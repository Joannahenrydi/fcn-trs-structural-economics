"""Persistent multi-session liquidity stress with conditional note repricing."""
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import json

import numpy as np

from experiments.baseline import ROOT
from experiments.historical_replay import BOOKS, mark
from experiments.market_data import market_inputs
from experiments.regulatory_feasibility import allocate


@dataclass
class Position:
    trade: str
    pool: str
    cash: float
    strike: float
    ki: float
    ko: float
    knocked: bool
    remaining: np.ndarray
    normals: np.ndarray
    reference: bool
    value: float
    live: bool


def advance(position, spot, rate, vol, historical):
    """Advance closing state and return same-day coupon/redemption cash."""
    if not position.live:
        return 0.
    position.knocked |= spot <= position.ki
    position.remaining -= 1
    coupon = historical["notional"] * historical["annual_coupon"] / historical["payments"]
    cash = 0.
    if position.remaining[0] == 0:
        cash = coupon
        final = len(position.remaining) == 1
        if final or spot >= position.ko:
            fraction = min(1., spot / position.strike) if final and position.knocked else 1.
            position.live = False
            position.value = 0.
            return cash + historical["notional"] * fraction
        position.remaining = position.remaining[1:]
    position.value = mark(spot, position.knocked, position.normals[:, :position.remaining[-1]],
                          rate, vol, historical["dividend_yield_proxy"], position.strike,
                          position.ki, position.ko, historical["notional"], coupon, position.remaining)
    return cash


def simulate(entity, legs, market, future_dates, terms, cfg, historical, csa, *, on_breach=None):
    def required_margin(value):
        return max(value-csa["vm_threshold_usd"], 0.), csa["im_rate"]*value

    margin = {leg.trade: required_margin(leg.value) for leg in legs if not leg.reference}
    pending = {}
    cash_pnl = total_pnl = external = terminal_shortfall = 0.
    closed = False
    timeline = []
    previous = market[0]
    for i, day in enumerate(future_dates):
        elapsed = (day-previous).days
        previous = day
        line = terms["line_usd"] * cfg["line_fractions"][i]
        if closed:
            timeline.append({"date": day.isoformat(), "state": "closed",
                             "unfunded_closeout_usd": terminal_shortfall, "cumulative_pnl_usd": total_pnl})
            continue
        carry = external * (market[2]+cfg["financing_spread"]) * elapsed/360
        cash_pnl -= carry
        total_pnl -= carry
        settlement = 0.
        for trade, amount in pending.pop(i, {}).items():
            settlement += sum(amount) - sum(margin[trade])
            margin[trade] = amount
        gross = market_pnl = 0.
        eligibility = cfg["eligible_cash_fractions"][i]
        for leg in legs:
            old = leg.value
            distribution = advance(leg, market[1]*cfg["spot_multipliers"][i],
                                   market[2], market[3]+cfg["vol_additions"][i], historical)
            delta = leg.value-old+distribution
            market_pnl += delta if leg.reference else -delta
            # TR resets settle daily. Note redemptions are funded by release of
            # a reserve equal to the preceding mark. Coupon cash is unreserved.
            if leg.reference:
                cash_pnl += delta
            elif distribution:
                cash_pnl += (old if not leg.live else 0.)-distribution
            gross += leg.value
            if not leg.reference:
                vm, im = required_margin(leg.value)
                posted_vm, _ = margin[leg.trade]
                if leg.live and abs(vm-posted_vm) < csa["vm_minimum_transfer_usd"]:
                    vm = posted_vm
                pending.setdefault(i+cfg["margin_lag_sessions"], {})[leg.trade] = (vm, im)
        total_pnl += market_pnl
        funded = []
        for leg in legs:
            if leg.reference:
                continue
            vm, im = margin[leg.trade]
            funded.append((leg.trade, entity, leg.pool, vm, im,
                           leg.cash*eligibility if leg.live else 0.))
        collateral_external, reused = allocate(funded, 1., True)
        external = max(collateral_external-cash_pnl, 0.)
        shortfall = max(external-line, 0.)
        penalty = 0.
        if shortfall:
            if on_breach is not None:
                on_breach(day=day, funded=funded, legs=legs, pending=pending,
                          cash_pnl=cash_pnl, line=line, closeout_bps=cfg["closeout_bps"])
            penalty = gross * cfg["closeout_bps"]/10000
            # Close at current marks with slippage; modeled collateral returns
            # on closeout and the short note reserve finances its repurchase.
            total_pnl -= penalty
            cash_pnl -= penalty
            terminal_shortfall = max(-cash_pnl-line, 0.)
            closed = True
        timeline.append({"date": day.isoformat(), "state": "forced_closeout" if closed else "open",
                         "settled_margin_call_usd": settlement, "posted_collateral_usd": sum(map(sum, margin.values())),
                         "next_margin_due_usd": sum(sum(amount)-sum(margin[t]) for t, amount in
                                                    pending.get(i+1, {}).items()),
                         "reused_usd": reused, "external_usd": external, "line_usd": line,
                         "pre_closeout_shortfall_usd": shortfall, "unfunded_closeout_usd": terminal_shortfall,
                         "closeout_cost_usd": penalty, "market_pnl_usd": market_pnl,
                         "funding_cost_usd": carry, "cumulative_pnl_usd": total_pnl})
    return timeline


def main(*, on_breach=None, write_results=True):
    def config(name):
        return json.loads((ROOT / f"configs/{name}.json").read_text())

    cfg, historical, csa = (config(name) for name in ("multiday_stress", "historical", "daily_pnl"))
    entities = config("entity_stress")["entities"]
    market = market_inputs(ROOT / "data/market", date.fromisoformat(historical["end"]),
                           historical["vol_lookback"])
    indices = {row[0].isoformat(): i for i, row in enumerate(market)}
    rows = defaultdict(dict)
    entries = {}
    with (ROOT / "results/historical_ledger.csv").open() as file:
        for row in csv.DictReader(file):
            rows[row["date"], row["trade_id"]][row["book"]] = row
            if row["book"] == BOOKS[3] and row["date"] == row["effective_date"]:
                entries[row["trade_id"]] = (row["date"], float(row["note_entry_cash"]))
    output = {}
    interval = historical["sessions_per_payment"]
    for anchor in cfg["anchor_dates"]:
        legs = defaultdict(list)
        index = indices[anchor]
        for order, (trade, (start, cash)) in enumerate(sorted(entries.items())):
            snapshot = rows.get((anchor, trade), {})
            if not snapshot:
                continue
            direct, d = snapshot[BOOKS[0]], snapshot[BOOKS[3]]
            age = index-indices[start]
            remaining = np.arange((age//interval+1)*interval,
                                  historical["payments"]*interval+1, interval)-age
            if not len(remaining):
                continue
            initial = market[indices[start]][1]
            rng = np.random.default_rng(historical["valuation_seed"]+market[indices[start]][0].toordinal())
            half = rng.standard_normal((historical["valuation_paths"]//2, historical["payments"]*interval))
            normals = np.vstack((half, -half))
            for reference, row, live_field, mark_field, ko in (
                (False, direct, "note_live", "client_note_mark", "ko_ratio"),
                (True, d, "trs_reference_live", "trs_reference_mark", "imperfect_ko_ratio"),
            ):
                if row[live_field] != "True":
                    continue
                value = float(row[mark_field])
                legs[f"entity_{order%2}"].append(Position(
                    trade, f"pool_{(order//2)%2}", cash if (order//4)%4 != 0 else 0.,
                    initial*historical["strike_ratio"], initial*historical["ki_ratio"],
                    initial*historical[ko], row["knock_in"] == "True",
                    remaining.copy(), normals, reference, value, True))
        dates = [row[0] for row in market[index+1:index+1+len(cfg["spot_multipliers"])]]
        if len(dates) != len(cfg["spot_multipliers"]):
            raise ValueError("Anchor requires a full stress window")
        output[anchor] = {entity: simulate(entity, legs[entity], market[index], dates, terms,
                                           cfg, historical, csa,
                                           on_breach=(on_breach if anchor == "2020-03-16"
                                                      and entity == "entity_0" else None))
                          for entity, terms in entities.items()}
    if write_results:
        (ROOT / "results/multiday_stress.json").write_text(json.dumps(output, indent=2)+"\n")


if __name__ == "__main__":
    main()

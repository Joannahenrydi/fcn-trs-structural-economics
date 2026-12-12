"""Synthetic eligibility and capital constraints on frozen replay positions."""
import csv
from collections import defaultdict
from datetime import date
import json

import numpy as np

from experiments.baseline import ROOT
from experiments.historical_replay import BOOKS
from experiments.treasury_replay import prior_lookup


def allocate(positions, fraction, pool):
    """Allocate eligible cash across VM only, with independent funding of IM."""
    buckets = defaultdict(lambda: [0., 0.])
    for trade, entity, group, vm, im, cash in positions:
        bucket = buckets[(entity, group) if pool else (entity, group, trade)]
        bucket[0] += vm
        bucket[1] += fraction * cash
    reusable = sum(min(vm, supply) for vm, supply in buckets.values())
    collateral = sum(vm + im for _, _, _, vm, im, _ in positions)
    return collateral-reusable, reusable


def main():
    cfg = json.loads((ROOT / "configs/regulatory_scenarios.json").read_text())
    funding = json.loads((ROOT / "configs/daily_pnl.json").read_text())
    directory = ROOT / "data/market"
    hibor = prior_lookup(json.loads((directory / "hibor_overnight.json").read_text()))
    with (directory / "DEXHKUS.csv").open() as file:
        fx = prior_lookup({row["observation_date"]: float(row["DEXHKUS"])
                           for row in csv.DictReader(file) if row["DEXHKUS"] not in ("", ".")})
    days, entries = defaultdict(list), {}
    with (ROOT / "results/daily_pnl_ledger.csv").open() as file:
        for row in csv.DictReader(file):
            if row["book"] != BOOKS[3]:
                continue
            days[row["date"]].append(row)
            if row["date"] == row["effective_date"]:
                entries[row["trade_id"]] = float(row["note_entry_cash"])
    metadata = {trade: (f"entity_{i%2}", f"pool_{(i//2)%2}", (i//4)%4 != 0)
                for i, trade in enumerate(sorted(entries))}
    results = {}
    for name, fraction, pool in (("A_no_reuse", 0., False), ("B_local_half", .5, False),
                                 ("C_eligible_pool", 1., True)):
        prior_day = None
        external = reused = cumulative = 0.
        observations = []
        for day, rows in sorted(days.items()):
            current = date.fromisoformat(day)
            dt = (current-date.fromisoformat(prior_day)).days/360 if prior_day else 0.
            old_fx, new_fx = fx(prior_day or day), fx(day)
            sofr_row = max(rows, key=lambda row: float(row["act_360_days"]))
            sofr = float(sofr_row["prior_sofr"])
            weight = funding["hkd_funding_fraction"]
            hkd_liability = external*weight*old_fx
            fx_pnl = hkd_liability*(1/old_fx-1/new_fx)
            carry = dt*(external*(1-weight)*(sofr+funding["collateral_funding_spread"])
                        +reused*sofr+hkd_liability*hibor(prior_day or day)/100/new_fx
                        -(external+reused)*sofr)
            positions = []
            gross = market = base = 0.
            for row in rows:
                trade = row["trade_id"]
                entity, group, allowed = metadata[trade]
                cash = entries[trade] if allowed and row["note_live"] == "True" else 0.
                positions.append((trade, entity, group, float(row["vm_posted_usd"]),
                                  float(row["im_posted_usd"]), cash))
                market += float(row["market_and_contract_residual_usd"])
                base += (float(row["funding_cost"])-float(row["collateral_net_carry_usd"])
                         -float(row["funding_compounding_usd"]))
                gross += abs(float(row["hedge_note_mark"]))+abs(float(row["trs_reference_mark"]))
            pnl = market-base-carry+fx_pnl
            cumulative += pnl
            external, reused = allocate(positions, fraction, pool)
            capital_charge = cfg["gross_mtm_capital_proxy_rate"]*gross
            headroom = (cfg["opening_liquid_capital_usd_assumed"]+cumulative-capital_charge
                        -cfg["required_liquid_capital_floor_usd_assumed"]-cfg["management_buffer_usd"])
            observations.append((pnl, external, reused, capital_charge, headroom))
            prior_day = day
        pnl, external, reused, charge, headroom = np.array(observations).T
        es = float(np.sort(-pnl)[-int(np.ceil(.025*len(pnl))):].mean())
        checks = {"capital_proxy": bool(headroom.min() >= 0),
                  "liquidity": bool(external.max() <= cfg["external_funding_limit_usd"]),
                  "tail_risk": es <= cfg["daily_es_limit_usd"]}
        results[name] = {"pnl_usd": cumulative, "es_usd": es,
                         "peak_external_usd": float(external.max()), "peak_reused_usd": float(reused.max()),
                         "peak_capital_charge_proxy_usd": float(charge.max()),
                         "min_capital_headroom_proxy_usd": float(headroom.min()),
                         "checks": checks, "feasible": all(checks.values()),
                         "score_usd": float(cumulative-cfg["capital_shadow_weight"]*charge.max()
                                            -cfg["liquidity_shadow_weight"]*external.max())}
    selected = max((name for name in results if results[name]["feasible"]),
                   key=lambda name: results[name]["score_usd"], default=None)
    payload = {"scope": "synthetic policy and portfolio-level capital proxy",
               "assumptions": cfg, "scenarios": results, "best_feasible_if_trade_required": selected,
               "selected_if_no_trade_available": (selected if selected and results[selected]["score_usd"] > 0
                                                  else "no_trade")}
    (ROOT / "results/regulatory_feasibility.json").write_text(json.dumps(payload, indent=2)+"\n")


if __name__ == "__main__":
    main()

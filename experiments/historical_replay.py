"""Paired historical trade replay with daily conditional revaluation."""
import csv
import hashlib
import json
from datetime import date

import numpy as np

from experiments.baseline import ROOT
from experiments.market_data import SERIES, market_inputs
from src.gbm import spot_paths

BOOKS = ("A_direct_fcn", "B_matched_fcn", "C_matched_trs", "D_imperfect_trs")


def mark(spot, knocked_in, future, rate, vol, dividend, strike, ki, ko,
         notional, coupon, payment_steps):
    """Conditional GBM marks using only current state and future session offsets."""
    paths = spot_paths(spot, rate-dividend, vol, 1/252, future)
    observed = paths[:, payment_steps-1]
    call = observed[:, :-1] >= ko
    exit_index = np.full(len(paths), len(payment_steps)-1)
    if call.shape[1]:
        hit = call.any(axis=1)
        exit_index[hit] = call[hit].argmax(axis=1)
    live = np.arange(len(payment_steps)) <= exit_index[:, None]
    discount = np.exp(-rate * payment_steps / 252)
    has_ki = knocked_in | (paths.min(axis=1) <= ki)
    loss = notional * np.maximum(1 - observed[:, -1] / strike, 0)
    principal = notional - loss*has_ki*(exit_index == len(payment_steps)-1)
    return float(np.mean((coupon*live) @ discount + discount[exit_index]*principal))


def leg(rows, start, end, cfg, ko_ratio):
    n = cfg["notional"]
    interval = cfg["sessions_per_payment"]
    tenor = cfg["payments"] * interval
    coupon = n * cfg["annual_coupon"] / cfg["payments"]
    initial = rows[start][1]
    strike, ki, ko = initial * np.array([cfg["strike_ratio"], cfg["ki_ratio"], ko_ratio])
    knocked_in = False
    values = {}
    rng = np.random.default_rng(cfg["valuation_seed"] + rows[start][0].toordinal())
    half = rng.standard_normal((cfg["valuation_paths"]//2, tenor))
    common_normals = np.vstack((half, -half))
    for i in range(start, min(end, start+tenor)+1):
        day, spot, rate, vol, _ = rows[i]
        age = i-start
        knocked_in |= age > 0 and spot <= ki
        payment = age > 0 and age % interval == 0
        called = payment and age < tenor and spot >= ko
        matured = age == tenor
        redemption = n if called else (n * min(1, spot/strike) if matured and knocked_in
                                       else n if matured else 0.)
        paid_coupon = coupon if payment else 0.
        pv = 0.
        if not (called or matured):
            offsets = np.arange((age//interval+1)*interval, tenor+1, interval)-age
            normals = common_normals[:, :offsets[-1]]
            pv = mark(spot, knocked_in, normals, rate, vol, cfg["dividend_yield_proxy"],
                      strike, ki, ko, n, coupon, offsets)
        values[i] = (pv, paid_coupon, redemption, knocked_in, called or matured)
        if called or matured:
            break
    return values


def ledger(rows, start, end, cfg):
    direct = leg(rows, start, end, cfg, cfg["ko_ratio"])
    imperfect = leg(rows, start, end, cfg, cfg["imperfect_ko_ratio"])
    trade_id = f"SPX-{rows[start][0]}"
    previous = previous_d = 0.
    for i in range(start, max(max(direct), max(imperfect))+1):
        day, _, rate, vol, vix = rows[i]
        mv, coupon, principal, ki, closed = direct.get(i, (0., 0., 0., False, False))
        mv_d, coupon_d, principal_d, ki_d, closed_d = imperfect.get(i, (0., 0., 0., False, False))
        entry = i == start
        days = 0 if entry else (day-rows[i-1][0]).days
        prior_rate = rate if entry else rows[i-1][2]
        dt = days/360
        # Daily settlement/reset convention. Prior mark is the overnight balance.
        accrued = previous * prior_rate * dt
        accrued_d = previous_d * prior_rate * dt
        direct_funding = previous * (prior_rate + cfg["direct_funding_spread"]) * dt
        d_funding = accrued_d + previous_d*cfg["imperfect_funding_spread"]*dt
        upl = 0. if entry else mv-previous
        upl_d = 0. if entry else mv_d-previous_d
        # TRS variation is settled daily and booked as realized at that reset.
        matched_trs = upl+coupon+principal
        imperfect_trs = upl_d+coupon_d+principal_d
        items = (
            (mv, upl, coupon, principal, 0., 0., direct_funding, previous, ki, closed),
            (0., 0., 0., 0., 0., 0., 0., 0., ki, closed),
            (-mv, -upl, -coupon, -principal, matched_trs, accrued, accrued, 0., ki, closed),
            (-mv, -upl, -coupon, -principal, imperfect_trs, accrued, d_funding,
             max(previous_d-previous, 0), ki_d, closed_d),
        )
        expected = (upl+coupon+principal-direct_funding, 0., 0.,
                    imperfect_trs-matched_trs+accrued-d_funding)
        for book, item, check in zip(BOOKS, items, expected):
            value, delta, cash, redemption, trs, income, cost, liquidity, hit, exit_event = item
            realized = cash+redemption+trs+income-cost
            net = realized+delta
            long_note = book in (BOOKS[0], BOOKS[1])
            short_note = book != BOOKS[0]
            has_trs = book in (BOOKS[2], BOOKS[3])
            ref_mark = mv_d if book == BOOKS[3] else mv
            yield {"trade_id": trade_id, "effective_date": rows[start][0], "date": day,
                   "book": book, "market_value": value, "upl_change": delta,
                   "client_note_mark": mv if long_note else 0.,
                   "hedge_note_mark": -mv if short_note else 0.,
                   "client_note_coupon": coupon if long_note else 0.,
                   "hedge_note_coupon": -coupon if short_note else 0.,
                   "client_note_redemption": principal if long_note else 0.,
                   "hedge_note_redemption": -principal if short_note else 0.,
                   "trs_reference_mark": ref_mark if has_trs else 0.,
                   "note_entry_cash": -value if entry else 0.,
                   "note_live": mv != 0,
                   "trs_reference_live": has_trs and ref_mark != 0,
                   "rpl_cash_and_carry": realized, "coupon_cash": cash, "redemption_cash": redemption,
                   "trs_total_return_settlement": trs, "financing_income": income,
                   "funding_cost": cost, "prior_sofr": prior_rate, "act_360_days": days,
                   "funding_gap_proxy": liquidity, "realized_vol_proxy": vol, "vix_pct": vix,
                   "knock_in": hit, "exit_event": exit_event,
                   "daily_pnl": net, "unexplained_pnl": net-check}
        previous, previous_d = mv, mv_d


def summarize(records):
    output = {}
    for book in BOOKS:
        rows = [row for row in records if row["book"] == book]
        by_day, by_trade = {}, {}
        for row in rows:
            pnl = row["daily_pnl"]
            by_day[row["date"]] = by_day.get(row["date"], 0) + pnl
            by_trade[row["trade_id"]] = by_trade.get(row["trade_id"], 0) + pnl
        daily = np.array([by_day[day] for day in sorted(by_day)])
        curve = np.r_[0., np.cumsum(daily)]
        losses = np.sort(-daily)
        output[book] = {
            "historical_net_pnl_usd": float(curve[-1]),
            "mean_cohort_pnl_usd": float(np.mean(list(by_trade.values()))),
            "gross_funding_cost_usd": sum(row["funding_cost"] for row in rows),
            "net_funding_cost_usd": sum(row["funding_cost"]-row["financing_income"] for row in rows),
            "max_single_cohort_funding_gap_proxy_usd": max(row["funding_gap_proxy"] for row in rows),
            "active_date_daily_es_97_5_usd": float(losses[-int(np.ceil(.025*len(losses))):].mean()),
            "maximum_drawdown_usd": float((np.maximum.accumulate(curve)-curve).max()),
            "max_abs_reconciliation_error_usd": max(abs(row["unexplained_pnl"]) for row in rows),
        }
    return output


def main():
    cfg = json.loads((ROOT / "configs/historical.json").read_text())
    directory = ROOT / "data/market"
    rows = market_inputs(directory, date.fromisoformat(cfg["end"]), cfg["vol_lookback"])
    start = date.fromisoformat(cfg["start"])
    starts = [i for i, row in enumerate(rows) if row[0] >= start and
              (i == 0 or rows[i-1][0].month != row[0].month)]
    if not starts:
        raise ValueError("No replay start dates in market snapshot")
    records = [record for i in starts for record in ledger(rows, i, len(rows)-1, cfg)]
    open_cohorts = sorted({row["trade_id"] for row in records
                           if row["date"] == rows[-1][0] and (row["note_live"] or row["trs_reference_live"])})
    with (ROOT / "results/historical_ledger.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    result = {
        "data_sha256": {name: hashlib.sha256((directory / f"{name}.csv").read_bytes()).hexdigest()
                        for name in SERIES},
        "first_trade": rows[starts[0]][0].isoformat(), "market_through": rows[-1][0].isoformat(),
        "monthly_cohorts": len(starts), "ledger_rows": len(records), "open_cohorts": open_cohorts,
        "books": summarize(records),
    }
    if any(book["max_abs_reconciliation_error_usd"] > 1e-6 for book in result["books"].values()):
        raise RuntimeError("Ledger does not reconcile")
    (ROOT / "results/historical_summary.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()

"""Daily economic P&L, deferred interest and collateral roll-forward."""
import csv
import json
from collections import defaultdict
from datetime import date

from experiments.baseline import ROOT
from experiments.historical_replay import BOOKS, summarize


def roll_forward(rows, cfg, dates):
    vm = im = pending = mark = cash_total = pnl_total = 0.0
    for source in rows:
        day = date.fromisoformat(source["date"])
        dt = float(source["act_360_days"]) / 360
        rate = float(source["prior_sofr"])
        value = float(source["market_value"])
        book = source["book"]
        active = source["note_live"] == "True" or source["trs_reference_live"] == "True"
        posted = vm + im
        # Research CSA for D's unsettled note hedge. Daily reset TRS has zero
        # post-reset MTM. Posted principal is a recoverable asset.
        target = max(-value - cfg["vm_threshold_usd"], 0.) if book == BOOKS[3] else 0.
        if not active or value == 0 or abs(target - vm) >= cfg["vm_minimum_transfer_usd"]:
            vm = target
        im = cfg["im_rate"] * abs(value) if book == BOOKS[3] else 0.
        transfer = vm + im - posted
        hkd_usd = posted * cfg["hkd_funding_fraction"]
        usd_balance = posted - hkd_usd
        hkd_balance = hkd_usd * cfg["usd_hkd_fx_scenario"]
        usd_cost = usd_balance * (rate + cfg["collateral_funding_spread"]) * dt
        hkd_cost = hkd_balance * cfg["hkd_annual_rate_scenario"] * dt
        collateral_interest = posted * rate * dt
        collateral_net = usd_cost + hkd_cost / cfg["usd_hkd_fx_scenario"] - collateral_interest

        base_carry = float(source["funding_cost"]) - float(source["financing_income"])
        # Compound the unpaid net debit at SOFR. Settle at month-end, or on
        # terminal close. At an open replay cutoff the accrual remains due.
        financing = base_carry + collateral_net + pending * rate * dt
        pending += financing
        following_session = dates.get(source["date"])
        settle = not active or (following_session is not None and following_session.month != day.month)
        funding_cash = pending if settle else 0.
        pending -= funding_cash

        entry = float(source["note_entry_cash"])
        coupon = float(source["coupon_cash"])
        redemption = float(source["redemption_cash"])
        reset = float(source["trs_total_return_settlement"])
        realized = entry + coupon + redemption + reset - funding_cash
        unrealized = value - mark - financing + funding_cash
        daily = realized + unrealized
        cash_total += realized - transfer
        pnl_total += daily
        balance_sheet = cash_total + value + vm + im - pending
        residual_market = float(source["upl_change"]) + coupon + redemption + reset
        yield {
            **source, "date": day, "vm_posted_usd": vm, "im_posted_usd": im,
            "vm_im_transfer_usd": transfer, "hkd_funding_balance": hkd_balance,
            "hkd_funding_cost_local": hkd_cost, "usd_collateral_funding_cost": usd_cost,
            "collateral_interest_usd": collateral_interest, "fx_pnl_usd": 0.,
            "deferred_financing_cash_usd": funding_cash, "funding_payable_usd": pending,
            "realized_cash_pnl_usd": realized, "unrealized_pnl_change_usd": unrealized,
            "cumulative_pnl_usd": pnl_total, "cumulative_cash_usd": cash_total,
            "market_and_contract_residual_usd": residual_market,
            "daily_pnl": daily, "funding_cost": financing,
            "financing_income": 0.,
            "funding_gap_proxy": float(source["funding_gap_proxy"]) + vm + im,
            "collateral_net_carry_usd": collateral_net,
            "funding_compounding_usd": financing - base_carry - collateral_net,
            "reference_termination_reset_usd": reset if source["exit_event"] == "True" else 0.,
            "unexplained_pnl": daily - residual_market + financing,
            "balance_sheet_error_usd": pnl_total - balance_sheet,
        }
        mark = value


def main():
    cfg = json.loads((ROOT / "configs/daily_pnl.json").read_text())
    groups = defaultdict(list)
    with (ROOT / "results/historical_ledger.csv").open(newline="") as handle:
        for row in csv.DictReader(handle):
            groups[row["trade_id"], row["book"]].append(row)
    calendar = sorted({row["date"] for rows in groups.values() for row in rows})
    dates = {a: date.fromisoformat(b) for a, b in zip(calendar, calendar[1:])}
    records = [row for rows in groups.values()
               for row in roll_forward(sorted(rows, key=lambda r: r["date"]), cfg, dates)]
    if not records or max(max(abs(r["balance_sheet_error_usd"]), abs(r["unexplained_pnl"]))
                          for r in records) > 1e-6:
        raise RuntimeError("Daily P&L failed reconciliation")
    with (ROOT / "results/daily_pnl_ledger.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    result = {"rows": len(records), "through": calendar[-1], "books": summarize(records),
              "max_balance_sheet_error_usd": max(abs(r["balance_sheet_error_usd"]) for r in records)}
    (ROOT / "results/daily_pnl_summary.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()

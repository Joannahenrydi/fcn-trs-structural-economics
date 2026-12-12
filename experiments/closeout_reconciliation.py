"""Reconcile closeout cash and enumerate paired whole-cohort reductions."""
from itertools import combinations
import json

from experiments.baseline import ROOT
from experiments.multiday_stress import main as replay
from experiments.regulatory_feasibility import allocate


def waterfall(selected, funded, marks, pending, cash_pnl, line, closeout_bps):
    fractions = dict.fromkeys(selected, 1.) if isinstance(selected, set) else selected
    retained = [(t, e, p, vm*keep, im*keep, cash*keep)
                for t, e, p, vm, im, cash in funded
                if (keep := 1-fractions.get(t, 0.)) > 0]
    initial_collateral = sum(vm+im for _, _, _, vm, im, _ in funded)
    remaining_collateral = sum(vm+im for _, _, _, vm, im, _ in retained)
    _, reuse_before = allocate(funded, 1., True)
    _, reuse_after = allocate(retained, 1., True)
    initial_need = max(initial_collateral-reuse_before-cash_pnl, 0.)
    draw = min(initial_need, line)
    opening_cash = cash_pnl+reuse_before+draw-initial_collateral
    returned_vm = sum(row[3]*fractions.get(row[0], 0.) for row in funded)
    returned_im = sum(row[4]*fractions.get(row[0], 0.) for row in funded)
    repurchase = sum(marks[t][0]*fraction for t, fraction in fractions.items())
    reference = sum(marks[t][1]*fraction for t, fraction in fractions.items())
    # The TRS is settled through the trigger close. Its reference mark
    # determines execution slippage but is not a second closeout receipt.
    fee = (repurchase+reference)*closeout_bps/10000
    available = (opening_cash+returned_vm+returned_im+reuse_after-reuse_before
                 +repurchase-repurchase-fee)
    repay = min(max(available, 0.), draw)
    new_draw = min(max(-available, 0.), line-draw)
    closing_cash = available-repay+new_draw
    closing_debt = draw-repay+new_draw
    requirement = closing_debt+max(-closing_cash, 0.)
    independent = max(remaining_collateral-reuse_after-(cash_pnl-fee), 0.)
    # Cash, debt, collateral and attributed reuse must conserve economic equity.
    starting_equity = opening_cash+initial_collateral-draw-reuse_before
    ending_equity = closing_cash+remaining_collateral-closing_debt-reuse_after
    return {
        "closed_cohorts": sorted(t for t, f in fractions.items() if f == 1.),
        "liquidated_fractions": fractions,
        "opening_cash_after_line_usd": opening_cash,
        "opening_draw_usd": draw,
        "pre_closeout_line_gap_usd": max(initial_need-line, 0.),
        "vm_returned_usd": returned_vm, "im_returned_usd": returned_im,
        "reuse_capacity_change_usd": reuse_after-reuse_before,
        "note_repurchase_cash_usd": -repurchase, "note_reserve_release_usd": repurchase,
        "trs_closeout_cash_after_daily_reset_usd": 0.,
        "cancelled_pending_margin_net_usd": sum(pending.get(t, 0.)*f for t, f in fractions.items()),
        "closeout_cost_usd": fee, "repayment_usd": repay, "incremental_draw_usd": new_draw,
        "closing_cash_usd": closing_cash, "closing_debt_usd": closing_debt,
        "remaining_required_funding_usd": requirement,
        "remaining_shortfall_usd": max(-closing_cash, 0.),
        "independent_funding_difference_usd": requirement-independent,
        "economic_equity_difference_usd": ending_equity-starting_equity+fee,
        "remaining_absolute_mark_mismatch_usd": sum(abs(a-b)*(1-fractions.get(t, 0.)) for t, (a,b) in marks.items()),
    }


def evaluate(day, funded, legs, pending, cash_pnl, line, closeout_bps):
    marks = {leg.trade: [0., 0.] for leg in legs}
    for leg in legs:
        marks[leg.trade][int(leg.reference)] = leg.value
    posted = {t: vm+im for t, _, _, vm, im, _ in funded}
    obligations = {t: sum(amount)-posted[t] for group in pending.values() for t, amount in group.items()}
    trades = sorted(t for t, values in marks.items() if sum(values) or posted.get(t, 0.))
    candidates = [waterfall(set(choice), funded, marks, obligations, cash_pnl, line, closeout_bps)
                  for n in range(len(trades)+1) for choice in combinations(trades, n)]
    if max(abs(row[field]) for row in candidates for field in (
            "independent_funding_difference_usd", "economic_equity_difference_usd")) > 1e-6:
        raise RuntimeError("Closeout waterfall failed reconciliation")
    feasible = [row for row in candidates if row["remaining_shortfall_usd"] <= 1e-6
                and len(row["closed_cohorts"]) < len(trades)]
    fractional = []
    for trade in trades:
        def at(fraction):
            return waterfall({trade: fraction}, funded, marks, obligations, cash_pnl, line, closeout_bps)

        if at(1.)["remaining_shortfall_usd"] > 0:
            continue
        low, high = 0., 1.
        for _ in range(48):
            mid = (low+high)/2
            if at(mid)["remaining_shortfall_usd"] > 0:
                low = mid
            else:
                high = mid
        fractional.append(at(high))
    for row in fractional:
        if max(abs(row[field]) for field in (
                "independent_funding_difference_usd", "economic_equity_difference_usd")) > 1e-6:
            raise RuntimeError("Fractional closeout failed reconciliation")
    return {"date": day.isoformat(), "line_usd": line, "candidates": len(candidates),
            "full_liquidation": candidates[-1],
            "no_action": candidates[0],
            "minimum_cost_single_cohort_fraction": min(
                fractional, key=lambda r: r["closeout_cost_usd"], default=None),
            "minimum_cost_partial": min(feasible, key=lambda r: r["closeout_cost_usd"], default=None),
            "minimum_residual_mark_mismatch_partial": min(
                feasible, key=lambda r: (r["remaining_absolute_mark_mismatch_usd"], r["closeout_cost_usd"]),
                default=None)}


def main():
    results = []
    replay(on_breach=lambda **snapshot: results.append(evaluate(**snapshot)), write_results=False)
    if len(results) != 1:
        raise RuntimeError("Expected one March 2020 Entity 0 closeout")
    (ROOT / "results/closeout_reconciliation.json").write_text(json.dumps(results[0], indent=2)+"\n")


if __name__ == "__main__":
    main()

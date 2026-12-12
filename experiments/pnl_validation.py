"""Independent cash and financing reconstruction, plus P&L explain scenarios."""
import csv
from collections import defaultdict
from datetime import date
import html
import json
from math import prod

from experiments.baseline import ROOT
from experiments.daily_pnl import roll_forward
from experiments.historical_replay import BOOKS


def oracle(rows, cfg, historical, calendar):
    """Price funding from lagged balances and closed-form cash-flow growth."""
    vm = im = note = reference = cash = 0.
    interest_flows = []
    for i, row in enumerate(rows):
        book = row["book"]
        today = row["date"]
        dt = (date.fromisoformat(today)-date.fromisoformat(rows[i-1]["date"])).days/360 if i else 0.
        r = float(row["prior_sofr"])
        posted = vm+im
        mark = float(row["market_value"])
        carry = 0.
        if book == BOOKS[0]:
            carry = note*(r+historical["direct_funding_spread"])*dt
        elif book == BOOKS[3]:
            carry = (reference*(r+historical["imperfect_funding_spread"])-note*r)*dt
        weight = cfg["hkd_funding_fraction"]
        carry += posted*dt*((1-weight)*cfg["collateral_funding_spread"]
                            +weight*(cfg["hkd_annual_rate_scenario"]-r))
        interest_flows.append((carry, 1+r*dt))
        accrued = sum(flow*prod(growth for _, growth in interest_flows[j+1:])
                      for j, (flow, _) in enumerate(interest_flows))

        alive = row["note_live"] == "True" or row["trs_reference_live"] == "True"
        following = calendar.get(today)
        settle = not alive or (following is not None and following.month != date.fromisoformat(today).month)
        settlement = accrued if settle else 0.
        if settle:
            interest_flows.clear()
        note = abs(float(row["hedge_note_mark"])) if book != BOOKS[0] else mark
        reference = float(row["trs_reference_mark"])
        if book == BOOKS[3]:
            required = max(note-cfg["vm_threshold_usd"], 0.)
            if note == 0 or abs(vm-required) >= cfg["vm_minimum_transfer_usd"]:
                vm = required
            im = cfg["im_rate"]*note
        trade_cash = sum(float(row[key]) for key in (
            "client_note_coupon", "hedge_note_coupon", "client_note_redemption",
            "hedge_note_redemption", "trs_total_return_settlement"))
        if i == 0:
            trade_cash -= mark
        cash += trade_cash-settlement-(vm+im-posted)
        unpaid = accrued-settlement
        yield (vm, im, settlement, unpaid, cash, cash+mark+vm+im-unpaid)


def explain(records):
    days = defaultdict(lambda: defaultdict(float))
    totals = defaultdict(float)
    for row in records:
        components = {
            "market_and_contract": row["market_and_contract_residual_usd"],
            "base_funding": -row["funding_cost"] + row["collateral_net_carry_usd"] + row["funding_compounding_usd"],
            "collateral_carry": -row["collateral_net_carry_usd"],
            "deferred_compounding": -row["funding_compounding_usd"],
        }
        for key, value in components.items():
            totals[key] += value
            days[row["date"].isoformat()][key] += value
    ranked = sorted(days, key=lambda day: sum(days[day].values()))
    return dict(totals), [{"date": day, "pnl_usd": sum(days[day].values()), **days[day]}
                          for day in ranked[:5]]


def waterfall(totals, output):
    """Publish a dependency-free static chart of the measured P&L bridge."""
    labels = ["Market / contract", "Base funding", "Collateral carry", "Compounding", "Net P&L"]
    changes = list(totals.values())
    running = [0.]
    for change in changes:
        running.append(running[-1]+change/1e6)
    ranges = list(zip(running, running[1:])) + [(0., running[-1])]
    scale = 280 / max(abs(point) for point in running)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 415" role="img" aria-label="Imperfect TRS cumulative profit and loss waterfall in USD millions">',
           '<rect width="820" height="415" fill="white"/>',
           '<g font-family="sans-serif" fill="#172533" text-anchor="middle">',
           '<text x="410" y="30" font-size="20">Historical imperfect B2B TRS P&amp;L</text>',
           '<text x="410" y="54" font-size="13">USD millions · v0.5 research assumptions</text>']
    for i, (label, (a, b)) in enumerate(zip(labels, ranges)):
        x = 90 + i*160
        y = 81-min(0, max(a, b))*scale
        height = abs(b-a)*scale
        color = "#214c76" if i == 4 else "#ac493b"
        svg.append(f'<rect x="{x-43}" y="{y:.2f}" width="86" height="{max(height, 1):.2f}" fill="{color}"/>')
        svg.append(f'<text x="{x}" y="{y+height+17:.2f}" font-size="13">{b-a:+.3f}</text>')
        svg.append(f'<text x="{x}" y="403" font-size="13">{html.escape(label)}</text>')
    svg.extend(['</g>', '</svg>'])
    output.write_text("\n".join(svg)+"\n")


def main():
    cfg = json.loads((ROOT / "configs/daily_pnl.json").read_text())
    historical = json.loads((ROOT / "configs/historical.json").read_text())
    groups = defaultdict(list)
    with (ROOT / "results/historical_ledger.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            groups[row["trade_id"], row["book"]].append(row)
    days = sorted({row["date"] for rows in groups.values() for row in rows})
    calendar = {a: date.fromisoformat(b) for a, b in zip(days, days[1:])}
    fields = ("vm_posted_usd", "im_posted_usd", "deferred_financing_cash_usd",
              "funding_payable_usd", "cumulative_cash_usd", "cumulative_pnl_usd")
    errors = dict.fromkeys(fields, 0.)
    d_records = []
    count = 0
    for (_, book), rows in groups.items():
        rows.sort(key=lambda row: row["date"])
        actual = list(roll_forward(rows, cfg, calendar))
        for observed, expected in zip(actual, oracle(rows, cfg, historical, calendar), strict=True):
            count += 1
            for field, value in zip(fields, expected, strict=True):
                errors[field] = max(errors[field], abs(value-observed[field]))
        if book == BOOKS[3]:
            d_records.extend(actual)
    if count == 0 or max(errors.values()) > 1e-6:
        raise RuntimeError(f"Independent financing validation failed: {errors}")
    sensitivity = []
    for threshold in (0, 250000, 1000000):
        for im in (0., .05, .10):
            terms = {**cfg, "vm_threshold_usd": threshold, "im_rate": im}
            records = [record for (_, book), rows in groups.items() if book == BOOKS[3]
                       for record in roll_forward(rows, terms, calendar)]
            sensitivity.append({"threshold_usd": threshold, "im_rate": im,
                                "pnl_usd": sum(r["daily_pnl"] for r in records),
                                "peak_cohort_collateral_usd": max(
                                    r["vm_posted_usd"]+r["im_posted_usd"] for r in records)})
    totals, extremes = explain(d_records)
    result = {"verified_rows": count, "max_abs_oracle_errors_usd": errors,
              "imperfect_trs_bridge_usd": totals, "worst_five_daily_pnl": extremes,
              "csa_sensitivity": sensitivity}
    (ROOT / "results/pnl_validation.json").write_text(json.dumps(result, indent=2)+"\n")
    waterfall(totals, ROOT / "results/pnl_waterfall.svg")


if __name__ == "__main__":
    main()

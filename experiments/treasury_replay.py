"""Compare collateral cash reuse on the frozen historical portfolio."""
import argparse
from bisect import bisect_left
from collections import defaultdict
import csv
import hashlib
import json
from urllib.request import urlopen, urlretrieve

from experiments.baseline import ROOT
from experiments.historical_replay import BOOKS

HKMA = ("https://api.hkma.gov.hk/public/market-data-and-statistics/"
        "monthly-statistical-bulletin/er-ir/hk-interbank-ir-daily")


def download(directory, end):
    directory.mkdir(parents=True, exist_ok=True)
    urlretrieve("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXHKUS"
                f"&cosd=2018-12-01&coed={end}", directory / "DEXHKUS.csv")
    observations = {}
    for offset in range(0, 10000, 500):
        with urlopen(f"{HKMA}?segment=hibor.fixing&pagesize=500&offset={offset}", timeout=30) as response:
            page = json.load(response)
        if not page["header"]["success"]:
            raise RuntimeError(page["header"])
        records = page["result"]["records"]
        for record in records:
            day = record["end_of_day"]
            if "2018-12-01" <= day <= end and record["ir_overnight"] is not None:
                observations[day] = record["ir_overnight"]
        if not records or min(r["end_of_day"] for r in records) < "2018-12-01":
            break
    if not observations or min(observations) > "2019-01-01":
        raise RuntimeError("Incomplete HKMA pagination")
    (directory / "hibor_overnight.json").write_text(json.dumps(observations, sort_keys=True)+"\n")


def prior_lookup(series):
    dates = sorted(series)

    def lookup(day):
        index = bisect_left(dates, day)-1
        if index < 0:
            raise ValueError(f"No prior funding observation for {day}")
        return series[dates[index]]

    return lookup


def external_balance(positions, fraction, pool):
    collateral = sum(posted for posted, _ in positions)
    if pool:
        reused = min(collateral, fraction*sum(cash for _, cash in positions))
    else:
        reused = sum(min(posted, fraction*cash) for posted, cash in positions)
    return collateral-reused, reused


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--download-through")
    options = args.parse_args()
    directory = ROOT / "data/market"
    if options.download_through:
        download(directory, options.download_through)
    hk_file = directory / "hibor_overnight.json"
    fx_file = directory / "DEXHKUS.csv"
    rates = json.loads(hk_file.read_text())
    with fx_file.open() as handle:
        fx_rows = {row["observation_date"]: float(row["DEXHKUS"]) for row in csv.DictReader(handle)
                   if row["DEXHKUS"] not in ("", ".")}
    hibor, fx = prior_lookup(rates), prior_lookup(fx_rows)
    cfg = json.loads((ROOT / "configs/daily_pnl.json").read_text())
    entries, dates = {}, defaultdict(list)
    with (ROOT / "results/daily_pnl_ledger.csv").open() as handle:
        for row in csv.DictReader(handle):
            if row["book"] == BOOKS[3]:
                dates[row["date"]].append(row)
                if row["date"] == row["effective_date"]:
                    entries[row["trade_id"]] = float(row["note_entry_cash"])
    totals = {name: defaultdict(float) for name in ("A_no_reuse", "B_half_reuse", "C_treasury")}
    history = []
    previous = None
    for day, rows in sorted(dates.items()):
        # New cohorts have a zero day count. Recover the actual portfolio interval.
        dt = max(float(row["act_360_days"]) for row in rows)/360 if previous else 0.
        ongoing = max(rows, key=lambda row: float(row["act_360_days"]))
        sofr = float(ongoing["prior_sofr"])
        observed_fx = fx(day)
        prior_fx = fx(previous) if previous else observed_fx
        market = sum(float(row["market_and_contract_residual_usd"]) for row in rows)
        base = sum(float(row["funding_cost"])-float(row["collateral_net_carry_usd"])
                   -float(row["funding_compounding_usd"]) for row in rows)
        positions = [(float(row["vm_posted_usd"])+float(row["im_posted_usd"]),
                      entries[row["trade_id"]] if row["note_live"] == "True" else 0.) for row in rows]
        record = {"date": day, "lagged_hibor_pct": hibor(day), "lagged_usdhkd": observed_fx}
        for name, fraction, pool in (("A_no_reuse", 0., False), ("B_half_reuse", .5, False),
                                     ("C_treasury", 1., True)):
            total = totals[name]
            external, reused = external_balance(positions, fraction, pool)
            old_external, old_reused = total["prior_external"], total["prior_reused"]
            weight = cfg["hkd_funding_fraction"]
            borrowed_hkd = old_external*weight*prior_fx
            rate = hibor(previous)/100 if pool and previous else cfg["hkd_annual_rate_scenario"]
            fx_pnl = borrowed_hkd*(1/prior_fx-1/observed_fx) if pool else 0.
            interest = (old_external*(1-weight)*(sofr+cfg["collateral_funding_spread"])
                        +old_reused*sofr)*dt
            interest += borrowed_hkd*rate*dt/(observed_fx if pool else prior_fx)
            remuneration = (old_external+old_reused)*sofr*dt
            day_pnl = market-base-interest+remuneration+fx_pnl
            for field, value in (("pnl_usd", day_pnl), ("base_funding_usd", base),
                                 ("collateral_net_carry_usd", interest-remuneration),
                                 ("fx_pnl_usd", fx_pnl), ("market_contract_usd", market)):
                total[field] += value
            total["peak_external_usd"] = max(total["peak_external_usd"], external)
            total["prior_external"], total["prior_reused"] = external, reused
            record[name+"_pnl_usd"] = day_pnl
        previous = day
        history.append(record)
    for total in totals.values():
        del total["prior_external"], total["prior_reused"]
    result = {"first_date": history[0]["date"], "last_date": history[-1]["date"],
              "last_hibor_observation": max(rates), "last_fx_observation": max(fx_rows),
              "source_hashes": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (hk_file, fx_file)},
              "books": totals}
    (ROOT / "results/treasury_summary.json").write_text(json.dumps(result, indent=2)+"\n")
    with (ROOT / "results/treasury_daily.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=history[0])
        writer.writeheader()
        writer.writerows(history)


if __name__ == "__main__":
    main()

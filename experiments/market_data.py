"""Download public market series and assemble point-in-time replay inputs."""
import argparse
import csv
from datetime import date
from pathlib import Path
from urllib.request import urlretrieve

import numpy as np

from experiments.baseline import ROOT

SERIES = ("SP500", "SOFR", "VIXCLS")
ENDPOINT = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def download(directory, end):
    directory.mkdir(parents=True, exist_ok=True)
    for name in SERIES:
        target = directory / f"{name}.csv"
        temporary = target.with_suffix(".tmp")
        urlretrieve(f"{ENDPOINT}?id={name}&cosd=2018-10-01&coed={end}", temporary)
        temporary.replace(target)


def observations(directory, name):
    with (directory / f"{name}.csv").open(newline="") as handle:
        reader = csv.DictReader(handle)
        dates = reader.fieldnames[0]
        values = {}
        for row in reader:
            if row[name] not in ("", "."):
                value = float(row[name])
                if not np.isfinite(value) or (name != "SOFR" and value <= 0):
                    raise ValueError(f"Invalid {name} value on {row[dates]}")
                values[date.fromisoformat(row[dates])] = value
    return values


def market_inputs(directory, end, lookback):
    spot = observations(directory, "SP500")
    sofr = observations(directory, "SOFR")
    vix = observations(directory, "VIXCLS")
    dates = sorted(day for day in spot.keys() & vix.keys() if day <= end)
    rates_dates = sorted(sofr)
    levels = np.array([spot[day] for day in dates])
    returns = np.diff(np.log(levels))
    rows = []
    for i in range(lookback, len(dates)):
        day = dates[i]
        # SOFR is published on the following business day. Strictly prior
        # observation dates avoid assuming knowledge of same-day SOFR.
        index = np.searchsorted(rates_dates, day) - 1
        if index < 0 or (day - rates_dates[index]).days > 7:
            raise ValueError(f"Missing lagged SOFR near {day}")
        vol = returns[i-lookback:i].std(ddof=1) * np.sqrt(252)
        rows.append((day, levels[i], sofr[rates_dates[index]] / 100, vol, vix[day]))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--directory", type=Path, default=ROOT / "data/market")
    args = parser.parse_args()
    download(args.directory, args.end)

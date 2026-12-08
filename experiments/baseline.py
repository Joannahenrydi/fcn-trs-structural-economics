"""Run the frozen synthetic contract and validation experiments."""
import json
from pathlib import Path

import numpy as np

from src.fcn import Note
from src.gbm import spot_paths
from src.trs import synthetic_ledger
from src.vanilla import EuropeanOption, black_scholes

ROOT = Path(__file__).resolve().parents[1]


def estimate(samples):
    mean = float(samples.mean())
    half_width = float(1.96 * samples.std(ddof=1) / np.sqrt(len(samples)))
    return {"mean": mean, "ci95_half_width": half_width}


def main():
    c = json.loads((ROOT / "configs/baseline.json").read_text())
    note = Note(**{key: c[key] for key in Note.__dataclass_fields__})
    rng = np.random.default_rng(c["seed"])
    prices, coupon_annuities, put_values, call_flags = [], [], [], []
    max_error = 0.0
    for start in range(0, c["paths"], 4096):
        normals = rng.standard_normal((min(4096, c["paths"] - start), c["steps"]))
        spots = spot_paths(c["spot"], c["rate"] - c["dividend"],
                           c["volatility"], c["tenor"] / c["steps"], normals)
        times, exit_index, coupons, principal = note.cashflows(spots)
        discount = np.exp(-c["rate"] * times)
        distributions = coupons + principal
        prices.append(distributions @ discount)
        coupon_annuities.append(coupons @ discount / c["coupon"])
        put_values.append(np.maximum(c["strike"] - spots[:, -1], 0) * discount[-1])
        alive_after_payment = np.arange(c["payments"]) < exit_index[:, None]
        call_flags.append(exit_index < c["payments"] - 1)
        # Deliberately simple reset schedule. The identity holds for any
        # adapted marks with zero terminal balance, including fair marks.
        marks = c["notional"] * np.column_stack((np.ones(len(spots)), alive_after_payment))
        initial, trs, cash = synthetic_ledger(distributions, marks, times, c["rate"])
        direct_pv = initial + distributions @ discount
        synthetic_pv = initial + (trs + cash) @ discount
        max_error = max(max_error, float(np.max(np.abs(direct_pv - synthetic_pv))))

    pvs = np.concatenate(prices)
    annuity = np.concatenate(coupon_annuities).mean()
    put = EuropeanOption(c["spot"], c["strike"], c["tenor"], c["rate"],
                         c["dividend"], c["volatility"], "put")
    benchmark = estimate(np.concatenate(put_values))
    benchmark["black_scholes"] = black_scholes(put)
    result = {
        "paths": len(pvs),
        "fcn_pv_usd": estimate(pvs),
        "par_coupon": float(c["coupon"] + (c["notional"] - pvs.mean()) / annuity),
        "risk_neutral_early_call_frequency": float(np.concatenate(call_flags).mean()),
        "max_abs_replication_error_usd": max_error,
        "vanilla_put_pv_per_share": benchmark,
        "convergence": {str(n): estimate(pvs[:n]) for n in (8192, 32768, len(pvs))},
    }
    if max_error > 1e-6:
        raise RuntimeError("Frictionless replication tolerance exceeded")
    if abs(benchmark["mean"] - benchmark["black_scholes"]) > benchmark["ci95_half_width"]:
        raise RuntimeError("Black–Scholes value outside the frozen run's 95% interval")
    output = json.dumps(result, indent=2) + "\n"
    (ROOT / "results/baseline.json").write_text(output)
    print(output, end="")


if __name__ == "__main__":
    main()

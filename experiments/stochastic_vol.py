"""Paired Heston and worst-of experiments with frozen synthetic parameters."""
from datetime import date
import json

import numpy as np

from experiments.baseline import ROOT, estimate
from experiments.market_data import observations
from src.fcn import Note
from src.gbm import spot_paths
from src.stochastic_vol import heston_paths
from src.vanilla import EuropeanOption, black_scholes


def value(note, paths, rate):
    times, exit_index, coupon, principal = note.cashflows(paths)
    return (coupon+principal) @ np.exp(-rate*times), exit_index, principal.sum(axis=1)


def run(c, cfg, regimes):
    note = Note(**{key: c[key] for key in Note.__dataclass_fields__})
    s, r, q, vol = (c[key] for key in ("spot", "rate", "dividend", "volatility"))
    tenor, steps = c["tenor"], c["steps"]
    h = cfg["heston"]
    rng = np.random.default_rng(c["seed"]+600)
    samples = {}
    regimes_samples = {day: [] for day in regimes}
    spot_bump, vol_bump = cfg["spot_bump"], cfg["volatility_bump"]
    for start in range(0, cfg["paths"], 2048):
        count = min(2048, cfg["paths"]-start)
        fine = rng.standard_normal((count, steps*2))
        orthogonal = rng.standard_normal(fine.shape)
        coarse = fine.reshape(count, steps, 2).sum(axis=2)/np.sqrt(2)
        other = orthogonal.reshape(count, steps, 2).sum(axis=2)/np.sqrt(2)

        def gbm(normal, sigma=vol):
            return spot_paths(s, r-q, sigma, tenor/steps, normal)

        def heston(z, zi, substeps=1, sigma=vol):
            return heston_paths(s, r-q, sigma**2, tenor=tenor,
                                spot_normals=z, independent_normals=zi, substeps=substeps, **h)

        def collect(name, paths):
            pv, exits, principal = value(note, paths, r)
            samples.setdefault(name, []).append(np.column_stack((pv, exits < note.payments-1,
                                                                 principal < note.notional-1e-6)))
            return pv

        first = gbm(coarse)
        daily = heston(coarse, other)
        refined = heston(fine, orthogonal, 2)
        gbm_pv = collect("gbm", first)
        daily_pv = collect("heston_daily", daily)
        heston_pv = collect("heston_half_day", refined)
        for corr in cfg["correlations"]:
            second = gbm(corr*coarse + np.sqrt(1-corr*corr)*other)
            collect(f"worst_of_gbm_{corr:g}", np.minimum(first, second))
        # Correlate spot shocks at 0.5 and use independent variance residuals.
        second_spot = .5*fine + np.sqrt(.75)*rng.standard_normal(fine.shape)
        second_heston = heston(second_spot, rng.standard_normal(fine.shape), 2)
        collect("worst_of_heston_0.5", np.minimum(refined, second_heston))
        for name, values in {
            "heston_minus_gbm": heston_pv-gbm_pv,
            "half_day_minus_daily": heston_pv-daily_pv,
            "heston_discounted_stock_ex_dividend": refined[:, -1]*np.exp(-r*tenor),
        }.items():
            samples.setdefault(name, []).append(values)

        def greeks(label, base, paths, up_vol, down_vol):
            up = value(note, paths*(1+spot_bump/s), r)[0]
            down = value(note, paths*(1-spot_bump/s), r)[0]
            for name, result in (
                ("delta", (up-down)/(2*spot_bump)),
                ("gamma", (up+down-2*base)/spot_bump**2),
                ("initial_vol_vega_per_point", (value(note, up_vol, r)[0]
                                               -value(note, down_vol, r)[0])/(200*vol_bump)),
            ):
                samples.setdefault(f"{label}_{name}", []).append(result)

        greeks("heston", heston_pv, refined, heston(fine, orthogonal, 2, vol+vol_bump),
               heston(fine, orthogonal, 2, vol-vol_bump))
        for day, regime_vol in regimes.items():
            regimes_samples[day].append(value(note, gbm(coarse, regime_vol), r)[0])
        put = np.maximum(note.strike-first[:, -1], 0)*np.exp(-r*tenor)
        samples.setdefault("gbm_european_put", []).append(put)

    results = {}
    for label, arrays in samples.items():
        values = np.concatenate(arrays)
        if values.ndim == 2:
            results[label] = {"pv_usd": estimate(values[:, 0]), "early_call_frequency": values[:, 1].mean(),
                              "principal_loss_frequency": values[:, 2].mean()}
        else:
            results[label] = estimate(values)
    results["gbm_european_put"]["black_scholes"] = black_scholes(
        EuropeanOption(s, note.strike, tenor, r, q, vol, "put"))
    results["heston_discounted_stock_ex_dividend"]["benchmark"] = s*np.exp(-q*tenor)
    results["public_vix_level_diagnostics"] = {
        day: {"vix_decimal": regimes[day], "gbm_pv_usd": estimate(np.concatenate(values))}
        for day, values in regimes_samples.items()
    }
    return results


def main():
    c = json.loads((ROOT / "configs/baseline.json").read_text())
    cfg = json.loads((ROOT / "configs/stochastic_vol.json").read_text())
    source = ROOT / "data/market/VIXCLS.csv"
    regimes = {}
    if source.exists():
        observations_by_date = observations(source.parent, "VIXCLS")
        regimes = {day: observations_by_date[date.fromisoformat(day)]/100
                   for day in cfg["public_vix_regime_dates"]}
    result = run(c, cfg, regimes)
    if result["gbm"]["pv_usd"] != result["worst_of_gbm_1"]["pv_usd"]:
        raise RuntimeError("Identical assets must reproduce the single-underlying result")
    (ROOT / "results/stochastic_vol.json").write_text(json.dumps({
        "paths": cfg["paths"], "results": result}, indent=2)+"\n")


if __name__ == "__main__":
    main()

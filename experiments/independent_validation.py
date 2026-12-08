"""Independent cash-flow Monte Carlo, grid refinement and tail bootstrap."""
from dataclasses import replace
import json

import numpy as np

from experiments.baseline import ROOT, estimate
from experiments.economics import main as residual_experiment
from src.fcn import Note
from src.gbm import spot_paths
from src.valuation import continuation_grid, reference_marks, spread_samples


def tail_statistics(components):
    total = components.sum(axis=1)
    count = int(np.ceil(.025 * len(total)))
    tail = np.argpartition(total, count-1)[:count]
    contributions = -components[tail].mean(axis=0)
    return np.r_[np.quantile(-total, .975), contributions.sum(), contributions]


def tail_validation(seed):
    names, components = residual_experiment(write_results=False, seed_offset=67)
    rng = np.random.default_rng(seed)
    observed = tail_statistics(components)
    replicates = np.array([
        tail_statistics(components[rng.integers(len(components), size=len(components))])
        for _ in range(300)
    ])
    metrics = ["var_97_5", "es_97_5", *names]
    bounds = np.quantile(replicates, [.025, .975], axis=0)
    ratios = replicates[:, names.index("S6_early_termination")+2] / replicates[:, 1]
    return {
        "paths": len(components), "bootstrap_resamples": len(replicates),
        "usd": {name: {"estimate": observed[i], "percentile_ci95": bounds[:, i].tolist()}
                for i, name in enumerate(metrics)},
        "termination_share_ci95": np.quantile(ratios, [.025, .975]).tolist(),
        "termination_largest_contributor_fraction": float(np.mean(
            np.argmax(replicates[:, 2:], axis=1) == names.index("S6_early_termination"))),
    }


def pricing_validation(c):
    note = Note(**{key: c[key] for key in Note.__dataclass_fields__})
    r, q, v, s = (c[key] for key in ("rate", "dividend", "volatility", "spot"))
    steps = c["steps"]
    sizes = (401, 801, 1601, 2401)
    rng = np.random.default_rng(c["seed"] + 314)
    grids = {n: continuation_grid(note, steps, r, q, v, n, align_barriers=True) for n in sizes}

    def value(size, contract=note, spot=s, rate=r, vol=v):
        grid, marks = (grids[size] if contract == note and rate == r and vol == v
                       else continuation_grid(contract, steps, rate, q, vol, size, align_barriers=True))
        return float(np.interp(spot, grid, marks[0, 0]))

    def cash_pv(contract, spot, rate, vol, normals):
        simulated = spot_paths(spot, rate-q, vol, contract.tenor/steps, normals)
        times, exits, coupons, principal = contract.cashflows(simulated)
        return simulated, times, exits, coupons + principal

    rolls = replace(note, tenor=note.tenor - note.tenor/steps)
    bumps = ((1., .01, .005), (.5, .005, .0025))
    greek_names = ("delta", "gamma", "vega_per_point", "rho_per_point", "theta_per_day")

    def sensitivities(evaluate, h, dv, dr):
        base = evaluate()
        up, down = evaluate(spot=s+h), evaluate(spot=s-h)
        return ((up-down)/(2*h), (up-2*base+down)/h**2,
                (evaluate(vol=v+dv)-evaluate(vol=v-dv))/(200*dv),
                (evaluate(rate=r+dr)-evaluate(rate=r-dr))/(200*dr),
                evaluate(contract=rolls)-base)

    raw = {n: [] for n in ("mc", *sizes)}
    annuities, prices = [], []
    mc_greeks = {str(h): [] for h, _, _ in bumps}
    for start in range(0, 2*c["paths"], 4096):
        normals = rng.standard_normal((min(4096, 2*c["paths"]-start), steps))
        spots, times, exits, distributions = cash_pv(note, s, r, v, normals)
        periods = np.diff(np.r_[0., times])
        discount = np.exp(-r*times)
        flows = distributions * discount
        prices.append(flows.sum(axis=1))
        # By the tower property, future discounted distributions replace
        # discounted lagged conditional marks in the expected numerator.
        future = np.cumsum(flows[:, ::-1], axis=1)[:, ::-1]
        live = np.arange(len(times)) <= exits[:, None]
        growth_minus_one = np.expm1(r*periods)
        raw["mc"].append(future @ (-np.expm1(-r*periods))
                         - (note.notional*live*growth_minus_one) @ discount)
        for n, (grid, marks) in grids.items():
            reference = reference_marks(spots, exits, note, grid, marks, s)
            numerator, _ = spread_samples(note, distributions, exits, times, reference, r)
            raw[n].append(numerator)
        annuities.append((note.notional * live * periods) @ discount)

        def evaluate(contract=note, spot=s, rate=r, vol=v):
            if contract == note and spot == s and rate == r and vol == v:
                return prices[-1]
            _, t, _, flows = cash_pv(contract, spot, rate, vol, normals)
            return flows @ np.exp(-rate*t)

        for h, dv, dr in bumps:
            mc_greeks[str(h)].append(np.column_stack(sensitivities(evaluate, h, dv, dr)))

    annuity = np.concatenate(annuities)
    mc_num = np.concatenate(raw["mc"])

    def ratio(num):
        fair = num.mean()/annuity.mean()
        return {"bps": float(fair*1e4),
                "ci95_half_width_bps": estimate(num-fair*annuity)["ci95_half_width"]/annuity.mean()*1e4}

    rows = {}
    for n in sizes:
        num = np.concatenate(raw[n])
        rows[n] = {"pv_usd": value(n), "spread": ratio(num), "paired_spread_gap": ratio(num-mc_num)}
    # Exploratory quadratic-in-spacing extrapolation. Use actual aligned spacing.
    spacing = [np.log(g[0][1]/g[0][0]) for g in (grids[n] for n in sizes[-2:])]
    coarse, fine = (rows[n] for n in sizes[-2:])
    factor = spacing[1]**2 / (spacing[0]**2-spacing[1]**2)
    extrapolation = {key: b + factor*(b-a) for key, a, b in (
        ("pv_usd", coarse["pv_usd"], fine["pv_usd"]),
        ("spread_bps", coarse["spread"]["bps"], fine["spread"]["bps"]),
    )}

    greeks = {}
    for h, dv, dr in bumps:
        samples = np.concatenate(mc_greeks[str(h)])
        greeks[str(h)] = {
            "mc": {name: estimate(samples[:, i]) for i, name in enumerate(greek_names)},
            "grid": {n: dict(zip(greek_names, sensitivities(
                lambda **kwargs: value(n, **kwargs), h, dv, dr))) for n in (801, 1601)},
        }
    return {"paths": len(annuity), "mc_pv_usd": estimate(np.concatenate(prices)),
            "mc_spread": ratio(mc_num), "aligned_grids": rows,
            "exploratory_extrapolation": extrapolation, "greeks": greeks}


def main():
    c = json.loads((ROOT / "configs/baseline.json").read_text())
    results = {"pricing": pricing_validation(c), "tail": tail_validation(c["seed"]+901)}
    (ROOT / "results/independent_validation.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()

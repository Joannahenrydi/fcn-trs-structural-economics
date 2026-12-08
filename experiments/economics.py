"""Run paired Q valuation and synthetic physical-measure B2B scenarios."""
from dataclasses import replace
import json

import numpy as np

from experiments.baseline import ROOT, estimate
from src.fcn import Note
from src.gbm import spot_paths
from src.valuation import continuation_grid, reference_marks, spread_samples


def metrics(pnl):
    losses = np.sort(-pnl)
    tail = losses[-int(np.ceil(0.025 * len(losses))):]
    return {
        "mean": float(pnl.mean()), "volatility": float(pnl.std(ddof=1)),
        "probability_of_loss": float(np.mean(pnl < 0)),
        "var_97_5": float(np.quantile(losses, 0.975)),
        "es_97_5": float(tail.mean()), "worst_loss": float(losses[-1]),
    }


def main(*, write_results=True, seed_offset=1):
    c = json.loads((ROOT / "configs/baseline.json").read_text())
    stress = json.loads((ROOT / "configs/residual.json").read_text())
    note = Note(**{key: c[key] for key in Note.__dataclass_fields__})
    rate, dividend, vol = (c[key] for key in ("rate", "dividend", "volatility"))
    steps, spot, paths = c["steps"], c["spot"], c["paths"]
    dt = note.tenor / steps
    rng = np.random.default_rng(c["seed"] + seed_offset)

    def grid_for(n=note, r=rate, v=vol, size=401):
        return continuation_grid(n, steps, r, dividend, v, size)

    def pv(n=note, s=spot, r=rate, v=vol, size=401):
        grid, marks = grid_for(n, r, v, size)
        return float(np.interp(s, grid, marks[0, int(s <= n.knock_in)]))

    def greeks(h, vol_bump, rate_bump, size):
        base = pv(size=size)
        up, down = pv(s=spot+h, size=size), pv(s=spot-h, size=size)
        shorter = replace(note, tenor=note.tenor - dt)
        return {
            "delta_per_spot": (up-down)/(2*h),
            "gamma_per_spot_squared": (up-2*base+down)/h**2,
            "vega_per_vol_point": (pv(v=vol+vol_bump,size=size)-pv(v=vol-vol_bump,size=size))/(200*vol_bump),
            "rho_per_rate_point": (pv(r=rate+rate_bump,size=size)-pv(r=rate-rate_bump,size=size))/(200*rate_bump),
            "theta_per_trading_day_fixed_relative_calendar": pv(n=shorter,size=size)-base,
        }

    grid, grid_marks = grid_for(size=801)
    coarse_grid, coarse_marks = grid_for()
    coarse_samples = []
    q_samples, annuities, direct_samples, components = [], [], [], []
    mismatch = replace(note, knock_out=stress["hedge_ko"])
    for start in range(0, paths, 4096):
        count = min(4096, paths-start)
        normals = rng.standard_normal((count, steps))
        q = spot_paths(spot, rate-dividend, vol, dt, normals)
        times, exit_index, coupons, principal = note.cashflows(q)
        discount = np.exp(-rate * times)
        distributions = coupons + principal
        marks = reference_marks(q, exit_index, note, grid, grid_marks, spot)
        numerator, annuity = spread_samples(note, distributions, exit_index, times, marks, rate)
        coarse = reference_marks(q, exit_index, note, coarse_grid, coarse_marks, spot)
        coarse_numerator, _ = spread_samples(note, distributions, exit_index, times, coarse, rate)
        coarse_samples.append(coarse_numerator)
        q_samples.append(numerator)
        annuities.append(annuity)
        direct_samples.append(distributions @ discount)

        p = spot_paths(spot, stress["physical_drift"], vol, dt, normals)
        _, exits, coupon, principal = note.cashflows(p)
        live = np.arange(note.payments) <= exits[:, None]
        base = (coupon + principal) @ discount
        p_marks = reference_marks(p, exits, note, grid, grid_marks, spot)
        _, _, hedge_coupon, hedge_principal = mismatch.cashflows(p)
        funding_annuity = (live * np.diff(np.r_[0, times])) @ discount
        delay = stress["payment_delay_days"] * dt
        default_time = rng.exponential(1 / stress["annual_hazard"], count)
        default_period = np.searchsorted(times, default_time).clip(max=note.payments-1)
        # Exposure proxy uses the preceding mark and separate collateral coverage.
        exposure = np.maximum(p_marks[np.arange(count), default_period]
                              - note.notional * stress["credit_collateral_fraction"], 0)
        credit = ((default_time < times[exits]) * exposure * (1-stress["recovery"])
                  * np.exp(-rate * default_time))
        components.append(np.column_stack((
            stress["notional_gap"] * (base - p_marks[:, 0]),
            -note.notional * stress["funding_spread"] * funding_annuity,
            (hedge_coupon + hedge_principal) @ discount - base,
            (coupon @ discount) * np.expm1(-rate * delay),
            -credit,
        )))

    numerator = np.concatenate(q_samples)
    annuity = np.concatenate(annuities)
    split = len(numerator) // 2
    spread = numerator[:split].mean() / annuity[:split].mean()
    pricing = {
        "chain_pv_usd": pv(), "chain_fine_pv_usd": pv(size=801),
        "gbm_mc_pv_usd": estimate(np.concatenate(direct_samples)),
        "fair_fixed_notional_spread_bps": float(spread * 10000),
        "coarse_grid_spread_bps": float(np.concatenate(coarse_samples)[:split].mean()
                                         / annuity[:split].mean() * 10000),
        "calibration_spread_ci95_half_width_bps": float(
            estimate(numerator[:split] - spread * annuity[:split])["ci95_half_width"]
            / annuity[:split].mean() * 10000),
        "holdout_trs_pv_usd": estimate(numerator[split:] - spread * annuity[split:]),
        "greeks": greeks(1.0, .01, .005, 401),
        "greeks_finer_grid": greeks(.5, .005, .0025, 801),
    }
    names = ["S2_notional", "S3_funding", "S6_early_termination", "S5_payment_delay", "S8_default"]
    pnl = np.concatenate(components)
    combined = pnl.sum(axis=1)
    # Use the very same worst paths for all components so attribution reconciles.
    worst = np.argsort(combined)[:int(np.ceil(.025 * paths))]
    risk = {"S0_matched": metrics(np.zeros(paths)), "S9_combined": metrics(combined),
            "standalone": {name: metrics(pnl[:, i]) for i, name in enumerate(names)},
            "combined_es_attribution": dict(zip(names, (-pnl[worst].mean(axis=0)).tolist()))}
    assert abs(sum(risk["combined_es_attribution"].values()) - risk["S9_combined"]["es_97_5"]) < 1e-6
    if write_results:
        for name, payload in (("pricing", pricing), ("residual", risk)):
            (ROOT / f"results/{name}.json").write_text(json.dumps(payload, indent=2) + "\n")
    return names, pnl


if __name__ == "__main__":
    main()

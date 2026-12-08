"""Risk-neutral geometric Brownian motion with supplied normal increments."""

import numpy as np


def terminal_spot(option, normals, scheme="exact"):
    """Advance each row over a uniform grid using exact log steps or Euler."""
    if normals.ndim != 2 or normals.shape[1] == 0:
        raise ValueError("Expected a matrix with at least one time step")
    dt = option.maturity / normals.shape[1]
    drift = option.rate - option.dividend
    diffusion = option.volatility * np.sqrt(dt)
    if scheme == "exact":
        log_steps = (drift - option.volatility**2 / 2) * dt + diffusion * normals
        return option.spot * np.exp(log_steps.sum(axis=1))
    if scheme == "euler":
        return option.spot * np.prod(1 + drift * dt + diffusion * normals, axis=1)
    raise ValueError("Expected exact or euler")


def spot_paths(spot, drift, volatility, dt, normals):
    """Exact GBM paths excluding the current spot, with arithmetic price drift."""
    increments = (drift - volatility**2 / 2) * dt + volatility * np.sqrt(dt) * normals
    return spot * np.exp(np.cumsum(increments, axis=-1))

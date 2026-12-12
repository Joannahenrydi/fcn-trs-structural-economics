"""Risk-neutral Heston full-truncation Euler with discrete close sampling."""
import numpy as np


def heston_paths(spot, drift, variance, kappa, theta, vol_of_vol, rho,
                 tenor, spot_normals, independent_normals, substeps=1):
    if spot_normals.shape != independent_normals.shape or spot_normals.shape[1] % substeps:
        raise ValueError("Normal arrays must match and span whole observation steps")
    dt = tenor / spot_normals.shape[1]
    log_spot = np.full(len(spot_normals), np.log(spot))
    raw_variance = np.full(len(spot_normals), variance)
    closes = np.empty((len(spot_normals), spot_normals.shape[1]//substeps))
    orthogonal = np.sqrt(1-rho*rho)
    for i, (zs, zi) in enumerate(zip(spot_normals.T, independent_normals.T, strict=True)):
        positive = np.maximum(raw_variance, 0.)
        diffusion = np.sqrt(positive*dt)
        log_spot += (drift-positive/2)*dt + diffusion*zs
        raw_variance += kappa*(theta-positive)*dt + vol_of_vol*diffusion*(rho*zs+orthogonal*zi)
        if (i+1) % substeps == 0:
            closes[:, i//substeps] = np.exp(log_spot)
    return closes

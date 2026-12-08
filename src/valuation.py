"""Daily log-spot Markov chain with a persistent knock-in state."""
import numpy as np
from math import erf


def continuation_grid(note, steps, rate, dividend, volatility, size=401, *, align_barriers=False):
    """Return spot grid and monthly ex-payment marks by knock-in state."""
    dt = note.tenor / steps
    stride = steps // note.payments
    anchor = np.log(note.knock_in)
    spacing = 4 / (size - 1)
    if align_barriers:
        barrier_gap = np.log(note.knock_out / note.knock_in)
        spacing = barrier_gap / max(1, round(barrier_gap / spacing))
    log_grid = anchor + spacing * (np.arange(size) - size // 2 - 0.5)
    grid = np.exp(log_grid)
    edges = (log_grid[1:] + log_grid[:-1]) / 2
    mean = log_grid + (rate - dividend - volatility**2 / 2) * dt
    z = (edges[None, :] - mean[:, None]) / (volatility * np.sqrt(2 * dt))
    cdf = (1 + np.vectorize(erf, otypes=[float])(z)) / 2
    transition = np.diff(cdf, axis=1, prepend=0, append=1)
    hit = np.arange(size) <= size // 2
    coupon = note.notional * note.coupon * note.tenor / note.payments
    values = note.notional * np.vstack((np.ones(size), np.minimum(1, grid / note.strike)))
    values += coupon
    marks = np.zeros((note.payments + 1, 2, size))
    discount = np.exp(-rate * dt)
    for day in range(steps - 1, -1, -1):
        values[0, hit] = values[1, hit]
        values = discount * (values @ transition.T)
        if day % stride == 0:
            marks[day // stride] = values
            if day:
                values[:, log_grid >= np.log(note.knock_out)] = note.notional
                values += coupon
    return grid, marks


def reference_marks(spots, exit_index, note, grid, marks, initial_spot):
    stride = spots.shape[1] // note.payments
    monthly = spots[:, stride - 1 :: stride]
    hit = np.minimum.accumulate(spots, axis=1)[:, stride - 1 :: stride] <= note.knock_in
    result = np.zeros((len(spots), note.payments + 1))
    result[:, 0] = np.interp(initial_spot, grid, marks[0, 0])
    for month in range(note.payments - 1):
        for state in (0, 1):
            active = (exit_index > month) & (hit[:, month] == state)
            result[active, month + 1] = np.interp(monthly[active, month], grid, marks[month + 1, state])
    return result


def spread_samples(note, distributions, exit_index, times, marks, rate):
    """Discounted zero-spread TRS and live fixed-notional spread annuity."""
    dt = np.diff(np.r_[0, times])
    discount = np.exp(-rate * times)
    active = np.arange(len(times)) <= exit_index[:, None]
    floating = note.notional * active * np.expm1(rate * dt)
    cashflows = np.diff(marks, axis=1) + distributions - floating
    return cashflows @ discount, (note.notional * active * dt) @ discount

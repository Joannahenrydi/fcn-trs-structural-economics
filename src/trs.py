"""Frictionless total return swap with matched mark-based financing."""
import numpy as np


def synthetic_ledger(distributions, ex_distribution_marks, times, rate):
    """Build TRS and cash-account legs including the purchase at time zero.

    Marks have a leading initial column and a zero balance after exit.
    Financing accrues at the exact risk-free growth rate on lagged marks.
    """
    periods = np.diff(np.r_[0.0, times])
    prior_marks = ex_distribution_marks[:, :-1]
    growth = np.exp(rate * periods)
    total_return = np.diff(ex_distribution_marks, axis=1) + distributions
    financing = prior_marks * np.expm1(rate * periods)
    trs = total_return - financing
    cash_account = prior_marks * growth - ex_distribution_marks[:, 1:]
    initial = -prior_marks[:, 0]
    return initial, trs, cash_account

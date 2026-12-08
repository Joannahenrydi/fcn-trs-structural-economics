"""Single-underlying fixed coupon note cash flows on a trading-day grid."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Note:
    notional: float
    tenor: float
    strike: float
    knock_in: float
    knock_out: float
    coupon: float
    payments: int

    def cashflows(self, spots):
        """Return monthly times, exit indices, coupon and redemption matrices.

        The final observation is maturity. Its principal follows the maturity
        rule. For the baseline, a hit of the final KO level also implies par.
        """
        steps = spots.shape[1]
        if steps < self.payments or steps % self.payments:
            raise ValueError("Trading-day grid must divide into payment periods")
        stride = steps // self.payments
        times = self.tenor * np.arange(1, self.payments + 1) / self.payments
        observed = spots[:, stride - 1 :: stride]
        calls = observed[:, :-1] >= self.knock_out
        exit_index = np.full(len(spots), self.payments - 1)
        if self.payments > 1:
            called = calls.any(axis=1)
            exit_index[called] = calls[called].argmax(axis=1)
        alive = np.arange(self.payments) <= exit_index[:, None]
        coupons = alive * (self.notional * self.coupon * self.tenor / self.payments)
        daily_alive = np.arange(steps) < ((exit_index + 1) * stride)[:, None]
        knocked_in = ((spots <= self.knock_in) & daily_alive).any(axis=1)
        maturity_loss = self.notional * np.maximum(1 - spots[:, -1] / self.strike, 0)
        matured = exit_index == self.payments - 1
        principal = np.zeros_like(coupons)
        principal[np.arange(len(spots)), exit_index] = (
            self.notional - maturity_loss * knocked_in * matured
        )
        return times, exit_index, coupons, principal

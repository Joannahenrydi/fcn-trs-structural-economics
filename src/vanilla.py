"""European options with continuous dividend yield and flat inputs."""

from dataclasses import dataclass
from math import erfc, exp, isfinite, log, sqrt


@dataclass(frozen=True)
class EuropeanOption:
    spot: float
    strike: float
    maturity: float
    rate: float
    dividend: float
    volatility: float
    kind: str

    def __post_init__(self):
        if not all(map(isfinite, (self.spot, self.strike, self.maturity,
                                  self.rate, self.dividend, self.volatility))):
            raise ValueError("Inputs must be finite")
        if min(self.spot, self.strike) <= 0 or min(self.maturity, self.volatility) < 0:
            raise ValueError("Require positive spot and strike and nonnegative time and volatility")
        if self.kind not in ("call", "put"):
            raise ValueError("Expected call or put")

    @property
    def sign(self):
        return 1 if self.kind == "call" else -1


def black_scholes(option: EuropeanOption) -> float:
    t = option.maturity
    stock = option.spot * exp(-option.dividend * t)
    strike = option.strike * exp(-option.rate * t)
    sign = option.sign
    width = option.volatility * sqrt(t)
    if width == 0:
        return max(sign * (stock - strike), 0.0)
    d1 = (log(option.spot) - log(option.strike)
          + (option.rate - option.dividend) * t) / width + width / 2
    d2 = d1 - width
    return sign * (stock * erfc(-sign * d1 / sqrt(2))
                   - strike * erfc(-sign * d2 / sqrt(2))) / 2

# v0.6 stochastic volatility and worst-of pricing

Run `python -m experiments.stochastic_vol`. The study uses 65,536 risk-neutral paths, USD 10 million face and the original one-year synthetic contract. Heston uses full-truncation Euler for variance with initial and long-run variance 0.0625, mean reversion 2.0, vol-of-vol 0.45 and spot/variance correlation −0.65. The discretization comparison couples daily and half-day Brownian increments while preserving the same daily close and monthly call observations.

The two-asset note applies each observation rule to the minimum normalized performance. Both names must meet the call barrier, any name can trigger knock-in and terminal loss depends on the weaker name. The base spots and contract ratios are identical for the two names. The worst-of Heston illustration correlates spot shocks at 0.5 and uses independent orthogonal variance shocks with each asset's local leverage correlation.

| Model | PV, USD | Early call frequency | Principal loss frequency |
| --- | ---: | ---: | ---: |
| Single-name GBM | 9,955,717 | 82.13% | 12.08% |
| Single-name Heston, half-day steps | 9,932,086 | 84.11% | 10.83% |
| Worst-of GBM, spot correlation 0.2 | 9,770,190 | 62.37% | 26.62% |
| Worst-of GBM, spot correlation 0.5 | 9,808,016 | 67.68% | 23.11% |
| Worst-of GBM, spot correlation 0.8 | 9,865,043 | 73.78% | 18.66% |
| Worst-of Heston, spot correlation 0.5 | 9,759,293 | 71.35% | 20.77% |

The paired Heston minus GBM difference is −USD 23,631 ± 2,799. Halving the Heston step changes PV by +USD 401 ± 864 under paired simulation. All intervals are approximate 95% Monte Carlo intervals. The observation-time refinement check is local to this contract and parameter set.

At correlation one the two GBM names reproduce the single-name PV exactly. Constant Heston variance agrees with exact GBM on supplied increments. The Heston discounted terminal spot mean is 97.996 ± 0.177 versus a martingale benchmark of 98.020. The GBM European put is 4.53875 ± 0.06325 versus Black–Scholes 4.52421.

The half-day Heston spot Delta is USD 14,768 ± 1,315 per spot point. Gamma is −USD 1,361 ± 2,566 per spot point squared and its sign is unresolved. Initial-volatility Vega is −USD 9,047 ± 425 per vol point, with long-run variance fixed. These bumps reuse the baseline normals and keep contractual barriers fixed.

When the local FRED snapshot is available, the experiment also substitutes three public VIX closes as flat GBM volatility stress levels. A 30-day volatility index used over the full note life is a diagnostic input, without a term or strike fit. The Heston parameters and cross-asset correlations remain synthetic. A historical option chain, implied-volatility surface fit, independent stochastic-volatility vanilla price benchmark and dynamic hedging remain open. [FRED VIX daily close](https://fred.stlouisfed.org/series/VIXCLS)

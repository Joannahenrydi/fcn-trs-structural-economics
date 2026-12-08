# v0.3.1 independent numerical validation

## Pricing convergence

The two numerical methods share contract terms, the daily observation schedule and risk-neutral GBM. The deterministic method prices monthly reference marks on an aligned log-spot Markov grid. The independent cash-flow estimator uses a fresh seed and 262,144 exact-step GBM paths. Its pricing comparison is independent of the grid's transition and interpolation implementation.

For the fixed-face TRS, let d(i) be the discount factor, g(i) the period risk-free growth factor, A(i) the ex-distribution mark and N the live face. If A(0) is fair and marks are zero after termination, the expected discounted pre-spread payoff equals the expected sum of d(i)(g(i) − 1)(A(i−1) − N). By iterated expectation, d(i−1)A(i−1) can be replaced in this expectation by the sum of the future time-zero discounted realized distributions. The resulting estimator uses no numerical continuation marks. Future cash flows are used only to estimate an unconditional inception expectation. Pathwise closeout valuation still requires conditional reference marks.

| Aligned grid points | FCN PV, USD | TRS spread, bp | Paired gap vs. cash-flow MC, bp |
| ---: | ---: | ---: | ---: |
| 401 | 9,951,676 | 2.82 | 22.47 |
| 801 | 9,956,496 | −11.85 | 7.80 |
| 1,601 | 9,957,708 | −15.54 | 4.11 |
| 2,401 | 9,957,940 | −16.25 | 3.41 |
| Exploratory two-grid extrapolation | 9,958,124 | −16.81 | 2.85 |
| Cash-flow Monte Carlo | 9,959,088 ± 2,418 | −19.65 ± 0.28 | — |

The finest two grid spreads differ by 0.71 bp on common paths. The finest grid's paired gap has a 95% sampling half-width of 7.30 bp, so the remaining difference is unresolved. Extrapolation assumes quadratic spacing error and serves as a sensitivity check. The cash-flow estimator is the more precise inception spread estimate under these assumptions. Quoted intervals measure Monte Carlo sampling error under fixed inputs.

## Greeks

Both grids use the same spot, volatility and rate bumps within each comparison. Spot bumps keep contractual barriers fixed. Monte Carlo finite differences use common normals across bumps. Theta shortens tenor by one baseline trading day and compresses the full observation calendar, as in v0.2.

- With a one-point spot bump, grid delta is USD 15,936 at 801 points and USD 15,819 at 1,601 points. The MC estimate is USD 15,479 ± 561.
- Grid gamma is approximately −USD 1,987 per spot point squared across both grids and bump sizes. The half-point MC estimate, −USD 5,354 ± 3,043, fails to corroborate it at the reported interval.
- Grid theta moves from USD 23 to USD 27 per day. The MC estimate of USD 46 ± 64 is too imprecise to establish the sign.
- The two grid vega and rho checks are close across bump sizes. Full estimates and sampling intervals are in the JSON results.

## Tail sampling and attribution

Rerun the existing additive B2B model with a new seed on 131,072 paths. In 300 percentile bootstrap resamples, resample complete scenario rows, preserving dependence between risk components. Recompute the combined portfolio's worst 2.5% and attribute each bootstrap ES to the components on those same rows.

| Metric | Repeated-run estimate | 95% bootstrap interval |
| --- | ---: | ---: |
| 97.5% VaR | USD 134,440 | USD 132,697–136,685 |
| 97.5% ES | USD 1,024,664 | USD 984,645–1,071,678 |
| Termination mismatch contribution | USD 945,495 | USD 901,419–994,088 |
| Termination share of ES | 92.27% | 91.63%–92.91% |

Termination mismatch ranks first in all 300 resamples. That finding applies to sampling variability at the fixed synthetic calibration. The bootstrap leaves model assumptions, stress severity and interaction effects fixed. Margin calls, funding resets and default closeout interactions remain for the next economic model.

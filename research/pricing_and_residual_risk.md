# Reference valuation and B2B residual risk

## v0.2 reference marks and financing spread

Under the baseline risk-neutral GBM, a daily log-spot Markov chain propagates two value functions backward, one for each knock-in state. At a live monthly observation the ex-payment mark is the discounted continuation value. Called and matured paths have zero ex-payment marks, with coupons and redemption included in distributions. Conditional marks retain the realized knock-in state. Transition probabilities integrate the normal distribution over grid cells and pool truncation tails into endpoint cells.

For the total-return receiver the floating leg accrues at the exact flat risk-free growth rate on the fixed face amount while the note is alive. The spread accrues on that same amount using simple year fractions. Estimate the fair spread as the sample mean discounted zero-spread PV divided by the mean discounted spread annuity. Calibrate on the first 65,536 paths and check zero PV on the remaining 65,536. The fair mark-based funded identity in v0.1 and the fixed-face funding convention here answer different questions.

| Check | Result |
| --- | ---: |
| 801-point Markov PV | USD 9,955,818 |
| Full independent GBM cash-flow MC PV | USD 9,955,542 ± 3,452 |
| Fair receiver-paid spread, 801-point grid | −22.76 bps |
| Fair receiver-paid spread, 401-point grid | −7.54 bps |
| Calibration sampling interval half-width | 15.28 bps |
| Holdout TRS PV | USD 1,256 ± 4,931 |

Intervals are approximate 95% sampling intervals and exclude discretization error. The 15.22 bps gap between grids is material. Treat the fair spread as an illustrative model estimate pending tighter numerical convergence. Negative spread reduces what the total-return receiver pays.

The fine-grid finite differences give delta USD 15,933 per spot point, gamma −USD 1,972 per spot point squared, vega −USD 18,835 per volatility percentage point, and rho −USD 19,261 per rate percentage point. Theta rolls tenor down one trading day and redistributes observation times on the shortened grid. It is USD 25 versus USD 9 in the coarser specification. The combined grid and bump sensitivity is reported in the results. Spot bumps preserve absolute contract barriers.

## v0.3 financial frictions

Simulate paired legs on 131,072 common synthetic physical-measure paths with 6% annual spot drift. Discount realized cash flows at 4% for comparable inception-dollar P&L. The symmetric benchmark has zero cash-flow residual by construction. Apply independently specified component shocks and sum them pathwise. The combined result is additive and excludes interactions, such as replacement funding after default. The credit shock uses an independent exponential default clock and preceding monthly note marks above a fixed collateral amount as a proxy for uncollateralized closeout. It is an illustrative credit loss, without a separate legal netting model.

| Scenario | Definition |
| --- | --- |
| S2 | 2% additive gap in the exposure versus its initial reference mark |
| S3 | 75 bps annual funding drag until exit |
| S5 | Five trading days of delay on received coupons |
| S6 | Received-leg early-call barrier at 102 versus 100 on the paid leg |
| S8 | 2% annual hazard, 40% recovery and collateral coverage of 95% of face |
| S9 | Sum of S2, S3, S5, S6 and S8 on shared paths |

S9 has a mean P&L of −USD 18,977, a loss probability of 81.18%, and 97.5% expected shortfall of USD 1.040 million. The S6 termination mismatch contributes USD 963,234, or 92.6% of combined expected shortfall. Attribution averages every component across the combined portfolio's worst 2.5% of paths, so it reconciles to portfolio expected shortfall. Under this calibration S6 has a positive mean contribution and substantial adverse tail exposure.

These experiments cover the baseline and selected frictions. Effective-date mismatch, valuation-model mismatch and collateral mismatch as standalone scenarios remain pending. Heston and worst-of reference marking also remain pending. The synthetic parameters and credit proxy should be revisited before extrapolating these findings.

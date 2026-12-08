# v0.1 methodology and validation

## Contract and measure

Simulate daily closes under risk-neutral GBM with drift r − q. The grid has 252 trading days and 12 equal payment periods. The 10% illustrative annual coupon accrues until exit, including the exit date. The note calls at par on a monthly observation at or above 100 before maturity. Knock-in occurs at or below 75 on any active daily close. At maturity after knock-in, principal is N × min(1, S(T)/K). Otherwise principal is par. The strike is 90 and the face amount is USD 10 million. Values assume flat continuously compounded discounting and cash settlement.

## Matched settlement identity

Let A(i) denote the ex-distribution reference mark, D(i) the contractual coupon plus redemption, and g(i) the risk-free growth factor for a period. At exit A(i) is zero and redemption enters D(i) once.

- The net TRS pays A(i) − A(i−1) + D(i) − A(i−1) × (g(i) − 1).
- The paired cash account pays A(i−1) × g(i) − A(i).
- The combined payment equals D(i) on every path, with initial outlay A(0) on both sides.

The experiment uses a par-until-exit reset schedule to test cash conservation. This identity requires the same marks, timing and financing convention on both legs. Market-consistent interim marks and fair spreads under alternative funding conventions remain v0.2 work.

## Frozen experiment

| Metric | Result |
| --- | ---: |
| Monte Carlo paths | 131,072 |
| FCN present value | USD 9,958,746 |
| 95% Monte Carlo interval half-width | USD 3,402 |
| Par annual coupon | 11.2755% |
| Early call frequency under Q | 82.3814% |
| Maximum absolute pathwise replication error | USD 1.12 × 10⁻⁸ |
| European put Monte Carlo value per share | 4.52047 |
| European put Black–Scholes benchmark | 4.52421 |

The replication check uses a USD 10⁻⁶ tolerance. The analytical put benchmark lies inside the simulated 95% interval. The FCN confidence half-width falls from USD 13,263 at 8,192 paths to USD 3,402 at 131,072 paths. Deterministic tests cover barrier equality, early termination, principal losses and terminal mark accounting.

H1 passes under the specified matched financing assumptions. H2–H6 require the later funding, attribution, credit and structure-selection experiments. All results use synthetic inputs. Future economic P&L experiments should use a separately specified physical measure or stress scenarios.

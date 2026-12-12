# v0.5.1 P&L explain validation

Run `python -m experiments.pnl_validation` after generating the v0.4 historical ledger. The independent calculation rebuilds maturity and coupon cash aggregates from signed leg cash flows, consumes the historical TRS cash reset and daily marks, and derives carry from prior note and reference balances. Each unpaid daily debit is grown to the measurement date by multiplying all subsequent accrual factors in its settlement period. This calculation is independent of the production accrual recurrence. The validation shares the historical replay's trade marks, cash events and market inputs, so it does not independently price the underlying trades.

The comparison spans 22,992 rows. VM and IM match exactly. The maximum differences are USD 3.64 × 10⁻¹¹ for funding payments and balances, USD 1.16 × 10⁻¹⁰ for cumulative cash, and USD 1.22 × 10⁻⁸ for cumulative economic P&L.

## Funding audit and P&L bridge

Base financing applies to the lagged swap and hedge marks. Incremental collateral carry applies to the lagged posted cash and credits its remuneration once. Deferred interest applies only to the unpaid net financing balance. Posted VM and IM principal is transferred between cash and recoverable collateral. This decomposition reconciles the booked amounts under the assumed funding stack. It assumes collateral must be funded separately and does not establish that hedge proceeds could not be reused under an actual funding or CSA agreement. Cash reuse and treasury netting would change the marginal funding requirement.

![Imperfect B2B TRS P&L waterfall](../results/pnl_waterfall.svg)

Cumulative economic P&L is −USD 5.913 million, comprising USD 0.795 million of market and contractual residuals, USD 3.324 million of base funding, USD 1.788 million of collateral carry and USD 5,738 of deferred compounding. The last two items explain the move from v0.4 to v0.5.

## CSA sensitivity and adverse days

Nine scenarios cross VM thresholds of USD 0, 250,000 and 1 million with IM rates of 0%, 5% and 10%. The minimum transfer is held at USD 100,000. The current model uses mark-linked IM and fixed HKD rate and FX scenarios. Across the nine cases, D P&L ranges from −USD 6.045 million to −USD 5.694 million. Peak collateral per cohort ranges from USD 9.676 million to USD 11.744 million. This is a term sensitivity at fixed trades, without repricing credit risk or changing default outcomes.

On the worst observed D book day, 2026-11-20, market and contract effects account for USD 382,484 of the USD 387,318 loss. Carry contributes the remaining USD 4,834. This separates long-run funding drag from the largest one-day loss in the replay. The results JSON reports the same breakdown for the five worst book days. These are ranked historical replay days under the single calibration.

[Machine-readable validation and sensitivities](../results/pnl_validation.json)

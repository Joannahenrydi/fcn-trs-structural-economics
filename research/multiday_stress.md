# v0.5.5 Multi-session liquidity and forced closeout

Run `python -m experiments.multiday_stress` after generating the v0.4 historical ledger. Initialize live trades and observed knock-in states at three historical closes, with synthetic market paths over the next five session dates. No new trades enter. At each stressed close the conditional GBM reprices surviving contracts from shocked spot and volatility, the prevailing simulated knock-in state, and remaining dates. The contractual KO thresholds, observation dates, coupons and redemption timing remain active. The spot rally is a targeted short-hedge margin pressure scenario. Its multipliers and volatility additions are levels relative to the anchor and do not describe actual subsequent market observations.

The short note hedge CSA computes VM and IM from the repriced hedge. VM applies the threshold and minimum transfer amount. Posted VM and IM stay separate and new amounts settle the next session. Cash reuse stays within synthetic entity and funding pool boundaries, and only offsets VM. Daily TRS cash resets, note coupon and redemption cash, and funding of the previous net external draw carry forward. The short-note reserve is assumed to release the previous mark at redemption and fund repurchase at closeout. Net funding is a USD SOFR-plus-spread proxy; the stress uses the fixed anchor rate and a shrinking line.

If required borrowing exceeds the cut line, the entity closes all remaining positions at current model marks plus a 35 bp gross-mark cost. Collateral is assumed returned at closeout. Closed positions generate no subsequent marks, margin calls or funding flows. Any modeled unfunded closeout cash shortfall is retained. This is a deterministic forced-exit rule and abstracts from collateral recovery lag, selective liquidation, clearing queues, bilateral default and external credit behavior.

| Anchor | Entity | Forced exit | Pre-closeout line gap, USD |
| --- | --- | --- | ---: |
| 2020-03-16 | 0 | Session 5, 2020-03-23 | 31,988 |
| 2020-03-16 | 1 | Survives five sessions | — |
| 2022-11-30 | 0 | Session 1 | 15,793,096 |
| 2022-11-30 | 1 | Session 1 | 3,352,395 |
| 2023-02-01 | 0 | Session 1 | 2,780,169 |
| 2023-02-01 | 1 | Session 1 | 27,555,415 |

The March case illustrates the incremental information in a multiday simulation. Entity 0 meets its line through session four and breaches on session five, while Entity 1 remains open. The timeline separates market P&L, margin due, margin settled, drawn funding, and closeout cost. The three anchors are illustrative and include adverse snapshots selected from v0.5.4. Their outcomes do not estimate a liquidation probability.

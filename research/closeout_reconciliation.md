# v0.5.6 Closeout cash reconciliation and partial liquidation

Run `python -m experiments.closeout_reconciliation` after the historical replay. The experiment captures the existing March 2020 Entity 0 simulation immediately before its forced exit on session five. The entity has two active FCN/TRS cohorts and a USD 31,988 gap against a USD 8.125 million line.

The cash waterfall caps the opening draw at the line, returns posted VM and IM, recalculates reusable cash within permitted pools, releases note reserves, pays hedge repurchase and execution costs, cancels unsettled margin instructions and repays available debt. Under the daily reset convention the TRS has zero post-reset closeout cash, though its reference mark contributes to the execution penalty. The signed cancelled pending amount is positive for a call and negative for a scheduled release. It has no same-day cash effect.

Two checks compare closing debt plus residual cash deficit against an independent net collateral funding equation and verify that economic equity decreases by the execution fee. All evaluated strategies reconcile within USD 0.000001.

| Trigger-day strategy | Cost, USD | Required financing after action, USD | Funding gap, USD |
| --- | ---: | ---: | ---: |
| No action | 0 | 8,156,988 | 31,988 |
| Full closeout | 118,054 | 0 | 0 |
| Least-cost whole-cohort reduction | 57,919 | 4,254,732 | 0 |
| Least-cost single-cohort fractional reduction | 439 | 8,125,000 | 0 |

All four whole-cohort subsets are enumerated. The January cohort is the cheapest feasible whole-cohort exit and also minimizes the remaining absolute difference between hedge and TRS reference marks among feasible partial whole-cohort exits. The mark difference is a state proxy for residual mismatch and does not measure Greeks or future losses.

For each cohort whose complete closure covers the gap, bisection finds the smallest feasible proportional reduction of both legs. The March cohort gives the cheapest of these single-cohort alternatives at a 0.7295% position reduction. It leaves essentially no spare credit line. The method does not optimize unrestricted fractional combinations across several cohorts or continuation value after the exit. Proportional reserve release, proportional collateral, immediate settlement, executable fractional notionals and a flat 35 bp cost are assumptions. Margin disputes, execution delay, minimum trading sizes, changes to netting terms and subsequent market moves can change the result.

# v0.4 public market data and historical trade replay

## Sources and provenance

The replay uses daily closing SPX, SOFR and VIX from FRED. SPX is a price index, so the experiment does not need single-stock dividend or split adjustments. VIX labels the daily volatility environment. Marking uses 60-session realized volatility ending at the current close, a flat curve from available lagged SOFR and a 2% dividend-yield proxy. There is no historical option-chain or implied-volatility-surface calibration.

- Equity close from [S&P 500 on FRED](https://fred.stlouisfed.org/series/SP500).
- Funding reference from [SOFR on FRED](https://fred.stlouisfed.org/series/SOFR). Valuation uses strictly prior rate observation dates, and funding uses the rate available at the preceding replay close.
- Volatility environment from [Cboe VIX on FRED](https://fred.stlouisfed.org/series/VIXCLS).

Snapshot hashes are in the summary. Public endpoints may revise historical observations. Raw downloads and the full daily ledger are local generated files. The repository publishes code, configurations and derived headline results.

## Study design

At the first session of each month, enter four books on the same SPX path with USD 10 million face per cohort. Positions are initiated at model marks. Daily valuation uses 2,048 antithetic GBM paths with common random numbers across the paired legs and successive valuation dates of each cohort. KI is monitored at closes. The research note observes and pays every 21 sessions, up to 252 sessions, with same-day settlement. A called note redeems at par. At maturity, a knocked-in note has downside below strike. Open cohorts are marked through the final market close and included in the results.

| Book | Trade economics |
| --- | --- |
| A Direct FCN | Long research note with funding at lagged SOFR + 50 bp on its preceding mark |
| B B2B FCN | Equal and opposite note legs, with matched financing benchmark |
| C Repackaged B2B TRS | Long daily-reset FCN-linked TRS and short reference FCN, with equal carry on the preceding mark |
| D Imperfect B2B TRS | C with a 102% autocall threshold on the TRS reference versus 100% on the short note, plus 75 bp TRS funding spread |

Funding accrues on the preceding balance using actual calendar days divided by 360. The convention settles and resets financing at each replay session. It does not model a deferred compounded overnight coupon. The TRS is settled in cash at each reset and its remaining post-reset value is zero under the study convention. The ledger records the reference mark and signed note marks separately. Cash-and-carry RPL includes gross coupon and redemption cash plus TRS reset and carry, while UPL change includes changes in note marks. Their sum is daily economic P&L. This presentation does not assign a tax or accounting cost basis to redemption.

## Results

The snapshot contains 96 monthly cohorts from 2019-01-02 through the latest common close on 2026-12-07, with 22,992 cohort/date/book records and six cohorts still open at the cutoff. Amounts are USD.

| Metric | A Direct FCN | B B2B FCN | C B2B TRS | D Imperfect B2B TRS |
| --- | ---: | ---: | ---: | ---: |
| Historical net P&L | −710,780 | 0 | 0 | −4,119,323 |
| Net funding cost | 5,938,895 | 0 | 0 | 3,324,263 |
| Active-date daily 97.5% ES | 699,958 | 0 | 0 | 129,025 |
| Maximum drawdown | 8,140,580 | 0 | 0 | 4,693,502 |
| Peak single-cohort funding gap proxy | 10,685,634 | 0 | 0 | 10,520,827 |

The D combined loss separates into approximately USD 3.32 million net funding cost and USD 0.80 million remaining market and cash-flow loss. B and C cancel to floating-point precision by construction. Maximum absolute daily reconciliation error across all books is under USD 0.000001. Simultaneously live cohorts overlap, so the aggregated daily loss series is a book history and not a set of independent trades. The funding-gap proxy is the peak single-cohort balance under the chosen funding convention. It excludes actual collateral, committed liquidity lines and cross-cohort offsets.

## Public contract cash-flow check

A separate replay reconstructs the contractual cash flows of HSBC USA Inc. SPX Trigger Autocallable Contingent Yield Notes, CUSIP 40443B205, using the filed initial index level, barriers and exact observation/payment date pairs. The replay produces USD 0.195 per USD 10 note payable on 2023-06-26, followed by USD 10.195 on 2023-09-26 after an autocall on 2023-09-22. This is a contractual reconstruction from closing data under the filed schedule and assumes no event of default or disruption. [SEC pricing supplement](https://www.sec.gov/Archives/edgar/data/83246/000110465923036178/tm2310004d13dps_424b2.pdf)

## Remaining scope

v0.5 adds separate settlement calendars, deferred compounded funding, daily VM and IM, collateral eligibility and default closeout interactions. v0.6 adds historical option inputs when licensed or available and extends calibration to Heston and worst-of. HKD and FX exposures, market credit spreads, economic capital, ROE, RAROC and the repackaging break-even surface remain subsequent work. The current results are USD historical-market replays of specified study contracts and modeled financing assumptions.

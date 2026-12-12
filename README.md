# Market-Calibrated FCN/TRS Historical Backtesting & Structural Economics

Pricing equivalence, funding efficiency, residual risk and capital allocation.

**Research through v0.6 — Heston and worst-of pricing experiments**

This independent Q-Quant research project studies when a directly held fixed coupon note and a synthetic position via an FCN-linked total return swap deliver equivalent cash flows, and how frictions can alter the economics.

## Run the study

Use Python 3.11 or newer from the repository root.

```sh
python -m pip install -r requirements.txt
python -m experiments.baseline
python -m experiments.economics
python -m experiments.independent_validation
python -m pip install pytest
python -m pytest -q
```

The experiment reads [synthetic inputs](configs/baseline.json) and writes [reproducible results](results/baseline.json). See the [v0.1 validation](research/validation_report.md) and the [v0.2–v0.3 findings](research/pricing_and_residual_risk.md).

The [v0.3.1 validation report](research/independent_validation.md) documents grid refinement, independent cash-flow Monte Carlo, Greeks stability and bootstrap tail intervals.

## Historical replay

```sh
python -m experiments.market_data --end 2026-12-08
python -m experiments.historical_replay
python -m experiments.edgar_replay
python -m experiments.daily_pnl
python -m experiments.pnl_validation
```

The first command fetches SPX, SOFR and VIX. The replay writes the locally generated daily ledger to `results/historical_ledger.csv`. See the [v0.4 methodology and results](research/historical_replay.md), [summary JSON](results/historical_summary.json) and [public contract cash-flow reconstruction](results/edgar_note_replay.json).

The [v0.5 ledger](research/daily_pnl.md) adds deferred funding, collateral balances and cumulative P&L reconciliation. Its generated local output is `results/daily_pnl_ledger.csv`. Research milestones are tracked in commits. A formal GitHub Release is pending.

See the [v0.5.1 validation](research/pnl_explain_validation.md) for independent funding and cash reconstruction, CSA sensitivities and adverse-day attribution.

The [v0.5.2 Treasury replay](research/treasury_replay.md) compares cash reuse policies and applies public HIBOR and USD/HKD to the pooled funding scenario.

The [v0.5.3 constraint study](research/regulatory_feasibility.md) fixes market inputs across cash reuse policies and checks synthetic funding, capital and ES limits.

The [v0.5.4 stress study](research/entity_stress.md) checks ring-fenced capital and funding lines under simultaneous loss, margin and liquidity shocks.

The [v0.5.5 liquidity stress replay](research/multiday_stress.md) reprices live legs, settles delayed margin calls and carries forced exits through a five-session horizon.

The [v0.5.6 closeout experiment](research/closeout_reconciliation.md) reconciles cash at the March 2020 trigger and compares full and partial exits.

The [v0.6 pricing study](research/stochastic_vol.md) compares GBM and Heston, tests worst-of correlation sensitivity and reports Monte Carlo Greeks. Historical option-surface calibration remains open.

## Roadmap

- v0.2 — GBM reference marks, fair TRS spread and Greeks implemented. Heston and worst-of remain extensions.
- v0.3 — Selected B2B residual P&L scenarios, attribution and tail risk implemented. See the findings for remaining scenarios.
- v0.4 — Public market data and historical trade replay.
- v0.5 — Daily funding, collateral and closeout.
- v0.6 — Heston, worst-of and historical calibration.
- v0.7 — Historical B2B P&L attribution and XVA.
- v0.8 — Capital efficiency, structure optimization and break-even surface.
- v0.9 — Out-of-sample validation and stress testing.
- v1.0 — Frozen research release.

The GBM and vanilla option utilities are reused from the existing Structured Products Pricing and Hedging research project.

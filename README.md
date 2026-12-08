# FCN vs. TRS: Quantitative Analysis of Structured Product Repackaging

Pricing equivalence, funding efficiency, residual risk and capital allocation.

**Research through v0.3.1 — Independent numerical validation**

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

## Roadmap

- v0.2 — GBM reference marks, fair TRS spread and Greeks implemented. Heston and worst-of remain extensions.
- v0.3 — Selected B2B residual P&L scenarios, attribution and tail risk implemented. See the findings for remaining scenarios.
- v0.4 — Funding accounts, collateral and liquidity stress.
- v0.5 — Exposure, CVA, DVA, FVA, MVA and wrong-way risk.
- v1.0 — Constrained structure selection, break-even surface, dashboard, independent validation and research release.

The GBM and vanilla option utilities are reused from the existing Structured Products Pricing and Hedging research project.

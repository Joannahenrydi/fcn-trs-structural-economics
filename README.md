# FCN vs. TRS: Quantitative Analysis of Structured Product Repackaging

Pricing equivalence, funding efficiency, residual risk and capital allocation.

**v0.1 study — Contract & Payoff Engine**

This independent Q-Quant research project studies when a directly held fixed coupon note and a synthetic position via an FCN-linked total return swap deliver equivalent cash flows, and how frictions can alter the economics.

## Run the study

Use Python 3.11 or newer from the repository root.

```sh
python -m pip install -r requirements.txt
python -m experiments.baseline
python -m pip install pytest
python -m pytest -q
```

The experiment reads [synthetic inputs](configs/baseline.json) and writes [reproducible results](results/baseline.json). See the [methodology and validation](research/validation_report.md).

## Roadmap

- v0.2 — Fair reference marks, fair TRS spread, Greeks, Heston and worst-of.
- v0.3 — Back-to-back residual P&L scenarios, attribution and tail risk.
- v0.4 — Funding accounts, collateral and liquidity stress.
- v0.5 — Exposure, CVA, DVA, FVA, MVA and wrong-way risk.
- v1.0 — Constrained structure selection, break-even surface, dashboard, independent validation and research release.

The GBM and vanilla option utilities are reused from the existing Structured Products Pricing and Hedging research project.

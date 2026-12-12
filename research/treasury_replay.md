# v0.5.2 Cash reuse and Treasury funding

Run `python -m experiments.treasury_replay --download-through 2026-12-07` after generating the v0.5 daily ledger. The study holds trades, marks, CSA terms, resets and base funding constant while changing how posted collateral is financed. Entry proceeds are a proxy for reusable hedge cash while the note remains open. Reused cash forgoes SOFR income. Reuse is capped at the collateral funding requirement, and unused capacity generates no incremental proceeds.

| Scenario | Assumption | P&L, USD | Net collateral carry, USD | Peak external collateral funding, USD |
| --- | --- | ---: | ---: | ---: |
| A | Separate funding, fixed HKD scenario | −5,907,738 | 1,788,415 | 81,109,945 |
| B | Reuse 50% of eligible inception proceeds within each cohort, fixed HKD scenario | −5,015,778 | 896,455 | 40,796,475 |
| C | Pool all eligible proceeds across concurrent cohorts, lagged public HKD market inputs | −4,126,026 | 7,910 | 2,011,489 |

All scenarios use the same pre-compounding convention for this comparison. The USD 5,738 v0.5 deferred compounding charge is excluded across all three. Peak funding is portfolio-wide external collateral borrowing, excluding the existing base financing book.

Relative to A, B improves P&L by USD 891,960 and C by USD 1,781,712. C's FX remeasurement contributes USD 1,207. The base financing charge of USD 3,324,263 and market/contract loss of USD 795,060 persist across the three scenarios. The A/C comparison jointly changes cash pooling and HKD funding inputs. C represents a modeled cross-cohort cash pool and assumes hedge proceeds are available for reuse.

C finances 25% of residual external funding in HKD. The prior local-currency liability accrues at overnight HIBOR and is remeasured in USD using consecutive available FX marks before rebalancing. Observations are strictly prior to the replay date, carried forward through missing dates. The source snapshots end on 2026-11-30 for HIBOR and 2026-12-04 for FX, versus the replay cutoff of 2026-12-07. The final replay dates use the last available fixings. The model has no FX hedge, transaction cost or cross-currency basis. Source data and daily output stay local, with hashes in the published summary. [HKMA HIBOR daily API](https://apidocs.hkma.gov.hk/documentation/market-data-and-statistics/monthly-statistical-bulletin/er-ir/hk-interbank-ir-daily/) · [FRED USD/HKD](https://fred.stlouisfed.org/data/DEXHKUS)

The automated regression suite compares the independent funding oracle against the ledger on a deterministic trade and checks pooled reuse with a cross-cohort cash surplus. Greeks-based attribution and contract-specific cash reuse remain separate research questions.

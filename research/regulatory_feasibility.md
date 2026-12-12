# v0.5.3 Regulatory-constrained funding feasibility

## Regulatory scope

The SFC describes Type 11 in the upcoming OTC derivatives licensing framework. This study assigns no commencement date or statutory requirement to it. Existing OTC reporting obligations depend on the entity and transaction. Updated UTI, UPI and critical data requirements took effect on 29 September 2025, alongside the reporting regime's adoption of ISO 20022. The research trade IDs are internal simulation keys. [SFC licensing webinar](https://apps.sfc.hk/edistributionWeb/api/circular/list-content/circular/intermediaries/supervision/doc?lang=EN&refNo=26EC41) · [SFC OTC regime](https://www.sfc.hk/en/Rules-and-standards/OTC-derivatives-regulatory-regime) · [Reporting circular](https://apps.sfc.hk/edistributionWeb/api/circular/list-content/circular/doc?lang=EN&refNo=24EC66)

The SFC's 2025–26 annual report describes consultation on draft FRR amendments and related guidelines. The values in this replay are synthetic capital, liquidity and risk checks. A production application would require entity-specific applicability analysis, legal opinions, executed CSA terms and capital calculations under applicable rules. [SFC annual report](https://www.sfc.hk/-/media/EN/files/COM/Annual-Report/2025-26/SFC-Annual-Report-2025-26_EN.pdf#page=54)

## Controlled replay

Run `python -m experiments.regulatory_feasibility` after generating the v0.5 ledger and downloading the v0.5.2 funding inputs. All scenarios share the same lagged HIBOR, USD/HKD, SOFR, trade events, VM and IM. Funding retains the v0.5.2 pre-compounding convention. Trade cohorts are deterministically assigned to two synthetic entities and two illustrative transfer pools per entity. The cash eligibility flag is synthetic and denies roughly one quarter of cohorts' short-note proceeds. Available proceeds may meet VM, with IM funded separately. B permits half of eligible proceeds within each trade. C permits full eligible proceeds within matching entity and pool. The pool restricts cash allocation and does not net derivative MTM or counterparty exposure. No company data enter the study.

LC headroom is assumed opening capital plus cumulative P&L less a 5% charge on gross note and reference marks, the assumed RLC floor and a management buffer. The charge and headroom are portfolio proxies, without legal-entity-level FRR measurements. Liquidity compares residual portfolio external collateral borrowing with a USD 65 million line. ES compares historical daily 97.5% loss with a USD 150,000 limit. Score subtracts research shadow costs on peak capital charge and peak external borrowing. The liquidity weight represents scarcity of capacity in addition to actual funding interest.

| Scenario | P&L USD m | Peak external USD m | Min capital headroom proxy USD m | Daily ES USD k | Feasible |
| --- | ---: | ---: | ---: | ---: | --- |
| A | −4.594 | 81.110 | 0.984 | 129.16 | No, liquidity line |
| B | −4.385 | 47.119 | 1.214 | 129.06 | Yes |
| C | −4.202 | 22.485 | 1.417 | 129.04 | Yes |

C saves approximately USD 392,114 of cumulative P&L versus A with funding inputs held fixed, and reduces peak external borrowing by USD 58.625 million. Its peak borrowing is substantially above the earlier USD 2.011 million unrestricted pool. Gross capital charge proxy peaks at USD 7.934 million in all three scenarios because neither positions nor offsets change. C ranks first among feasible funding policies conditional on trading. If abstention is available at zero incremental economics, it wins under this calibration. The figures neither establish legal reuse rights nor quantify statutory capital relief.

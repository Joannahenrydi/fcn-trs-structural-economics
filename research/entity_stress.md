# v0.5.4 Entity capital and joint market–liquidity stress

Run `python -m experiments.entity_stress` with the v0.5 daily ledger and v0.5.2 funding market data. The C policy's cash allocation, base carry, collateral carry and FX remeasurement roll forward separately for each synthetic entity. Each starts with USD 11 million assumed capital, a USD 2.5 million floor, a USD 2.5 million management buffer and a USD 32.5 million line. Entity headroom deducts a charge of 5% of its own gross note and swap reference marks. Neither entity can draw on the other's capital or funding line.

Each stress is an instantaneous overlay on every historical close. Moderate applies a 1% gross-mark loss, incremental VM of 5% of absolute hedge marks, 1.25× IM, a 25% haircut to eligible hedge cash and a 25% line reduction. Severe uses 2.5%, 10%, 1.5×, 50% and 50%, respectively. All shocks are simultaneous and cash is reallocated only within permitted entity and pool buckets. Stress losses reduce capital on the same date that margin and line constraints are checked. Stress effects reset before the next historical snapshot.

| Overlay | Entity | Capital breach days | Line breach days | Same-day joint breaches | Peak external, USD m |
| --- | --- | ---: | ---: | ---: | ---: |
| Baseline | 0 | 0 | 0 | 0 | 10.96 |
| Baseline | 1 | 63 | 0 | 0 | 11.87 |
| Moderate | 0 | 0 | 0 | 0 | 16.14 |
| Moderate | 1 | 142 | 1 | 1 | 24.57 |
| Severe | 0 | 21 | 169 | 21 | 25.39 |
| Severe | 1 | 238 | 332 | 233 | 37.77 |

Summed capital headroom stays positive on all 63 days when Entity 1 breaches its baseline capital proxy. Under severe stress, a hypothetical pooled line check passes on 205 days with at least one entity shortfall. This demonstrates why pooling checks can misclassify feasibility. Dates count observations with a breach, so a prolonged episode can span multiple observations.

These are scenario overlays, with fixed shocks tied to current marks. They do not reprice the instruments, estimate event probabilities, model multiday funding contagion or calculate statutory FRR capital. Entity assignment, buffers, lines and shock sizes are synthetic.

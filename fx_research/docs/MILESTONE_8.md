# Independent validation and strategy acceptance

Open [Validation](http://127.0.0.1:8765/?view=validation). Choose H4 or D1, a strategy row, then a period to inspect all eight benchmarks, coverage, regimes and target sensitivity. Expand Frozen rules to inspect each instrument's entry and target. R is the original stop distance.

## Registration and scope

The first registration was written on 21 December 2026 at 12:42:07 UTC. The independent test opened at 12:42:22 UTC. This consumed the period from 1 July through 30 November 2026. Any change informed by these results needs a new independent period. Restoring a copy or starting with an empty runtime does not restore independence.

- Registration key `064dc0c6e7bdb52d5305d3ff2cdd3f8ee816840f8fb5240de6bcd7810ed52d7e`
- Development study `cb38bf03c51c1136`
- SHA-256 of freeze.json `5ce0f2845cd9d8e6e4da987e4a2303e4017303bf974bc41c70a9ec00186e05fe`
- SHA-256 of independent.json `88a681882e7c6b71a928ba3af9fcf80a099db0fe978e25a1c37d4c55cd91d070`

The candidate uses core-1 directional calls on the 28 G8 pairs, split between USD pairs and crosses. USD/INR and commodities lack verified execution coverage. Macro remains prospective only in Prediction lab. The study uses two unrestricted entry methods. Immediate enters at the first hourly open strictly after issue with a 2 ATR target. Shortlist takes the first ranked Milestone 6 entry and target for each qualifying pair and horizon. All have an independent 1 ATR stop, frozen at the forecast, with no timed exit or trailing adjustment. Alternative exit rules and the single-trade policy stay exploratory.

Each direction, including the benchmark, runs the same trigger definition, target, stop, price tape and cutoff. Opposite directions can fill at different times. The study uses H1 bars throughout for comparable historical and prospective resolution. Unknown ordering stays unresolved. No incomplete trade is force-closed. Every period starts flat and excludes bars ending at or after its upper boundary. Earlier candles can warm up features. Historical replay assumes issue at forecast close. Prospective replay uses the actual issue time. Coverage and selection differences limit direct comparisons across strategies.

## Evidence and rules

1. Development covers January–June 2025. Two walk-forward periods cover July–September and October–December 2025. The shortlist was selected using all three, so its displayed results on those periods are selection evidence. January–June 2026 supplies an additional exit check.
2. For each horizon and currency group, require a benchmark to match at least 60% of closed immediate simulations in each of the first three periods. Choose the highest worst-period mean benchmark R on those matches. Use the same primary for both entry methods. Sparse and flat calls can reduce paired coverage. All eight comparisons remain visible.
3. Freeze sources, input fingerprints, strategy definitions, primary comparisons and evidence thresholds before releasing the independent test. Match by instrument and forecast. Compute each difference only where both simulations close. Cohort gross returns use all closed candidate simulations. Positive average returns can coexist with weak relative performance.
4. Only baseline-1 prospective forecasts with prospective core-1 decisions, both cutoff and issue strictly after registration and issue within 900 seconds of cutoff, enter monitoring. A new hour triggers replay after execution prices refresh. Reconstructed and startup observations are excluded.

The provisional effect size is 0.10R. The approximate two-sided 95% family adjustment divides 0.05 by 777,728 comparisons (28 instruments × 2 horizons × 31 entries × 4 targets × 2 overlap policies × 7 exits × 8 benchmarks). This conservative allowance includes exploratory configurations. Within each sample, sum centered paired differences across instruments in each synchronized seven-day block anchored to Unix time. Include empty intervening weeks. Use the largest of independent variance, weekly clustered variance and Bartlett-weighted covariance through four weekly lags with a cluster count correction. Effective count is the paired sample variance divided by squared standard error, rounded down. A zero variance or fewer than three represented weeks withholds the interval.

The planning count is the ceiling of ((adjusted normal quantile + 80% power quantile) × development paired standard deviation / 0.10) squared. This approximates detection of 0.10R against zero. The stronger advantage check requires the lower interval endpoint above 0.10R. Each independent stage needs at least 20 represented weeks and its required effective count. Intervals are approximate, especially with few weeks, long-lived positions and repeated monitoring. A live display is not a sequentially valid stopping test.

Stability requires positive mean gross R at the selected target and both alternative targets, plus three positive regimes with at least ten closures each, across development, both walks, exit test and holdout. Alternative targets use the next lower and higher registered levels, with the other extreme substituted at an endpoint. Each uses its own closed sample. Prospective confirmation additionally requires positive mean and sufficient primary advantage. Costs are excluded by design. The net expectancy check is blocked and the implementation cannot approve a strategy for execution.

## Independent results

| Horizon | Group | Method | Primary | Closed | Gross R | Matched | Edge R | Adjusted interval R | Effective / required |
|---|---|---|---|---:|---:|---:|---:|---|---:|
| H4 | USD | Immediate | Currency differential | 3,339 | +0.054 | 3,326 | +0.060 | −0.186 to +0.306 | 899 / 7,429 |
| H4 | USD | Shortlist | Currency differential | 501 | +0.094 | 369 | +0.039 | −0.233 to +0.311 | 335 / 3,682 |
| H4 | Crosses | Immediate | Mean reversion | 9,680 | −0.125 | 9,588 | −0.114 | −0.582 to +0.354 | 557 / 16,122 |
| H4 | Crosses | Shortlist | Mean reversion | 2,199 | +0.126 | 1,106 | +0.084 | −0.274 to +0.442 | 381 / 5,027 |
| D1 | USD | Immediate | Mean reversion | 162 | −0.026 | 157 | +0.298 | −1.478 to +2.074 | 44 / 15,343 |
| D1 | Crosses | Immediate | Historical frequency | 517 | −0.141 | 457 | +0.107 | −0.557 to +0.770 | 141 / 8,680 |
| D1 | Crosses | Shortlist | Historical frequency | 123 | −0.062 | 89 | +0.006 | −0.637 to +0.648 | 67 / 3,283 |

No daily USD pair qualified for Shortlist. Every interval includes zero and no method established stability. The samples overlap, so counts cannot be added as independent observations.

## Operations

The initial study ran `python -m src.validation freeze` followed by `python -m src.validation holdout` in the project virtual environment. Registration and historical publication use create-once hard links on the same local volume. A blocked link attempt can leave an unpublished temporary file. Only freeze.json, opened.json and independent.json define registered state. Input checksums protect the price snapshot. Each historical unit has a Parquet file and a digest for resumption. The read-only API exposes a published summary. File safeguards are local and assume a trusted runtime directory.

The background worker runs src.hourly separately from scheduled capture. For a manual refresh against existing prices use `.venv/Scripts/python.exe -m src.validation monitor` from fx_research. This replaces latest.json only. Review its update time and runtime/lab.log for stalled collection. Monitor verifies registered sources and stops on a mismatch. Keep the exact source version with the runtime archive. A different rule version needs separate registration, fresh prospective data and a new independent period. Never remove the existing registration to test a revision.

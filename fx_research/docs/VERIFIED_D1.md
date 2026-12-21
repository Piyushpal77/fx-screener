# Independent D1 research dataset · ny-bid-1

[Open Diagnostics → Verified D1](http://127.0.0.1:8765/?view=diagnostics&daily=1) to inspect a pair, see rejected sessions and export accepted rows. This separate dataset leaves the registered study, forecasts, scores and ledger unchanged. The old D1 warnings still apply.

## First publication

Run `b9aece80cb784eeea8ceb1911e6ac43e` covers 1 January 2025 through 18 December 2026. The 357,351 hourly rows include warm-up and partial boundary days. Across 28 G8 pairs and 513 weekdays, 14,275 of 14,364 sessions had all 24 hours. 13,274 passed all applicable checks (92.41%). Of these, 13,133 also had an ECB reference. The median absolute closing difference against Yahoo H1 was 1.40 basis points.

| First failed check | Sessions |
| --- | ---: |
| Incomplete session | 89 |
| Too few comparable hours | 28 |
| Closing price gap | 390 |
| Hourly divergence | 457 |
| Cross-rate consistency | 119 |
| ECB range | 7 |

509 days have at least one accepted pair. Only 113 have all 28. NZDCHF passed on 178 days and AUDCHF on 404. Report coverage by pair and date. Preserve gaps when computing returns and forecast horizons. USD/INR and the four commodities need separate sources and session rules.

## Verification contract

* Use [Dukascopy](https://www.dukascopy.com/europe/english/forex/forex-trading-accounts/link/?c=6549e8cf6a40d) bid OHLC. Monthly H1 archives cover December 2024 through November 2026. For December 2026, aggregate completed UTC days from M1 through 20 December. Exclude inactive placeholders. All 672 pair-hours sampled on 12 November 2026 matched the monthly archive exactly on all four prices. This tests aggregation within the same feed.
* Label a weekday by its 17:00 America/New_York close (21:00 UTC during daylight time and 22:00 otherwise). Require exactly 24 end-stamped active hours in the interval (previous calendar day close, close]. Sunday evening belongs to Monday. Never fill gaps. Replay accepted OHLC independently in DuckDB before publication.
* Compare against Yahoo hourly data at matching timestamps. Require at least 20 hours including the closing hour. Absolute limits in basis points are 10 for the session close, 5 for median hourly close differences, 20 for the largest hourly close difference and 35 for any matched OHLC field.
* Require at least three two-leg paths through other G8 currencies and a closing difference within 12 basis points of their median. This checks internal consistency. Where available, compare [ECB indicative cross rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.ok.html) against the 14:00–15:00 Europe/Berlin hourly range with 10 basis points of tolerance.
* These engineering tolerances are provisional. The checks establish price consistency and reproducibility. They cannot establish executable fills or predictive performance.

## Operations and provenance

Keep the entire ignored `runtime/independent` directory with the Yahoo research archives. From fx_research, rebuild from cached inputs with `.venv/Scripts/python.exe -m src.daily`. Each publication creates a new runs directory containing inputs.json, the ECB snapshot, Parquet outputs, verified-daily.csv and manifest.json. The published.json pointer changes atomically after checks. The CSV uses trading date and UTC end time. The audit files retain exclusion reasons.

The first publication used HTTP for 1,147 of 1,148 Dukascopy archives after HTTPS timeouts and rate limiting. SHA-256 protects against subsequent local changes only. Keep this version research-only. Before promotion, re-fetch those inputs over authenticated HTTPS when available, compare digests and investigate any changes. Preserve the original manifest and raw files. Respect provider rate limits.

The HTTPS collection commands are `.venv/Scripts/python.exe -m src.duka` for completed months and `.venv/Scripts/python.exe -m src.duka --minutes` for the current month. Inspect collection.json and minutes.json for failures before rebuilding with `.venv/Scripts/python.exe -m src.daily --ecb` to update the [ECB archive](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip). The hourly worker attempts missing completed dates once daily after 03:00 UTC over HTTPS. A failed refresh retains the previous publication. Check the latest accepted date and reference overlap before using an update.

Before Milestone 10, resolve the weak coverage on CHF crosses, confirm authenticated provenance, and freeze a new dataset and evaluation period. The previously inspected holdout cannot serve as fresh evidence.

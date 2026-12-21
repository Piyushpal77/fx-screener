# H4 forward comparison

The hourly worker runs `python -m src.forecast_watch` against the read-only ledger. Keep runtime/forecast_watch with the ledger. The first run registers a timestamp. Only H4 core-1 prospective forecasts issued within 15 minutes of a close strictly after registration contribute to scores.json. Earlier records in signals.csv are exploratory. A positive median means historical analogues finished in the forecast direction after 30 H4 bars, including for shorts. The agreement policy abstains otherwise. No directional reversals, tuning or changes to the live ranking.

Compare core, agreement and withheld calls at each observed step. The primary comparison is at 30 bars. Check call counts, distinct cycles, hit rates, signed movement and excursions in ATR. A higher hit rate on fewer observations alone cannot establish improvement. Overlapping horizons and shared currencies create dependence. No validation decision has been made.

## Separate source audit

Run `python -m src.mirror` then `python -m src.coverage` with the original independent publication present. The latter writes isolated CSVs and a manifest under runtime/independent/coverage. Data adapted from [Yllvar's Dukascopy-derived archive](https://huggingface.co/datasets/Yllvar/fx-historical-data) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), converted to end timestamps and aggregated. The corroborated subset requires identical hourly OHLC and original verification rules. This is a second distribution channel for the same upstream provider. First-party HTTPS confirmation remains incomplete. The optional src.authenticate command stops on the first failure.

CHF flags cover hourly OHLC errors above 35 bp or close errors above 20 bp. Two-leg ranges use Yahoo legs with 12 bp tolerance for diagnosis only. Silver and gold require a clear New York 17–18 break and all 23 trading hours. USDINR_session uses 26 quarter-hours from 09:00 India time. USDINR_partial_0930 omits the first half hour. ECB cross rates, EIA Brent spot and Westmetall LME copper cash settlement are dated observations only. None of these files participates in current forecasts.

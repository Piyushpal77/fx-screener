# Milestone 31 · Ranked research and prospective monitoring

[Open the dashboard](http://127.0.0.1:8765/?view=lab&model=unified). The default evidence view is prospective. The horizon selector controls the ranked list, rolling statistics, historical comparison and pair details. Qualifying only hides calls that fail the cost stress. Historical sample changes never alter current ranks.

## Frozen ranking rule

Within each horizon sort scored M11 calls by the M29 predicted net ATR minus one additional round-trip cost. Break ties alphabetically. Positive stressed estimates clear the screen. Positive ordinary estimates that fail stress are cost sensitive. Other calls have nonpositive net. Missing estimates and abstentions receive no rank. A snapshot can preview the order. Only the highest positive stressed estimate enters the prospective ranking study. No qualifying call means the study skips the entire cycle at that horizon. No trading orders are sent.

The first worker refresh registers the code hash in runtime/forecast_monitor/monitor.sqlite. The monitor accepts the first prospective ranking per cutoff after registration only when both source issuance and recording occur within 15 minutes. It never backfills a late ranking. Preserve this database and the M30 ledger together. A protocol change requires a separately versioned study.

## Automatic monitoring

The worker refreshes after each polling loop, normally about every 30 seconds. The dashboard polls independently. Check worker and monitor timestamps, expected H4 cutoff, missing coverage and unresolved paths. Either timestamp exceeding 180 seconds, a mismatched batch or unresolved price paths pauses display of rankings. Partial coverage is disclosed. If a check fails, inspect runtime/worker.err.log and the M30 batch before interpreting results. Monitoring alerts appear locally in the terminal.

Only fully settled prospective cohorts enter rolling statistics. Rank 1 and matched M11 use identical recorded signal cycles and identical opportunity denominators, including zero for skips. Other engines use all eligible M30 cycles. A partially settled cohort may contribute to the M30 cumulative view before it enters the monitor.

Compare the latest 12 complete signal times with the preceding 12. Require a full recent window and fills at four distinct signal times for a performance status. Net losses and flat results take precedence, followed by failure under double costs and deterioration against an equally populated prior window. These thresholds are descriptive choices. Overlapping windows, correlated currencies, estimated execution costs and unvalidated M29 movement forecasts preclude interpreting a positive status as strategy acceptance.

At verification the worker and monitor were healthy. The source was a preview with 66 of 84 pair-horizon rows. None of the five M11 calls cleared double costs. There were no settled prospective observations.

# Milestone 14 · Rotation and emerging moves

[Open Rotation](http://127.0.0.1:8765/?view=lab&model=rotation) under H4 in Prediction Lab. The study runs independently after M13 and leaves existing rankings unchanged. Preserve runtime/rotation including the cycle records and results.sqlite. From fx_research run `.venv/Scripts/python.exe -m src.rotation` for development replay. A manual run may create a snapshot for a previously unrecorded cycle. Only on-time prospective batches within 15 minutes of the H4 close qualify for forward scoring.

## Reading the workspace

- Rank the eight currencies by average three-bar change divided by pair ATR, reversing the sign for the quote currency. Compare with three bars earlier using the same constituents at both timestamps. Require five or more valid peers per side. Missing scheduled observations invalidate the affected leg. Pair signals exclude the target from both baskets.
- Classify each completed close in order. Breakout exceeds the prior 20-bar range. Exhaustion risk begins 2.5 ATR from the 20-bar mean. Trend uses 14-bar efficiency of at least 45%. Compression uses ATR below 75% of its 40-bar average. Range uses efficiency up to 20%. Other closes are transitional.
- Flag only a new qualifying direction in compression, range or transition. Require a strength gap of at least 0.5, widening by at least 0.35, signed participation of at least 0.33, extension under 1.5 ATR and a confirming price change. A reversal starts from an opposite or zero gap. Acceleration continues an existing lead. Consecutive identical triggers count once.
- At 6, 12 and 30 bars, track the first close 0.5 ATR in either direction, time to favorable onset, crossing the original breakout level and terminal direction. A false start reaches the adverse threshold first. If neither threshold is reached, the outcome remains unresolved. Gross movements use the following close as entry and exclude costs.

## Development replay

Two adjacent 360-bar windows use overlapping observations with complete future paths inside each window. The phase breakdown was added after the initial replay. These are exploratory comparisons.

| Window | Bars | Calls | Direction | Matched momentum | Gross ATR |
|---|---:|---:|---:|---:|---:|
| Recent | 6 | 1,029 | 49.3% | 48.4% | −0.091 |
| Earlier | 6 | 1,108 | 46.8% | 46.7% | −0.118 |
| Recent | 12 | 1,001 | 48.2% | 49.1% | −0.145 |
| Earlier | 12 | 1,084 | 45.3% | 46.1% | −0.373 |
| Recent | 30 | 937 | 48.8% | 49.0% | −0.189 |
| Earlier | 30 | 1,018 | 48.2% | 50.6% | −0.298 |

The rotation trigger lacks consistent predictive advantage. Use the regime and leadership views as research context. Keep the signals out of production rankings pending independent evidence.

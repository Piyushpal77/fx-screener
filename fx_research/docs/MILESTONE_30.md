# Milestone 30 · Unified forecast dashboard

Open the [dashboard](http://127.0.0.1:8765/?view=lab&model=unified). Run `python -m src.consolidation` from fx_research after M29 registration for initial registration or a preview. The H4 worker refreshes the dashboard after a successful movement study. Its separate ledger is runtime/consolidation/audit.sqlite.

## Scope and interpretation

The matched universe consists of the 28 G8 pairs. Missing data is displayed separately from a neutral decision. M11 is the reference across 6, 12 and 30 H4 bars. M13 selected is a comparison at 12 and 30. Exhaustion + 3 is a conditional direction. Momentum is a performance benchmark. The dashboard retains disagreements. Alignment does not alter ranking or eligibility. No orders or production changes are made.

Magnitude, net win estimate and expected net ATR refer to immediate M11 entries only. M29 peak estimates failed to beat historical mean error and are experimental. A predicted peak cannot be treated as a realized return.

## Independent accounting

A separate scorer rebuilds exits from archived closes for each M26 test observation. It uses next-close entry for immediate forecasts. Exhaustion needs two consecutive improving closes and a recovery of at least 0.5 signal ATR by bar three. Entry is the following close. Every exit uses the original checkpoint. Costs reproduce the M26 assumptions with carry adjusted for elapsed time. Neither broker fills nor a fresh historical holdout were available.

Registration checks observation counts, fills, net and double-cost returns for every method by period and pooled against M26 and M29. These checks cover 55 method and sample combinations. Forecasts and candles are shared with earlier research. Independent scoring verifies arithmetic and timing, while new predictive evidence requires forward settlement.

| H4 bars | Opportunities | M11 | M13 selected | Exhaustion + 3 | Momentum |
|---|---:|---:|---:|---:|---:|
| 6 | 5,654 | +0.0067 | — | +0.0034 | −0.1894 |
| 12 | 2,770 | +0.0052 | +0.0056 | −0.0027 | −0.2523 |
| 30 | 1,061 | +0.0162 | −0.0603 | −0.0073 | −0.3594 |

Each cell is modeled net ATR per opportunity, including zero for skipped trades. M11 lost across all horizons in period three and under doubled costs overall. M13 at 12 bars retained 450 of 457 M11 calls with the same directions. Its slight improvement is weak evidence of additional value. The six-bar delayed reversal remained positive under doubled costs at +0.0022 but lost in the last two periods. Retain the original controls and monitor this challenger prospectively.

## Prospective validation

Freeze the protocol and accept only post-registration prospective M29 batches issued within 15 minutes of cutoff. Preserve the first eligible batch per cutoff and first settlement per pair, horizon and cutoff. Snapshots, late cycles and reconstructions do not count. Incomplete paths and changed signal closes stay unresolved for retry. Counts refer to pair-horizon observations, including skips. The terminal separates pending observations from missing or revised data.

Historical observations are spaced by horizon. Prospective calls may overlap and share currencies. Before promoting an engine, assess paired net differences on matching timestamps, stability across periods and costs, and uncertainty with time blocks that cover overlapping horizons. Do not count raw trades as independent samples. No engine is automatically promoted.

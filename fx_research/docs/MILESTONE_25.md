# Milestone 25 · Trend duration

[Open the study](http://127.0.0.1:8765/?view=lab&model=duration). Use `python -m src.trend_duration` in the project environment for registration or preview after M24 registration. The H4 worker uses frozen M23 forecasts and stores separate batches in runtime/trend_duration_v2. Only on-time post-registration prospective batches enter forward evaluation.

## Before entry

For each horizon, fit two logistic models on earlier periods using M21 signal features. The first predicts a favourable close at least 0.75 signal ATR from the next-close entry by bar n/2 after detection. Among paths reaching this threshold, the second predicts whether both final closes retain at least half the full-window favourable peak. Multiply probabilities for extended moves. Multiply the first probability by one minus the second for brief moves. The remaining probability covers other paths, including late breakouts. Future closes are used only as labels and for simulated exits.

Use the M24 timed exit when early movement probability is below its training frequency. Otherwise select profit protection if conditional retention meets its training frequency, or the fixed +1 ATR trigger if lower. Six-bar screening additionally requires the M23 profit filter and an extended probability at least as high as its training frequency. Thresholds are exploratory. Exit triggers execute one close later.

## Four walk-forward periods after two training periods

Timed counts and mean returns match M24 by cohort and period. Gross ATR per M21 selected opportunity includes zero for skipped calls.

| Bars | Calls | Timed | Conditional | Screen + timed | Screen + conditional | Brier vs prior |
|---|---:|---:|---:|---:|---:|---:|
| 6 | 535 | −0.0943 | −0.1025 | +0.0140 | +0.0143 | 0.3214 vs 0.3180 |
| 12 | 403 | +0.1563 | +0.1566 | — | — | 0.5419 vs 0.5418 |
| 30 | 127 | +0.5420 | +0.4986 | — | — | 0.6794 vs 0.6819 |

The corrected v2 protocol counts bars 1 through n/2 from detection, including the entry close. It supersedes the preliminary preview that included one extra close. The combined six-bar rule kept 72 entries, won 50% and averaged +0.106 ATR per fill. Per-opportunity returns were +0.0237, +0.0334, zero and +0.0014 by period on 47, 17, 0 and 8 entries. M23 alone kept 98 for +0.0086 ATR per opportunity with timed exits.

Lower multiclass Brier is better. Only the 30-bar cohort beat historical frequencies and its conditional exit still underperformed. Keep the controls. Compare six-bar screening prospectively with M23 alone, account for costs and audit concentration across periods and currencies before promotion. Overlapping calls and repeated historical comparisons limit inference.

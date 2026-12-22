# Milestone 20 · Trend continuation and breakouts

[Open Breakouts](http://127.0.0.1:8765/?view=lab&model=continuation) under H4. This independent G8 study requires 25 consecutive scheduled closes. It keeps the first signal in a run of the same setup and direction.

A breakout closes beyond the prior 20-bar high or low. Pressure closes within 0.25 ATR of that boundary in the 20-bar moving average's five-bar slope direction. Resumption follows at least a 0.5 ATR three-bar pullback with a confirming close and aligned 14-bar movement. Pressure and resumption require 14-bar efficiency of at least 30%, price on the trend side of the average and a confirming close. Priority is breakout, pressure, resumption.

Six consecutive 360-bar blocks supply two initial and four evaluation periods. Within each horizon and setup, forecast from prior periods only. Use trend-aligned or unaligned examples separately if at least 30 are available for that group. Otherwise require 20 pooled examples. Smooth directional frequency with five positive and five negative observations. The projected close uses the median signed terminal move scaled by current ATR. Forward estimates freeze after all six periods.

| H4 bars | Resumption calls | Direction | Matched momentum | Gross ATR |
|---|---:|---:|---:|---:|
| 6 | 760 | 50.9% | 49.9% | +0.123 |
| 12 | 748 | 52.4% | 51.1% | +0.166 |
| 30 | 678 | 51.5% | 52.7% | +0.183 |

Twelve-bar resumption returned +0.121, −0.298, +0.523 and +0.099 ATR per signal. Of 1,273 pressure calls, 81.4% closed beyond the frozen boundary within 12 bars and 48.2% finished beyond it. Of 2,617 breakout calls, 71.1% closed back across the boundary at least once. Re-entry and ending beyond can both occur.

Gross ATR starts at the next close and excludes costs. Samples overlap across time and currencies. These exploratory windows are previously inspected. Preserve runtime/continuation. Manual initialization with `.venv/Scripts/python.exe -m src.continuation` creates a snapshot. The worker records subsequent timely H4 forecasts separately, withholding settlement for incomplete paths or revised reference closes.

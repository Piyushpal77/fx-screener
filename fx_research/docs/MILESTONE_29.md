# Milestone 29 · Delayed entry and attainable movement

[Open the study](http://127.0.0.1:8765/?view=lab&model=moves). Run `python -m src.move_lab` after M28 registration to create or refresh the preview. The H4 worker saves frozen forecasts in runtime/move_lab. Forward results use only timely prospective batches after registration and require an intact path through the original checkpoint.

## Matched research design

Replay M26's archived G8 H4 candles. Fit on two initial periods and expand through four tests. Verify immediate counts and modeled net ATR against M28 for both families in every window. M11 retains its original direction. Exhaustion uses the M28 mean-reversion direction. The two families can overlap.

- Immediate enters at the next completed close. Confirm 3 and Confirm 6 require two successive favourable closes and recovery of at least 0.5 signal ATR from the worst close including detection. Enter one close later. Confirmation expires by bar n−2, so the six-bar horizon allows at most four confirmation bars. Exit at the original checkpoint.
- M26 spread and slippage assumptions apply to fills only. Recalculate adverse carry for elapsed time from the delayed entry to the checkpoint. Stress doubles all modeled costs. These are scenarios without observed broker fills.
- Separate ridge regressions by horizon and family estimate signed gross return, attainable peak and net win rate from direction-relative signals, regime and modeled cost. The peak is the best favourable close relative to entry, floored at zero. It is a hindsight measure. The linear win estimate is clipped to [0,1]. Training requires 20 prior calls. The net screen requires estimated gross above twice costs and a win estimate of at least 50%. Screen plus confirm applies that immediate forecast before waiting up to six bars.
- Net ATR per opportunity counts unfilled calls as zero. Dashes denote no entries. Historical sampling is spaced by horizon. Forward windows can overlap.

| Family | Bars | Immediate | Net screen | Confirm 3 | Confirm 6 | Screen + confirm |
|---|---:|---:|---:|---:|---:|---:|
| M11 | 6 | +0.0067 | −0.0073 | −0.0036 | −0.0112 | −0.0051 |
| M11 | 12 | +0.0052 | −0.0103 | +0.0044 | +0.0053 | −0.0041 |
| M11 | 30 | +0.0162 | −0.0038 | −0.0172 | −0.0127 | −0.0185 |
| Exhaustion | 6 | +0.0005 | −0.0057 | +0.0034 | +0.0024 | −0.0004 |
| Exhaustion | 12 | −0.0257 | — | −0.0027 | −0.0194 | — |
| Exhaustion | 30 | −0.0278 | — | −0.0073 | −0.0224 | — |

## Interpretation

Six-bar exhaustion with Confirm 3 filled 72 of 223 signals across 5,654 opportunities. Direction was correct on 62.5% and 54.2% covered costs. Net ATR averaged +0.269 per fill and +0.0034 per opportunity, or +0.0022 per opportunity at double costs. Period returns were +0.0154, +0.0047, −0.0025 and −0.0034. The first period accounted for more than the pooled gain. Track this rule prospectively without retuning.

M11 twelve-bar Confirm 6 barely improved mean return and remained negative at double costs. Retain M11 immediate as control. Peak prediction mean absolute error exceeded the earlier mean benchmark in all six comparisons. At 30 bars M11 predicted 2.398 ATR on average versus 2.283 observed, with 1.399 ATR error versus 1.351 for the benchmark. Seven of 34 exhaustion calls at 30 bars lacked sufficient history for scoring. No rule qualifies for promotion.

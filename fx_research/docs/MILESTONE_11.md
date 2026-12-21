# Milestone 11 · Adaptive H4 forecasts

[Prediction lab](http://127.0.0.1:8765/?view=lab&model=adaptive) switches between M10 and M11. The worker runs both after H4 capture. Keep runtime/adaptive with runtime/horizons. Run `.venv/Scripts/python.exe -m src.adaptive` from fx_research for development replay only. A manual replay may create a snapshot if the worker has not yet recorded that cycle.

## Method

The h4-adaptive-v2 experiment fits a separate ridge regression for each pair, cutoff and horizon to predict the sign of the future closing move. Its inputs include the M10 factors, six- and eighteen-bar momentum and interactions with trend efficiency, volatility and breadth. Use at most 1,500 bars of mature labels, halve weight every 750 bars and divide weights by horizon for overlapping outcomes. The penalty of 32 pulls coefficients toward momentum at 12 and 30 bars, and toward acceleration and extension reversal at six.

Blend the trend estimate with the M10 path balance (40% paths at six bars and 10% otherwise). Abstain below 0.08 absolute blended edge. At six bars require agreement between M10 direction and the fitted model. The up score is uncalibrated. Estimated signed movement is edge times M10 absolute size. Timing counts first favorable half-ATR closes on the historical paths.

When extension exceeds 0.4 in the forecast direction, require a 0.25 ATR retracement followed by recovery to the reference close or better. With supporting breadth and nonnegative extension, use the next close. Otherwise require a move of at least 0.25 ATR followed by another advance ending within 1.5 ATR. Confirmation expires after three bars at six and six bars otherwise. Fill at the following close. Count unfilled calls as zero. All results exclude costs.

## Development replay

Two consecutive 360-bar windows per instrument, latest first. Changing coverage can affect comparisons. Momentum uses the same M11 calls. Entries show gross ATR per directional call.

| Window | H4 bars | Calls | Accuracy | Momentum | Selected entry | Immediate |
|---|---:|---:|---:|---:|---:|---:|
| Recent | 6 | 305 | 52.8% | 48.9% | −0.035 | +0.021 |
| Recent | 12 | 125 | 52.0% | 49.6% | +0.114 | +0.071 |
| Recent | 30 | 43 | 58.1% | 58.1% | +0.035 | +0.382 |
| Earlier | 6 | 359 | 52.4% | 49.9% | +0.039 | +0.028 |
| Earlier | 12 | 139 | 48.2% | 59.0% | +0.129 | −0.086 |
| Earlier | 30 | 61 | 39.3% | 44.3% | −0.385 | −0.640 |

The initial six-bar version scored 49.2% on 622 calls in the recent window. The agreement requirement was added after seeing that result. Both windows are exploratory. On 44 shared recent twelve-bar calls M10 and M11 both scored 54.5%. Only 18 recent thirty-bar calls were shared. Prioritize the twelve-bar timing comparison for prospective assessment. No promotion or claim of a durable advantage. M10 decisions are recomputed on matching inputs for comparisons. Snapshots and late records stay out of forward results.

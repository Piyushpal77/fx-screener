# Milestone 24 · Breakout profit capture

[Open the study](http://127.0.0.1:8765/?view=lab&model=capture). Run `python -m src.capture` from the project environment after M23 registration. The worker snapshots M23 calls after each H4 cycle. Only on-time prospective batches issued after registration qualify. All exits settle together after the full path is available. Preview batches stay separate.

## Matched comparison

Reconstruct the M23 G8 breakout sample using two initial training periods and four expanding-window evaluations. Verify timed counts and returns against the frozen M23 plan in each period and overall for selected and all breakouts. Keep the same next-close entry. Observe direction-adjusted H4 closes in signal ATR units. Execute the first trigger at the following close, capped at the original checkpoint. Intrabar touches are ignored. Protection can still exit at a loss.

| Exit | Trigger | 6 bars (535) | 12 bars (403) | 30 bars (127) |
|---|---|---:|---:|---:|
| Timed | Original checkpoint | −0.0943 | +0.1563 | +0.5420 |
| Fixed | +1 ATR | −0.0718 | +0.1804 | +0.3020 |
| Adaptive | 75% of M23 predicted peak, bounded to 0.5–2 ATR | −0.0573 | +0.1589 | +0.2134 |
| Trail | Give back 0.5 after reaching +0.75 | −0.0561 | +0.1765 | +0.3461 |
| Fade | Two consecutive adverse closes after reaching +0.5 | −0.0696 | +0.1084 | +0.2948 |
| Protect | Fall to +0.25 or below after reaching +1 | −0.0847 | +0.1708 | +0.5737 |
| Combined | First adaptive, trail, fade or protect trigger | −0.0583 | +0.1457 | +0.2338 |

Results are gross ATR per selected entry. Giveback plus missed peak equals the full-window peak less exit return. The first component measures the decline from the best close while held. The second measures additional peak movement after exit. Neither peak is an executable benchmark.

The 12-bar fixed rule beat timed in two periods. The 30-bar protection rule gained +0.354, −0.689, +0.053 and +0.268 ATR versus timed across the four periods. Its pooled improvement weights each entry equally. All six-bar variants lost money. Thresholds are experimental. Overlapping observations, multiple comparisons and omitted costs limit inference. Retain timed controls and track the 12-bar fixed and 30-bar protection rules prospectively before considering promotion.

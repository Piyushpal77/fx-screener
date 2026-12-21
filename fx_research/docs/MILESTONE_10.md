# Milestone 10 · H4 forecast paths

[Prediction lab](http://127.0.0.1:8765/?view=lab) shows the latest H4 research snapshot and separates historical replay from new forward outcomes. The existing forecast engines and weights remain unchanged. The first replay is development evidence only.

## Experiment h4-path-v1

For each available G8 pair, estimate 6, 12 and 30 completed H4 bars separately. Compare trend, impulse, structure, breadth, acceleration, extension, efficiency and relative volatility using squared distance. Select up to 32 nearest same-pair setups with non-overlapping outcome paths. Require 16 and reject gaps in the recent 20 bars or the training outcome. Only use labels already observable at the cutoff.

At least 60% of analogues must agree on direction, confirmed by the sign of the median move. Otherwise abstain. Up share is an empirical frequency. The middle 50% and median close use signed terminal moves scaled by current ATR. Size uses median absolute terminal movement. Onset is the median first close at least 0.5 ATR in the forecast direction among hits. The hit count includes the denominator so misses remain visible.

Study immediate entry at the next close and a 0.25 ATR pullback or breakout within the first three bars followed by entry at the next close. Exit at the original horizon. Unfilled setups score zero. Select the highest positive historical gross mean among methods triggered in at least half the analogues, otherwise wait. These are closing-price proxies with no spreads, slippage or financing.

## First replay

Sample up to 360 recent bars per pair at horizon spacing. Each replay uses archived prices as available today. Cross-pair dependence, uneven coverage and prior inspection preclude treating this as an independent test.

| H4 bars | Calls | Direction | Momentum on same calls | Size MAE vs recent median, ATR | Selected vs immediate, gross ATR |
|---|---:|---:|---:|---:|---:|
| 6 | 438 | 52.05% | 47.95% | 0.688 vs 0.695 | −0.055 vs −0.036 |
| 12 | 229 | 47.60% | 53.28% | 0.993 vs 1.025 | −0.147 vs −0.184 |
| 30 | 110 | 41.82% | 54.55% | 1.580 vs 1.703 | −0.944 vs −1.039 |

The size comparison uses matched estimates against the previous 60 completed absolute moves in ATR. Signed terminal estimates underperformed unchanged price at all horizons. Interpret arrival errors only alongside the share reaching the milestone. No promotion.

## Operations

The scheduled worker records new H4 paths after baseline capture. Only prospective cycles issued within 15 minutes qualify. Snapshot and late runs are excluded. Keep runtime/horizons with the ledger. Per-cycle JSON preserves the first forecast and results.sqlite stores the first complete outcome per forecast and horizon. Missing timestamps or a changed reference close prevent settlement. From fx_research, run `.venv/Scripts/python.exe -m src.horizon` for a development replay. It writes replay.json and can create a snapshot for a previously unrecorded cycle. Preserve current files before changing engine versions.

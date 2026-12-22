# Milestone 27 · Forecast reliability

[Open the audit](http://127.0.0.1:8765/?view=lab&model=audit). Run `python -m src.edge_audit` after M26 registration for a preview. The worker records timely M15 batches with frozen decision models under runtime/edge_audit. Preview snapshots never enter prospective evidence.

## Experiment

Use M26's archived G8 sample, next-close entry, timed exits and cost assumptions. Fit each active engine and horizon separately on two initial periods and expand training before each of four test periods. Verify counts and original net ATR against M26 for every period and overall. M13 selected has no six-bar forecast.

Ridge regression estimates gross ATR using regime, forecast-relative votes from six models and estimated cost. Subtract the full modeled cost to obtain edge. A separate regularized logistic model predicts a positive net outcome. Compare its Brier score to the earlier engine win rate. Lower is better.

Positive edge accepts estimates above zero. Buffered also requires 12 training timestamps and an estimate exceeding one timestamp-clustered standard error of the fitted mean. This is a research threshold, with no guarantee of a positive individual trade. Clustering groups simultaneous calls but cannot remove serial dependence. Avoided shows the complementary trades. All net figures use the full opportunity count including zero for skipped trades.

| Engine | H4 bars | Original calls | Original net | Positive edge | Buffered net | Buffered calls | Brier vs prior |
|---|---:|---:|---:|---:|---:|---:|---:|
| M11 | 6 | 1196 | +0.0067 | −0.0013 | −0.0046 | 42 | 0.2551 vs 0.2535 |
| M11 | 12 | 457 | +0.0052 | −0.0158 | −0.0095 | 63 | 0.2601 vs 0.2508 |
| M13 selected | 12 | 450 | +0.0056 | −0.0110 | −0.0096 | 68 | 0.2593 vs 0.2508 |
| M11 | 30 | 139 | +0.0162 | −0.0123 | +0.0051 | 63 | 0.2741 vs 0.2641 |
| M13 selected | 30 | 158 | −0.0603 | 0 | 0 | 0 | 0.2723 vs 0.2704 |

## Failure analysis

Classify each call once. A net win takes precedence. A positive gross move erased by costs counts as cost. A favourable signal-to-checkpoint move with nonpositive entry-to-checkpoint return counts as delay. Remaining failures are directional, including flat moves. This accounting does not prove that earlier execution was feasible.

| Engine and bars | Direction | Delay | Cost | Net wins |
|---|---:|---:|---:|---:|
| M11 6 | 454 | 77 | 52 | 613 |
| M11 12 | 200 | 13 | 15 | 229 |
| M13 12 | 198 | 13 | 14 | 225 |
| M11 30 | 55 | 4 | 13 | 67 |
| M13 30 | 71 | 9 | 8 | 70 |

All 450 M13 selected calls at 12 bars matched M11 in timestamp, pair and direction. Only seven M11 calls were removed. At 30 bars just 28 calls overlapped, with 27 agreements. Treat the two horizons separately. Both 12-bar engines lost about 0.043 ATR per opportunity in trend regimes and earned about 0.132 in exhaustion risk, based on 82 and 45 calls respectively. These are retrospective subgroup observations.

Retain unchanged controls. No probability model beat its prior. The only improvement over an original engine came from avoiding all 30-bar M13 entries. Test additional independent directional information and timing prospectively before changing selection. Cost estimates remain scenarios. No strategy was promoted.

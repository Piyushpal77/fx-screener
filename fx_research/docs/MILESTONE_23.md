# Milestone 23 · Breakout follow-through

Open [Follow-through](http://127.0.0.1:8765/?view=lab&model=followthrough). Run `python -m src.followthrough` from fx_research with the project environment to register or refresh the preview. The H4 worker records on-time observations after registration. Snapshots never enter the prospective results. The frozen plan, batches and settlements live in runtime/followthrough_v2.

## Protocol

Use the M21 archived G8 cross sample and its six signal-time features. Reserve two periods for initial fitting and evaluate four successive periods, refitting on earlier periods only. Paths must finish within their period. Check the immediate baseline against M21 before registration. Freeze the final models for prospective scoring.

Enter at the next H4 close. Measure signed movement in original ATR units through bar 6, 12 or 30 from detection. Logistic models predict positive terminal return and reaching +1 ATR on a close. Ridge regressions estimate terminal return and maximum favourable close excursion including zero at entry. The peak is a hindsight diagnostic. It cannot be assumed achievable as an exit.

The experimental profit rule requires a predicted win chance above 50% and expected gross return above 0.05 ATR. For the extension rule, group earlier breakouts by purchased currency and sold currency separately, reversing the legs for shorts. Average the two 80th percentiles of directional distance from the 20-bar mean in ATR. Use the horizon-wide percentile for a leg with fewer than 30 observations. Skip signals above the limit. These thresholds are research choices.

## Gross ATR per M21 selected signal

Skipped signals earn zero. Parentheses give fills.

| Bars | Immediate | Currency limit | Profit rule | Both |
|---|---:|---:|---:|---:|
| 6 | −0.0943 (535) | −0.0997 (294) | +0.0086 (98) | −0.0158 (23) |
| 12 | +0.1563 (403) | +0.0653 (196) | −0.0158 (81) | +0.0100 (45) |
| 30 | +0.5420 (127) | +0.0922 (50) | +0.2095 (84) | +0.0611 (45) |

At 12 bars 70.5% sustained the breakout, 48.9% reached +1 ATR and 49.9% finished profitable. Mean predicted peak was 1.301 ATR versus 1.422 observed, with mean absolute error of 1.147 ATR. Large individual errors limit target-setting usefulness.

The six-bar profit rule was positive in three periods and lost 0.0231 ATR per opportunity in the last. The M22 illustrative 0.05 ATR cost per fill consumes its aggregate gross gain. Overlapping calls and shared currencies limit independence. Keep immediate as a control and collect prospective outcomes before changing selection. Test fixed, predeclared exits against the same signals to measure how much excursion can be captured without hindsight.

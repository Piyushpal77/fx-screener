# Milestone 28 · Currency direction and reversals

[Open the study](http://127.0.0.1:8765/?view=lab&model=legs). From fx_research run `python -m src.leg_model` after M26 registration. The H4 worker uses frozen models and stores previews separately from prospective evidence in runtime/leg_model.

## Method

Use the archived M26 G8 sample and the same next-close entries, timed exits and cost scenarios. Train on two initial blocks and expand by one completed block before each of four evaluation periods. Validate M11 and available M13 selected metrics against M26 for every period and overall. Fit each horizon separately.

- Pooled ridge regression estimates post-entry direction from momentum, moving averages, mean reversion, exhaustion reversal and Donchian direction. The currency model adds a signed base/quote effect and separate feature interactions for each currency present. Both use penalty 80 on signed outcomes and abstain below absolute score 0.10. Scores are uncalibrated.
- Exhaustion follows the M14 regime definition, including 2.5 ATR distance from the 20-bar average after breakout classification takes precedence. Predict toward the average. This is a directional reversal hypothesis, not a confirmed structural change.
- For each currency, average signed three-bar moves across other pairs, reversing quote signs. Require four valid peers per leg and exclude both orientations of the target. Breadth is half the base minus quote difference. Confirm at absolute breadth of 0.25 or higher. Rotation requires a change from the opposite sign or zero in the preceding three-bar window. Common currencies and triangular pricing still create dependence.
- Accuracy uses positive signed returns before costs on active calls. Net ATR per opportunity includes zero for abstentions. M26 costs are modeled scenarios. Historical entries are spaced by horizon within each pair. Prospective H4 forecasts can overlap.

## Thirty-bar evaluation

All 1,061 opportunities had peer coverage. The filters change the sample, so changes in accuracy describe selection.

| Method | Calls | Accuracy | Net ATR | Double costs |
|---|---:|---:|---:|---:|
| M11 | 139 | 57.6% | +0.0162 | −0.0249 |
| M13 selected | 158 | 49.4% | −0.0603 | −0.1063 |
| Pooled | 272 | 49.6% | −0.0896 | −0.1724 |
| Currency model | 677 | 51.3% | −0.2699 | −0.4754 |
| Cross breadth | 569 | 49.6% | −0.3725 | −0.5386 |
| Confirmed currency | 175 | 55.4% | −0.0812 | −0.1292 |
| Confirmed M11 | 67 | 56.7% | −0.0073 | −0.0266 |
| Exhaustion reversal | 34 | 47.1% | −0.0278 | −0.0375 |
| Reversal + rotation | 0 | — | — | — |

The currency model was negative in all eight currency groups. Its four period results were −0.0496, +0.2572, −0.5892 and −0.5014. M11 won directionally on 57.6% of calls but only 48.2% covered costs. Its 139 calls span 39 timestamps. No 30-bar replacement qualifies.

At six and twelve bars the currency model returned −0.0380 and −0.0852. Exhaustion reversal returned +0.0005 and −0.0257. Reversal with rotation produced just ten and two calls. Preserve M11 as a control. Investigate whether reversals develop after a delay using a predefined confirmation window and delayed entry prices before evaluating on forward observations.

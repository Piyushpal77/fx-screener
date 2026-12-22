# Milestone 22 · Breakout entry research

Run `python -m src.retest` from fx_research using the project environment. The H4 worker also updates the study after M21. Open [Breakout entries](http://127.0.0.1:8765/?view=lab&model=retest).

## Matched experiment

Replay the archived M21 sample with two initial periods and four evaluation periods. Fit only on earlier periods. Selected forecasts require an estimated probability of at least 60% that the final three closes stay beyond the original 20-bar boundary. This event can occur while an entry loses money.

- Immediate enters at the next H4 close.
- Skip stretched excludes breakouts beyond 0.75 ATR from the boundary or 2.5 ATR from the moving average in the forecast direction.
- Retest requires a close within 0.25 ATR of the boundary and a later strengthening close more than 0.25 and at most 0.75 ATR outside. Enter at the following close. A close more than 0.25 ATR inside invalidates the setup. Confirmation must occur within six bars and at least two bars before evaluation.
- Hybrid waits for a retest only on stretched signals.

All paths end at the original forecast checkpoint. Gross ATR per selected signal includes zero for missed entries. The stress scenario subtracts 0.05 ATR per fill, an illustrative assumption. Forward observations are tracked separately from replay.

## Initial replay

| H4 bars | Selected | Immediate | Skip stretched | Retest | Hybrid |
|---|---:|---:|---:|---:|---:|
| 6 | 535 | −0.094 | +0.011 | +0.009 | +0.019 |
| 12 | 403 | +0.156 | +0.004 | +0.010 | +0.014 |
| 30 | 127 | +0.542 | 0.000 | +0.113 | +0.113 |

At 12 bars the stretch filter excluded 398 signals. Retests filled 40, with 50% sustained and 45% profitable. Better timing contributed +0.016 ATR per selected signal while missed entries cost 0.162. Immediate results by period were +0.220, +0.237, +0.309 and −0.223. Only seven 30-bar retests filled.

Keep immediate as the control. Track the six-bar hybrid prospectively. Investigate extension relative to each instrument's prior distribution before applying a hard exclusion. These overlapping historical observations provide no independent confirmation of profitability.

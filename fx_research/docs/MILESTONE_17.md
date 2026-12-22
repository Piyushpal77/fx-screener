# Milestone 17 · Exhaustion reversals

[Open Reversals](http://127.0.0.1:8765/?view=lab&model=reversal) under H4. The study takes every six-bar exhaustion call from M16, independent of confidence selection. Preserve runtime/reversal with the M16 history. Initial registration uses `.venv/Scripts/python.exe -m src.reversal`. The worker captures new prospective calls within 15 minutes and preserves first outcomes. Gaps and changed reference prices prevent settlement.

The baseline enters at close one. Confirmation requires a favorable close at least 0.25 ATR from forecast price during bars one through three. Pullback requires the opposite move. Both enter one close later. Early exit uses the baseline entry and the following close after a gain of at least 0.5 ATR. The common deadline is close six. No trigger earns zero. Stress deducts an illustrative 0.05 ATR per fill. No broker execution was measured.

| Method | Fills / 202 | Gross ATR per call | Stressed ATR | Median favorable ATR | Median adverse ATR |
|---|---:|---:|---:|---:|---:|
| Next close | 202 | 0.058 | 0.008 | 0.581 | 0.359 |
| Confirmation | 114 | 0.085 | 0.057 | 0.416 | 0.251 |
| Pullback | 83 | 0.033 | 0.013 | 0.497 | 0.275 |
| Early exit | 202 | −0.018 | −0.068 | 0.581 | 0.316 |

All four evaluation periods were previously inspected. Confirmation beat immediate entry in two periods. The latest returned −0.153 versus +0.187 ATR. Only 45.6% of confirmation fills reached 0.5 ATR at a close. Peak times use first occurrence and include entry. Projected movement for new signals uses all six historical periods, conditional on a fill. It does not determine simulated exits. Keep all methods in prospective research.

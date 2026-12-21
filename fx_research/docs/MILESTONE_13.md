# Milestone 13 · Pre-entry selection

[Open Opportunities](http://127.0.0.1:8765/?view=lab&model=opportunities) in the H4 Prediction Lab. This separate experiment leaves the M12 registration and the M11 ranking unchanged. Preserve runtime/opportunities, including the first forecasts per cycle and results.sqlite. The worker runs after M12. Only prospective forecasts within 15 minutes of the close qualify for forward evaluation. Development replay uses `.venv/Scripts/python.exe -m src.opportunity` from fx_research and may create a snapshot for an unrecorded cycle.

## Decisions

- At 12 bars keep the M11 direction. At 30 bars combine normalized 18-bar trend, currency breadth with acceleration, and reversal of short-term extension. Weight each by its historical agreement with the terminal direction over 12–40 fully observed non-overlapping 30-bar paths. Use a 360-bar half-life, eight units of shrinkage toward zero and softmax scaling of four. Abstain below 0.15 absolute score.
- Rank directional setups by estimated signed movement from the next close to the horizon close. A separate per-pair ridge regression uses at most 1,500 fully matured observations. Clip training returns to ±3 ATR, weight by a 750-bar half-life divided by horizon, and use penalty 16. Retain positive estimates. This is a gross research proxy.
- The first filter required a majority of profitable similar paths, positive capped mean and fewer than half of paths experiencing a one-ATR adverse close. It excluded valuable opportunities in the recent replay. Its warnings and results remain visible separately. The regression followed that observation. Both windows are development evidence.
- Evaluate all original calls, including exclusions. Direction uses the forecast close. Entry comparisons use the next close. Policy means count excluded setups as zero. The excluded mean measures what would have happened if those setups had been taken.

## Replay results

| Window | H4 bars | Calls | Retained | Direction | Same-call momentum | All gross ATR | Selected gross ATR |
|---|---:|---:|---:|---:|---:|---:|---:|
| Recent | 12 | 125 | 123 | 52.0% | 49.6% | +0.071 | +0.103 |
| Earlier | 12 | 139 | 136 | 48.2% | 59.0% | −0.086 | −0.069 |
| Recent | 30 | 87 | 52 | 63.2% | 57.5% | +0.788 | +0.686 |
| Earlier | 30 | 101 | 45 | 46.5% | 51.5% | +0.069 | +0.166 |

30-bar accuracy on the 19 shared M11 calls in each window was 57.9% versus 68.4% recently and 52.6% versus 42.1% earlier. Coverage matters. The 12-bar improvement rests on five exclusions across both windows. The 30-bar filter reduced gross returns in the recent window. Neither result warrants promotion. No transaction costs, stop paths or execution guarantees are implied.

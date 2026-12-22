# Milestone 18 · Adaptive exits

[Open Exits](http://127.0.0.1:8765/?view=lab&model=exits). The M17 confirmation entry is fixed. Exits start strictly after the fill candle. Normalize prices by the ATR known at forecast time and measure excursions from entry. Use the median favorable high or low for the target, 75th percentile adverse excursion for the stop, and median first peak time rounded up for the timer. Each evaluation period uses all prior completed periods. The forward plan freezes the distribution from 175 historical fills.

Each method closes any remainder by the sixth H4 close after signal. The timer counts bars after entry. A gap beyond a stop fills at the open, and a favorable gap is capped at target. Ambiguous H4 paths require four valid matching H1 bars and an unambiguous first touch. Otherwise exclude the path from both sides of that comparison. Missed entries count as zero. Stress subtracts 0.05 ATR per fill as an illustrative assumption.

| Exit | Simulated gross ATR per call |
|---|---:|
| M17 hold to bar six | +0.0849 |
| Target only | −0.0019 |
| Stop only | +0.0550 |
| Timer only | +0.0565 |
| Target and stop | −0.0353 |
| Target, stop and timer | −0.0336 |

The four evaluation periods reproduce 202 calls and 114 fills. No unresolved paths remained. These previously inspected windows provide development evidence. Preserve M17 as baseline. Keep runtime/exits with the M16 and M17 archives. The worker stores new prospective batches and outcomes separately. Manual initialization with `.venv/Scripts/python.exe -m src.exits` creates a snapshot only.

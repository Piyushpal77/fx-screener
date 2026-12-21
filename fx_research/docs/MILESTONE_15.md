# Milestone 15 · Regime-specific forecasts

[Open Regime lab](http://127.0.0.1:8765/?view=lab&model=regimes) to compare accuracy, coverage, matched momentum and gross movement per opportunity. Research forecasts run separately from existing rankings. Preserve runtime/regime_lab including frozen.json, study.sqlite and latest.json. Running `.venv/Scripts/python.exe -m src.regime_lab` initializes a missing study or reuses its existing choices. A manual run can create a snapshot. Use a new version and directory for a different policy.

## Comparison design

Two adjacent 360-H4-bar development windows are sampled at horizon spacing. Each observation needs a complete future path and matching inputs for all applicable models. The M14 label uses only conditions at the reference close. Comparisons cover G8 pairs with shared inputs across the eight benchmarks, Core, M10, M11, M14 and, where applicable, M12 and M13. The USD macro experiment remains prospective only. M13 selection scores its directional calls after screening. M13 direction is also reported separately at 30 bars.

Engine score equals correct minus incorrect directional calls divided by all common opportunities. An abstention contributes zero. A flat finish counts as a miss on a directional call. Accuracy uses calls only. Gross ATR uses the next close as entry and counts abstentions as zero. Gross movement excludes costs. Neither random direction nor the combined policy can win selection.

Only a unique positive leader with at least 20 calls across six distinct closes qualifies. These are exploratory screening choices. The earlier leader is fixed for each regime and horizon. Missing leaders and neutral calls cause abstention. The later window tests that mapping and also shows its retrospective leaders. Both windows have been used in research. Correlated pairs, small groups and multiple comparisons limit inference.

## Later replay leaders

| Regime | 6 bars | 12 bars | 30 bars |
|---|---|---|---|
| Breakout | None | None | Moving average |
| Exhaustion risk | Mean reversion | None | None |
| Trend | Moving average | Historical frequency | Core |
| Compression | Mean reversion | Mean reversion | None |
| Range | Core | Mean reversion | Moving average |
| Transition | Mean reversion | Momentum | Moving average |

Only mean reversion at six bars in compression and exhaustion risk led both windows. It made 69 and 34 calls respectively in the later period. Across all regimes, the moving-average benchmark scored 61.2% over 250 thirty-bar calls in that period. This is descriptive.

| Frozen choices | Calls / opportunities | Accuracy | Momentum on those calls | Gross ATR / opportunity |
|---|---:|---:|---:|---:|
| 6 bars | 1,172 / 1,362 | 49.4% | 47.9% | −0.035 |
| 12 bars | 671 / 684 | 49.6% | 52.6% | +0.009 |
| 30 bars | 70 / 250 | 50.0% | 60.0% | −0.154 |

Do not promote the policy based on this replay. The worker checks source hashes and preserves the first forecast batch and settlement. Only prospective closes after registration issued within 15 minutes qualify. Missing scheduled closes and changed reference prices leave outcomes pending. Forward results do not update the frozen choices.

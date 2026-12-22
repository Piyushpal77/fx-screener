# Milestone 32 · FX command centre

[Open the command centre](http://127.0.0.1:8765/). Choose a 6, 12 or 30 bar horizon and search by currency or pair. Stars save pins in this browser. Select a pair to inspect archived H4 candles at the forecast cutoff. The chart supports 36, 72 and 180 bar views. The optional bands show one ATR above and below the signal close. They describe volatility and provide no stop or target recommendation.

The watchlist shows M11, M13 selected and delayed exhaustion directions. Skip indicates an abstention. A dash indicates missing information. The evidence link opens the detailed ranking and performance dashboard. Stale data pauses rankings.

## Calendar reconciliation

The worker reads a ledger snapshot through a read-only connection and filters out timestamps outside the H4 calendar. Recovery requires all 21 expected recent timestamps plus an extra off-calendar row in that interval. Missing candles stay missing. Original pair and horizon combinations take precedence.

The separate recovery cache in runtime/command_centre/latest.json must match both the cutoff and issuance time. Reconstructed rows carry an asterisk and have no scored calls. They are excluded from rankings and prospective results.

The verification snapshot contained 66 original rows and 18 reconstructions across AUDCAD, AUDUSD, CADCHF, GBPAUD, GBPCAD and USDCAD. This covered all 84 display slots across 28 pairs. The snapshot provides no forward performance evidence.

## Verification

The Python suite passed 156 tests. The Chrome smoke test checked candle rendering, pin persistence, pair selection, chart controls, horizon changes, mobile width and access to the existing baseline and research views.

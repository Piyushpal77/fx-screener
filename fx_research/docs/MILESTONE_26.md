# Milestone 26 · Cross-engine selection

[Open the terminal](http://127.0.0.1:8765/?view=lab&model=cross). From fx_research run `python -m src.cross_history` once and `python -m src.cross_engine` to register or refresh the preview. The worker consumes saved M15 batches. Only timely prospective batches after registration enter forward evidence. The latest decisions and historical results are separate.

## Matched comparison

M15 supplies the common forecast grid across 28 G8 crosses, excluding USD/INR, commodities and later event-specific studies without matching votes. Historical opportunities are spaced by horizon within each pair. Use two initial 360-bar windows and four expanding-window tests. Forward sampling runs each H4 close and can overlap. Compare these cohorts separately. Enter at the next H4 close and exit at the original checkpoint. Returns are normalized by signal ATR. Skips contribute zero. Currency groups overlap because each pair belongs to both legs.

- Currency choice averages prior net ATR per opportunity on each leg by horizon. Require 20 trades and six timestamps on both legs. Abstain on nonpositive scores, ties or a silent winner. The minimum is a research setting.
- Consensus requires at least three nonzero votes and two-thirds directional agreement across momentum, moving average, mean reversion, currency differential, Core, M11 and M14. Related inputs can produce correlated votes.
- Agreement trades only when the two methods agree. The random control and existing regime route are excluded from selection. Neither is included in the displayed rankings.

## Execution assumptions

Use one round-trip spread of 1 pip on USD pairs, 2.5 on other GBP or NZD crosses and 1.8 elsewhere. Add 0.4 pip total slippage and an annual adverse financing scenario of 3% of signal price prorated by elapsed calendar time between entry and exit, including weekends. Pip size is 0.01 for JPY quotes and 0.0001 otherwise. Divide the sum in price units by ATR. Stress doubles all costs without refitting. This spread-only scenario assumes no separate commission. Broker quotes, side-specific swaps, holidays and actual fills remain unverified.

## Initial walk-forward results

| H4 bars | Opportunities | Highest modeled net | Trades | Net ATR per opportunity | Double cost | Consensus | Currency choice | Agreement |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| 6 | 5,654 | M11 | 1,196 | +0.0067 | −0.0206 | −0.1298 | −0.0240 | −0.0090 |
| 12 | 2,770 | M13 selected | 450 | +0.0056 | −0.0206 | −0.2045 | −0.0093 | −0.0126 |
| 30 | 1,061 | M11 | 139 | +0.0162 | −0.0249 | −0.2510 | −0.2754 | −0.1002 |

Each overall leader lost in period three, by 0.0405, 0.0427 and 0.1633 ATR per opportunity respectively. The best result was chosen retrospectively. No tested overall strategy was positive under doubled costs.

### Highest positive modeled net by currency

A dash indicates no positive result. These rankings use the evaluation sample for description only.

| Currency | 6 bars | 12 bars | 30 bars |
|---|---|---|---|
| AUD | M11 | M13 selected | Donchian |
| CAD | M11 | M11 | M11 |
| CHF | — | — | Donchian |
| EUR | — | — | — |
| GBP | M11 | M11 | — |
| JPY | — | — | Moving average |
| NZD | M11 | Volatility breakout | Volatility breakout |
| USD | M11 | Currency choice | Historical frequency |

Keep all methods experimental. Prioritize paired bid/ask observations and broker financing calibration, then evaluate fixed candidates prospectively with time-clustered uncertainty. Sparse trades, correlated currencies and multiple comparisons make individual ranks unstable.

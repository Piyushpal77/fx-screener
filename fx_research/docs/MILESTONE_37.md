# Milestone 37 · M11 horizon comparison

Open the [command centre](http://127.0.0.1:8765/) and choose **M11 by horizon** above the watchlist. Select a 6, 12 or 30 bar cell to load the corresponding pair, chart, forecast details and history. **By engine** returns to the original watchlist. Pins and search work in both views.

| Label | Original M11 calls at the current cutoff |
| --- | --- |
| Aligned | At least two calls point the same way and none oppose |
| Conflict | At least one long and one short |
| Single | Exactly one directional call |
| All skip | All three horizons abstain |
| Incomplete | No directional call and at least one unavailable horizon |

A dash means unavailable. An asterisk marks a reconstructed window that can still be inspected separately. Reconstructed directions never contribute to the comparison. Pins sort first, followed by the number of original directional calls and then pair name.

This view uses direction alone. Agreement can include calls that fail the cost screen. Horizons share price data, so agreement does not provide independent validation. The ranking rules, capture worker and prospective ledger are unchanged.

Run `node --test tests/horizonComparison.test.mjs` from fx_research to check classification. The browser smoke test covers horizon selection, pair search, filters, pins and mobile width.

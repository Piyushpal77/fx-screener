# Milestone 36 · Currency breakdown

Open **Currency breakdown** in the [command centre](http://127.0.0.1:8765/) and select a 6, 12 or 30 bar horizon. The panel follows the existing M11 ranking for that horizon. Preview and recorded rankings are labelled separately. If the monitor is unavailable or stale, the breakdown is withheld.

**All ranked** includes scored calls with negative estimates. **Clear double costs** keeps only calls whose estimated return after doubled modeled costs is strictly positive. The panel uses the full ranking regardless of watchlist filters. Selecting a pair resets search and watchlist filters and opens its chart. Pins are preserved.

A long EUR/USD call adds one long EUR and one short USD. A short USD/JPY call adds one short USD and one long JPY. Together these produce a USD net count of −2. Repeated means at least two calls share the same currency direction. Opposite calls remain visible even when the net count is zero.

These counts describe model calls. They do not measure money at risk, adjust for correlations or represent executed positions. This view leaves the worker, scoring rules and prospective ledger unchanged.

Run `node --test tests/currency.test.mjs` with Node 24 from fx_research. The Chrome smoke test covers filtering, pair navigation and mobile width.

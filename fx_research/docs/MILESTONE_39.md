# Milestone 39 · Ranked blotter, cross-pair lifecycle and workspace navigation

Expand **Ranked blotter & active lifecycle** in the [command centre](http://127.0.0.1:8765/). The panel combines the frozen M31 ranking queue for the selected 6, 12 or 30 bar H4 horizon with a cross-pair view of all unexpired and unresolved prospective windows from the M30 audit ledger.

## Ranked queue and cross-pair lifecycle

- **Ranked M11** lists scored original M11 calls ordered by M29 predicted net ATR minus one additional round-trip cost, with alphabetical tie-breaking. **Clear double costs only** filters to calls with strictly positive stressed estimates. When the worker, market data or monitor is stale, rankings pause automatically. Calendar reconstructions remain excluded.
- **Active lifecycle** scans post-registration prospective batches in `runtime/consolidation/audit.sqlite` across all 28 G8 pairs and `{6, 12, 30}` H4 horizons. Filter by horizon or engine (`M11`, `M13 selected`, `Exhaustion + 3`, `Momentum`) to inspect directional calls currently `Confirming`, `Awaiting entry`, `Open`, `Unconfirmed`, `Price gap` or `Unresolved`. Snapshots, late issuances and calendar reconstructions never enter this view.
- Entry and open states are provisional observations derived from archived H4 closes through the batch cutoff. Final returns come exclusively from settled records in the prospective audit ledger. No orders are placed.

## Research export and workspace links

- `/api/command/export?scope=forecasts&format=csv` (or `format=json` and optional `n=6|12|30`) exports all 84 pair-horizon slots at the current cutoff, distinguishing `Original`, `Recovered` and `Unavailable` windows while keeping `Recovered` rows unranked.
- `/api/command/export?scope=prospective&format=csv` (or `format=json`) exports post-registration prospective opportunities and settled ATR returns from `runtime/consolidation/audit.sqlite`.
- Selecting a pair in the Command centre blotter, [Unified forecast dashboard](http://127.0.0.1:8765/?view=lab&model=unified) or M31 ranked table navigates directly across workspaces without reloading the terminal, preserving `?view=`, `?model=`, `?pair=` and `?n=` URL parameters.

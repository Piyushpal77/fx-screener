# Milestone 33 · Pair forecast history

Open the [command centre](http://127.0.0.1:8765/), select a currency pair and horizon, then scroll below the chart. The history panel opens on prospective records. Switch to historical replay to inspect the four frozen test periods. Changing the pair or horizon resets the panel to prospective M11.

Choose M11, delayed exhaustion, momentum or M13 selected. M13 is available at 12 and 30 bars. The latest 12 opportunities show signal time in UTC, direction, outcome, entry bar relative to the signal, and realized modeled returns in ATR units. The summary uses all settled opportunities for the selected sample.

Direction accuracy measures positive gross returns among fills. Net wins measure positive returns after costs among fills. Net and double-cost averages count skips as zero. Pending and unresolved records contribute to neither calculation. Unresolved means the horizon has elapsed but the ledger has no settlement. A pending signal can still be waiting for confirmation. Results can overlap in time.

The worker builds a separate replay cache using the original audit snapshot and scoring rules. It checks each period and the pooled metrics against the registered plan before publishing. The initial replay contained 9,485 observations across 84 pair and horizon combinations. Run `.venv/Scripts/python.exe -m src.pair_history` from fx_research to initialize the cache manually.

The read-only endpoint `/api/command/{symbol}/{n}` uses the prospective audit ledger and checks registration, issuance time, cutoff and origin. Reconstructions and snapshots are excluded. A pair can settle before the entire cross-pair cohort qualifies for the rolling monitor. The history view does not change ranking, model selection or execution.

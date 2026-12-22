# Milestone 35 · Forecast lifecycle

Select a pair, horizon and engine in the [command centre](http://127.0.0.1:8765/). Under **Prospective**, the lifecycle table follows all unexpired windows plus the latest 12 opportunities. Times are UTC. The H4 bar count uses the research calendar and advances only through the dashboard cutoff.

- **Skipped** means the engine abstained.
- **Confirming** means the delayed reversal still needs two improving closes and at least half an ATR of recovery by bar three. A failed confirmation becomes **Unconfirmed**.
- **Awaiting entry** shows the scheduled model entry at the next close following the signal or confirmation.
- **Open** means the archived close path supports the modeled entry. No order is placed.
- **Price gap** indicates incomplete candles or a mismatch with the original signal close.
- **Unresolved** indicates that expiry has passed without a recorded outcome.
- **Settled** shows the final modeled net return in ATR units from the prospective ledger.

Entry observations are provisional and can change when archived data changes. Only the original settlement ledger supplies realized model returns. The panel never writes forecasts, modifies study rules or counts preview and reconstructed rows. Historical replay remains separate.

Tests compare simulated long and short reversals with the frozen settlement function, including confirmation on either eligible bar, missed confirmation, price gaps and overlapping windows. Verification of live capture requires the first eligible close and subsequent H4 observations.

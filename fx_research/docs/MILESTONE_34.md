# Milestone 34 · H4 capture audit

Expand **H4 capture audit** on the [command centre](http://127.0.0.1:8765/). The summary shows the next scheduled close in browser local time or the deadline of an open capture. Details use UTC. The dashboard refreshes about every 30 seconds.

The audit checks up to 12 recent scheduled closes strictly after both the forecast and ranking studies registered. It uses the existing H4 calendar, including its weekend exclusions. A scheduled close does not guarantee that the feed publishes candles.

Each row shows elapsed seconds from close to baseline capture, forecast issuance and ranking storage. The window count covers original forecast rows. A recorded cycle requires an on-time prospective baseline, a nonempty prospective forecast and a stored ranking, in that order, within 900 seconds inclusive. A ranking may contain no qualifying trade.

Missing stages remain pending through the deadline. Afterward the first missing stage is shown. Invalid timings, empty batches and nonprospective records are flagged separately. Check runtime/worker.err.log for the underlying cause. The audit reads three independent SQLite stores, so a capture in progress can take another refresh to appear.

This view measures recording completeness only. Settlement and performance are tracked separately. The audit never backfills a missed ranking, changes a study or writes to the ledgers. If the audit cannot read its inputs the dashboard shows an unavailable notice.

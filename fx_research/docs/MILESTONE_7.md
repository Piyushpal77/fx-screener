# Research workspaces

The terminal runs at http://127.0.0.1:8765/ after starting the local services. The instrument and horizon carry across tabs. Tabs have direct links. A fresh page load starts with EUR/USD and H4.

## Explore the current market

In [Command centre](http://127.0.0.1:8765/) choose Momentum, Core or USD macro. The horizon controls ranking and the chart. Both forecast directions stay visible. Filter the watchlist by selection, conflict or change. The diamond marks changes in direction or group membership between adjacent recorded cycles for the same engine. Hover to see the changes or select the instrument. A missing forecast on either cycle leaves the comparison unavailable. A rank change alone does not trigger the marker.

The ribbon always uses the six-bar G8 measure. Current H4 and daily comparisons can include snapshots. They have no ranking weight. The technical panel and development summary retain their baseline meaning. Core and macro movement and onset estimates use historical analogues and remain uncalibrated.

- [Benchmarks](http://127.0.0.1:8765/?view=benchmarks) compares development results at each checkpoint. The last column uses matched observations.
- [Forward record](http://127.0.0.1:8765/?view=forward) separates origins and shows collection history. Select a cutoff to open the decision history for the current instrument through that cycle.
- [Data health](http://127.0.0.1:8765/?view=health) shows baseline feed coverage and recorded experimental status. Issues only filters baseline feed problems. Select an instrument to return to its chart.
- [Prediction lab](http://127.0.0.1:8765/?view=lab) shows independent rankings, factors, price paths and macro availability. Matched results require the same underlying forecast.
- [Entry & exit](http://127.0.0.1:8765/?view=trades) opens the historical core exit period by default. Choose Live core or Live macro for prospective simulation results. See the [simulation conventions](MILESTONE_6.md).

## Trace a decision

In [Evidence](http://127.0.0.1:8765/?view=evidence) select the forecast engine, instrument and checkpoint. The cohort table covers all current-version prospective decisions for the chosen horizon across the universe or just the chosen instrument. Changing the history page or selecting an archive row does not truncate this table.

- Issued includes neutral forecasts. Directional excludes neutral calls. Scored requires an observed checkpoint for a directional call. Accuracy and mean signed gross price change use only scored calls. Empty estimates remain blank. A forecast contributes once to All and once to each applicable group.
- Historical alignment uses the peer direction stored with the momentum decision. Missing peers remain unassessed. The experimental engines did not record a frozen peer, so the terminal omits their alignment statistics.
- Decision history includes snapshots, reconstructions and missing cycles. Select a cutoff to inspect the forecast ID, version, origin, issue time, recorded selection, source reference and available outcomes. The archived chart reads up to 180 bars from that cycle’s saved file through its cutoff. A missing file or mismatched closing price leaves the chart unavailable. The Chart shortcut opens the current chart.
- Outcomes measure movement from the reference close. Favourable and adverse percentages are oriented to the selected direction. They are separate from simulated trade fills. Snapshot calls do not contribute to prospective results.

The evidence endpoints read SQLite and Parquet without changing predictions. Preserve runtime/bars alongside the ledger for replay. No holdout evaluation, strategy approval or forecast rule changes are part of this milestone.

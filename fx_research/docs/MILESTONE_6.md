# Entry and exit research

Open [Entry & exit](http://127.0.0.1:8765/?view=trades). Pick a horizon, instrument, period, overlap policy and target. Select a row to inspect its ledger. In Exit test, select a shortlisted rule on the right to compare seven exits. Use the status filter to inspect open, ambiguous and blocked records individually.

## Running the study

Run from fx_research after loading the normal price history.

```powershell
.venv/Scripts/python.exe -m src.lab_feed
.venv/Scripts/python.exe -m src.lab
.venv/Scripts/python.exe -m src.lab --live
```

The first command imports Yahoo hourly and 15-minute prices into runtime/lab. The second reads fixed price manifests and writes compressed Parquet by instrument, horizon and period. A run with identical inputs resumes from pair and horizon checkpoints. The third replays eligible prospective forecasts from read-only SQLite against cached prices. The running worker launches this last job with --refresh once per hour in a separate low-priority process. Check runtime/lab.log for failures. Keep the referenced files with each manifest. Monitor disk space as price snapshots and results accumulate.

Historical core calls and prospective core and macro calls have separate reports. Only actual prospective issue times qualify in the latter two. Startup snapshots, missed-cycle reconstructions and neutral calls do not generate trades. The lab does not change the original forecast or its checkpoint tracking. The current execution study covers the 28 major currency crosses. USD/INR needs a verified session calendar. The four spot commodities need verified spot data. No futures or artificial prices fill those gaps.

## Entry conventions

Use forecast close, ATR and previously confirmed support and resistance. Immediate uses the first hourly open strictly after issue. A price-based trigger fills at the threshold or the opening price if the market opens through it. Entry time identifies the containing hour. Delay and age are bar-based estimates. No precise intrabar timestamp is implied.

Test pullbacks against and breakouts with the forecast direction at 0.25, 0.50 or 0.75 ATR or the corresponding structure level. A structural level already crossed at issue is ineligible. The momentum pullback requires a 0.25 ATR retracement followed by a directional hourly close recovering the reference. Momentum breakout requires a close past structure with a directional body above 0.25 ATR. Both use the next open. These definitions are experimental.

The issue hour counts toward 4/12/24 trading hours for H4 and 24/48/72 for D1. Exclude the bar already underway at issue. Normal weekend closures pause the clock. Other missing intervals interrupt evaluation. Each forecast has 31 entries × 4 independent targets × 2 overlap policies. These are dependent observations.

## Chronology and outcome evidence

The baseline stop is 1 frozen ATR. Targets are 1, 1.5, 2 and 3 ATR. Entries expire, baseline positions do not. Stop gaps fill at the opening price. Target gains are capped at the limit. A full set of four 15-minute bars can clarify an hour only when its aggregated OHLC agrees. The initial finer history is short and does not cover the historical study. No tick source is connected. Unknown ordering, including a possible pre-entry extreme, stays unresolved. The sensitivity figures substitute a full initial loss or target gain for each unresolved record. They are scenarios, not bounds on gaps.

In single-trade mode the first fill reserves the instrument, horizon, engine, entry, target and exit rule across both directions. Forecast ID breaks same-hour ties. A gap after entry blocks the remaining period. Unresolved cases stop at the ambiguous bar. Open marks, missing evidence, expired triggers and unresolved results stay outside closed-return means. Excursions are conservative in partial entry and exit bars. R divides gross movement by the initial stop distance. No spreads, slippage, swaps, sizing or orders are included.

## Exit screen and limits

Each period starts flat and uses only bars ending strictly before its upper boundary. Development uses January–June 2025. Two successive walk-forward periods cover July–September and October–December 2025. Exit experiments use January–June 2026. The July 2026 holdout is excluded. Positions still open at a cutoff remain open in that report.

For each pair and horizon, require at least eight matched unrestricted closures, positive mean R and positive paired improvement over immediate at the same target in each of the first three periods. Take up to three rules by their weakest period improvement. These are exploratory screening choices. Conditioning on fills and closures can favour selective entries. Inspect coverage alongside the matched comparison. The screen establishes neither statistical significance nor strategy acceptance.

Alongside the baseline, test a stop at half the target distance for fixed 2R, a stop 0.1 ATR beyond structure, a one-ATR trailing stop, breakeven after +1 ATR, reversal on an adverse three-hour close change exceeding 0.5 ATR with next-open exit, and a timed exit after 120 or 480 trading hours. Stop changes become effective after the completed hour. No later trigger can change an earlier price decision. Further holdout, prospective and cost validation is required before drawing conclusions.

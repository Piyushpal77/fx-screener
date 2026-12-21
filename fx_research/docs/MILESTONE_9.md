# Market data integrity and research diagnostics

[Diagnostics](http://127.0.0.1:8765/?view=diagnostics) has separate D1 reconciliation and research diagnostics views. The historical audit covers the consumed July–November 2026 period for 28 G8 pairs. This is exploratory work. The validation registration, execution tape, original Yahoo bars, decision ledger, scoring rules and benchmark results remain unchanged. Neither the INR session nor commodity spot data qualified for this audit.

## D1 decision

Quarantine the interpretation of current D1 results, including H4/D1 alignment. The frozen stream continues collecting its original observations with a visible warning. No reconstructed bar can enter scoring or validation. Do not move the whole daily candle 24 hours earlier. The high and low could then contain prices observed after the relabelled cutoff.

The adapter labels a Yahoo daily date at the following local midnight. A separate EUR/USD yfinance sample returned Europe/London midnight date labels. A label alone does not establish when each field was measured. The hourly archive is indexed by end time. For the original 794 D1 calls, 482 had both the assigned hourly close and the close exactly 24 elapsed hours earlier. The earlier close was nearer in 444 cases. Median absolute errors were 0.311 and 0.025 original D1 ATR respectively. The other 312 calls were excluded from this paired comparison. All 13,435 historical H4 forecast closes matched their corresponding hourly closes. Both archives originate from Yahoo.

The second check uses all eligible weekday dates, regardless of whether the core produced a directional forecast. Group hourly observations by local trading date. Compare each reconstructed field with the original D1 field for that date. Scale absolute differences by the original 14-bar ATR for audit consistency. The provider ATR is itself subject to the D1 issue.

| Session | Complete / scheduled | Paired with provider | Median close difference in ATR | Provider close vs rebuilt open |
|---|---:|---:|---:|---:|
| UTC midnight | 2,410 / 3,024 | 2,317 | 0.333 | 0.008 |
| London midnight | 2,417 / 3,024 | 2,324 | 0.332 | 0.030 |
| New York 17:00 | 2,424 / 3,024 | 2,344 | 0.324 | 0.076 |

On 2,253 of 2,317 matched UTC days the provider close was nearer the reconstructed open. Median absolute UTC errors for open, high and low were 0.013, 0.018 and 0.053 ATR. The pattern is consistent with an opening-time reference in the daily close field. The exact upstream cause remains unverified.

## Session handling

For London and UTC the trading date spans midnight to the next midnight. New York sessions end at 17:00 on the labelled date. Each boundary is localized separately with the regional daylight-saving rules. Hours ending after the start up to and including the end contribute to the candle. Duplicate, off-grid, invalid and non-finite observations invalidate their hour. Incomplete dates have no OHLC values. No price is carried forward.

The strict calendar expects entire weekday windows. It is a completeness test, not an exchange holiday schedule. Only 14 of 616 UTC Fridays and 21 of 616 London Fridays were complete. None of the 588 New York Mondays had a full Sunday-to-Monday session. A short market day and a provider outage can both fail this test. The next data requirement is an independent intraday archive with verified opening, closing and holiday conventions. Confirm session completeness on both sides of weekends and DST changes before considering a new forecast version.

For an independent intraday comparison, use [ECB indicative rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.ok.html) and calculate each pair as quote units per EUR divided by base units per EUR. The check uses the 14:00–15:00 Europe/Berlin hourly range around the reference procedure. Across 109 reference dates, 2,915 of 3,052 indicative values fell within that range. The displayed distance is zero inside the range and the relative distance to the nearest edge in basis points otherwise. These are indicative checks. They cannot verify the session closing quote. An independent Dukascopy hourly sample could not be retrieved during this run.

## Strategy diagnostics

Select H4 or D1 and a candidate. Instrument, currency, regime and month tables report closed gross R and leave-one-group-out means. Both currency legs count in currency slices. Three-month windows overlap and use UTC issue months. These groupings are descriptive and can share exposures.

The same-target control replays each original shortlist decision with identical direction, instrument, issue, frozen ATR, target distance, stop and time boundary. The audit requires exact state and gross outcome agreement with every original shortlist row before publication. The control uses immediate entry. Waiting receives zero only on confirmed expiry. Otherwise both sides must close. This comparison differs from the original independent test, whose immediate method always targets 2 ATR. Open, unresolved and missing observations stay separate.

| Group | Comparable calls | Wait R per call | Immediate R per call | Stops avoided | Targets missed |
|---|---:|---:|---:|---:|---:|
| H4 crosses | 6,801 | +0.039 | −0.072 | 2,411 | 2,198 |
| H4 USD | 1,915 | +0.025 | +0.104 | 771 | 643 |
| D1 crosses, provisional | 204 | −0.047 | −0.005 | 27 | 56 |

The control may resolve before the entry window expires. Counts alone ignore payoff asymmetry. These overlapping gross simulations cannot establish profitability, causation or independent strategy acceptance.

## Operations

Run from fx_research with the Milestone 8 archive available.

```powershell
.venv/Scripts/python.exe -m src.integrity --ecb
```

The ECB option downloads the fixed sample from the [ECB Data API](https://data-api.ecb.europa.eu/service/data/EXR/D.AUD+CAD+CHF+GBP+JPY+NZD+USD.EUR.SP00.A?startPeriod=2026-07-01&endPeriod=2026-11-30&format=csvdata) if absent. Omit the option for an offline build using any existing cache. The historical builder verifies frozen sources, prices and validation checkpoint digests and publishes a new audit.json only after the run succeeds. Historical detail is stored under runtime/integrity by run ID. No holdout is opened for new validation.

The hourly lab process derives versioned research Parquet files under runtime/integrity/shadow from the available H1 cache. shadow.json records source, coverage and last available boundary. The source watermark can lag the current clock. Identical sessions reuse the same file. A changed history creates a new file. Inspect runtime/lab.log for refresh failures. Keep audit and source files with the original runtime archive.

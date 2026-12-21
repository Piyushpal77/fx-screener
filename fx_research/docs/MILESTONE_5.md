# Milestone 5 · Prediction lab

Open [Prediction lab](http://127.0.0.1:8765/?view=lab). The Command centre still shows the original six-bar momentum reference. The new tab switches between completed H4 and D1 cycles and displays the two experimental rankings. No order placement, allocation or position sizing is involved.

## Data and timing

Each experiment references an existing Release 1 forecast. Its cycle holds the price snapshot filenames. The combination of forecast ID and engine version is unique. New outcomes attach to that original forecast, so comparisons use exactly the same reference close and subsequent observations. The experimental tables are additive and the Release 1 records are preserved.

First launch reads the last archived price inputs for each horizon and labels the result a snapshot. A forecast computed more than 15 minutes after a scheduled close is ineligible for the prospective comparison. Recovery may reconstruct price signals but never makes a historical macro forecast. Missed and incomplete inputs retain an explanation. A new rule requires a new engine ID before further collection.

## Core model · core-1

All parameters are hypotheses. The score is a directional index on a scale of −1 to +1. It is not a probability. The reference uses arithmetic ATR over 14 bars.

- Trend measures the difference between the 8-bar exponential mean and 20-bar simple mean in ATR units. Impulse measures the three-bar change in ATR units. Both use a hyperbolic tangent to bound outliers.
- Structure expresses the close within the previous 20-bar range, clipped to the extremes.
- Breadth averages the signed direction of three-bar returns across the currency baskets. Acceleration measures the proportion strengthening versus weakening from the previous three-bar interval. Each leg is oriented relative to the forecast pair. The pair itself is excluded. For USD/INR, only the USD basket exists. All required peer prices must exist at the same three endpoints. A missing input suspends that forecast.
- Regimes use prior range breaks, extension beyond 2.5 ATR, ATR compression below 75% of its 40-bar mean and 14-bar directional efficiency. Efficiency above 0.45 indicates trend and below 0.20 indicates range. The remainder is transitional.
- Normally, the score averages the five factors. Breakouts give an extra vote to structure. A range uses the mean of breadth, acceleration, negative structure and negative short-term extension. The last term uses the distance from the 5-bar exponential mean in ATR units, bounded by the hyperbolic tangent.
- Strength is the absolute score. Below 0.10 the call is flat. Exhaustion rises from zero at 0.75 ATR from the 20-bar mean to one at 3.25 ATR. Readiness discounts exhaustion and extension in the predicted direction. Confidence remains uncalibrated.
- Rank each engine separately by strength. Fixed selections take the top 3, 5 and 10 directional calls. Qualification requires strength of at least 0.35, readiness of at least 0.50 and exhaustion no higher than 0.50. Hybrid takes up to five qualifying calls. Timeframe alignment has no weight.

## Price path estimates

Find up to 40 non-overlapping historical windows for the same instrument and horizon, using squared distance on the five factors and a penalty of one for a different regime. Each complete window ends before both the forecast and the 1 July 2026 holdout boundary. With fewer than 12 windows or a flat call, withhold estimates. Window length is 30 completed H4 observations or 20 daily observations. These are experimental samples and can remain correlated.

Report the median maximum favourable movement in ATR and price units, the median signed finish, and median time among paths reaching 0.25, 0.50, 1, 1.50 and 2 ATR. When the prior 20-bar extreme is still ahead, also show the time to cover that distance in ATR. A price touch does not establish a confirmed closing breakout.

The four bracket tables count which level was touched first from the reference close, with a one-ATR adverse barrier. Same-bar ties remain unknown and paths reaching neither level are open at the observation limit. These are finite-window descriptions of comparable price paths. The separate entry simulation and unrestricted-duration trade research belong to Milestone 6.

## USD experiment · usd-macro-1

Commit the core result first. The macro experiment runs only on new prospective USD forecasts. It uses the latest observations received by the scheduled cutoff, including their original receipt times. Later revisions never change the record. DFF and DGS10 must share a period and be at most eight days old. UNRATE and CPIAUCSL must be at most 75 days old. Missing or stale data suppress the experiment.

The initial overlay uses the ten-year Treasury yield less the effective federal funds rate. Once distinct periods accumulate, it also uses changes in those rates, monthly CPI percentage change and monthly unemployment change. Terms use bounded transforms with scales of 1, 0.15, 0.25, 0.30 and −0.20 respectively. The mean is oriented toward the USD side of the pair. The experimental score is 80% core and 20% overlay. These weights are unvalidated research assumptions. No non-US economic input is inferred. Historical analogues remain price-only.

## Interpreting evidence

The Benchmarks tab includes the historical development score for the core alongside the original eight benchmarks. Run `.venv/Scripts/python.exe -m src.research` to refresh it. Macro forecasts are excluded. The Prediction lab reports prospective results separately for both engines and on their shared subset at each checkpoint. With a filter, both engines must meet that selection for matched results. Flat calls contribute zero signed change and are excluded from directional accuracy. Gross results omit costs. No comparison establishes readiness for trading.

Run the automated checks in the project README. Before changing the implementation, preserve the ledger and its referenced Parquet files. Tests use isolated fixtures and include a release arriving after cutoff, missing and stale series, opposite USD orientation, selection membership, restart duplication, failure isolation, same-candle ambiguity, and causal feature generation.

# Milestone 16 · Confidence selection

[Open Confidence](http://127.0.0.1:8765/?view=lab&model=confidence) under Prediction Lab. The study tracks six-bar H4 mean reversion in compression and exhaustion risk, plus 30-bar moving averages across regimes. It preserves M15 forecasts and rankings.

## Design

Six consecutive 360-bar periods use M15 common inputs and horizon-spaced reference closes. The first two periods initialize the models. Each subsequent period uses only preceding periods. The final two periods were previously inspected when choosing these hypotheses. Treat the walk-forward results as development evidence. Currency groups overlap because each pair belongs to both constituents. The aggregate counts each pair once.

For each setup, average correctness across pairs at each H4 reference close. Average those close-level results with 16 prior closes at 50%. Shrink each currency's close-level accuracy toward this setup estimate using 12 additional closes. Average the two currency scores. Retain scores of at least 55% with at least six prior closes per currency. These provisional settings are fixed for forward evaluation. The score is experimental. Brier error averages squared differences from the binary hit outcome on all scored calls. A constant 50% score yields 0.25.

## Walk-forward results

| Setup | Calls | Accuracy | Momentum | Retained | Retained accuracy | Gross ATR all → filtered | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| Compression | 262 | 52.3% | 48.1% | 88 | 56.8% | −0.146 → −0.019 | 0.259 |
| Exhaustion risk | 202 | 60.4% | 39.1% | 61 | 62.3% | +0.058 → −0.025 | 0.245 |
| Moving average | 1,090 | 50.0% | 55.0% | 0 | — | +0.120 → 0 | 0.253 |

Gross movement measures the next close through the forecast horizon before costs, divided by original ATR. Skipped calls contribute zero. Direction uses the forecast reference close. The 30-bar calls span only 44 distinct reference closes.

| Currency | Compression | Exhaustion risk | Moving average |
|---|---:|---:|---:|
| EUR | 48.6% | 60.5% | 51.6% |
| GBP | 59.0% | 59.1% | 51.4% |
| AUD | 61.4% | 73.3% | 49.3% |
| NZD | 46.3% | 54.7% | 50.0% |
| USD | 53.3% | 48.9% | 51.9% |
| CAD | 46.9% | 61.9% | 45.7% |
| CHF | 56.1% | 69.2% | 49.3% |
| JPY | 48.5% | 68.9% | 50.7% |

Exhaustion mean reversion exceeded 50% in all four evaluation periods. The compression results varied from about 42% to 65%. Moving averages ranged from 41% to 61%. No filter is promoted. Monitor gross movement alongside accuracy and selection coverage.

## Currency concentration check

Removing every pair involving one currency at a time from the four test periods left exhaustion accuracy between 56.7% and 69.6%. Removing AUD or JPY produced the low end. Removing USD produced the high end. Gross movement fell to −0.007 ATR per call without AUD, so the positive aggregate movement is sensitive to composition. Compression accuracy ranged from 50.2% to 54.7% and gross movement stayed negative in all eight exclusions. Moving-average accuracy ranged from 49.4% to 51.4%. These are unfiltered results on the existing observations, with no retraining.

## Operations

Preserve runtime/confidence and runtime/regime_lab. The history export and registration commands for a fresh study are `.venv/Scripts/python.exe -m src.confidence_history` and `.venv/Scripts/python.exe -m src.confidence`. Keep the original study intact and use a separate version and directory for revisions. The worker reads M15 batches after registration, freezes decisions within 15 minutes of the close and copies matched outcomes from the read-only M15 study. Late and preview batches are snapshots. Code changes stop new scoring until a new protocol is established.

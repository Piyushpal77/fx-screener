# Milestone 21 · Setup quality

[Open Setup quality](http://127.0.0.1:8765/?view=lab&model=quality). M20 signals are retained. Separate regularized logistic models for each setup and horizon use prior pullback depth, confirming move, distance to the moving average, trend efficiency, distance to the frozen boundary and position within the signal candle. The first two 360-bar periods initialize the models. The next four are each scored using only prior periods. Overlapping paths and prior inspection make this development evidence.

Resumption success means finishing in the forecast direction. Pressure and breakout success require all final three closes beyond the original 20-bar boundary. Held stays beyond it from first crossing. Recovered returns inside then sustains. Failed ends back inside or on the boundary. Unconfirmed ends outside without the required three closes. No cross means pressure never converted. Movement from the signal and gross returns from the next close are separate measures.

| Breakout horizon | Calls retained | Sustained overall | Sustained retained | Failure overall → retained | Gross ATR overall → filtered |
|---|---:|---:|---:|---:|---:|
| 6 | 535 / 2,688 | 52.6% | 69.0% | 37.2% → 22.2% | −0.049 → −0.019 |
| 12 | 403 / 2,617 | 49.9% | 70.5% | 42.6% → 23.3% | −0.062 → +0.024 |
| 30 | 127 / 2,374 | 53.1% | 72.4% | 42.7% → 22.8% | +0.186 → +0.029 |

The 60% score screen counts skipped signals as zero in filtered returns. Only 50.4% of retained 12-bar breakouts finished farther in the forecast direction than the signal close. All returns exclude costs.

The same screen retained only 19, 1 and 2 resumption calls respectively. A second exploratory test used the prior training score distribution's 80th percentile after seeing the sparse results. Accuracy was 50.0% on 152, 44.6% on 112 and 51.6% on 91. No reliable high-probability pullback rule emerged.

Preserve runtime/setup_quality. The worker scores completed H4 cycles with the frozen models and records prospective outcomes separately. Manual initialization via `.venv/Scripts/python.exe -m src.quality` creates a snapshot. Earlier development runs in runtime/quality and runtime/quality_v2 are excluded. No existing ranking or validation rule changed.

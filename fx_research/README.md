# FX Research · Release 1 through Milestone 40

[Operational resilience](http://127.0.0.1:8765/?view=diagnostics&daily=1) adds Dukascopy HTTPS rate-limit backoff, launcher lifecycle cleanup and frozen-digest verification. See [operations and release checks](docs/MILESTONE_40.md).

[Ranked blotter and active lifecycle](http://127.0.0.1:8765/) surfaces cross-pair prospective windows, ranked M11 calls, CSV/JSON exports and direct workspace navigation. See [blotter, exports and navigation](docs/MILESTONE_39.md).

[Forecast coverage](http://127.0.0.1:8765/) diagnoses original, recovered and unavailable windows against the 21-bar H4 calendar. See [calendar audit](docs/MILESTONE_38.md).

[M11 horizon comparison](http://127.0.0.1:8765/) classifies 6, 12 and 30 bar original M11 calls into aligned, conflicting and single-horizon setups. See [classification rules](docs/MILESTONE_37.md).

[Currency breakdown](http://127.0.0.1:8765/) measures base and quote currency concentration across ranked M11 calls. See [exposure counts](docs/MILESTONE_36.md).

[Forecast lifecycle](http://127.0.0.1:8765/) tracks prospective confirmation, scheduled entry, open windows, price gaps and settlement. See [state definitions](docs/MILESTONE_35.md).

[H4 capture audit](http://127.0.0.1:8765/) reconciles baseline capture, forecast issuance and ranking deadlines across three SQLite ledgers. See [deadline rules](docs/MILESTONE_34.md).

[Pair forecast history](http://127.0.0.1:8765/) separates pair-level prospective outcomes from the four historical replay periods. See [accounting and endpoints](docs/MILESTONE_33.md).

[FX command centre](http://127.0.0.1:8765/) provides archived H4 charts, multi-engine watchlists and isolated calendar reconstructions. See [design and reconciliation](docs/MILESTONE_32.md).

[Forecast dashboard](http://127.0.0.1:8765/?view=lab&model=unified) ranks M11 research calls and monitors prospective results. See [ranking and operational checks](docs/MILESTONE_31.md).

[Unified forecast dashboard](http://127.0.0.1:8765/?view=lab&model=unified) compares historical results and separately recorded prospective evidence. See [methods and results](docs/MILESTONE_30.md).

[Delayed entry](http://127.0.0.1:8765/?view=lab&model=moves) compares M11 and exhaustion entries after modeled costs. See [methods and results](docs/MILESTONE_29.md).

[Currency direction](http://127.0.0.1:8765/?view=lab&model=legs) tests currency effects, exhaustion reversals and confirmation from other pairs. See [methods and results](docs/MILESTONE_28.md).

[Forecast reliability](http://127.0.0.1:8765/?view=lab&model=audit) compares M11 and M13 failure modes and experimental entry filters. See [methods and results](docs/MILESTONE_27.md).

[Cross-engine comparison](http://127.0.0.1:8765/?view=lab&model=cross) evaluates selection, consensus and abstention under modeled costs. See [methods and results](docs/MILESTONE_26.md).

[Trend duration](http://127.0.0.1:8765/?view=lab&model=duration) evaluates pre-entry persistence, conditional exits and six-bar screening. See [methods and results](docs/MILESTONE_25.md).

[Profit capture](http://127.0.0.1:8765/?view=lab&model=capture) compares seven breakout exits. See [methods and results](docs/MILESTONE_24.md).

[Follow-through](http://127.0.0.1:8765/?view=lab&model=followthrough) compares breakout profitability, remaining movement and currency limits. See [methods and results](docs/MILESTONE_23.md).

[Breakout entries](http://127.0.0.1:8765/?view=lab&model=retest) compares immediate and retest entries. See [methods and results](docs/MILESTONE_22.md).

[Setup quality](http://127.0.0.1:8765/?view=lab&model=quality) evaluates pullbacks and breakout persistence. See [methods and results](docs/MILESTONE_21.md).

[Trend continuation and breakouts](http://127.0.0.1:8765/?view=lab&model=continuation) compares pullback resumptions, range pressure and confirmed breakouts. See [methods and results](docs/MILESTONE_20.md).

[Reversal persistence](http://127.0.0.1:8765/?view=lab&model=persistence) measures sustained reversals, temporary pullbacks and continuation. See [definitions and results](docs/MILESTONE_19.md).

[Adaptive exits](http://127.0.0.1:8765/?view=lab&model=exits) evaluates targets, stops and holding times. See [methods and results](docs/MILESTONE_18.md).

[Exhaustion reversals](http://127.0.0.1:8765/?view=lab&model=reversal) compares entry timing, attainable moves and simulated outcomes. See [methods and results](docs/MILESTONE_17.md).

[Forecast confidence](http://127.0.0.1:8765/?view=lab&model=confidence) compares mean reversion and moving averages across currencies and periods. See [selection rules and results](docs/MILESTONE_16.md).

[Regime lab](http://127.0.0.1:8765/?view=lab&model=regimes) compares engines by market condition and tracks forecasts from fixed earlier choices. See [selection rules and replay results](docs/MILESTONE_15.md).

[Rotation](http://127.0.0.1:8765/?view=lab&model=rotation) shows currency leadership, regime transitions and emerging moves. See [methods and replay results](docs/MILESTONE_14.md).

[Opportunities](http://127.0.0.1:8765/?view=lab&model=opportunities) compares pre-entry selection and 30-bar direction forecasts. See [methods and replay results](docs/MILESTONE_13.md).

[Forward study](http://127.0.0.1:8765/?view=lab&model=trial) tracks the 12-bar entry comparison and medium-term direction filter. See [registration and results](docs/MILESTONE_12.md).

[Adaptive H4 forecasts](http://127.0.0.1:8765/?view=lab&model=adaptive) compares Milestones 10 and 11 on shared calls and tracks forward outcomes. See [model and replay results](docs/MILESTONE_11.md).

[H4 forecast paths](http://127.0.0.1:8765/?view=lab) compares direction, movement size and entry timing across three horizons. See [experiment design and replay results](docs/MILESTONE_10.md).

[Verified D1](http://127.0.0.1:8765/?view=diagnostics&daily=1) shows independent New York close candles, exclusions and a CSV export for 28 G8 pairs. [Verification rules, coverage and source limitations](docs/VERIFIED_D1.md) explain why this dataset remains research-only.

[Diagnostics](http://127.0.0.1:8765/?view=diagnostics) compares D1 prices with complete hourly reconstructions, checks intraday prices against ECB references and explores concentration and expired entries. **Daily results and cross-horizon alignment remain provisional.** See [Milestone 9 findings and operations](docs/MILESTONE_9.md).

[Validation](http://127.0.0.1:8765/?view=validation) compares frozen core entries with eight benchmarks and monitors post-registration outcomes. **The July–November 2026 holdout has been used.** Preserve runtime/validation alongside the ledger, lab and price archives. See [registration, results and limits](docs/MILESTONE_8.md).

Start with the [command centre](http://127.0.0.1:8765/) or open [Evidence](http://127.0.0.1:8765/?view=evidence) to inspect archived decisions, candles and outcomes. See the [workspace guide](docs/MILESTONE_7.md).

The [Entry & exit lab](http://127.0.0.1:8765/?view=trades) compares simulated gross outcomes independently of forecast checkpoints. After the initial market data import run `.venv/Scripts/python.exe -m src.lab_feed` then `.venv/Scripts/python.exe -m src.lab` to populate the historical workspace. See [Milestone 6 methods and limitations](docs/MILESTONE_6.md).

The [Prediction lab](http://127.0.0.1:8765/?view=lab) compares a multi-factor core with a separate prospective USD macro experiment. See [Milestone 5 rules and limitations](docs/MILESTONE_5.md) for factor definitions, coverage, timing and interpretation.

[Open the local terminal](http://127.0.0.1:8765/) after starting both processes. This is a research baseline with no order placement or position sizing. Both legacy screeners and their databases are independent.

## Windows setup

Run in the fx_research directory using PowerShell with uv, Python 3.14 and Node 24 available.

```powershell
uv sync --locked
npm.cmd --prefix web ci
npm.cmd --prefix web run build
.venv/Scripts/python.exe -m src.feed
.venv/Scripts/python.exe -m src.worker --cache
.venv/Scripts/python.exe -m src.research
.\scripts\start.ps1
```

The feed command bootstraps the maximum available daily history and requests two years of hourly history. Run full imports with the worker stopped. A startup snapshot is a reference view only. The worker runs independently of the browser. Run `./scripts/stop.ps1` to stop the two local processes before switching branches. Start them again after login with `./scripts/start.ps1`. The start command is safe to repeat while running. Check runtime/*.err.log for issues. This release needs local disk storage, outbound access to Yahoo Finance and FRED, and port 8765 free on loopback.

## What the terminal measures

- **Command centre** shows short and medium swing directions from six-bar price momentum. The displayed move is the six-bar change divided by the arithmetic mean of 14 true ranges. The G8 strip is the signed average of those moves over all seven crosses per currency. Missing crosses suppress the affected strip values. The independent currency benchmark uses percentage changes. Forecast alignment is descriptive.
- **Selection** ranks the absolute move, breaking ties by symbol. The experimental threshold requires at least one ATR of movement and agreement with the moving average. Hybrid keeps up to five qualifying instruments. These are reference rules, without calibrated probabilities or optimised thresholds.
- **Benchmarks** compares random direction (stable hash), 60-bar historical directional frequency, six-bar momentum, 5 versus 20 bar mean, six-bar currency basket differential, reversion toward the 20-bar mean, a close beyond the previous 20-bar range and a one-bar change greater than the preceding ATR. A flat call abstains. Gross change is the signed percentage change from the reference close, without fills, costs or compounding. The last column uses the same symbols and times for each comparison with momentum. Samples overlap. The development report excludes observations and outcomes from 1 July 2026 onwards. It does not certify a strategy.
- **Forward record** separates on-time, reconstructed and missed cycles. The startup snapshot is unscored. A new prospective run must finish within 15 minutes of the scheduled close. A late recovery can reconstruct price-only rules from the available historical bars. Those bars may reflect subsequent vendor revisions. Reconstructions never contribute to prospective accuracy. Economic observations are receipt-stamped separately. Only the latest reported observation of each of DFF, DGS10, CPIAUCSL and UNRATE is sampled, without backfilling earlier releases or feeding the core forecasts.
- **Data health** lists all 33 instruments, their usable depth and current eligibility. No futures, synthetic data or stale forecasts are substituted. Gold, silver, Brent and copper remain disabled until reliable spot OHLC feeds are verified.

## Time conventions and limits

H4 uses four distinct consecutive hourly Yahoo candles in UTC bins. Daily candles close at the next provider-local midnight (London for the current FX feeds). Weekday scheduling skips the incomplete final Friday H4 bin. A 90-second delay precedes the fetch. Health is evaluated against the expected cutoff. Weekday scheduling does not model every local holiday or the INR session. Unavailable candles can reduce coverage.

Baseline checkpoints count completed observations (H4 at 1, 3, 6, 12, 18, 30 bars and D1 at 1, 3, 5, 10, 15, 20 bars). These counts can span longer than nominal trading days across missing bars and short sessions. The terminal labels them as bars. No trade-level target, stop or simulated fill outcomes are claimed in this release.

## Operations and evidence

SQLite uses WAL and a single operational writer. The forecast payload includes each benchmark and selection membership. The cycle records the exact versioned Parquet paths. Keep the referenced files alongside the database. Checkpoints are separate inserts. The worker creates a dated SQLite backup on the first capture of a day. To create another backup with the worker stopped run `.venv/Scripts/python.exe -m src.worker --backup`. To restore, stop both processes, preserve the entire current runtime folder, and use a clean runtime directory with the backup copied as ledger.sqlite, the saved bars directory and the matching latest.json. Never reuse stale WAL or SHM files. Rebuild the study and restart. Keep backups of the whole runtime folder on separate storage.

Run `.venv/Scripts/python.exe -m src.research` independently. A low-priority process reads a fixed input manifest, writes one verified unit per pair and timeframe and publishes the summary only at the end. Rerunning with the same manifest resumes completed units. Another manifest starts a new study. Research does not write to the forecast ledger. Source data, experiments, logs and backups are Git-ignored. Monitor disk usage as immutable snapshots accumulate.

```powershell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/ruff.exe check src tests
node --test tests/currency.test.mjs tests/horizonComparison.test.mjs
.venv/Scripts/python.exe tests/browser_smoke.py
```

From the workspace root you can also launch or stop the local terminal with `.\run_research.bat` and `.\run_research.bat --stop`. Read-only CSV and JSON exports of current forecasts and prospective audit records are served at `/api/command/export?scope=forecasts&format=csv` and `/api/command/export?scope=prospective&format=csv`.

The browser test uses installed Chrome and a running terminal with EUR/USD candles. It checks chart pixels, horizon switching, selection and the 33 instrument rows. Unit tests use isolated data. Set FX_HOME to an isolated absolute directory when running a separate test instance.

[TradingView Lightweight Charts](https://www.tradingview.com/) provides chart rendering under Apache License 2.0. See the installed package LICENSE. Market prices come from Yahoo via yfinance. Macro observations come from FRED. Review data source terms before redistributing any data.

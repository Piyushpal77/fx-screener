# Milestone 40 · Operational resilience and release completion

Milestone 40 hardens background data collection, local process management and frozen-protocol verification across the FX Research terminal without altering any SHA-256 registered study source.

## HTTPS rate-limit resilience

- `src.duka` and `src.authenticate` retry transient HTTP `429` and `503` responses up to five attempts using bounded exponential backoff and numeric `Retry-After` headers, while failing immediately on permanent `403` and `404` responses. HTTPS collection limits worker concurrency to avoid provider bursts and never downgrades to unauthenticated HTTP.
- `src.daily_refresh` paces uncached HTTPS fetches sequentially and enforces a six-hour retry cooldown after a failed attempt on the same UTC date instead of locking out retries until midnight. Failed refreshes leave `runtime/independent/published.json` and the existing Verified D1 archive untouched.

## Process lifecycle, live capture timing and verification

- `src.worker` checks G8 candle availability (`feed_ready`) before locking a new H4 or D1 cycle so short Yahoo Finance publication lags retry on the next 30-second loop instead of inserting a premature `'missed'` or partial-basket snapshot at `+90s`. Once `consolidation.build` (`M30`) finishes, `forecast_monitor.refresh` (`M31`) runs immediately ahead of downstream experimental studies and daily backups to keep ranking storage well inside the 900-second deadline.
- `web/CaptureAudit.tsx` distinguishes historical offline reconstructions (`missed (worker was offline)`) from active failures and displays `Worker armed` when the live worker and monitor pass health checks.
- `scripts/start.ps1` and `scripts/stop.ps1` clean up stale `.pid` markers when saved processes are no longer active. From the repository root, `run_research.bat` starts both services and opens `http://127.0.0.1:8765/` (`run_research.bat --stop` stops them, and `run_research.bat --install-startup` / `--remove-startup` manages the Windows Startup shortcut via `scripts/startup.ps1`).
- `web/package.json` declares `"type": "module"` so Node 24 runs `node --test tests/currency.test.mjs tests/horizonComparison.test.mjs` without module reparsing warnings.
- `web/Evidence.tsx` normalizes missing `groups` lists on flat (`Momentum = 0`) baseline decisions so `Evidence` cycle comparisons render cleanly across zero-change H4/D1 candles without altering `src/rules.py`.
- Automated tests verify that all registered SHA-256 source digests (`validation`, `regime_lab`, `consolidation` and `forecast_monitor`) remain intact alongside the Python, Node, TypeScript and Chrome smoke suites.

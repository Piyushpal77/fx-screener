"""Read-only local terminal."""

import json
import sqlite3
import time
from pathlib import Path

import duckdb
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import evidence, integrity, lab_report
from .advanced import CORE, MACRO
from .experiments import report
from .feed import CCY, ROOT, SYMBOLS, manifest, read
from .ledger import latest, summary
from .rules import NAMES, STEPS, VERSION

app = FastAPI(docs_url=None, redoc_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


def cached(name, default):
    path = ROOT / name
    return json.loads(path.read_text()) if path.exists() else default


@app.get("/api/consolidation")
def consolidation():
    from .forecast_monitor import status

    data = cached("consolidation/latest.json", {})
    data["operations"] = status(
        data,
        cached("forecast_monitor/latest.json", {}),
        cached("heartbeat.json", {}),
        int(time.time()),
    )
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/command")
def command_centre():
    from . import blotter, capture_audit
    from .command_centre import combine

    data = combine(consolidation(), cached("command_centre/latest.json", {}))
    try:
        data["capture"] = capture_audit.read(int(time.time()))
    except sqlite3.Error, OSError, ValueError, KeyError, TypeError:
        data["capture"] = None
    try:
        data["active"] = blotter.active_lifecycle(data)
    except (
        sqlite3.Error,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        duckdb.Error,
    ):
        data["active"] = None
    return data


@app.get("/api/command/export")
def command_export(scope: str = "forecasts", format: str = "csv", n: int | None = None):
    from . import blotter
    from .command_centre import combine

    if (
        scope not in ("forecasts", "prospective")
        or format not in ("csv", "json")
        or (n is not None and n not in blotter.audit.STEPS)
    ):
        raise HTTPException(400, "Invalid export query")
    data = combine(consolidation(), cached("command_centre/latest.json", {}))
    if not data.get("batch"):
        raise HTTPException(503, "Forecast archive unavailable")
    try:
        if scope == "forecasts":
            rows = blotter.forecast_rows(data, n)
            columns = blotter.FORECAST_COLUMNS
        else:
            rows = blotter.prospective_rows(data, n)
            columns = blotter.PROSPECTIVE_COLUMNS
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "Export unavailable") from exc
    if format == "json":
        return {"cutoff": data["batch"]["cutoff"], "scope": scope, "rows": rows}
    suffix = f"-{n}h4" if n is not None else ""
    filename = f"fx-research-{scope}{suffix}.csv"
    return Response(
        content=blotter.to_csv(rows, columns),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/command/{symbol}/{n}")
def pair_history(symbol: str, n: int):
    from . import pair_history as history

    data = cached("consolidation/latest.json", {})
    if not data.get("batch"):
        raise HTTPException(503, "Forecast archive unavailable")
    if symbol not in data["pairs"] or n not in history.audit.STEPS:
        raise HTTPException(404, "Unknown pair or horizon")

    def load_closes():
        try:
            candles = chart(symbol, "H4", data["batch"]["cutoff"])
        except duckdb.Error, OSError, ValueError, sqlite3.Error:
            return {}
        return {c["time"]: c["close"] for c in candles}

    try:
        return history.read(data, symbol, n, load_closes)
    except (sqlite3.Error, OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, "Pair history unavailable") from exc


@app.get("/api/move-lab")
def move_lab():
    data = cached("move_lab/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/legs")
def currency_directions():
    data = cached("leg_model/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/edge-audit")
def edge_audit():
    data = cached("edge_audit/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/cross")
def cross_engine():
    data = cached("cross_engine/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/duration")
def trend_duration():
    data = cached("trend_duration_v2/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/capture")
def capture():
    data = cached("capture/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/followthrough")
def followthrough():
    data = cached("followthrough_v2/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/retest")
def retest():
    data = cached("breakout_entries/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/quality")
def quality():
    data = cached("setup_quality/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/continuation")
def continuation():
    data = cached("continuation/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/persistence")
def persistence():
    data = cached("persistence_v2/latest.json", {})
    data["stale"] = data.get("batch", {}).get("cutoff") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/exits")
def exits():
    data = cached("exits/latest.json", {})
    data["stale"] = data.get("batch", {}).get("t") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/reversal")
def reversal():
    data = cached("reversal/latest.json", {})
    data["stale"] = data.get("batch", {}).get("t") != latest(
        "H4", int(time.time()) - 90
    )
    return data


@app.get("/api/confidence")
def confidence():
    frozen = cached("confidence/frozen.json", {})
    current = cached("confidence/latest.json", {})
    return {
        **current,
        **{
            k: frozen[k]
            for k in ("periods", "test", "registered", "threshold", "minCloses")
            if k in frozen
        },
        "stale": current.get("batch", {}).get("cutoff")
        != latest("H4", int(time.time()) - 90),
    }


@app.get("/api/regime-lab")
def regime_lab():
    frozen = cached("regime_lab/frozen.json", {})
    current = cached("regime_lab/latest.json", {})
    return {
        **current,
        **{
            k: frozen[k]
            for k in ("earlier", "recent", "choices", "registered", "asof")
            if k in frozen
        },
        "stale": current.get("batch", {}).get("cutoff")
        != latest("H4", int(time.time()) - 90),
    }


@app.get("/api/rotation")
def rotation():
    batch = cached("rotation/latest.json", {})
    replay = cached("rotation/replay.json", {})
    return {
        "batch": batch,
        "stale": batch.get("cutoff") != latest("H4", int(time.time()) - 90),
        "replay": replay if replay.get("engine") == batch.get("engine") else {},
        "forward": cached("rotation/forward.json", {}),
    }


@app.get("/api/opportunities")
def opportunities():
    batch = cached("opportunities/latest.json", {})
    replay = cached("opportunities/replay.json", {})
    return {
        "batch": batch,
        "stale": batch.get("cutoff") != latest("H4", int(time.time()) - 90),
        "replay": replay if replay.get("engine") == batch.get("engine") else {},
        "forward": cached("opportunities/forward.json", {}),
    }


@app.get("/api/trial12")
def trial12():
    report = cached("trial12/report.json", {})
    return {
        "report": report,
        "development": cached("trial12/development.json", {}),
        "stale": report.get("asof") != latest("H4", int(time.time()) - 90),
    }


@app.get("/api/horizons")
def horizons(adaptive: bool = False):
    folder = "adaptive" if adaptive else "horizons"
    batch = cached(folder + "/latest.json", {})
    replay = cached(folder + "/replay.json", {})
    return {
        "batch": batch,
        "stale": batch.get("cutoff") != latest("H4", int(time.time()) - 90),
        "replay": replay if replay.get("engine") == batch.get("engine") else {},
        "forward": cached(folder + "/forward.json", {}),
    }


@app.get("/api/health")
def health():
    return {"version": VERSION, "ready": (ROOT / "ledger.sqlite").exists()}


@app.get("/api/terminal")
def terminal(method: str = "Momentum", group: str = "All instruments"):
    if method not in NAMES:
        raise HTTPException(400)
    if not health()["ready"]:
        raise HTTPException(503, "Waiting for initial capture")
    db = sqlite3.connect((ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("BEGIN")
    try:
        log = manifest()
        frames = {}
        for f in STEPS:
            due = latest(f, int(time.time()) - 90)
            cycles = db.execute(
                "select * from cycles where frame=? and version=? order by cutoff desc limit 2",
                (f, VERSION),
            ).fetchall()
            current = dict(cycles[0]) if cycles else {}
            vals = {}
            previous = {}
            for cycle in reversed(cycles):
                if (
                    cycle["cutoff"] != due
                    and db.execute(
                        "SELECT 1 FROM sqlite_master WHERE name='experiments'"
                    ).fetchone()
                ):
                    for prior in db.execute(
                        """SELECT f.symbol,e.engine,e.payload FROM experiments e
                            JOIN forecasts f ON e.forecast=f.id WHERE f.frame=? AND f.version=?
                            AND f.cutoff=? AND e.payload IS NOT NULL AND e.engine IN (?,?)""",
                        (f, VERSION, cycle["cutoff"], CORE, MACRO),
                    ):
                        item = json.loads(prior["payload"])
                        previous.setdefault(prior["symbol"], {})[
                            "core" if prior["engine"] == CORE else "macro"
                        ] = {
                            "direction": item["direction"],
                            "groups": item["groups"],
                            "rank": item["rank"],
                        }
                for r in db.execute(
                    "select * from forecasts where cutoff=? and frame=? and version=?",
                    (cycle["cutoff"], f, VERSION),
                ):
                    payload = json.loads(r["payload"])
                    if cycle["cutoff"] != due:
                        previous.setdefault(r["symbol"], {})["baseline"] = {
                            "direction": payload["Momentum"],
                            "groups": payload.get("groups", []),
                            "rank": payload.get("rank"),
                        }
                    payload["previous"] = vals.get(r["symbol"], {}).get("Momentum")
                    payload["kind"] = r["kind"]
                    payload["time"] = r["cutoff"]
                    vals[r["symbol"]] = payload
            rows = {}
            for s, symbol in SYMBOLS.items():
                m = log.get(s + "." + f, {})
                value = vals.get(s, {})
                error = m.get("error") or (
                    "" if value.get("time") == due else "Missing or stale candle"
                )
                rows[s] = {
                    "source": symbol if symbol and s + "=X" == symbol else None,
                    "count": m.get("count", 0),
                    "last": m.get("last"),
                    "first": m.get("first"),
                    "file": m.get("file"),
                    "error": error,
                    "data": None if error else value,
                }
            strength = {}
            for c in CCY:
                parts = [
                    (1 if s.startswith(c) else -1) * x["data"]["momentum"]
                    for s, x in rows.items()
                    if x["data"] and c in s and "INR" not in s
                ]
                if len(parts) == 7:
                    strength[c] = sum(parts) / 7
            frames[f] = {
                "previous": previous,
                "prior": cycles[1]["cutoff"]
                if len(cycles) > 1 and current.get("cutoff") == due
                else None,
                "rows": rows,
                "cutoff": due,
                "kind": current.get("kind") if current.get("cutoff") == due else None,
                "issued": current.get("issued")
                if current.get("cutoff") == due
                else None,
                "strength": strength,
                "engines": report(db, f, due, group),
            }
        cycles = [
            dict(x)
            for x in db.execute(
                "select frame,cutoff,issued,kind,(select count(*) from forecasts f where f.frame=c.frame and f.cutoff=c.cutoff and f.version=c.version) n from cycles c order by issued desc limit 80"
            )
        ]
        sources = []
        if db.execute(
            "select 1 from sqlite_master where name='source_checks'"
        ).fetchone():
            sources = [
                dict(x)
                for x in db.execute(
                    "select series,checked,error,(select max(received) from macro m where m.series=c.series) received from source_checks c"
                )
            ]
        return {
            "frames": frames,
            "cycles": cycles,
            "forward": summary(db, method, group),
            "sources": sources,
            "names": NAMES,
            "steps": STEPS,
            "study": cached("study.json", {}),
            "worker": cached("heartbeat.json", {}),
            "version": VERSION,
        }
    finally:
        db.close()


@app.get("/api/evidence/{symbol}/{frame}")
def inspect_records(
    symbol: str,
    frame: str,
    step: int = 1,
    engine: str = "baseline",
    before: int | None = None,
    local: bool = False,
):
    if (
        symbol not in SYMBOLS
        or frame not in STEPS
        or step not in STEPS[frame]
        or engine not in ("baseline", "core", "macro")
    ):
        raise HTTPException(400, "Invalid evidence query")
    if not health()["ready"]:
        raise HTTPException(503, "Waiting for ledger")
    db = sqlite3.connect((ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute("BEGIN")
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='experiments'"
        ).fetchone():
            raise HTTPException(503, "Waiting for engine schema")
        return {
            **evidence.archive(db, symbol, frame, before),
            "metrics": evidence.metrics(
                db, frame, step, engine, symbol if local else None
            ),
            "version": VERSION,
            "coreVersion": CORE,
            "macroVersion": MACRO,
        }
    finally:
        db.close()


@app.get("/api/chart/{s}/{frame}")
def chart(s: str, frame: str, cutoff: int | None = None):
    if s not in SYMBOLS or frame not in STEPS:
        raise HTTPException(404)
    if cutoff is None:
        info = manifest().get(s + "." + frame, {})
    else:
        source = sqlite3.connect(
            (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
        )
        try:
            record = source.execute(
                """SELECT c.snapshot,f.payload FROM cycles c
              JOIN forecasts f USING(frame,cutoff,version)
              WHERE f.symbol=? AND f.frame=? AND f.cutoff=? AND f.version=?""",
                (s, frame, cutoff, VERSION),
            ).fetchone()
        finally:
            source.close()
        if not record:
            return []
        path = (ROOT / json.loads(record[0]).get(s, "")).resolve()
        if (
            not path.is_relative_to((ROOT / "bars").resolve())
            or path.suffix != ".parquet"
            or not path.is_file()
        ):
            return []
        info = {"file": str(path)}
    if not info.get("file"):
        return []
    with duckdb.connect(config={"threads": 1}) as db:
        data = read(db, info)
        if cutoff is not None:
            data = data.loc[: pd.Timestamp(cutoff, unit="s", tz="UTC")]
            if (
                data.empty
                or data.index[-1].timestamp() != cutoff
                or data.Close.iloc[-1] != json.loads(record[1])["close"]
            ):
                return []
        data = data.tail(180)
    return [
        {"time": int(t.timestamp()), "open": o, "high": h, "low": l, "close": c}
        for t, o, h, l, c in data.itertuples()
    ]


@app.get("/api/independent")
def independent_report():
    report = cached("independent/published.json", None)
    if not report:
        return {"state": "Pending"}
    return {
        "refresh": cached("independent/refresh.json", {}),
        **{k: v for k, v in report.items() if k != "hashes"},
    }


def daily_file(name, version):
    from .validation import hash_file

    report = cached("independent/published.json", {})
    if name not in report.get("hashes", {}):
        raise HTTPException(404)
    if version and version != report["folder"]:
        raise HTTPException(409, "Dataset updated")
    root = (ROOT / "independent" / "runs").resolve()
    path = (root / report["folder"] / name).resolve()
    if (
        not path.is_relative_to(root)
        or not path.is_file()
        or hash_file(path) != report["hashes"][name]
    ):
        raise HTTPException(409, "Dataset integrity check failed")
    return path


@app.get("/api/independent/export")
def export_daily(version: str = ""):
    return FileResponse(
        daily_file("verified-daily.csv", version),
        media_type="text/csv",
        filename="ny-bid-verified.csv",
    )


@app.get("/api/independent/{symbol}")
def sessions_by_symbol(symbol: str, version: str = ""):
    if symbol not in integrity.PAIRS[:-1]:
        raise HTTPException(404)
    path = daily_file(symbol + ".audit.parquet", version)
    with duckdb.connect(config={"threads": 1}) as db:
        res = db.execute(
            """select strftime(day,'%Y-%m-%d') as session_date, epoch(ts) as time,
        status,hours,overlap,close_bp,median_bp,max_bp,ohlc_bp,triangle_bp,ecb_bp,paths,
        case when status='Verified' then Open end as open,
        case when status='Verified' then High end as high,
        case when status='Verified' then Low end as low,
        case when status='Verified' then Close end as close
        from read_parquet(?) order by day""",
            [str(path)],
        )
        keys = [field[0] for field in res.description]
        return [dict(zip(keys, row, strict=True)) for row in res.fetchall()]


@app.get("/api/integrity")
def integrity_report():
    report = cached("integrity/audit.json", None)
    if not report:
        return {"state": "Awaiting audit"}
    lock = cached("validation/freeze.json", {})
    if report["key"] != lock.get("key") or report["version"] != integrity.VERSION:
        raise HTTPException(409, "Audit version mismatch")
    return {**report, "shadow": cached("integrity/shadow.json", {})}


@app.get("/api/integrity/{symbol}")
def daily_records(symbol: str, session: str = "UTC"):
    report = integrity_report()
    if symbol not in report.get("rows", {}) or session not in integrity.SESSIONS:
        raise HTTPException(400, "Unknown instrument or session")
    base = (ROOT / "integrity").resolve()
    path = (base / report["folder"] / f"{symbol}-{session}.parquet").resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise HTTPException(404, "No audit records")
    with duckdb.connect(config={"threads": 1}) as db:
        res = db.execute(
            """select strftime(day,'%Y-%m-%d') as trading_day,epoch(start) as begins,
            epoch(ts) as ends,epoch(assigned) as assigned,hours,expected,complete,
            Open,High,Low,Close,providerOpen,providerHigh,providerLow,providerClose,atr
            from read_parquet(?) order by day desc""",
            [str(path)],
        )
        keys = [field[0] for field in res.description]
        return [dict(zip(keys, row, strict=True)) for row in res.fetchall()]


@app.get("/api/validation")
def validation_report():
    from .validation import verify

    lock = cached("validation/freeze.json", None)
    if not lock:
        return {"state": "Unregistered"}
    try:
        verify(lock)
    except ValueError:
        raise HTTPException(409, "Registration or source mismatch") from None
    result = cached("validation/latest.json", None)
    if not result:
        return {"state": "Registered", "key": lock["key"]}
    if lock["key"] != result["key"]:
        raise HTTPException(409, "Result mismatch")
    return {"state": "Published", **result}


@app.get("/api/lab")
def lab_index():
    return lab_report.index()


@app.get("/api/lab/{symbol}/{frame}")
def lab_results(
    symbol: str,
    frame: str,
    phase: str = "Development",
    policy: str = "All",
    target: float = 2,
    variant: int = 0,
    style: str = "ATR",
):
    if (
        symbol not in SYMBOLS
        or frame not in STEPS
        or policy not in ("Single", "All")
        or target not in lab_report.TARGETS
        or style not in lab_report.STYLES
        or not 0 <= variant < len(lab_report.VARIANTS)
    ):
        raise HTTPException(400, "Invalid research query")
    result = lab_report.report(symbol, frame, phase, policy, target, variant, style)
    if result is None:
        raise HTTPException(404, "No verified sample for this selection")
    return result


web = Path(__file__).resolve().parents[1] / "web" / "dist"
if web.exists():
    app.mount("/", StaticFiles(directory=web, html=True))

"""Read-only local terminal."""

import json
import sqlite3
import time
from pathlib import Path

import duckdb
from fastapi import FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles

from . import lab_report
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
            for cycle in reversed(cycles):
                for r in db.execute(
                    "select * from forecasts where cutoff=? and frame=? and version=?",
                    (cycle["cutoff"], f, VERSION),
                ):
                    payload = json.loads(r["payload"])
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
                "rows": rows,
                "cutoff": due,
                "kind": current.get("kind"),
                "issued": current.get("issued"),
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


@app.get("/api/chart/{s}/{frame}")
def chart(s: str, frame: str):
    if s not in SYMBOLS or frame not in STEPS:
        raise HTTPException(404)
    info = manifest().get(s + "." + frame, {})
    if not info.get("file"):
        return []
    with duckdb.connect(config={"threads": 1}) as db:
        data = read(db, info).tail(180)
    return [
        {"time": int(t.timestamp()), "open": o, "high": h, "low": l, "close": c}
        for t, o, h, l, c in data.itertuples()
    ]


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

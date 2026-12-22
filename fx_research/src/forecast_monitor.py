"""M31 monitor. M30 settles the original calls independently of ranking."""

import json
import math
import sqlite3
import time
from pathlib import Path

from .confidence import digest
from .consolidation import HOME as SOURCE
from .consolidation import STEPS
from .feed import ROOT, atomic
from .ledger import grid, latest

HOME = ROOT / "forecast_monitor"
WINDOW = 12
STALE = 180


def rank(batch, n):
    rows = []
    for r in batch["rows"]:
        if r["n"] != n or not r["directions"]["M11"]:
            continue
        a = r["calls"].get("M11", {})
        if (
            not all(
                isinstance(x, (float, int)) and math.isfinite(x)
                for x in (a.get("net"), r["cost"])
            )
            or r["cost"] < 0
        ):
            continue
        stress = a["net"] - r["cost"]
        rows.append(
            {
                "symbol": r["symbol"],
                "net": a["net"],
                "stress": stress,
                "cost": r["cost"],
                "win": a.get("win"),
                "peak": a.get("peak"),
                "side": r["directions"]["M11"],
                "reason": "Clears double cost"
                if stress > 0
                else "Cost sensitive"
                if a["net"] > 0
                else "Nonpositive net",
            }
        )
    return sorted(rows, key=lambda r: (-r["stress"], r["symbol"]))


def freeze(db, batch, now, registered, rankings):
    t = batch["cutoff"]
    if (
        batch["origin"] == "prospective"
        and registered < t <= batch["issued"] <= now <= t + 900
    ):
        with db:
            db.execute(
                "insert or ignore into rankings values(?,?,?)",
                (t, now, json.dumps(rankings, allow_nan=False)),
            )
    saved = db.execute("select payload from rankings where t=?", (t,)).fetchone()
    return (json.loads(saved[0]), True) if saved else (rankings, False)


def window(cycles):
    rows = [v for cycle in cycles for v in cycle]
    fills = [v for v in rows if v is not None]
    return {
        "cycles": len(cycles),
        "fills": len(fills),
        "dates": sum(any(v is not None for v in c) for c in cycles),
        "wins": sum(v["net"] > 0 for v in fills) / len(fills) if fills else None,
        **{
            k: sum(v[k] for v in fills) / len(rows) if rows else None
            for k in ("net", "stress")
        },
    }


def compare(cycles):
    recent = window(cycles[-WINDOW:])
    prior = window(cycles[-2 * WINDOW : -WINDOW])
    if recent["cycles"] < WINDOW or recent["dates"] < 4:
        flag = "Collecting"
    elif recent["net"] <= 0:
        flag = "Net loss" if recent["net"] < 0 else "Flat"
    elif recent["stress"] <= 0:
        flag = "Cost sensitive"
    elif (
        prior["cycles"] == WINDOW
        and prior["dates"] >= 4
        and recent["net"] < prior["net"]
    ):
        flag = "Slowing"
    else:
        flag = "Positive"
    return {"recent": recent, "prior": prior, "flag": flag, "total": len(cycles)}


def performance(source, db, cutoff):
    # Use only fully settled issued cohorts. Keep the ranked strategy on matched dates.
    locked = {
        t: json.loads(p)
        for t, p in db.execute("select t,payload from rankings where t<=?", (cutoff,))
    }
    settled = {
        (t, n, s): json.loads(p)
        for t, s, n, p in source.execute(
            "select t,s,n,payload from settled where t<=?", (cutoff,)
        )
    }
    groups = {
        str(n): {
            k: []
            for k in (
                ["M11", "Exhaustion + 3", "Momentum", "Rank 1", "Matched M11"]
                + ([] if n == 6 else ["M13 selected"])
            )
        }
        for n in STEPS
    }
    for t, raw in source.execute(
        "select t,payload from batches where t<=? order by t", (cutoff,)
    ):
        b = json.loads(raw)
        if b["origin"] != "prospective" or not t <= b["issued"] <= t + 900:
            continue
        for n in STEPS:
            symbols = [r["symbol"] for r in b["rows"] if r["n"] == n]
            if not symbols or any((t, n, s) not in settled for s in symbols):
                continue
            group = groups[str(n)]
            results = {s: settled[t, n, s] for s in symbols}
            for k in next(iter(results.values())):
                group[k].append([v[k] for v in results.values()])
            if t in locked:
                picks = locked[t][str(n)]
                winner = (
                    picks[0]["symbol"] if picks and picks[0]["stress"] > 0 else None
                )
                group["Rank 1"].append(
                    [v["M11"] if s == winner else None for s, v in results.items()]
                )
                group["Matched M11"].append([v["M11"] for v in results.values()])
    return {
        n: {k: compare(cycles) for k, cycles in by_engine.items()}
        for n, by_engine in groups.items()
    }


def refresh():
    HOME.mkdir(exist_ok=True, parents=True)
    now = int(time.time())
    data = json.loads((SOURCE / "latest.json").read_text())
    b = data["batch"]
    t = b["cutoff"]
    protocol = digest(Path(__file__))
    with sqlite3.connect(HOME / "monitor.sqlite") as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS plan(id INTEGER PRIMARY KEY, registered INTEGER, signature TEXT);
        CREATE TABLE IF NOT EXISTS rankings(t INTEGER PRIMARY KEY, issued INTEGER, payload TEXT);
        """)
        with db:
            db.execute("insert or ignore into plan values(1,?,?)", (now, protocol))
        registered, sig = db.execute(
            "select registered,signature from plan where id=1"
        ).fetchone()
        if sig != protocol:
            raise ValueError("Ranking protocol changed")
        rankings, recorded = freeze(
            db, b, now, registered, {str(n): rank(b, n) for n in STEPS}
        )
        with sqlite3.connect(
            (SOURCE / "audit.sqlite").as_uri() + "?mode=ro", uri=True
        ) as source:
            results = performance(source, db, t)
    atomic(
        HOME / "latest.json",
        {
            "checked": now,
            "registered": registered,
            "cutoff": t,
            "recorded": recorded,
            "rankings": rankings,
            "results": results,
            "window": WINDOW,
            "next": grid("H4", t, t + 7 * 86400)[0],
        },
    )


def status(data, monitor, heartbeat, now):
    batch = data.get("batch", {})
    t = batch.get("cutoff")
    alerts = []
    if not t or t != latest("H4", now - 90):
        alerts.append("Forecast batch out of date")
    if not 0 <= now - heartbeat.get("last", 0) <= STALE:
        alerts.append("Worker heartbeat overdue")
    if (
        not monitor
        or monitor.get("cutoff") != t
        or not 0 <= now - monitor.get("checked", 0) <= STALE
    ):
        alerts.append("Performance monitor out of date")
    if data.get("gaps"):
        alerts.append("Unresolved price paths")
    ready = not alerts
    if batch.get("origin") != "prospective" or not monitor.get("recorded"):
        alerts.append("Preview only")
    missing = len(data.get("pairs", [])) * len(STEPS) - len(batch.get("rows", []))
    if missing > 0:
        alerts.append(f"{missing} missing pair windows")
    return {
        "alerts": alerts,
        "healthy": ready,
        "current": ready
        and bool(monitor.get("recorded"))
        and batch.get("origin") == "prospective",
        "heartbeat": heartbeat.get("last"),
        "monitor": monitor if t and monitor.get("cutoff") == t else None,
    }

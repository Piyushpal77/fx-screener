"""Additive, versioned research records linked to the frozen Release 1 forecast IDs."""

import json
import logging
import sqlite3
import time

import pandas as pd

from .advanced import (
    CORE,
    MACRO,
    features,
    macro_inputs,
    overlay,
    predict,
    rank,
    unavailable_reason,
)
from .rules import VERSION


def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS experiments(
        forecast INTEGER NOT NULL REFERENCES forecasts(id),engine TEXT NOT NULL,
        issued INTEGER NOT NULL,origin TEXT NOT NULL,payload TEXT,reason TEXT NOT NULL,
        PRIMARY KEY(forecast,engine));
    CREATE INDEX IF NOT EXISTS experiment_keys ON experiments(engine,origin,forecast);
    """)


def encode(data):
    return json.dumps(data, allow_nan=False, separators=(",", ":"))


def save(db, records, engine, rows, issued, origin, reasons):
    rank(rows)
    with db:
        for s, base in records.items():
            payload = encode(rows[s]) if s in rows else None
            db.execute(
                "INSERT OR IGNORE INTO experiments VALUES(?,?,?,?,?,?)",
                (
                    base["id"],
                    engine,
                    issued,
                    origin,
                    payload,
                    "" if payload else reasons.get(s, "Incomplete price inputs"),
                ),
            )


def record(
    db, frame, bars, signals, cutoff, *, preview=False, clock=time.time, prepared=None
):
    init(db)
    records = {
        r["symbol"]: r
        for r in db.execute(
            """SELECT * FROM forecasts WHERE frame=? AND cutoff=? AND version=?""",
            (frame, cutoff, VERSION),
        )
    }
    if not records:
        return
    first = next(iter(records.values()))
    t = pd.Timestamp(cutoff, unit="s", tz="UTC")
    stored = db.execute(
        "SELECT origin FROM experiments WHERE forecast=? AND engine=?",
        (first["id"], CORE),
    ).fetchone()
    if (
        stored
        and db.execute(
            "SELECT 1 FROM experiments WHERE forecast=? AND engine=?",
            (first["id"], MACRO),
        ).fetchone()
    ):
        return
    core = {}
    cache = {} if prepared is None else prepared
    if stored:
        origin = stored["origin"]
        core = {
            x["symbol"]: json.loads(x["payload"])
            for x in db.execute(
                """SELECT symbol,e.payload FROM experiments e JOIN forecasts f ON e.forecast=f.id
            WHERE f.frame=? AND f.cutoff=? AND f.version=? AND e.engine=? AND e.payload IS NOT NULL""",
                (frame, cutoff, VERSION, CORE),
            )
        }
    else:
        for s in records:
            if s not in signals:
                continue
            if s not in cache:
                cache[s] = features(s, bars, signals[s])
            if t in cache[s].index:
                core[s] = predict(frame, cache[s], bars[s], t)
        issued = int(clock())
        if issued < cutoff:
            raise ValueError("Cannot issue before the cutoff")
        origin = "snapshot" if preview else first["kind"]
        if origin == "prospective" and issued > cutoff + 900:
            origin = "reconstructed"
        save(
            db,
            records,
            CORE,
            core,
            issued,
            origin,
            {s: unavailable_reason(s, bars, t) for s in records if s not in core},
        )
    # Core has committed. Macro failures cannot roll it back or modify its ranking.
    reasons = {}
    experimental = {}
    if origin != "prospective":
        reason = "Prospective cycles only"
    else:
        try:
            inputs, reason = macro_inputs(db, cutoff)
        except sqlite3.Error, ValueError, TypeError, OverflowError:
            logging.getLogger(__name__).exception("Macro input unavailable")
            inputs, reason = {}, "Invalid release data"
        if inputs:
            for s, x in core.items():
                effect = overlay(s, x["score"], inputs)
                if effect is None:
                    continue
                if s not in cache:
                    cache[s] = features(s, bars, signals[s])
                if t not in cache[s].index:
                    continue
                result = predict(frame, cache[s], bars[s], t, effect)
                result["inputs"] = inputs
                experimental[s] = result
    issued = int(clock())
    if origin == "prospective" and issued > cutoff + 900:
        reason = "Missed decision window"
        experimental.clear()
    for s in records:
        reasons[s] = (
            "USD pairs only"
            if "USD" not in s
            else ("Core unavailable" if s not in core else reason or "Input gap")
        )
    save(db, records, MACRO, experimental, issued, origin, reasons)


def process(db, frame, bars, signals, previous, preview=False):
    init(db)
    pending = db.execute(
        """SELECT cutoff FROM cycles WHERE frame=? AND version=?
        AND cutoff>? ORDER BY cutoff DESC""",
        (frame, VERSION, previous or 0),
    ).fetchall()
    cache = {}
    for item in pending:
        record(db, frame, bars, signals, item[0], preview=preview, prepared=cache)


def report(db, frame, cutoff, subset="All instruments"):
    if not db.execute(
        "SELECT 1 FROM sqlite_master WHERE name='experiments'"
    ).fetchone():
        return {}
    rows = {CORE: {}, MACRO: {}}
    for r in db.execute(
        """SELECT f.symbol,e.* FROM experiments e JOIN forecasts f ON f.id=e.forecast
        WHERE f.frame=? AND f.cutoff=? AND f.version=? AND e.engine IN (?,?)""",
        (frame, cutoff, VERSION, CORE, MACRO),
    ):
        rows[r["engine"]][r["symbol"]] = {
            "data": json.loads(r["payload"]) if r["payload"] else None,
            "reason": r["reason"],
            "origin": r["origin"],
            "issued": r["issued"],
        }
    # Each member of the comparison uses exactly the same underlying outcome.
    pairs = db.execute(
        """SELECT f.id,o.step,o.change,c.payload baseline,m.payload experimental
        FROM forecasts f JOIN experiments c ON f.id=c.forecast AND c.engine=?
        LEFT JOIN experiments m ON f.id=m.forecast AND m.engine=? AND m.origin='prospective'
        JOIN outcomes o ON o.forecast=f.id
        WHERE f.frame=? AND f.version=? AND f.kind='prospective' AND c.origin='prospective'
        AND c.payload IS NOT NULL""",
        (CORE, MACRO, frame, VERSION),
    )
    buckets = {}
    for item in pairs:
        step = item["step"]
        core = json.loads(item["baseline"])
        augmented = json.loads(item["experimental"]) if item["experimental"] else None
        for label, x in [("Core", core), ("Macro", augmented)]:
            if x and (subset == "All instruments" or subset in x["groups"]):
                add(buckets, step, label, x, item["change"])
        if augmented and (
            subset == "All instruments"
            or (subset in core["groups"] and subset in augmented["groups"])
        ):
            add(buckets, step, "Matched core", core, item["change"])
            add(buckets, step, "Matched macro", augmented, item["change"])
    metrics = []
    for (step, name), r in sorted(buckets.items()):
        metrics.append(
            {
                "step": step,
                "name": name,
                "n": r["n"],
                "active": r["active"],
                "hit": round(100 * r["wins"] / r["active"], 2) if r["active"] else None,
                "gross": round(100 * r["total"] / r["n"], 4),
            }
        )
    return {
        "core": rows[CORE],
        "macro": rows[MACRO],
        "metrics": metrics,
        "versions": [CORE, MACRO],
    }


def add(buckets, step, label, row, change):
    stats = buckets.setdefault(
        (step, label), {"n": 0, "total": 0, "active": 0, "wins": 0}
    )
    stats["n"] += 1
    stats["active"] += int(row["direction"] != 0)
    signed = change * row["direction"]
    stats["total"] += signed
    stats["wins"] += int(signed > 0)

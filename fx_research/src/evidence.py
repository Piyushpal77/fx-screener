"""Read-only inspection of frozen forecast decisions and their checkpoint evidence."""

import json

from .advanced import CORE, MACRO
from .rules import VERSION

GROUPS = ("All", "Top 3", "Top 5", "Top 10", "Threshold", "Hybrid")


def alignment(row):
    peer = row.get("other_direction")
    if peer is None:
        return "Unassessed"
    if not peer or not row["Momentum"]:
        return "Partial"
    return "Aligned" if peer == row["Momentum"] else "Conflict"


def metrics(db, frame, step, engine, symbol=None):
    """Count once per membership, including pending and neutral forecasts in coverage."""
    baseline = engine == "baseline"
    buckets = {k: [0, 0, 0, 0, 0.0] for k in GROUPS}
    if baseline:
        buckets.update(
            {
                k: [0, 0, 0, 0, 0.0]
                for k in ("Aligned", "Partial", "Conflict", "Unassessed")
            }
        )
    source = "f" if baseline else "e"
    join = (
        ""
        if baseline
        else "JOIN experiments e ON e.forecast=f.id AND e.engine=:engine AND e.origin='prospective'"
    )
    direction = "Momentum" if baseline else "direction"
    rows = db.execute(
        f"""
        SELECT {source}.payload, o.change FROM forecasts f {join}
        LEFT JOIN outcomes o ON o.forecast=f.id AND o.step=:step
        WHERE f.frame=:frame AND f.version=:version AND f.kind='prospective'
        AND (:symbol IS NULL OR f.symbol=:symbol) AND {source}.payload IS NOT NULL
    """,
        {
            "engine": CORE if engine == "core" else MACRO,
            "frame": frame,
            "step": step,
            "version": VERSION,
            "symbol": symbol,
        },
    )
    for payload, change in rows:
        row = json.loads(payload)
        groups = {"All", *row.get("groups", [])}
        if baseline:
            groups.add(alignment(row))
        for name in groups:
            if name not in buckets:
                continue
            counts = buckets[name]
            counts[0] += 1
            if row[direction]:
                counts[1] += 1
                if change is not None:
                    result = change * row[direction]
                    counts[2] += 1
                    counts[3] += int(result > 0)
                    counts[4] += result
    return [
        {
            "name": name,
            "issued": n,
            "directional": active,
            "scored": scored,
            "hit": 100 * wins / scored if scored else None,
            "gross": 100 * total / scored if scored else None,
        }
        for name, (n, active, scored, wins, total) in buckets.items()
    ]


def archive(db, symbol, frame, before):
    rows = db.execute(
        """
        SELECT c.cutoff,c.issued,c.kind,c.snapshot,f.id,f.payload FROM cycles c
        LEFT JOIN forecasts f ON f.frame=c.frame AND f.cutoff=c.cutoff AND f.version=c.version AND f.symbol=?
        WHERE c.version=? AND c.frame=? AND (? IS NULL OR c.cutoff<=?)
        ORDER BY c.cutoff DESC LIMIT 26
    """,
        (symbol, VERSION, frame, before, before),
    ).fetchall()
    records = []
    for cutoff, issued, kind, snapshot, key, payload in rows[:25]:
        baseline = json.loads(payload) if payload else None
        record = {
            "cutoff": cutoff,
            "id": key,
            "issued": issued,
            "kind": kind,
            "input": json.loads(snapshot).get(symbol),
            "baseline": baseline,
            "alignment": alignment(baseline) if baseline else "Unassessed",
            "outcomes": [],
        }
        if key is not None:
            record["outcomes"] = [
                dict(r)
                for r in db.execute(
                    "SELECT step,observed,change,mfe,mae FROM outcomes WHERE forecast=? ORDER BY step",
                    (key,),
                )
            ]
            for row in db.execute(
                "SELECT * FROM experiments WHERE forecast=? AND engine IN (?,?)",
                (key, CORE, MACRO),
            ):
                record["core" if row["engine"] == CORE else "macro"] = {
                    "data": json.loads(row["payload"]) if row["payload"] else None,
                    "origin": row["origin"],
                    "issued": row["issued"],
                    "reason": row["reason"],
                }
        records.append(record)
    return {"records": records, "older": rows[25][0] if len(rows) > 25 else None}

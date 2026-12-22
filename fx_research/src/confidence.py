"""M16 expanding-period validation and fixed prospective confidence screen."""

import hashlib
import json
import sqlite3
import time
from pathlib import Path

from . import confidence_history as history
from . import regime_lab as lab
from .confidence_history import HOME, SETUPS, observation
from .feed import CCY, atomic

THRESHOLD = 0.55
MIN_CLOSES = 6
ENGINE = "confidence-v1"


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def sources():
    return {
        **lab.sources(),
        "confidence": digest(Path(__file__)),
        "confidence_history": digest(Path(history.__file__)),
    }


def groups(rows):
    result = {"All": []}
    for c in CCY:
        result[c] = []
    for r in rows:
        result["All"].append(r)
        result[r["symbol"][:3]].append(r)
        result[r["symbol"][3:]].append(r)
    return result


def evidence(rows):
    closes = {}
    for r in rows:
        closes.setdefault(r["t"], []).append(r["hit"])
    return sum(sum(a) / len(a) for a in closes.values()), len(closes)


def fit(rows):
    model = {}
    for k in SETUPS:
        buckets = groups([r for r in rows if r["setup"] == k])
        wins, n = evidence(buckets["All"])
        prior = (wins + 8) / (n + 16)
        model[k] = {}
        for currency, subset in buckets.items():
            w, count = evidence(subset)
            model[k][currency] = {
                "score": prior
                if currency == "All"
                else (w + 12 * prior) / (count + 12),
                "closes": count,
            }
    return model


def predict(row, model):
    group = model[row["setup"]]
    a, b = group[row["symbol"][:3]], group[row["symbol"][3:]]
    confidence = (a["score"] + b["score"]) / 2
    support = min(a["closes"], b["closes"])
    reason = (
        "Limited history"
        if support < MIN_CLOSES
        else "Below threshold"
        if confidence < THRESHOLD
        else "Selected"
    )
    return {
        **row,
        "confidence": confidence,
        "support": support,
        "reason": reason,
        "keep": reason == "Selected",
    }


def summary(rows):
    def avg(rs, key):
        return sum(r[key] for r in rs) / len(rs) if rs else None

    scored = [r for r in rows if "keep" in r]
    kept = [r for r in scored if r["keep"]]
    return {
        "calls": len(rows),
        "closes": len({r["t"] for r in rows}),
        "accuracy": avg(rows, "hit"),
        "momentum": avg(rows, "momentum"),
        "gross": avg(rows, "gross"),
        "kept": len(kept),
        "selected": avg(kept, "hit"),
        "matched": avg(kept, "momentum"),
        "score": avg(kept, "confidence"),
        "policy": sum(r["gross"] for r in kept) / len(scored) if scored else None,
        "brier": sum((r["confidence"] - r["hit"]) ** 2 for r in scored) / len(scored)
        if scored
        else None,
    }


def table(rows):
    return {
        k: {
            c: summary(subset)
            for c, subset in groups([r for r in rows if r["setup"] == k]).items()
        }
        for k in SETUPS
    }


def replay(blocks):
    train = []
    tested = []
    periods = []
    for i, block in enumerate(blocks):
        if i and block["start"] != blocks[i - 1]["end"]:
            raise ValueError("Nonconsecutive validation periods")
        rows = block["rows"]
        if not all(block["start"] <= r["t"] < block["end"] for r in rows):
            raise ValueError("Misdated call")
        if i >= 2:
            model = fit(train)
            rows = [predict(r, model) for r in rows]
            tested.extend(rows)
        periods.append(
            {
                "start": block["start"],
                "end": block["end"],
                "test": i >= 2,
                "table": table(rows),
            }
        )
        train.extend(rows)
    return {"periods": periods, "model": fit(train), "test": table(tested)}


def register():
    path = HOME / "frozen.json"
    if path.exists():
        return
    data = json.loads((HOME / "history.json").read_text())
    if data["sources"] != lab.sources() or len(data["blocks"]) != 6:
        raise ValueError("History mismatch")
    study = replay(data["blocks"])
    atomic(
        path,
        {
            **study,
            "engine": ENGINE,
            "registered": int(time.time()),
            "asof": data["asof"],
            "sources": sources(),
            "threshold": THRESHOLD,
            "minCloses": MIN_CLOSES,
            "history": digest(HOME / "history.json"),
        },
    )


def track(db, source, batch, study, now, preview):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS batches(t INTEGER PRIMARY KEY,payload TEXT);
    CREATE TABLE IF NOT EXISTS results(t INTEGER,s TEXT,n INTEGER,payload TEXT,PRIMARY KEY(t,s,n));
    """)
    t = batch["cutoff"]
    rows = [
        predict(row, study["model"]) for r in batch["rows"] if (row := observation(r))
    ]
    live = (
        not preview
        and batch["origin"] == "prospective"
        and study["registered"] < t <= batch["issued"] <= now <= t + 900
    )
    current = {
        "cutoff": t,
        "issued": now,
        "origin": "prospective" if live else "snapshot",
        "rows": rows,
    }
    with db:
        db.execute(
            "insert or ignore into batches values(?,?)",
            (t, json.dumps(current, allow_nan=False)),
        )
        done = set(db.execute("select t,s,n from results"))
        pending = 0
        for stamp, payload in db.execute("select t,payload from batches"):
            saved = json.loads(payload)
            if saved["origin"] != "prospective":
                continue
            for r in saved["rows"]:
                key = (stamp, r["symbol"], r["n"])
                if key in done:
                    continue
                result = source.execute(
                    "select payload from results where t=? and s=? and n=?", key
                ).fetchone()
                if result is None:
                    pending += 1
                    continue
                actual = observation(json.loads(result[0]))
                if not actual or any(
                    actual[k] != r[k] for k in ("symbol", "t", "setup", "d", "n")
                ):
                    raise ValueError("Changed forecast")
                db.execute(
                    "insert into results values(?,?,?,?)",
                    (*key, json.dumps({**r, **actual}, allow_nan=False)),
                )
    saved = json.loads(
        db.execute("select payload from batches where t=?", (t,)).fetchone()[0]
    )
    settled = [json.loads(p) for (p,) in db.execute("select payload from results")]
    return {"batch": saved, "pending": pending, "forward": table(settled)}


def build(preview=False):
    study = json.loads((HOME / "frozen.json").read_text())
    if study["sources"] != sources():
        raise ValueError("Confidence protocol changed")
    batch = json.loads((lab.HOME / "latest.json").read_text())["batch"]
    with (
        sqlite3.connect(
            (lab.HOME / "study.sqlite").as_uri() + "?mode=ro", uri=True
        ) as source,
        sqlite3.connect(HOME / "study.sqlite") as db,
    ):
        atomic(
            HOME / "latest.json",
            track(db, source, batch, study, int(time.time()), preview),
        )


if __name__ == "__main__":
    register()
    build(True)

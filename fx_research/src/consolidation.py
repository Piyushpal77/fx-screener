"""M30 matched forecast audit with a separate prospective ledger."""

import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import move_lab as source
from .confidence import digest
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "consolidation"
DELAY = "Exhaustion + 3"
STEPS = (6, 12, 30)


def signals(r):
    v = r["votes"]
    out = {"M11": v["M11"]}
    if r["n"] != 6:
        out["M13 selected"] = v["M13 selected"]
    out[DELAY] = v["Mean reversion"] if r["regime"] == "Exhaustion risk" else 0
    out["Momentum"] = v["Momentum"]
    return out


def score(r, prices, dates):
    n = r["n"]
    if (
        len(prices) != n + 1
        or len(dates) != n + 1
        or prices[0] != r["price"]
        or not np.isfinite(prices).all()
    ):
        raise ValueError("Invalid settlement")
    s = r["symbol"]
    pip = 0.01 if s.endswith("JPY") else 0.0001
    spread = 1 if "USD" in s else 2.5 if "GBP" in s or "NZD" in s else 1.8
    result = {}
    for name, d in signals(r).items():
        entry = 1 if d else None
        if name == DELAY and d:
            path = d * (np.asarray(prices) - prices[0]) / r["atr"]
            entry = next(
                (
                    j + 1
                    for j in (2, 3)
                    if path[j - 2] < path[j - 1] < path[j]
                    and path[j] - min(path[:j]) >= 0.5
                ),
                None,
            )
        if not entry:
            result[name] = None
            continue
        days = (dates[-1] - dates[entry]) / 86400
        fee = ((spread + 0.4) * pip + days * prices[0] * 0.03 / 365) / r["atr"]
        gross = float(d * (prices[-1] - prices[entry]) / r["atr"])
        result[name] = {
            "gross": gross,
            "net": gross - fee,
            "stress": gross - 2 * fee,
            "entry": entry,
        }
    return result


def report(rows):
    out = {}
    for n in STEPS:
        group = [(t, y) for t, k, y in rows if k == n]
        table = {}
        for name in group[0][1] if group else ():
            calls = [(t, y[name]) for t, y in group if y[name]]
            table[name] = {
                "count": len(group),
                "fills": len(calls),
                "dates": len({t for t, _ in calls}),
                "accuracy": sum(r["gross"] > 0 for _, r in calls) / len(calls)
                if calls
                else None,
                "wins": sum(r["net"] > 0 for _, r in calls) / len(calls)
                if calls
                else None,
                **{
                    k: sum(r[k] for _, r in calls) / len(group)
                    for k in ("gross", "net", "stress")
                },
            }
        out[str(n)] = table
    return out


def snapshot(db, t):
    raw = db.execute(
        "select snapshot from cycles where frame='H4' and version=? and cutoff=?",
        (VERSION, t),
    ).fetchone()[0]
    bars, _, _ = load(
        {
            s + ".H4": {"file": f}
            for s, f in json.loads(raw).items()
            if s in source.lab.rotation.PAIRED
        },
        "H4",
    )
    return bars


def signature():
    return {**source.signature(), "consolidation": digest(Path(__file__))}


def register(db):
    cross = json.loads((source.cross.HOME / "plan.json").read_text())
    moves = json.loads((source.HOME / "plan.json").read_text())
    data = json.loads((source.cross.HOME / "history.json").read_text())
    t = data["asof"]
    if (
        t != moves["asof"]
        or t != cross["asof"]
        or moves["signature"] != source.signature()
    ):
        raise ValueError("Incompatible study")
    bars = snapshot(db, t)
    dates = grid("H4", t - 900 * 86400, t)
    where = {v: i for i, v in enumerate(dates)}
    idx = pd.to_datetime(dates, unit="s", utc=True)
    panels = {s: f.Close.reindex(idx).to_numpy() for s, f in bars.items()}
    records = []
    periods = []
    for block in data["blocks"][2:]:
        sample = []
        for r in block["rows"]:
            i = where[r["t"]]
            stop = i + r["n"] + 1
            y = score(r, panels[r["symbol"]][i:stop], dates[i:stop])
            sample.append((r["t"], r["n"], y))
        periods.append(report(sample))
        records.extend(sample)
    test = report(records)
    for a, b, c in zip(
        [test, *periods],
        [cross["test"], *cross["periods"]],
        [moves["test"], *moves["periods"]],
        strict=True,
    ):
        for n, table in a.items():
            for k, row in table.items():
                ref = c[n]["Exhaustion"]["Confirm 3"] if k == DELAY else b[n]["All"][k]
                if (
                    row["count"] != ref["count"]
                    or row["fills"] != ref.get("fills", ref.get("calls"))
                    or any(not np.isclose(row[m], ref[m]) for m in ("net", "stress"))
                ):
                    raise ValueError(f"Unmatched replay {n} {k}")
    atomic(
        HOME / "plan.json",
        {
            "signature": signature(),
            "registered": int(time.time()),
            "asof": t,
            "test": test,
            "periods": periods,
        },
    )


def track(store, batch, bars, registered):
    store.executescript("""
    CREATE TABLE IF NOT EXISTS batches(t INTEGER PRIMARY KEY,payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS settled(t INTEGER,s TEXT,n INTEGER,payload TEXT,PRIMARY KEY(t,s,n));
    """)
    cutoff = batch["cutoff"]
    with store:
        if (
            batch["origin"] == "prospective"
            and registered < cutoff <= batch["issued"] <= cutoff + 900
        ):
            store.execute(
                "insert or ignore into batches values(?,?)",
                (cutoff, json.dumps(batch, allow_nan=False)),
            )
        done = set(store.execute("select t,s,n from settled"))
        pending = gaps = cycles = 0
        for t, raw in store.execute(
            "select t,payload from batches where t<=?", (cutoff,)
        ):
            cycles += 1
            if t == cutoff:
                batch = json.loads(raw)
            dates = [t, *grid("H4", t, min(cutoff, t + 14 * 86400))[:30]]
            for r in json.loads(raw)["rows"]:
                s, n = r["symbol"], r["n"]
                if (t, s, n) in done:
                    continue
                if len(dates) <= n:
                    pending += 1
                    continue
                idx = pd.to_datetime(dates[: n + 1], unit="s", utc=True)
                c = (
                    bars[s].Close.reindex(idx).to_numpy(float)
                    if s in bars
                    else np.array([np.nan])
                )
                if not np.isfinite(c).all() or c[0] != r["price"]:
                    gaps += 1
                    continue
                y = score(r, c, dates[: n + 1])
                store.execute(
                    "insert or ignore into settled values(?,?,?,?)",
                    (t, s, n, json.dumps(y, allow_nan=False)),
                )
    rows = [
        (t, n, json.loads(p))
        for t, n, p in store.execute(
            "select t,n,payload from settled where t<=?", (cutoff,)
        )
    ]
    return {
        "batch": batch,
        "cycles": cycles,
        "pending": pending,
        "gaps": gaps,
        "settled": len(rows),
        "forward": report(rows),
    }


def build(db, preview=False):
    HOME.mkdir(exist_ok=True, parents=True)
    path = HOME / "plan.json"
    if preview and not path.exists():
        register(db)
    plan = json.loads(path.read_text())
    if plan["signature"] != signature():
        raise ValueError("Protocol changed")
    t = db.execute(
        "select max(cutoff) from cycles where frame='H4' and version=?", (VERSION,)
    ).fetchone()[0]
    data = json.loads((source.HOME / "latest.json").read_text())
    b = data["batch"]
    if t != b["cutoff"] or data["signature"] != source.signature():
        raise ValueError("M29 unavailable")
    bars = snapshot(db, t)
    rows = [{**r, "directions": signals(r)} for r in b["rows"]]
    now = int(time.time())
    live = (
        not preview
        and b["origin"] == "prospective"
        and plan["registered"] < t <= b["issued"] <= now <= t + 900
    )
    batch = {
        "cutoff": t,
        "issued": now,
        "rows": rows,
        "origin": "prospective" if live else "snapshot",
    }
    with sqlite3.connect(HOME / "audit.sqlite") as store:
        saved = track(store, batch, bars, plan["registered"])
    atomic(
        HOME / "latest.json",
        {**plan, **saved, "pairs": list(source.lab.rotation.PAIRED)},
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

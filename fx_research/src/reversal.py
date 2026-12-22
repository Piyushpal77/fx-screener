"""Six-bar exhaustion study with strictly delayed close-based fills."""

import json
import sqlite3
import time

import numpy as np
import pandas as pd

from . import confidence as conf
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "reversal"
MODES = ("Next close", "Confirmation", "Pullback", "Early exit")
SETUP = "Exhaustion risk"


def simulate(x):
    if len(x) != 7 or not np.isfinite(x).all():
        raise ValueError("Incomplete path")
    results = {}
    for name in MODES:
        entry = 1
        if name in MODES[1:3]:
            sign = 1 if name == "Confirmation" else -1
            entry = next((i + 1 for i in range(1, 4) if x[i] * sign >= 0.25), None)
        if entry is None:
            results[name] = {"gross": 0.0, "entry": None}
            continue
        exit_at = 6
        if name == "Early exit":
            exit_at = next((i + 1 for i in range(2, 6) if x[i] - x[1] >= 0.5), 6)
        path = x[entry : exit_at + 1] - x[entry]
        results[name] = {
            "entry": entry,
            "exit": exit_at,
            "gross": float(path[-1]),
            "mfe": float(path.max()),
            "mae": float(-path.min()),
            "peak": int(path.argmax()),
        }
    return results


def summarize(rows):
    out = {}
    for name in MODES:
        trades = [r[name] for r in rows]
        fills = [v for v in trades if v["entry"]]
        if not trades:
            continue
        gross = sum(v["gross"] for v in trades) / len(trades)
        out[name] = {
            "count": len(trades),
            "fills": len(fills),
            "gross": gross,
            "stress": gross - 0.05 * len(fills) / len(trades),
        }
        if fills:
            out[name].update(
                {
                    k: float(np.median([v[k] for v in fills]))
                    for k in ("mfe", "mae", "peak")
                }
            )
            out[name]["half"] = sum(v["mfe"] >= 0.5 for v in fills) / len(fills)
    return out


def resolve(r, bars, end):
    t = r["t"]
    dates = grid("H4", t, min(end, t + 12 * 86400))[:6]
    if len(dates) != 6 or r["symbol"] not in bars:
        return None
    prices = (
        bars[r["symbol"]]
        .Close.reindex(pd.to_datetime([t, *dates], unit="s", utc=True))
        .to_numpy(float)
    )
    if not np.isfinite(prices).all() or prices[0] != r["price"]:
        return None
    return simulate(r["d"] * (prices - prices[0]) / r["atr"])


def register(bars, signals, t):
    lock = HOME / "frozen.json"
    if lock.exists():
        return
    history = json.loads((conf.HOME / "history.json").read_text())
    if history["asof"] > t:
        raise ValueError("Future archive")
    train = []
    test = []
    periods = []
    for i, block in enumerate(history["blocks"]):
        rows = []
        for r in block["rows"]:
            if r["setup"] != SETUP:
                continue
            s = r["symbol"]
            stamp = pd.Timestamp(r["t"], unit="s", tz="UTC")
            result = resolve(
                {
                    **r,
                    "price": bars[s].at[stamp, "Close"],
                    "atr": signals[s].at[stamp, "atr"],
                },
                bars,
                block["end"],
            )
            if not result or not np.isclose(result["Next close"]["gross"], r["gross"]):
                raise ValueError("M16 baseline mismatch")
            rows.append(result)
        periods.append(summarize(rows))
        (train if i < 2 else test).extend(rows)
    atomic(
        lock,
        {
            "source": digest(),
            "registered": int(time.time()),
            "train": summarize(train),
            "test": summarize(test),
            "periods": periods,
            "forecast": summarize(train + test),
        },
    )


def digest():
    from pathlib import Path

    return conf.digest(Path(__file__))


def build(ledger, preview=False):
    HOME.mkdir(exist_ok=True, parents=True)
    t, snapshot = ledger.execute(
        "select cutoff,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    bars, _, signals = load(
        {p + ".H4": {"file": f} for p, f in json.loads(snapshot).items()}, "H4"
    )
    if preview:
        register(bars, signals, t)
    plan = json.loads((HOME / "frozen.json").read_text())
    if digest() != plan["source"]:
        raise ValueError("Changed protocol")
    batch = json.loads((conf.HOME / "latest.json").read_text())["batch"]
    if batch["cutoff"] != t:
        raise ValueError("Stale source")
    now = int(time.time())
    live = (
        not preview
        and batch["origin"] == "prospective"
        and plan["registered"] < t <= batch["issued"] <= now <= t + 900
    )
    stamp = pd.Timestamp(t, unit="s", tz="UTC")
    calls = [
        {
            **r,
            "price": float(bars[r["symbol"]].at[stamp, "Close"]),
            "atr": float(signals[r["symbol"]].at[stamp, "atr"]),
        }
        for r in batch["rows"]
        if r["setup"] == SETUP
    ]
    current = {"t": t, "live": live, "calls": calls, "issued": now}
    with sqlite3.connect(HOME / "study.sqlite") as db:
        db.executescript(
            "create table if not exists batches(t integer primary key,p text);create table if not exists outcomes(t integer,s text,p text,primary key(t,s));"
        )
        db.execute(
            "insert or ignore into batches values(?,?)", (t, json.dumps(current))
        )
        pending = 0
        done = set(db.execute("select t,s from outcomes"))
        for key, p in db.execute("select t,p from batches"):
            saved = json.loads(p)
            if key == t:
                current = saved
            if not saved["live"]:
                continue
            for r in saved["calls"]:
                if (key, r["symbol"]) in done:
                    continue
                result = resolve(r, bars, t)
                if result:
                    db.execute(
                        "insert into outcomes values(?,?,?)",
                        (key, r["symbol"], json.dumps(result)),
                    )
                else:
                    pending += 1
        stats = summarize(
            [json.loads(p) for (p,) in db.execute("select p from outcomes")]
        )
    atomic(
        HOME / "latest.json",
        {"batch": current, "pending": pending, "forward": stats, **plan},
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

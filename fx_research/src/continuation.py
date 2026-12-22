"""Independent H4 continuation, breakout anticipation and follow-through study."""

import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import horizon, rotation
from .confidence import digest
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "continuation"
ENGINE = "continuation-v1"
NAMES = ("Resumption", "Pressure", "Breakout")


def signals(b):
    c = b.Close
    prev = c.shift()
    tr = pd.concat(
        [b.High - b.Low, (b.High - prev).abs(), (b.Low - prev).abs()], axis=1
    ).max(axis=1)
    atr = tr.rolling(14).mean()
    high = b.High.shift().rolling(20).max()
    low = b.Low.shift().rolling(20).min()
    ma = c.rolling(20).mean()
    trend = np.sign(ma - ma.shift(5))
    impulse = c.diff()
    efficient = (c.diff(14).abs() / impulse.abs().rolling(14).sum()) >= 0.3
    aligned = (trend * (c - ma) > 0) & (trend * impulse > 0)
    resume = (
        aligned
        & (trend * c.diff(3).shift() <= -0.5 * atr)
        & (trend * c.diff(14) > 0)
        & efficient
    )
    boundary = np.where(trend > 0, high, low)
    pressure = aligned & (trend * (boundary - c) <= 0.25 * atr) & efficient
    crossed = (c > high) | (c < low)
    kind = pd.Series(
        np.select([crossed, pressure, resume], [3, 2, 1], 0), index=b.index
    )
    d = pd.Series(np.where(crossed, np.where(c > high, 1, -1), trend), index=b.index)
    ok = (c.rolling(25).count() == 25) & (atr > 0)
    fresh = (kind > 0) & ((kind != kind.shift()) | (d != d.shift()))
    return pd.DataFrame(
        {
            "kind": kind,
            "d": d,
            "price": c,
            "atr": atr,
            "level": np.where(d > 0, high, low),
            "momentum": np.sign(c.diff(6)),
            "aligned": (trend == d) & efficient,
        },
        index=b.index,
    )[ok & ok.shift(fill_value=False) & fresh]


def outcome(r, c):
    if len(c) != r["bars"] + 1 or not np.isfinite(c).all() or c[0] != r["price"]:
        raise ValueError("Invalid price path")
    x = r["d"] * (c[1:] - c[0]) / r["atr"]
    beyond = r["d"] * (c - r["level"]) > 0
    idx = np.flatnonzero(beyond)
    first = int(idx[0]) if len(idx) else None
    out = {
        "kind": r["kind"],
        "aligned": int(r["aligned"]),
        "call": 1,
        "hit": int(x[-1] > 0),
        "momentum": int(r["momentum"] * (c[-1] - c[0]) > 0),
        "gross": float(x[-1] - x[0]),
        "move": float(x[-1]),
        "cross": int(first is not None),
        "held": int(beyond[-1]),
        "half": int(max(x) >= 0.5),
    }
    if first is not None:
        out["onset"] = first
        if first < len(c) - 1:
            out["reentry"] = int(not beyond[first + 1 :].all())
    if "estimate" in r:
        out["error"] = abs(out["move"] - r["estimate"])
        out["flat"] = abs(out["move"])
        out["brier"] = (r["share"] - out["hit"]) ** 2
    return out


def evaluate(r, c, atr, i, n, core):
    return outcome(r, c[i : i + n + 1])


def estimate(r, training):
    past = training[(r["bars"], r["kind"])]
    local = [x for x in past if x["aligned"] == r["aligned"]]
    sample = local if len(local) >= 30 else past
    if len(sample) < 20:
        return r
    return {
        **r,
        "samples": len(sample),
        "share": (sum(x["hit"] for x in sample) + 5) / (len(sample) + 10),
        "estimate": float(np.median([x["move"] for x in sample])),
        "breakShare": sum(x["cross"] for x in sample) / len(sample),
    }


def report(items):
    result = {}
    for n in horizon.STEPS:
        rows = [x for k, x in items if k == n]
        result[str(n)] = {}
        for kind, name in enumerate(NAMES, 1):
            sample = [x for x in rows if x["kind"] == kind]
            stats = {"calls": len(sample)}
            for key in (
                "hit",
                "momentum",
                "gross",
                "half",
                "cross",
                "held",
                "reentry",
                "onset",
                "error",
                "flat",
                "brier",
            ):
                values = [x[key] for x in sample if key in x]
                stats[key] = sum(values) / len(values) if values else None
            result[str(n)][name] = stats
    return result


def collect(bars, t, development):
    times = grid("H4", t - 900 * 86400, t)[-2221:]
    idx = pd.to_datetime(times, unit="s", utc=True)
    periods = [[] for _ in range(6)]
    current = []
    for s, b in bars.items():
        frame = b.reindex(idx)
        c = frame.Close.to_numpy()
        events = signals(frame)
        for ev in (events if development else events.loc[idx[-1] :]).itertuples():
            i = idx.get_loc(ev.Index)
            age = len(idx) - 1 - i
            if age > 2160:
                continue
            for n in horizon.STEPS:
                r = {
                    "symbol": s,
                    "kind": int(ev.kind),
                    "price": float(ev.price),
                    "atr": float(ev.atr),
                    "momentum": int(ev.momentum),
                    "aligned": bool(ev.aligned),
                    "bars": n,
                    "d": int(ev.d),
                    "level": float(ev.level),
                    "core": 0,
                }
                if age == 0:
                    current.append(r)
                elif (
                    development
                    and (age - 1) % 360 + 1 >= n
                    and np.isfinite(c[i : i + n + 1]).all()
                ):
                    periods[5 - (age - 1) // 360].append((r, c[i : i + n + 1]))
    return periods, current


def replay(periods):
    training = {(n, k): [] for n in horizon.STEPS for k in range(1, 4)}
    test = []
    windows = []
    for j, period in enumerate(periods):
        results = []
        for r, path in period:
            row = estimate(r, training)
            results.append((r["bars"], outcome(row, path)))
        if j >= 2:
            windows.append(report(results))
            test.extend(results)
        for n, x in results:
            training[n, x["kind"]].append(x)
    models = {}
    for n, k in training:
        for aligned in (True, False):
            models[f"{n}-{k}-{aligned}"] = estimate(
                {"bars": n, "kind": k, "aligned": aligned}, training
            )
    return {"models": models, "test": report(test), "periods": windows}


def build(ledger, preview=False):
    t, kind, snapshot = ledger.execute(
        "select cutoff,kind,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    files = {
        s + ".H4": {"file": p}
        for s, p in json.loads(snapshot).items()
        if s in rotation.PAIRED
    }
    bars, _, _ = load(files, "H4")
    bars = {s: b.loc[: pd.Timestamp(t, unit="s", tz="UTC")] for s, b in bars.items()}
    HOME.mkdir(exist_ok=True, parents=True)
    lock = HOME / "plan.json"
    init = preview and not lock.exists()
    periods, current = collect(bars, t, init)
    if init:
        atomic(
            lock,
            {
                **replay(periods),
                "digest": digest(Path(__file__)),
                "registered": int(time.time()),
                "asof": t,
            },
        )
    study = json.loads(lock.read_text())
    if study["digest"] != digest(Path(__file__)):
        raise ValueError("Protocol changed")
    rows = [
        {**r, **study["models"][f"{r['bars']}-{r['kind']}-{r['aligned']}"]}
        for r in current
    ]
    now = int(time.time())
    live = (
        not preview
        and kind == "prospective"
        and study["registered"] < t <= now <= t + 900
    )
    path = HOME / f"{ENGINE}-{t}.json"
    if not path.exists():
        atomic(
            path,
            {
                "cutoff": t,
                "origin": "prospective" if live else "snapshot",
                "issued": now,
                "rows": rows,
            },
        )
    horizon.settle(bars, SimpleNamespace(HOME=HOME, ENGINE=ENGINE, evaluate=evaluate))
    with sqlite3.connect(HOME / "results.sqlite") as db:
        results = [
            (n, json.loads(p))
            for n, p in db.execute(
                "select n,payload from results where engine=?", (ENGINE,)
            )
        ]
    atomic(
        HOME / "latest.json",
        {
            "batch": json.loads(path.read_text()),
            "forward": report(results),
            "test": study["test"],
            "periods": study["periods"],
        },
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

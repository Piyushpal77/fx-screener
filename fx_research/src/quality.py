"""M21 pre-entry quality study on unchanged M20 signals."""

import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import continuation as base
from . import horizon
from .confidence import digest
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "setup_quality"
ENGINE = "quality-v3"
STATES = ("Held", "Recovered", "Failed", "Unconfirmed", "No cross")
CUT = 0.60


def features(frame):
    events = base.signals(frame)
    c = frame.Close
    a = events.atr
    d = events.d
    impulse = c.diff()
    events["depth"] = -d * c.diff(3).shift() / a
    events["push"] = d * impulse / a
    events["stretch"] = d * (c - c.rolling(20).mean()) / a
    events["efficiency"] = d * c.diff(14) / impulse.abs().rolling(14).sum()
    events["distance"] = d * (c - events.level) / a
    events["close_position"] = (
        d
        * (2 * c - frame.High - frame.Low)
        / (frame.High - frame.Low).replace(0, np.nan)
    )
    return events


FIELDS = ["depth", "push", "stretch", "efficiency", "distance", "close_position"]


def collect(bars, t, replay):
    idx = pd.to_datetime(grid("H4", t - 900 * 86400, t)[-2221:], unit="s", utc=True)
    periods = [[] for _ in range(6)]
    current = []
    for symbol, b in bars.items():
        frame = b.reindex(idx)
        events = features(frame)
        c = frame.Close.to_numpy()
        for e in (events if replay else events.loc[idx[-1] :]).itertuples():
            i = idx.get_loc(e.Index)
            age = len(c) - 1 - i
            x = [float(getattr(e, f)) for f in FIELDS]
            if age > 2160 or not np.isfinite(x).all():
                continue
            for n in horizon.STEPS:
                r = {
                    "symbol": symbol,
                    "kind": int(e.kind),
                    "d": int(e.d),
                    "price": float(e.price),
                    "level": float(e.level),
                    "atr": float(e.atr),
                    "bars": n,
                    "core": 0,
                    "x": x,
                }
                if not age:
                    current.append(r)
                elif (age - 1) % 360 + 1 >= n and np.isfinite(c[i : i + n + 1]).all():
                    periods[5 - (age - 1) // 360].append((r, c[i : i + n + 1]))
    return periods, current


def outcome(r, c):
    if len(c) != r["bars"] + 1 or c[0] != r["price"] or not np.isfinite(c).all():
        raise ValueError("Invalid path")
    d = r["d"]
    path = d * (c[1:] - c[0]) / r["atr"]
    beyond = d * (c - r["level"]) > 0
    crossed = np.flatnonzero(beyond)
    if not len(crossed):
        state = "No cross"
    elif not beyond[-1]:
        state = "Failed"
    elif not beyond[-3:].all():
        state = "Unconfirmed"
    elif beyond[crossed[0] :].all():
        state = "Held"
    else:
        state = "Recovered"
    success = path[-1] > 0 if r["kind"] == 1 else state in ("Held", "Recovered")
    return {
        "state": state,
        "success": int(success),
        "gross": float(path[-1] - path[0]),
        "hit": int(path[-1] > 0),
    }


def fit(samples):
    if len(samples) < 40:
        return None
    x = np.array([r["x"] for r, y in samples])
    y = np.array([y for r, y in samples])
    mu = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0), 0.01)
    design = np.column_stack((np.ones(len(y)), np.clip((x - mu) / scale, -3, 3)))
    beta = np.zeros(design.shape[1])
    penalty = np.diag([1] + [20] * len(mu))
    for _ in range(10):
        p = 1 / (1 + np.exp(-design @ beta))
        beta += np.linalg.solve(
            (design.T * (p * (1 - p))) @ design + penalty,
            design.T @ (y - p) - penalty @ beta,
        )
    return {
        "beta": beta.tolist(),
        "upper": float(np.quantile(1 / (1 + np.exp(-design @ beta)), 0.8)),
        "mu": mu.tolist(),
        "scale": scale.tolist(),
        "prior": float(y.mean()),
        "count": len(y),
    }


def predict(r, model):
    if not model:
        return {**r, "score": None, "selected": False}
    x = np.clip((np.array(r["x"]) - model["mu"]) / model["scale"], -3, 3)
    p = float(1 / (1 + np.exp(-np.dot(np.r_[1, x], model["beta"]))))
    return {
        **r,
        "score": p,
        "prior": model["prior"],
        "selected": p >= CUT,
        "ranked": p >= model["upper"],
        "upper": model["upper"],
    }


def evaluate(r, c, atr, i, n, core):
    y = outcome(r, c[i : i + n + 1])
    result = {
        "kind": r["kind"],
        "call": int(r["selected"]),
        "ranked": int(r.get("ranked", False)),
        **y,
        "state": STATES.index(y["state"]),
    }
    if r["score"] is not None:
        result["error"] = (r["score"] - y["success"]) ** 2
        result["reference"] = (r["prior"] - y["success"]) ** 2
    return result


def summarize(rows):
    keep = [r for r in rows if r["call"]]
    top = [r for r in rows if r["ranked"]]

    def mean(group, k):
        v = [r[k] for r in group if k in r]
        return sum(v) / len(v) if v else None

    def rate(group, state):
        return (
            sum(r["state"] == STATES.index(state) for r in group) / len(group)
            if group
            else None
        )

    return {
        "count": len(rows),
        "kept": len(keep),
        "top": len(top),
        "top_hit": mean(top, "success"),
        "top_gross": mean(top, "gross"),
        "kept_hit": mean(keep, "hit"),
        "kept_gross": mean(keep, "gross"),
        "success": mean(rows, "success"),
        "selected": mean(keep, "success"),
        "gross": mean(rows, "gross"),
        "policy": sum(r["gross"] for r in keep) / len(rows) if rows else None,
        "error": mean(rows, "error"),
        "reference": mean(rows, "reference"),
        "selected_fail": rate(keep, "Failed"),
        **{
            s: rate(rows, s)
            for s in ("Held", "Recovered", "Failed", "Unconfirmed", "No cross")
        },
    }


def report(rows):
    return {
        str(n): {
            name: summarize([v for k, v in rows if k == n and v["kind"] == j])
            for j, name in enumerate(base.NAMES, 1)
        }
        for n in horizon.STEPS
    }


def key(r):
    return str(r["bars"]) + "-" + str(r["kind"])


def replay(periods):
    training = {}
    models = {}
    windows = []
    test = []
    for j, period in enumerate(periods):
        scores = []
        for r, c in period:
            name = key(r)
            record = evaluate(predict(r, models.get(name)), c, None, 0, r["bars"], 0)
            training.setdefault(name, []).append((r, record["success"]))
            scores.append((r["bars"], record))
        if j >= 2:
            test.extend(scores)
            windows.append(report(scores))
        models = {k: fit(v) for k, v in training.items()}
    return {"test": report(test), "periods": windows, "models": models}


def build(ledger, preview=False):
    t, kind, snapshot = ledger.execute(
        "select cutoff,kind,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    files = {
        s + ".H4": {"file": f}
        for s, f in json.loads(snapshot).items()
        if s in base.rotation.PAIRED
    }
    bars, _, _ = load(files, "H4")
    bars = {s: b.loc[: pd.Timestamp(t, unit="s", tz="UTC")] for s, b in bars.items()}
    HOME.mkdir(exist_ok=True, parents=True)
    lock = HOME / "plan.json"
    initial = preview and not lock.exists()
    periods, current = collect(bars, t, initial)
    hashes = [digest(Path(p)) for p in (__file__, base.__file__, horizon.__file__)]
    if initial:
        atomic(
            lock,
            {
                **replay(periods),
                "hashes": hashes,
                "registered": int(time.time()),
                "asof": t,
            },
        )
    plan = json.loads(lock.read_text())
    if plan["hashes"] != hashes:
        raise ValueError("Protocol changed")
    rows = [predict(r, plan["models"].get(key(r))) for r in current]
    now = int(time.time())
    live = (
        not preview
        and kind == "prospective"
        and plan["registered"] < t <= now <= t + 900
    )
    file = HOME / f"{ENGINE}-{t}.json"
    if not file.exists():
        atomic(
            file,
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
            "batch": json.loads(file.read_text()),
            "forward": report(results),
            "test": plan["test"],
            "periods": plan["periods"],
            "threshold": CUT,
        },
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

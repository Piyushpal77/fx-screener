"""M23 earlier-period estimates of post-entry breakout movement."""

import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import horizon
from . import quality as q
from .feed import ROOT, atomic
from .rules import VERSION, load

HOME = ROOT / "followthrough_v2"
ENGINE = "follow-v2"


def outcome(r, c):
    y = q.outcome(r, c)
    moves = r["d"] * (c[1:] - c[1]) / r["atr"]
    return {
        "gross": y["gross"],
        "held": y["success"],
        "peak": float(max(moves)),
        "follow": int(max(moves) >= 1),
    }


def legs(r):
    s = r["symbol"]
    return (s[:3], s[3:]) if r["d"] == 1 else (s[3:], s[:3])


def fit(rows):
    if len(rows) < 40:
        return None
    buckets = {}
    for r, y in rows:
        for side, currency in zip(("long", "short"), legs(r)):
            buckets.setdefault(side + currency, []).append(r["x"][2])
    pooled = float(np.quantile([r["x"][2] for r, y in rows], 0.8))
    limits = {
        k: float(np.quantile(v, 0.8)) if len(v) >= 30 else pooled
        for k, v in buckets.items()
    }
    win = q.fit([(r, int(y["gross"] > 0)) for r, y in rows])
    follow = q.fit([(r, y["follow"]) for r, y in rows])
    x = np.array([r["x"] for r, y in rows])
    design = np.column_stack(
        (np.ones(len(rows)), np.clip((x - win["mu"]) / win["scale"], -3, 3))
    )
    targets = np.array([[y["gross"], y["peak"]] for r, y in rows])
    beta = np.linalg.solve(
        design.T @ design + np.diag([0] + [50] * x.shape[1]), design.T @ targets
    )
    return {
        "win": win,
        "follow": follow,
        "beta": beta.tolist(),
        "limits": limits,
        "pooled": pooled,
    }


def forecast(r, m):
    if not m:
        raise ValueError("Insufficient training history")
    w = m["win"]
    x = np.clip((np.array(r["x"]) - w["mu"]) / w["scale"], -3, 3)
    gross, peak = np.r_[1, x] @ m["beta"]
    cap = float(
        np.mean(
            [
                m["limits"].get(side + currency, m["pooled"])
                for side, currency in zip(("long", "short"), legs(r))
            ]
        )
    )
    win = q.predict(r, w)["score"]
    follow = q.predict(r, m["follow"])["score"]
    return {
        **r,
        "win": win,
        "reach": follow,
        "expected": float(gross),
        "remaining": max(0.0, float(peak)),
        "cap": cap,
        "regular": r["x"][2] <= cap,
        "edge": bool(win > 0.5 and gross > 0.05),
    }


def evaluate(r, c, atr, i, n, core):
    return {**r, **outcome(r, c[i : i + n + 1])}


def summarize(rows):
    result = {}
    for name, keep in {
        "Immediate": rows,
        "Within currency limit": [r for r in rows if r["regular"]],
        "Profit filter": [r for r in rows if r["edge"]],
        "Both": [r for r in rows if r["regular"] and r["edge"]],
    }.items():

        def mean(fn, keep=keep):
            return float(np.mean([fn(r) for r in keep])) if keep else None

        result[name] = {
            "count": len(rows),
            "fills": len(keep),
            "gross": sum(r["gross"] for r in keep) / len(rows) if rows else None,
            "avg": mean(lambda r: r["gross"]),
            "wins": mean(lambda r: r["gross"] > 0),
            "win": mean(lambda r: r["win"]),
            "reach": mean(lambda r: r["reach"]),
            "follow": mean(lambda r: r["follow"]),
            "held": mean(lambda r: r["held"]),
            "expected": mean(lambda r: r["expected"]),
            "remaining": mean(lambda r: r["remaining"]),
            "peak": mean(lambda r: r["peak"]),
            "error": mean(lambda r: abs(r["remaining"] - r["peak"])),
        }
    return result


def report(records):
    return {
        str(n): {
            group: summarize(
                [r for k, r in records if k == n and (group == "All" or r["selected"])]
            )
            for group in ("All", "Selected")
        }
        for n in horizon.STEPS
    }


def models(training):
    return {str(n): fit(rows) for n, rows in training.items()}


def replay(periods):
    training = {}
    windows = []
    test = []
    for j, period in enumerate(periods):
        quality = {
            k: q.fit([(r, y["held"]) for r, y in rows]) for k, rows in training.items()
        }
        frozen = models(training) if j >= 2 else {}
        records = []
        for r, c in period:
            if r["kind"] != 3:
                continue
            n = r["bars"]
            y = outcome(r, c)
            if j >= 2:
                scored = forecast(q.predict(r, quality[n]), frozen[str(n)])
                records.append((n, {**scored, **y}))
            training.setdefault(n, []).append((r, y))
        if j >= 2:
            windows.append(report(records))
            test.extend(records)
    return {"test": report(test), "periods": windows, "models": models(training)}


def register(ledger):
    m21 = json.loads((q.HOME / "plan.json").read_text())
    t = m21["asof"]
    snapshot = ledger.execute(
        "select snapshot from cycles where frame='H4' and version=? and cutoff=?",
        (VERSION, t),
    ).fetchone()[0]
    files = {
        s + ".H4": {"file": f}
        for s, f in json.loads(snapshot).items()
        if s in q.base.rotation.PAIRED
    }
    bars, _, _ = load(files, "H4")
    periods, _ = q.collect(bars, t, True)
    study = replay(periods)
    for n, groups in study["test"].items():
        old = m21["test"][n]["Breakout"]
        if (
            old["kept"] != groups["Selected"]["Immediate"]["count"]
            or old["count"] != groups["All"]["Immediate"]["count"]
            or not np.isclose(old["gross"], groups["All"]["Immediate"]["gross"])
            or not np.isclose(
                old["kept_gross"], groups["Selected"]["Immediate"]["gross"]
            )
        ):
            raise ValueError("Unmatched M21 sample")
    atomic(
        HOME / "plan.json",
        {**study, "registered": int(time.time()), "digest": digest()},
    )


def digest():
    return [q.digest(Path(p)) for p in (__file__, q.__file__, horizon.__file__)]


def build(ledger, preview=False):
    HOME.mkdir(exist_ok=True, parents=True)
    if preview and not (HOME / "plan.json").exists():
        register(ledger)
    plan = json.loads((HOME / "plan.json").read_text())
    if plan["digest"] != digest():
        raise ValueError("Protocol changed")
    t, snapshot = ledger.execute(
        "select cutoff,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    source = json.loads((q.HOME / "latest.json").read_text())["batch"]
    if source["cutoff"] != t:
        raise ValueError("Stale M21 forecasts")
    bars, _, _ = load(
        {s + ".H4": {"file": f} for s, f in json.loads(snapshot).items()}, "H4"
    )
    bars = {s: b.loc[: pd.Timestamp(t, unit="s", tz="UTC")] for s, b in bars.items()}
    now = int(time.time())
    live = (
        not preview
        and source["origin"] == "prospective"
        and plan["registered"] < t <= source["issued"] <= now <= t + 900
    )
    path = HOME / f"{ENGINE}-{t}.json"
    if not path.exists():
        atomic(
            path,
            {
                "origin": "prospective" if live else "snapshot",
                "cutoff": t,
                "issued": now,
                "rows": [
                    forecast(r, plan["models"][str(r["bars"])])
                    for r in source["rows"]
                    if r["kind"] == 3
                ],
            },
        )
    horizon.settle(bars, SimpleNamespace(HOME=HOME, ENGINE=ENGINE, evaluate=evaluate))
    with sqlite3.connect(HOME / "results.sqlite") as db:
        records = [
            (n, json.loads(p))
            for n, p in db.execute(
                "select n,payload from results where engine=?", (ENGINE,)
            )
        ]
    atomic(
        HOME / "latest.json",
        {
            **plan,
            "forward": report(records),
            "batch": json.loads(path.read_text()),
        },
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

"""M24 close-confirmed breakout exits on frozen M23 entries."""

import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import followthrough as f
from . import horizon
from . import quality as q
from .feed import ROOT, atomic
from .rules import VERSION, load

HOME = ROOT / "capture"
ENGINE = "capture-v1"


RULES = ("Timed", "Fixed", "Adaptive", "Trail", "Fade", "Protect", "Combined")


def target(r):
    return float(np.clip(0.75 * r["remaining"], 0.5, 2))


def evaluate(r, c, atr, i, n, core):
    path = c[i : i + n + 1]
    q.outcome(r, path)
    moves = r["d"] * (path[1:] - path[1]) / r["atr"]
    goal = target(r)
    exits = {}
    high = 0.0
    for j, x in enumerate(moves[:-1]):
        high = max(high, x)
        triggers = {
            "Fixed": x >= 1,
            "Adaptive": x >= goal,
            "Trail": high >= 0.75 and high - x >= 0.5,
            "Fade": high >= 0.5 and j >= 2 and x < moves[j - 1] < moves[j - 2],
            "Protect": high >= 1 and x <= 0.25,
        }
        for name, hit in triggers.items():
            if hit:
                exits.setdefault(name, j + 1)
                if name != "Fixed":
                    exits.setdefault("Combined", j + 1)
    result = {"selected": r["selected"], "peak": float(max(moves)), "goal": goal}
    for name in RULES:
        k = exits.get(name, n - 1)
        result[name] = [float(moves[k]), k, float(max(moves[: k + 1]))]
    return result


def summarize(rows):
    result = {}
    for name in RULES:

        def avg(fn, rule=name):
            return float(np.mean([fn(*r[rule], r) for r in rows])) if rows else None

        result[name] = {
            "count": len(rows),
            "gross": avg(lambda x, k, h, r: x),
            "lift": avg(lambda x, k, h, r: x - r["Timed"][0]),
            "wins": avg(lambda x, k, h, r: x > 0),
            "early": avg(lambda x, k, h, r: k < r["Timed"][1]),
            "duration": avg(lambda x, k, h, r: k),
            "giveback": avg(lambda x, k, h, r: h - x),
            "missed": avg(lambda x, k, h, r: r["peak"] - h),
            "loss": avg(lambda x, k, h, r: h >= 1 and x <= 0),
            "goal": avg(lambda x, k, h, r: r["goal"]),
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


def replay(periods):
    training = {}
    windows = []
    test = []
    for j, period in enumerate(periods):
        quality = {
            k: q.fit([(r, y["held"]) for r, y in rows]) for k, rows in training.items()
        }
        frozen = f.models(training) if j >= 2 else {}
        records = []
        for r, c in period:
            if r["kind"] != 3:
                continue
            n = r["bars"]
            y = f.outcome(r, c)
            if j >= 2:
                scored = f.forecast(q.predict(r, quality[n]), frozen[str(n)])
                records.append((n, evaluate(scored, c, None, 0, n, 0)))
            training.setdefault(n, []).append((r, y))
        if j >= 2:
            windows.append(report(records))
            test.extend(records)
    return {"test": report(test), "periods": windows}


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
    prior = json.loads((f.HOME / "plan.json").read_text())
    for section, baseline in zip(
        [study["test"], *study["periods"]],
        [prior["test"], *prior["periods"]],
        strict=True,
    ):
        for n, groups in section.items():
            for cohort, table in groups.items():
                old = baseline[n][cohort]["Immediate"]
                timed = table["Timed"]
                if timed["count"] != old["count"] or (
                    old["count"] and not np.isclose(timed["gross"], old["gross"])
                ):
                    raise ValueError("Unmatched M23 sample")
    atomic(
        HOME / "plan.json",
        {**study, "registered": int(time.time()), "digest": digest()},
    )


def digest():
    return [
        q.digest(Path(p)) for p in (__file__, f.__file__, q.__file__, horizon.__file__)
    ]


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
    source = json.loads((f.HOME / "latest.json").read_text())["batch"]
    if source["cutoff"] != t:
        raise ValueError("Stale M23 forecasts")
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
                    {**r, "goal": target(r)} for r in source["rows"] if r["kind"] == 3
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

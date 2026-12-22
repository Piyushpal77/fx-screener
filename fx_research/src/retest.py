"""M22 matched breakout entry experiments using M21's earlier-period scores."""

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
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "breakout_entries"
ENGINE = "retest-v2"
MODES = ("Immediate", "Skip stretched", "Retest", "Hybrid")
COST = 0.05


def stretched(r):
    return r["d"] * (r["price"] - r["level"]) / r["atr"] > 0.75 or r["x"][2] > 2.5


def timing(r, c, mode):
    """Return entry index and status using only completed closes."""
    if mode not in MODES:
        raise ValueError(mode)
    if mode == "Skip stretched" and stretched(r):
        return None, "Excluded"
    if mode == "Immediate" or (mode != "Retest" and not stretched(r)):
        return (1, "Filled") if len(c) > 1 else (None, "Next close")
    limit = min(6, r["bars"] - 2)
    x = r["d"] * (np.asarray(c) - r["level"]) / r["atr"]
    touched = False
    for j in range(1, min(len(x), limit + 1)):
        if x[j] < -0.25:
            return None, "Invalidated"
        if touched and 0.25 < x[j] <= 0.75 and x[j] > x[j - 1]:
            return (j + 1, "Filled") if len(x) > j + 1 else (None, "Next close")
        if abs(x[j]) <= 0.25:
            touched = True
    if len(x) > limit:
        return None, "Expired"
    return None, "Await rebound" if touched else "Await retest"


def evaluate(r, c, atr, i, n, core):
    path = c[i : i + n + 1]
    result = {
        "call": int(r["selected"]),
        "extended": int(stretched(r)),
        "sustained": q.outcome(r, path)["success"],
    }
    for m in MODES:
        j, _ = timing(r, path, m)
        result[m + " entry"] = j or 0
        result[m + " gross"] = (
            float(r["d"] * (path[-1] - path[j]) / r["atr"]) if j else 0.0
        )
    return result


def summarize(rows):
    result = {}
    for m in MODES:
        fills = [r for r in rows if r[m + " entry"]]
        missed = [r for r in rows if not r[m + " entry"]]
        total = sum(r[m + " gross"] for r in fills)

        def per(value):
            return value / len(rows) if rows else None

        def share(key, group=fills):
            return sum(r[key] for r in group) / len(group) if group else None

        result[m] = {
            "count": len(rows),
            "fills": len(fills),
            "gross": per(total),
            "stress": per(total - COST * len(fills)),
            "entry": share(m + " entry"),
            "perFill": share(m + " gross"),
            "held": share("sustained"),
            "wins": sum(r[m + " gross"] > 0 for r in fills) / len(fills)
            if fills
            else None,
            "timing": per(sum(r[m + " gross"] - r["Immediate gross"] for r in fills)),
            "avoid": per(-sum(r["Immediate gross"] for r in missed)),
        }
    return result


def report(records):
    result = {}
    for n in horizon.STEPS:
        rows = [r for k, r in records if n == k]
        result[str(n)] = {
            "All": summarize(rows),
            "Selected": summarize([r for r in rows if r["call"]]),
            "Stretched": summarize([r for r in rows if r["extended"]]),
            "Regular": summarize([r for r in rows if not r["extended"]]),
        }
    return result


def replay(periods):
    training = {}
    windows = []
    test = []
    for j, period in enumerate(periods):
        models = {k: q.fit(v) for k, v in training.items()}
        records = []
        for r, c in period:
            if r["kind"] != 3:
                continue
            n = r["bars"]
            scored = q.predict(r, models.get(n))
            y = evaluate(scored, c, None, 0, n, 0)
            training.setdefault(n, []).append((r, y["sustained"]))
            if j >= 2:
                records.append((n, y))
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
                    {**r, "extended": stretched(r)}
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
    active = []
    for f in HOME.glob(ENGINE + "-*.json"):
        batch = json.loads(f.read_text())
        start = batch["cutoff"]
        if start != t and (batch["origin"] != "prospective" or t - start > 12 * 86400):
            continue
        dates = grid("H4", start, t)
        for r in batch["rows"]:
            if len(dates) >= r["bars"]:
                continue
            s = r["symbol"]
            idx = pd.to_datetime([start, *dates], unit="s", utc=True)
            c = (
                bars[s].Close.reindex(idx).to_numpy()
                if s in bars
                else np.array([np.nan])
            )
            valid = np.isfinite(c).all() and c[0] == r["price"]
            active.append(
                {
                    **r,
                    "start": start,
                    "age": len(dates),
                    "status": {
                        m: timing(r, c, m)[1] if valid else "Data gap" for m in MODES
                    },
                }
            )
    atomic(
        HOME / "latest.json",
        {
            **plan,
            "active": active,
            "forward": report(records),
            "batch": json.loads(path.read_text()),
        },
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

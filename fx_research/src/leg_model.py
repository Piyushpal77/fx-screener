"""M28 currency-conditioned directions and pair-excluded confirmation."""

import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import cross_engine as cross
from . import regime_lab as lab
from .confidence import digest
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "leg_model"
CCY = cross.CURRENCIES


def breadth(symbol, moves):
    legs = []
    for c in (symbol[:3], symbol[3:]):
        peers = [
            v * (1 if p[:3] == c else -1)
            for p, v in moves.items()
            if c in (p[:3], p[3:])
            and p not in (symbol, symbol[3:] + symbol[:3])
            and np.isfinite(v)
        ]
        if len(peers) < 4:
            return None
        legs.append(float(np.mean(peers)))
    return (legs[0] - legs[1]) / 2


def panels(bars, t):
    idx = pd.to_datetime(grid("H4", t - 900 * 86400, t)[-2250:], unit="s", utc=True)
    close = pd.DataFrame({s: b.Close.reindex(idx) for s, b in bars.items()})
    recent = np.sign(close.diff(3)).where(close.rolling(4).count() == 4)
    prior = recent.shift(3)
    return {
        int(stamp.timestamp()): (
            recent.loc[stamp].to_dict(),
            prior.loc[stamp].to_dict(),
        )
        for stamp in idx
    }


def features(r):
    v = r["votes"]
    rev = v["Mean reversion"] if r["regime"] == "Exhaustion risk" else 0
    common = [
        v["Momentum"],
        v["Moving average"],
        v["Mean reversion"],
        rev,
        v["Donchian"],
    ]
    x = common.copy()
    for c in CCY:
        side = int(r["symbol"][:3] == c) - int(r["symbol"][3:] == c)
        x.extend([side, *[abs(side) * a for a in common]])
    return x


def fit(rows):
    result = {}
    for n in lab.horizon.STEPS:
        sample = [r for r in rows if r["n"] == n]
        x = np.array([features(r) for r in sample], float)
        y = np.sign([r["payoff"] for r in sample])

        def solve(z, target=y):
            return np.linalg.solve(
                z.T @ z + np.eye(z.shape[1]) * 80, z.T @ target
            ).tolist()

        result[str(n)] = [solve(x[:, :5]), solve(x)]
    return result


def forecast(r, models, panels):
    v = r["votes"]
    x = features(r)
    pooled, local = models[str(r["n"])]
    raw = float(np.dot(local, x))

    def direction(value):
        return int(np.sign(value)) if abs(value) >= 0.10 else 0

    d = direction(raw)
    now, old = panels[r["t"]]
    a = breadth(r["symbol"], now)
    b = breadth(r["symbol"], old)
    confirm = int(np.sign(a)) if a is not None and abs(a) >= 0.25 else 0
    turn = confirm if b is not None and confirm * b <= 0 else 0
    rev = x[3]
    m11 = v["M11"]
    votes = {"M11": m11}
    if r["n"] != 6:
        votes["M13 selected"] = v["M13 selected"]
    votes.update(
        {
            "Pooled": direction(np.dot(pooled, x[:5])),
            "Currency model": d,
            "Cross breadth": confirm,
            "Confirmed currency": d if d == confirm else 0,
            "Confirmed M11": m11 if m11 == confirm else 0,
            "Exhaustion reversal": rev,
            "Reversal + rotation": rev if rev == turn else 0,
        }
    )
    return {
        **r,
        "votes": votes,
        "cost": cross.cost(r),
        "breadth": a,
        "prior": b,
        "score": raw,
    }


def report(rows):
    out = {}
    for n in lab.horizon.STEPS:
        out[str(n)] = {}
        for group in ["All", *CCY, "Exhaustion risk"]:
            sample = [
                r
                for r in rows
                if r["n"] == n
                and (
                    group == "All"
                    or group in (r["symbol"][:3], r["symbol"][3:], r["regime"])
                )
            ]
            metrics = cross.metrics(sample)
            for k, m in metrics.items():
                calls = [r for r in sample if r["votes"][k]]
                m["accuracy"] = (
                    sum(r["votes"][k] * r["payoff"] > 0 for r in calls) / len(calls)
                    if calls
                    else None
                )
                m["available"] = sum(r["breadth"] is not None for r in sample)
            out[str(n)][group] = metrics
    return out


def replay(blocks, panel):
    history = []
    tests = []
    periods = []
    for j, block in enumerate(blocks):
        if j >= 2:
            frozen = fit(history)
            scored = [forecast(r, frozen, panel) for r in block["rows"]]
            periods.append(report(scored))
            tests.extend(scored)
        history.extend(block["rows"])
    return {"test": report(tests), "periods": periods, "training": fit(history)}


def signature():
    return {**cross.signature(), "leg": digest(Path(__file__))}


def register(db, data):
    t = data["asof"]
    snapshot = db.execute(
        "select snapshot from cycles where frame='H4' and version=? and cutoff=?",
        (VERSION, t),
    ).fetchone()[0]
    bars, _, _ = load(
        {
            s + ".H4": {"file": f}
            for s, f in json.loads(snapshot).items()
            if s in lab.rotation.PAIRED
        },
        "H4",
    )
    study = replay(data["blocks"], panels(bars, t))
    old = json.loads((cross.HOME / "plan.json").read_text())
    for a, b in zip(
        [study["test"], *study["periods"]], [old["test"], *old["periods"]], strict=True
    ):
        for n, table in a.items():
            for k in ["M11"] if n == "6" else ["M11", "M13 selected"]:
                if any(
                    table["All"][k][key] != val for key, val in b[n]["All"][k].items()
                ):
                    raise ValueError("Unmatched M26 baseline")
    return study


def build(db, preview=False):
    HOME.mkdir(exist_ok=True, parents=True)
    path = HOME / "plan.json"
    if preview and not path.exists():
        data = json.loads((cross.HOME / "history.json").read_text())
        if data["sources"] != lab.sources() or len(data["blocks"]) != 6:
            raise ValueError("Incompatible history")
        study = register(db, data)
        atomic(
            path,
            {
                **study,
                "asof": data["asof"],
                "signature": signature(),
                "registered": int(time.time()),
            },
        )
    plan = json.loads(path.read_text())
    if signature() != plan["signature"]:
        raise ValueError("Protocol changed")
    t, snapshot = db.execute(
        "select cutoff,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    source = json.loads((lab.HOME / "latest.json").read_text())["batch"]
    if t != source["cutoff"]:
        raise ValueError("Stale M15 batch")
    bars, _, _ = load(
        {
            s + ".H4": {"file": f}
            for s, f in json.loads(snapshot).items()
            if s in lab.rotation.PAIRED
        },
        "H4",
    )
    bars = {s: b.loc[: pd.Timestamp(t, unit="s", tz="UTC")] for s, b in bars.items()}
    panel = panels(bars, t)
    rows = [forecast(r, plan["training"], panel) for r in source["rows"]]
    now = int(time.time())
    live = (
        not preview
        and source["origin"] == "prospective"
        and plan["registered"] < t <= source["issued"] <= now <= t + 900
    )
    batch = {
        "cutoff": t,
        "issued": now,
        "origin": "prospective" if live else "snapshot",
        "rows": rows,
    }
    with sqlite3.connect(HOME / "study.sqlite") as store:
        saved = lab.track(store, batch, bars)
        forward = report(
            [json.loads(p) for (p,) in store.execute("select payload from results")]
        )
    atomic(HOME / "latest.json", {**plan, **saved, "forward": forward})


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

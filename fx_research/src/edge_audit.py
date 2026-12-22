"""M27 walk-forward reliability audit and cost-aware abstention."""

import json
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import cross_engine as cross
from . import quality as q
from . import regime_lab as lab
from .confidence import digest
from .feed import ROOT, atomic
from .rules import VERSION, load

HOME = ROOT / "edge_audit"
REGIMES = lab.rotation.REGIMES
ENGINES = {6: ("M11",), 12: ("M11", "M13 selected"), 30: ("M11", "M13 selected")}


def features(r, k):
    d = r["votes"][k]
    return (
        [int(r["regime"] == g) for g in REGIMES]
        + [
            d * r["votes"][v]
            for v in (
                "Momentum",
                "Moving average",
                "Currency differential",
                "Core",
                "M10",
                "M14",
            )
        ]
        + [min(1.0, r["cost"])]
    )


def fit(rows, k):
    x = np.array([[1, *features(r, k)] for r in rows], float)
    y = np.array([r["payoff"] * r["votes"][k] for r in rows])
    logistic = q.fit(
        [
            ({"x": features(r, k)}, int(g > r["cost"]))
            for r, g in zip(rows, y, strict=True)
        ]
    )
    if not logistic:
        raise ValueError("Insufficient training calls")
    inv = np.linalg.inv(x.T @ x + np.diag([0] + [40] * (x.shape[1] - 1)))
    beta = inv @ x.T @ y
    clusters = defaultdict(lambda: np.zeros(len(beta)))
    for r, v in zip(rows, x * (y - x @ beta)[:, None], strict=True):
        clusters[r["t"]] += v
    z = np.array(list(clusters.values())) @ inv
    return {
        "logistic": logistic,
        "beta": beta.tolist(),
        "cov": (z.T @ z).tolist(),
        "dates": len(clusters),
    }


def train(rows):
    return {
        str(n): {
            k: fit([r for r in rows if r["n"] == n and r["votes"][k]], k) for k in names
        }
        for n, names in ENGINES.items()
    }


def predict(r, models):
    audit = {}
    for k in ENGINES[r["n"]]:
        if not r["votes"][k]:
            continue
        m = models[str(r["n"])][k]
        values = features(r, k)
        x = np.array([1, *values])
        edge = float(x @ m["beta"] - r["cost"])
        se = float(np.sqrt(max(0, x @ m["cov"] @ x)))
        p = q.predict({"x": values}, m["logistic"])["score"]
        audit[k] = {
            "edge": edge,
            "se": se,
            "p": p,
            "prior": m["logistic"]["prior"],
            "reason": "Nonpositive edge"
            if edge <= 0
            else "Limited dates"
            if m["dates"] < 12
            else "Uncertain"
            if edge <= se
            else "Keep",
        }
    return {**r, "audit": audit}


def summarize(rows, k):
    calls = []
    for r in rows:
        if k not in r["audit"]:
            continue
        d = r["votes"][k]
        gross = d * r["payoff"]
        net = gross - r["cost"]
        failure = (
            "Win"
            if net > 0
            else "Cost"
            if gross > 0
            else "Delay"
            if d * r["move"] > 0
            else "Direction"
        )
        calls.append(
            {
                **r["audit"][k],
                "net": net,
                "stress": net - r["cost"],
                "failure": failure,
                "t": r["t"],
            }
        )
    result = {}
    for name, group in {
        "Original": calls,
        "Positive edge": [r for r in calls if r["edge"] > 0],
        "Buffered": [r for r in calls if r["reason"] == "Keep"],
        "Avoided": [r for r in calls if r["reason"] != "Keep"],
    }.items():

        def avg(fn, items=group):
            return sum(fn(r) for r in items) / len(items) if items else None

        result[name] = {
            "count": len(rows),
            "calls": len(group),
            "dates": len({r["t"] for r in group}),
            "net": sum(r["net"] for r in group) / len(rows) if rows else None,
            "stress": sum(r["stress"] for r in group) / len(rows) if rows else None,
            "per": avg(lambda r: r["net"]),
            "expected": avg(lambda r: r["edge"]),
            "prob": avg(lambda r: r["p"]),
            "wins": avg(lambda r: r["net"] > 0),
            "brier": avg(lambda r: (r["p"] - (r["net"] > 0)) ** 2),
            "prior": avg(lambda r: (r["prior"] - (r["net"] > 0)) ** 2),
            **{
                f: sum(r["failure"] == f for r in group)
                for f in ("Direction", "Delay", "Cost", "Win")
            },
        }
    return result


def report(rows):
    return {
        str(n): {
            k: {
                g: summarize(
                    [
                        r
                        for r in rows
                        if r["n"] == n and (g == "All" or g == r["regime"])
                    ],
                    k,
                )
                for g in ("All", *REGIMES)
            }
            for k in names
        }
        for n, names in ENGINES.items()
    }


def replay(blocks):
    history = []
    tests = []
    periods = []
    for j, b in enumerate(blocks):
        rows = [cross.prepare(r) for r in b["rows"]]
        if j >= 2:
            models = train(history)
            scored = [predict(r, models) for r in rows]
            periods.append(report(scored))
            tests.extend(scored)
        history.extend(rows)
    return {"test": report(tests), "periods": periods, "training": train(history)}


def signature():
    return {
        **cross.signature(),
        "audit": digest(Path(__file__)),
        "quality": digest(Path(q.__file__)),
    }


def verify(study):
    prior = json.loads((cross.HOME / "plan.json").read_text())
    for section, base in zip(
        [study["test"], *study["periods"]],
        [prior["test"], *prior["periods"]],
        strict=True,
    ):
        for n, by_engine in section.items():
            for k, groups in by_engine.items():
                old = base[n]["All"][k]
                original = groups["All"]["Original"]
                if any(
                    old[a] != original[a] for a in ("count", "calls")
                ) or not np.isclose(old["net"], original["net"]):
                    raise ValueError("M26 baseline mismatch")


def build(db, preview=False):
    HOME.mkdir(exist_ok=True, parents=True)
    path = HOME / "plan.json"
    if preview and not path.exists():
        data = json.loads((cross.HOME / "history.json").read_text())
        if data["sources"] != lab.sources() or len(data["blocks"]) != 6:
            raise ValueError("Incompatible history")
        study = replay(data["blocks"])
        verify(study)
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
    rows = [predict(cross.prepare(r), plan["training"]) for r in source["rows"]]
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

"""Cross-engine walk-forward comparison on the M15 common observation grid."""

import json
import sqlite3
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from . import regime_lab as lab
from .confidence import digest
from .cross_history import HOME
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

BLEND = "Consensus"
CHOOSE = "Currency choice"
FILTER = "Agreement"
CURRENCIES = sorted(
    {s[:3] for s in lab.rotation.PAIRED} | {s[3:] for s in lab.rotation.PAIRED}
)
FAMILIES = (
    "Momentum",
    "Moving average",
    "Mean reversion",
    "Currency differential",
    "Core",
    "M11",
    "M14",
)


@lru_cache(maxsize=8192)
def schedule(t, n):
    dates = grid("H4", t, t + 14 * 86400)
    return dates[0], dates[n - 1]


def cost(r):
    s = r["symbol"]
    pip = 0.01 if s.endswith("JPY") else 0.0001
    spread = 1 if "USD" in s else 2.5 if "NZD" in s or "GBP" in s else 1.8
    a, b = schedule(r["t"], r["n"])
    # Illustrative round trip on a spread-only account, plus adverse carry.
    return ((spread + 0.4) * pip + r["price"] * 0.03 * (b - a) / (365 * 86400)) / r[
        "atr"
    ]


def prepare(r):
    votes = {
        k: v for k, v in r["votes"].items() if k not in (lab.ROUTE, "Random direction")
    }
    active = [votes[k] for k in FAMILIES if votes[k]]
    total = sum(active)
    votes[BLEND] = (
        int(np.sign(total)) if len(active) >= 3 and 3 * abs(total) >= len(active) else 0
    )
    return {**r, "votes": votes, "cost": cost(r)}


def metrics(rows):
    if not rows:
        return {}
    out = {}
    for k in rows[0]["votes"]:
        calls = [r for r in rows if r["votes"][k]]
        count = len(calls)
        gross = sum(r["payoff"] * r["votes"][k] for r in calls) / len(rows)
        fee = sum(r["cost"] for r in calls) / len(rows)
        out[k] = {
            "count": len(rows),
            "calls": count,
            "dates": len({r["t"] for r in calls}),
            "gross": gross,
            "cost": fee,
            "net": gross - fee,
            "stress": gross - 2 * fee,
            "hit": sum(r["payoff"] * r["votes"][k] > r["cost"] for r in calls) / count
            if calls
            else None,
        }
    return out


def report(rows):
    return {
        str(n): {
            c: metrics(
                [
                    r
                    for r in rows
                    if r["n"] == n
                    and (c == "All" or c in (r["symbol"][:3], r["symbol"][3:]))
                ]
            )
            for c in ["All", *CURRENCIES]
        }
        for n in lab.horizon.STEPS
    }


def select(r, tables):
    s = r["symbol"]
    a, b = [tables[str(r["n"])][leg] for leg in (s[:3], s[3:])]
    scores = {}
    for k in a.keys() & b.keys():
        if (
            k == BLEND
            or min(a[k]["calls"], b[k]["calls"]) < 20
            or min(a[k]["dates"], b[k]["dates"]) < 6
        ):
            continue
        scores[k] = (a[k]["net"] + b[k]["net"]) / 2
    top = max(scores.values(), default=0)
    winners = [k for k, v in scores.items() if v == top and v > 0]
    engine = winners[0] if len(winners) == 1 else None
    d = r["votes"].get(engine, 0)
    return {
        **r,
        "choice": engine,
        "votes": {**r["votes"], CHOOSE: d, FILTER: d if d == r["votes"][BLEND] else 0},
    }


def replay(blocks):
    history = []
    tests = []
    periods = []
    for j, block in enumerate(blocks):
        rows = [prepare(r) for r in block["rows"]]
        if j >= 2:
            frozen = report(history)
            scored = [select(r, frozen) for r in rows]
            periods.append(report(scored))
            tests.extend(scored)
        history.extend(rows)
    return {"test": report(tests), "periods": periods, "training": report(history)}


def signature():
    return {
        **lab.sources(),
        "cross": digest(Path(__file__)),
        "history": digest(Path(__file__).with_name("cross_history.py")),
    }


def build(db, preview=False):
    path = HOME / "plan.json"
    if preview and not path.exists():
        data = json.loads((HOME / "history.json").read_text())
        if data["sources"] != lab.sources() or len(data["blocks"]) != 6:
            raise ValueError("Incompatible history")
        study = replay(data["blocks"])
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
    rows = [select(prepare(r), plan["training"]) for r in source["rows"]]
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

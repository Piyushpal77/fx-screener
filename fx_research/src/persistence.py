"""Currency-conditioned reversal persistence on M16 exhaustion calls."""

import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import reversal as rev
from .feed import CCY, ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "persistence_v2"
ENGINE = "persistence-v2"
LABELS = ("Sustained", "Pullback", "Continuation", "Mixed")


def label(path):
    if len(path) != 12 or not np.isfinite(path).all():
        raise ValueError("Incomplete outcome")
    if path[-1] >= 1 and sum(path[-3:] >= 1) >= 2:
        return LABELS[0]
    if max(path) >= 0.5 and path[-1] <= 0:
        return LABELS[1]
    if max(path) < 0.5 and path[-1] <= -0.5:
        return LABELS[2]
    return LABELS[3]


def setup(r, bars):
    t, s, d = r["t"], r["symbol"], r["d"]
    dates = grid("H4", t - 12 * 86400, t)[-20:]
    if s not in bars or len(dates) != 20:
        return None
    b = bars[s].reindex(pd.to_datetime(dates, unit="s", utc=True))
    if (
        b.Close.iloc[-1] != r["price"]
        or not np.isfinite(b[["Close", "High", "Low"]]).all().all()
    ):
        return None
    c = b.Close.to_numpy()
    a = r["atr"]
    stretch = d * (c.mean() - c[-1]) / a
    trend = d * (c[-13] - c[-1]) / a
    slowdown = d * ((c[-1] - c[-4]) - (c[-4] - c[-7])) / a
    rejection = (c[-1] - b.Low.iloc[-1] if d > 0 else b.High.iloc[-1] - c[-1]) / a
    if stretch < 2.5 or trend <= 0:
        return None
    fading = slowdown > 0 and rejection >= 0.25
    return {
        "symbol": s,
        "t": t,
        "d": d,
        "price": r["price"],
        "atr": a,
        "bars": 12,
        "core": 0,
        "stretch": float(stretch),
        "trend": float(trend),
        "slowdown": float(slowdown),
        "rejection": float(rejection),
        "fading": bool(fading),
    }


def checkpoint(r, prices):
    x = r["d"] * (prices[1:4] - r["price"]) / r["atr"]
    if len(x) != 3 or not np.isfinite(x).all():
        raise ValueError("Missing checkpoint")
    if x[-1] >= 0.5:
        return "Sustained"
    if max(x) >= 0.5 and x[-1] <= 0:
        return "Pullback"
    if x[-1] <= -0.5:
        return "Continuation"
    return "Mixed"


def fit(rows):
    counts = {}
    for r in rows:
        key = str(int(r["fading"]))
        s = r["symbol"]
        for group in (
            "All",
            key,
            key + s[:3] + str(r["d"]),
            key + s[3:] + str(-r["d"]),
        ):
            counts.setdefault(group, [0] * 4)[LABELS.index(r["actual"])] += 1
    return counts


def predict(r, counts):
    def shrink(k, prior, weight):
        x = np.array(counts.get(k, [0] * 4))
        return (x + weight * prior) / (x.sum() + weight), int(x.sum())

    key = str(int(r["fading"]))
    overall, _ = shrink("All", np.full(4, 0.25), 4)
    pool, _ = shrink(key, overall, 16)
    base, n = shrink(key + r["symbol"][:3] + str(r["d"]), pool, 12)
    quote, m = shrink(key + r["symbol"][3:] + str(-r["d"]), pool, 12)
    scores = (base + quote) / 2
    return {
        **r,
        "support": [n, m],
        "scores": scores.tolist(),
        "pooled": pool.tolist(),
        "forecast": LABELS[scores.argmax()],
        "selected": bool(min(n, m) >= 5 and scores[0] >= 0.5),
    }


def evaluate(r, c, atr, i, n, core):
    path = r["d"] * (c[i + 1 : i + n + 1] - c[i]) / atr[i]
    actual = label(path)
    target = np.eye(4)[LABELS.index(actual)]
    return {
        "actual": actual,
        "hit": int(actual == r["forecast"]),
        "base_hit": int(np.argmax(r["pooled"]) == LABELS.index(actual)),
        "brier": float(np.sum((target - r["scores"]) ** 2)),
        "base_brier": float(np.sum((target - r["pooled"]) ** 2)),
        "gross": float(path[-1] - path[0]),
        "call": int(r["selected"]),
        "symbol": r["symbol"],
        "fading": r["fading"],
    }


def metrics(rows):
    checked = [r for r in rows if "check" in r]
    holds = [r for r in checked if r["check"] == "Sustained"]
    selected = [r for r in rows if r["call"]]

    def mean(k):
        return sum(r[k] for r in rows) / len(rows) if rows else None

    return {
        "count": len(rows),
        "checked": len(checked),
        "later": sum(r["check"] == r["actual"] for r in checked) / len(checked)
        if checked
        else None,
        "holds": len(holds),
        "held": sum(r["actual"] == "Sustained" for r in holds) / len(holds)
        if holds
        else None,
        "kept": len(selected),
        "precision": sum(r["actual"] == "Sustained" for r in selected) / len(selected)
        if selected
        else None,
        "policy": sum(r["gross"] for r in selected) / len(rows) if rows else None,
        **{k: mean(k) for k in ("hit", "base_hit", "brier", "base_brier", "gross")},
        **{k: sum(r["actual"] == k for r in rows) for k in LABELS},
    }


def report(rows):
    return {
        "All": metrics(rows),
        **{k: metrics([r for r in rows if k in r["symbol"]]) for k in CCY},
        "Fading": metrics([r for r in rows if r["fading"]]),
        "Other": metrics([r for r in rows if not r["fading"]]),
    }


def register(bars, signals):
    data = json.loads((rev.conf.HOME / "history.json").read_text())
    training = []
    tests = []
    periods = []
    for j, block in enumerate(data["blocks"]):
        model = fit(training)
        examples = []
        results = []
        for r in block["rows"]:
            if r["setup"] != rev.SETUP:
                continue
            s, t = r["symbol"], r["t"]
            dates = grid("H4", t, min(block["end"], t + 12 * 86400))[:12]
            if len(dates) != 12:
                continue
            stamp = pd.Timestamp(t, unit="s", tz="UTC")
            row = setup(
                {
                    **r,
                    "price": float(bars[s].at[stamp, "Close"]),
                    "atr": float(signals[s].at[stamp, "atr"]),
                },
                bars,
            )
            if not row:
                continue
            c = (
                bars[s]
                .Close.reindex(pd.to_datetime([t, *dates], unit="s", utc=True))
                .to_numpy()
            )
            if not np.isfinite(c).all():
                continue
            result = evaluate(predict(row, model), c, [row["atr"]], 0, 12, 0)
            result["check"] = checkpoint(row, c)
            results.append(result)
            examples.append({**row, "actual": result["actual"]})
        if j >= 2:
            tests.extend(results)
            periods.append(metrics(results))
        training.extend(examples)
    atomic(
        HOME / "plan.json",
        {
            "model": fit(training),
            "periods": periods,
            "test": report(tests),
            "registered": int(time.time()),
            "digest": rev.conf.digest(Path(__file__)),
        },
    )


def build(ledger, preview=False):
    HOME.mkdir(exist_ok=True, parents=True)
    t, snapshot = ledger.execute(
        "select cutoff,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    bars, _, signals = load(
        {s + ".H4": {"file": p} for s, p in json.loads(snapshot).items()}, "H4"
    )
    if preview and not (HOME / "plan.json").exists():
        register(bars, signals)
    plan = json.loads((HOME / "plan.json").read_text())
    if plan["digest"] != rev.conf.digest(Path(__file__)):
        raise ValueError("Model changed")
    batch = json.loads((rev.HOME / "latest.json").read_text())["batch"]
    if batch["t"] != t:
        raise ValueError("Stale M17 cycle")
    rows = [predict(x, plan["model"]) for r in batch["calls"] if (x := setup(r, bars))]
    now = int(time.time())
    live = (
        not preview
        and batch["live"]
        and plan["registered"] < t <= batch["issued"] <= now <= t + 900
    )
    path = HOME / f"{ENGINE}-{t}.json"
    if not path.exists():
        atomic(
            path,
            {
                "cutoff": t,
                "issued": now,
                "origin": "prospective" if live else "snapshot",
                "rows": rows,
            },
        )
    saved = json.loads(path.read_text())
    store = HOME / "study.sqlite"
    with sqlite3.connect(store) as db:
        db.execute(
            "create table if not exists checks(t integer,s text,p text,primary key(t,s))"
        )
        db.execute(
            "create table if not exists results(t integer,s text,p text,primary key(t,s))"
        )
        done = set(db.execute("select t,s from results"))
        pending = 0
        for f in HOME.glob(ENGINE + "-*.json"):
            b = json.loads(f.read_text())
            if b["origin"] != "prospective":
                continue
            for r in b["rows"]:
                key = (r["t"], r["symbol"])
                if key in done:
                    continue
                pending += 1
                dates = grid("H4", r["t"], min(t, r["t"] + 12 * 86400))[:12]
                if len(dates) < 3 or r["symbol"] not in bars:
                    continue
                c = (
                    bars[r["symbol"]]
                    .Close.reindex(pd.to_datetime([r["t"], *dates], unit="s", utc=True))
                    .to_numpy()
                )
                if not np.isfinite(c).all() or c[0] != r["price"]:
                    continue
                if len(dates) == 3 and dates[-1] == t and live:
                    db.execute(
                        "insert or ignore into checks values(?,?,?)",
                        (*key, checkpoint(r, c)),
                    )
                if len(dates) != 12:
                    continue
                result = evaluate(r, c, [r["atr"]], 0, 12, 0)
                check = db.execute(
                    "select p from checks where t=? and s=?", key
                ).fetchone()
                if check:
                    result["check"] = check[0]
                db.execute(
                    "insert into results values(?,?,?)", (*key, json.dumps(result))
                )
                pending -= 1
        forward = report(
            [json.loads(p) for (p,) in db.execute("select p from results")]
        )
        active = [
            {"symbol": s, "t": t0, "check": v}
            for t0, s, v in db.execute(
                "select t,s,p from checks where (t,s) not in (select t,s from results)"
            )
        ]
    atomic(
        HOME / "latest.json",
        {
            "batch": saved,
            "active": active,
            "pending": pending,
            "forward": forward,
            "test": plan["test"],
            "periods": plan["periods"],
        },
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

"""M29 delayed confirmation and post-cost movement forecasts."""

import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import cross_engine as cross
from . import leg_model
from . import regime_lab as lab
from .confidence import digest
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "move_lab"
FAMILIES = ("M11", "Exhaustion")
RULES = ("Immediate", "Net screen", "Confirm 3", "Confirm 6", "Screen + confirm")


def direction(r, family):
    if family == "M11":
        return r["votes"]["M11"]
    return r["votes"]["Mean reversion"] if r["regime"] == "Exhaustion risk" else 0


def features(r, d):
    v = r["votes"]
    return (
        [
            d * v[k]
            for k in (
                "Momentum",
                "Moving average",
                "Mean reversion",
                "M10",
                "Core",
                "M14",
            )
        ]
        + [int(r["regime"] == g) for g in lab.rotation.REGIMES]
        + [r["cost"]]
    )


def fit(samples):
    result = {}
    for n in lab.horizon.STEPS:
        result[str(n)] = {}
        for family in FAMILIES:
            group = [r for r in samples if r["n"] == n and r["family"] == family]
            if len(group) < 20:
                result[str(n)][family] = None
                continue
            x = np.array([[1, *r["x"]] for r in group])
            y = np.array(
                [
                    [
                        r["Immediate"]["gross"],
                        r["Immediate"]["peak"],
                        float(r["Immediate"]["net"] > 0),
                    ]
                    for r in group
                ]
            )
            beta = np.linalg.solve(
                x.T @ x + np.diag([0] + [40] * (x.shape[1] - 1)), x.T @ y
            )
            result[str(n)][family] = {
                "beta": beta.tolist(),
                "count": len(group),
                "mean": float(y[:, 1].mean()),
            }
    return result


def predict(r, models):
    calls = {}
    cost = cross.cost(r)
    for family in FAMILIES:
        d = direction(r, family)
        if not d:
            continue
        x = features({**r, "cost": cost}, d)
        model = models[str(r["n"])][family] if models else None
        call = {
            "x": x,
            "d": d,
            "family": family,
            "n": r["n"],
            "keep": False,
            "peak": None,
            "win": None,
            "net": None,
            "mean": None,
        }
        if model:
            gross, peak, win = np.r_[1, x] @ model["beta"]
            call.update(
                peak=max(0.0, float(peak)),
                win=float(np.clip(win, 0, 1)),
                net=float(gross - cost),
                keep=bool(gross > 2 * cost and win >= 0.5),
                mean=model["mean"],
            )
        calls[family] = call
    return {**r, "calls": calls, "cost": cost}


def confirmation(x, window, n):
    # A 0.5 ATR recovery from the running low with two improving closes.
    for j in range(2, min(window, n - 2, len(x) - 1) + 1):
        if x[j] > x[j - 1] > x[j - 2] and x[j] - min(x[:j]) >= 0.5:
            return j + 1
    return None


def evaluate(r, c):
    n = r["n"]
    if len(c) != n + 1 or c[0] != r["price"] or not np.isfinite(c).all():
        raise ValueError("Incomplete or revised path")
    results = []
    for call in r["calls"].values():
        x = call["d"] * (c - c[0]) / r["atr"]
        short = confirmation(x, 3, n)
        long = confirmation(x, 6, n)
        row = call.copy()
        for name, j in zip(
            RULES,
            [
                1,
                1 if call["keep"] else None,
                short,
                long,
                long if call["keep"] else None,
            ],
            strict=True,
        ):
            if j is None:
                row[name] = None
                continue
            # Shift the entry clock while keeping the M26 original-price cost convention.
            fee = (
                r["cost"]
                if j == 1
                else cross.cost(
                    {**r, "t": cross.schedule(r["t"], j - 1)[1], "n": n - j + 1}
                )
            )
            gross = float(x[-1] - x[j])
            row[name] = {
                "gross": gross,
                "peak": float(max(x[j:]) - x[j]),
                "entry": j,
                "net": gross - fee,
                "stress": gross - 2 * fee,
            }
        results.append(row)
    return results


def summarize(rows, count):
    table = {}
    for rule in RULES:
        filled = [r[rule] for r in rows if r[rule] is not None]

        def avg(fn, group=filled):
            return sum(fn(r) for r in group) / len(group) if group else None

        table[rule] = {
            "count": count,
            "signals": len(rows),
            "fills": len(filled),
            "entry": avg(lambda r: r["entry"]),
            "peak": avg(lambda r: r["peak"]),
            "accuracy": avg(lambda r: r["gross"] > 0),
            "wins": avg(lambda r: r["net"] > 0),
            "per": avg(lambda r: r["net"]),
            "net": sum(r["net"] for r in filled) / count if count else None,
            "stress": sum(r["stress"] for r in filled) / count if count else None,
        }
    scored = [r for r in rows if r["peak"] is not None]
    table["Immediate"].update(
        predicted=avg(lambda r: r["peak"], scored),
        win=avg(lambda r: r["win"], scored),
        scored=len(scored),
        mae=avg(lambda r: abs(r["peak"] - r["Immediate"]["peak"]), scored),
        reference=avg(lambda r: abs(r["mean"] - r["Immediate"]["peak"]), scored),
    )
    return table


def report(records):
    out = {}
    for n in lab.horizon.STEPS:
        group = [v for k, v in records if k == n]
        out[str(n)] = {
            family: summarize(
                [r for calls in group for r in calls if r["family"] == family],
                len(group),
            )
            for family in FAMILIES
        }
    return out


def replay(blocks, bars, t):
    dates = grid("H4", t - 900 * 86400, t)
    idx = pd.to_datetime(dates, unit="s", utc=True)
    close = {s: b.Close.reindex(idx).to_numpy() for s, b in bars.items()}
    positions = {ts: i for i, ts in enumerate(dates)}
    train = []
    periods = []
    tests = []
    for j, block in enumerate(blocks):
        frozen = fit(train) if j >= 2 else None
        records = []
        for r in block["rows"]:
            n = r["n"]
            i = positions[r["t"]]
            c = close[r["symbol"]][i : i + n + 1]
            scored = evaluate(predict(r, frozen), c)
            train.extend(scored)
            records.append((n, scored))
        if j >= 2:
            periods.append(report(records))
            tests.extend(records)
    return {"test": report(tests), "periods": periods, "training": fit(train)}


def track(store, batch, bars):
    store.executescript("""
    CREATE TABLE IF NOT EXISTS batches(t INTEGER PRIMARY KEY,payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS results(t INTEGER,s TEXT,n INTEGER,payload TEXT,PRIMARY KEY(t,s,n));
    """)
    with store:
        store.execute(
            "insert or ignore into batches values(?,?)",
            (batch["cutoff"], json.dumps(batch, allow_nan=False)),
        )
        done = set(store.execute("select t,s,n from results"))
        pending = 0
        for t, raw in store.execute("select t,payload from batches"):
            saved = json.loads(raw)
            if saved["origin"] != "prospective":
                continue
            dates = grid("H4", t, batch["cutoff"])[:30]
            for r in saved["rows"]:
                s, n = r["symbol"], r["n"]
                if (t, s, n) in done:
                    continue
                pending += 1
                if len(dates) < n or s not in bars:
                    continue
                idx = pd.to_datetime([t, *dates[:n]], unit="s", utc=True)
                c = bars[s].Close.reindex(idx).to_numpy(float)
                if not np.isfinite(c).all() or c[0] != r["price"]:
                    continue
                result = evaluate(r, c)
                store.execute(
                    "insert or ignore into results values(?,?,?,?)",
                    (t, s, n, json.dumps(result, allow_nan=False)),
                )
                pending -= 1
    saved = json.loads(
        store.execute(
            "select payload from batches where t=?", (batch["cutoff"],)
        ).fetchone()[0]
    )
    return {"batch": saved, "pending": pending}


def signature():
    return {**cross.signature(), "move": digest(Path(__file__))}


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
    study = replay(data["blocks"], bars, t)
    old = json.loads((leg_model.HOME / "plan.json").read_text())
    for a, b in zip(
        [study["test"], *study["periods"]], [old["test"], *old["periods"]], strict=True
    ):
        for n, table in a.items():
            for family, k in zip(FAMILIES, ("M11", "Exhaustion reversal"), strict=True):
                prior = b[n]["All"][k]
                r = table[family]["Immediate"]
                if r["fills"] != prior["calls"] or not np.isclose(
                    r["net"], prior["net"]
                ):
                    raise ValueError("Unmatched M28 baseline")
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
    rows = [predict(r, plan["training"]) for r in source["rows"]]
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
        saved = track(store, batch, bars)
        forward = report(
            [
                (n, json.loads(p))
                for n, p in store.execute("select n,payload from results")
            ]
        )
    atomic(HOME / "latest.json", {**plan, **saved, "forward": forward})


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

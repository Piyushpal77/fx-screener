"""Registered 12-bar paired entry study and secondary H4 agreement filter."""

import hashlib
import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import adaptive as model
from . import horizon as h
from .advanced import features
from .feed import PAIRS, ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "trial12"
PLAN = {
    "version": "paired-h4-v1",
    "engine": model.ENGINE,
    "primary": "Mean selected minus immediate gross ATR across all prospective directional M11 12-bar calls. Unfilled = zero.",
    "secondary": "Keep M11 calls supported by two of core, six-bar momentum and M10 at 12 or 30 bars.",
    "uncertainty": "Descriptive 95% bootstrap of whole UTC weeks after 12 complete observed weeks. No automatic promotion.",
}


def protocol():
    files = ["trial", "adaptive", "horizon", "rules", "advanced", "feed", "ledger"]
    return {
        **PLAN,
        "sources": {
            s: hashlib.sha256(
                Path(__file__).with_name(s + ".py").read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            for s in files
        },
    }


def register(db, now):
    db.executescript("""
    create table if not exists registration(id integer primary key check(id=1),start integer,plan text);
    create table if not exists batches(t integer primary key, digest text, issued integer);
    create table if not exists calls(t integer,s text,n integer,payload text,primary key(t,s,n));
    create table if not exists results(t integer,s text,n integer,payload text,primary key(t,s,n));
    """)
    plan = json.dumps(protocol(), sort_keys=True)
    with db:
        db.execute("insert or ignore into registration values(1,?,?)", (now, plan))
    start, saved = db.execute("select start,plan from registration").fetchone()
    if saved != plan:
        raise ValueError("Registered study changed. Preserve the current cohort.")
    return start


def agrees(r):
    d = r["direction"]
    return bool(
        d and sum([r["core"] * d >= 0.1, r["momentum"] == d, r["previous"] == d]) >= 2
    )


def capture(db, batch, start, now):
    t = batch["cutoff"]
    if not (
        batch["engine"] == model.ENGINE
        and batch["origin"] == "prospective"
        and start < t <= batch["issued"] <= now <= t + 900
    ):
        return
    digest = hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()
    existing = db.execute("select digest from batches where t=?", (t,)).fetchone()
    if existing:
        if existing[0] != digest:
            raise ValueError("Changed prospective batch")
        return
    with db:
        db.execute("insert into batches values(?,?,?)", (t, digest, batch["issued"]))
        for r in batch["rows"]:
            if r["bars"] in (12, 30):
                db.execute(
                    "insert into calls values(?,?,?,?)",
                    (
                        t,
                        r["symbol"],
                        r["bars"],
                        json.dumps({**r, "keep": agrees(r)}, allow_nan=False),
                    ),
                )


def outcome(r, prices):
    d = r["direction"]
    x = (prices[1:] - r["price"]) / r["atr"]
    result = {
        "keep": r["keep"],
        "direction": d,
        "method": r["entry"],
        "movement": float(x[-1]),
    }
    if d:
        returns = model.entries(x[None, :], d)[0]
        chosen = returns[model.MODES.index(r["entry"])]
        result.update(
            hit=int(x[-1] * d > 0),
            momentum=int(x[-1] * r["momentum"] > 0),
            filled=int(np.isfinite(chosen)),
            selected=float(np.nan_to_num(chosen)),
            immediate=float(returns[0]),
        )
        result["delta"] = result["selected"] - result["immediate"]
    return result


def settle(db, bars, asof):
    pending = db.execute(
        "select c.t,c.s,c.n,c.payload from calls c left join results r using(t,s,n) where r.t is null"
    ).fetchall()
    with db:
        for t, s, n, p in pending:
            r = json.loads(p)
            if s not in bars or asof < t + n * 14400:
                continue
            dates = grid("H4", t, asof)[:n]
            if len(dates) != n:
                continue
            idx = pd.to_datetime([t, *dates], unit="s", utc=True)
            prices = bars[s].Close.reindex(idx).to_numpy(float)
            if (
                prices[0] != r["price"]
                or not np.isfinite(prices).all()
                or min(prices) <= 0
            ):
                continue
            result = outcome(r, prices)
            db.execute(
                "insert into results values(?,?,?,?)",
                (
                    t,
                    s,
                    n,
                    json.dumps(
                        {**result, "prices": prices.tolist(), "end": dates[-1]},
                        allow_nan=False,
                    ),
                ),
            )


def interval(rows, asof, start, pending):
    # Resample entire calendar weeks, preserving within-week dependence across pairs.
    week = 604800
    groups = {}
    for r in rows:
        w = (r["t"] + 259200) // week
        if (
            start <= w * week - 259200
            and (w + 1) * week - 259200 <= asof
            and w not in pending
        ):
            groups.setdefault(w, []).append(r["delta"])
    if len(groups) < 12:
        return None
    totals = np.array([[sum(g), len(g)] for g in groups.values()])
    indices = np.random.default_rng(12).integers(0, len(groups), (3000, len(groups)))
    sums = totals[indices].sum(axis=1)
    return np.quantile(sums[:, 0] / sums[:, 1], [0.025, 0.975]).tolist()


def summary(rows):
    calls = [r for r in rows if r["direction"]]
    kept = [r for r in calls if r["keep"]]

    def mean(rs, key):
        return sum(r[key] for r in rs) / len(rs) if rs else None

    return {
        "count": len(rows),
        "calls": len(calls),
        "kept": len(kept),
        "baseline": mean(calls, "hit"),
        "accuracy": mean(kept, "hit"),
        "momentum": mean(kept, "momentum"),
        "delta": mean(calls, "delta"),
        "selected": mean(calls, "selected"),
        "immediate": mean(calls, "immediate"),
        "filled": mean(calls, "filled"),
        "timing": mean([r for r in calls if r["filled"]], "delta"),
        "skipped": mean([r for r in calls if not r["filled"]], "delta"),
    }


def report(db, start, asof):
    data = {
        "start": start,
        "asof": asof,
        "batches": db.execute("select count(*) from batches").fetchone()[0],
        "scores": {},
    }
    for n in (12, 30):
        done = [
            {"t": t, **json.loads(p)}
            for t, p in db.execute("select t,payload from results where n=?", (n,))
        ]
        calls = [r for r in done if r["direction"]]
        pending = [
            t
            for t, p in db.execute(
                "select c.t,c.payload from calls c left join results r using(t,s,n) where c.n=? and r.t is null",
                (n,),
            )
            if json.loads(p)["direction"]
        ]
        data["scores"][str(n)] = {
            **summary(done),
            "pending": len(pending),
            "overdue": sum(len(grid("H4", t, asof)) >= n for t in set(pending)),
            "cycles": len({r["t"] for r in calls}),
        }
        if n == 12:
            data["methods"] = {
                m: summary([r for r in calls if r["method"] == m]) for m in model.MODES
            }
            data["interval"] = interval(
                calls, asof, start, {(t + 259200) // 604800 for t in pending}
            )
    return data


def replay(bars, signals):
    groups = {k: {12: [], 30: []} for k in ("recent", "earlier")}
    for s, b in bars.items():
        x = features(s, bars, signals[s])
        if x.empty:
            continue
        for n in (12, 30):
            z, c, atr, good, intact = h.inputs(b, x, n)
            eligible = good & intact
            i = len(c) - 1
            for j in range(i - n, max(20, i - n - 720), -n):
                if not eligible[j]:
                    continue
                r = h.forecast(z, c, atr, j, n, eligible, model)
                if not r:
                    continue
                r.update(
                    core=float(x.at[b.index[j], "score"]),
                    momentum=int(np.sign(c[j] - c[j - 6])),
                )
                r["keep"] = agrees(r)
                groups["recent" if i - j <= 360 else "earlier"][n].append(
                    outcome(r, c[j : j + n + 1])
                )
    return {
        k: {str(n): summary(rows) for n, rows in v.items()} for k, v in groups.items()
    }


def run(ledger, development=False):
    HOME.mkdir(parents=True, exist_ok=True)
    t, snapshot, kind = ledger.execute(
        "select cutoff,snapshot,kind from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    files = {
        s + ".H4": {"file": f}
        for s, f in json.loads(snapshot).items()
        if s in PAIRS[:-1]
    }
    if not development:
        db = sqlite3.connect(HOME / "trial.sqlite")
        now = int(time.time())
        start = register(db, now)
        path = model.HOME / f"{model.ENGINE}-{t}.json"
        if kind == "prospective" and path.exists():
            batch = json.loads(path.read_text())
            if batch["cutoff"] != t:
                raise ValueError("Cycle mismatch")
            capture(db, batch, start, now)
    bars, _, signals = load(files, "H4")
    bars = {s: b.loc[: pd.Timestamp(t, unit="s", tz="UTC")] for s, b in bars.items()}
    if development:
        atomic(
            HOME / "development.json", {"cutoff": t, "windows": replay(bars, signals)}
        )
        return
    settle(db, bars, t)
    data = report(db, start, t)
    data["eligible_cycles"] = ledger.execute(
        "select count(*) from cycles where frame='H4' and version=? and cutoff>? and kind='prospective'",
        (VERSION, start),
    ).fetchone()[0]
    atomic(HOME / "report.json", data)
    db.close()


if __name__ == "__main__":
    import sys

    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as ledger:
        run(ledger, "--replay" in sys.argv)

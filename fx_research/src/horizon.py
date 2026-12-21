"""H4-only, horizon-specific shadow forecasts and time-ordered replay."""

import json
import sqlite3
import time

import numpy as np
import pandas as pd

from .advanced import FACTORS, features
from .feed import PAIRS, ROOT, atomic
from .rules import VERSION, load

ENGINE = "h4-path-v1"
STEPS = (6, 12, 30)
HOME = ROOT / "horizons"
FIELDS = [*FACTORS, "extension", "efficiency", "volatility"]
MODES = ("Immediate", "Pullback", "Breakout")


def entries(close, d):
    """Signal at completed bar, next completed close as a gross entry proxy."""
    x = close * d
    values = []
    for mask in (
        np.ones_like(x[:, :1], dtype=bool),
        x[:, :3] <= -0.25,
        x[:, :3] >= 0.25,
    ):
        t = np.argmax(mask, axis=1) + (0 if len(values) == 0 else 1)
        price = x[np.arange(len(x)), t]
        values.append(np.where(mask.any(axis=1), x[:, -1] - price, np.nan))
    return np.column_stack(values)


def forecast(state, c, atr, i, n, valid, variant=None):
    if not valid[i]:
        return None
    # Every training label has matured by i. No overlap between selected paths.
    k = np.flatnonzero(valid[: max(0, i - n + 1)])
    k = k[np.isfinite(c[k + n])]
    if len(k) < 16:
        return None
    dist = np.square(state[k] - state[i]).sum(axis=1)
    picked = []
    for j in k[np.argsort(dist, kind="stable")]:
        if all(abs(j - p) >= n for p in picked):
            picked.append(j)
            if len(picked) == 32:
                break
    if len(picked) < 16:
        return None
    k = np.array(picked)
    paths = (c[k[:, None] + np.arange(1, n + 1)] - c[k, None]) / atr[k, None]
    terminal = paths[:, -1]
    low, median, high = np.quantile(terminal, [0.25, 0.5, 0.75])
    up = float((terminal > 0).mean())
    d = (
        1
        if up >= 0.60 and median > 0
        else -1
        if (terminal < 0).mean() >= 0.60 and median < 0
        else 0
    )
    row = {
        "bars": n,
        "samples": len(k),
        "up": up,
        "direction": d,
        "median": float(median),
        "lower": float(low),
        "upper": float(high),
        "price": float(c[i]),
        "atr": float(atr[i]),
        "entry": "Wait",
        "timing": None,
        "hits": 0,
        "methods": [],
    }
    row["size"] = float(np.median(np.abs(terminal)))
    row["reference_size"] = (
        float(
            np.median(
                np.abs(
                    (c[i - 60 : i] - c[i - 60 - n : i - n]) / atr[i - 60 - n : i - n]
                )
            )
        )
        if i >= 60 + n and np.isfinite(atr[i - 60 - n : i - n]).all()
        else None
    )
    if d:
        touch = paths * d >= 0.5
        hit = touch.any(axis=1)
        row["hits"] = int(hit.sum())
        if hit.any():
            row["timing"] = float(np.median(touch[hit].argmax(axis=1) + 1))
        for mode, returns in zip(MODES, entries(paths, d).T):
            filled = np.isfinite(returns)
            row["methods"].append(
                {
                    "mode": mode,
                    "fills": int(filled.sum()),
                    "mean": float(np.nan_to_num(returns).mean()),
                }
            )
        best = max(
            row["methods"],
            key=lambda m: m["mean"] if m["fills"] >= len(k) / 2 else -np.inf,
        )
        if best["mean"] > 0:
            row["entry"] = best["mode"]
    if variant:
        return variant.adjust(row, paths, state, c, atr, i, n, valid)
    return row


def inputs(b, x, n):
    a = x.reindex(b.index)
    z = a[FIELDS].to_numpy(float)
    atr = a.atr.to_numpy(float)
    good = np.isfinite(z).all(axis=1) & (atr > 0)
    delta = b.index.to_series().diff()
    ok = delta.eq(pd.Timedelta(hours=4)) | (
        delta.eq(pd.Timedelta(hours=56))
        & (b.index.day_of_week == 0)
        & (b.index.hour == 4)
    )
    # Require continuous recent history. Filter broken paths separately from query eligibility.
    good &= ok.rolling(20).min().eq(1).to_numpy()
    intact = ok.rolling(n).min().shift(-n).eq(1).to_numpy()
    return z, b.Close.to_numpy(float), atr, good, intact


def score(row, c, atr, i, n, core):
    future = (c[i + 1 : i + n + 1] - c[i]) / atr[i]
    move = future[-1]
    d = row["direction"]
    choice = row["entry"]
    result = {
        "error": abs(move - row["median"]),
        "flat": abs(move),
        "inside": row["lower"] <= move <= row["upper"],
        "call": bool(d),
        "brier": (row["up"] - float(move > 0)) ** 2,
    }
    result["size_error"] = abs(abs(move) - row["size"])
    if row["reference_size"] is not None:
        result["recent_error"] = abs(abs(move) - row["reference_size"])
        result["matched_error"] = result["size_error"]
    if d:
        result["hit"] = float(move * d > 0)
        result["momentum"] = float(
            (row["momentum"] if "momentum" in row else np.sign(c[i] - c[i - 6])) * move
            > 0
        )
        if abs(core) >= 0.1:
            result["core"] = float(move * core > 0)
            result["paired"] = result["hit"]
        result["immediate"] = entries(future[None, :], d)[0, 0]
        r = (
            entries(future[None, :], d)[0, MODES.index(choice)]
            if choice in MODES
            else np.nan
        )
        result["filled"] = float(np.isfinite(r))
        result["chosen"] = r if np.isfinite(r) else 0.0
        hit = np.flatnonzero(future * d >= 0.5)
        result["reached"] = float(len(hit) > 0)
        if len(hit) and row["timing"] is not None:
            result["timing_error"] = abs(hit[0] + 1 - row["timing"])
    return result


def summarize(data):
    if not data:
        return {}
    df = pd.DataFrame(data)
    stats = {k: float(v) for k, v in df.drop(columns="cycle").mean().dropna().items()}
    return {
        **stats,
        "count": len(df),
        "cycles": int(df.cycle.nunique()),
        "calls": int(df.call.sum()),
        "shared": int(df.shared_old.count()) if "shared_old" in df else 0,
        "pairs": int(df["core"].count()) if "core" in df else 0,
    }


def settings(variant):
    return (
        (variant.HOME, variant.ENGINE, variant.evaluate)
        if variant
        else (HOME, ENGINE, score)
    )


def settle(b, variant=None):
    home, engine, evaluate = settings(variant)
    records = {n: [] for n in STEPS}
    with sqlite3.connect(home / "results.sqlite") as db:
        db.execute(
            "create table if not exists results(engine text, cutoff integer,symbol text,n integer,payload text, primary key(engine,cutoff,symbol,n))"
        )
        done = set(
            db.execute("select cutoff,symbol,n from results where engine=?", (engine,))
        )
        for file in home.glob(engine + "-*.json"):
            batch = json.loads(file.read_text())
            if batch["origin"] != "prospective":
                continue
            t = batch["cutoff"]
            stamp = pd.Timestamp(t, unit="s", tz="UTC")
            for r in batch["rows"]:
                s, n = r["symbol"], r["bars"]
                if (t, s, n) in done or s not in b or stamp not in b[s].index:
                    continue
                f = b[s].loc[stamp:].iloc[: n + 1]
                if len(f) <= n or f.Close.iloc[0] != r["price"]:
                    continue
                from .ledger import grid

                if grid("H4", t, int(f.index[-1].timestamp())) != [
                    int(v.timestamp()) for v in f.index[1:]
                ]:
                    continue
                # Retain the original ATR and pre-signal momentum even after provider revisions.
                result = evaluate(r, f.Close.to_numpy(), [r["atr"]], 0, n, r["core"])
                db.execute(
                    "insert or ignore into results values(?,?,?,?,?)",
                    (
                        engine,
                        t,
                        s,
                        n,
                        json.dumps(result, default=float, allow_nan=False),
                    ),
                )
        for t, n, payload in db.execute(
            "select cutoff,n,payload from results where engine=?", (engine,)
        ):
            records[n].append({"cycle": t, **json.loads(payload)})
    atomic(home / "forward.json", {str(n): summarize(v) for n, v in records.items()})


def build(db, replay=False, variant=None):
    home, engine, evaluate = settings(variant)
    cycle = db.execute(
        "select cutoff,kind,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    if not cycle:
        return
    t, kind, snapshot = cycle
    cutoff = pd.Timestamp(t, unit="s", tz="UTC")
    log = {
        s + ".H4": {"file": f}
        for s, f in json.loads(snapshot).items()
        if s in PAIRS[:-1]
    }
    b, _, signals = load(log, "H4")
    b = {s: x.loc[:cutoff] for s, x in b.items()}
    rows = []
    stats = {n: [] for n in STEPS}
    earlier = {n: [] for n in STEPS}
    for s, bars in b.items():
        if bars.empty or bars.index[-1] != cutoff:
            continue
        x = features(s, b, signals[s])
        if x.empty:
            continue
        for n in STEPS:
            z, c, atr, good, intact = inputs(bars, x, n)
            eligible = good & intact
            i = len(c) - 1
            if good[i]:
                eligible[i] = True
                r = forecast(z, c, atr, i, n, eligible, variant)
                if r:
                    rows.append(
                        {
                            "symbol": s,
                            "momentum": float(np.sign(c[i] - c[i - 6])),
                            "core": float(x.at[cutoff, "score"]),
                            **r,
                        }
                    )
            if replay:
                for j in range(i - n, max(20, i - n - (720 if variant else 360)), -n):
                    if not eligible[j]:
                        continue
                    r = forecast(z, c, atr, j, n, eligible, variant)
                    if r:
                        target = stats if i - j <= 360 else earlier
                        target[n].append(
                            {
                                "cycle": bars.index[j],
                                **evaluate(
                                    r, c, atr, j, n, x.at[bars.index[j], "score"]
                                ),
                            }
                        )
    issued = int(time.time())
    mode = (
        "prospective"
        if kind == "prospective" and 0 <= issued - t <= 900 and not replay
        else "snapshot"
    )
    home.mkdir(exist_ok=True, parents=True)
    if replay:
        atomic(
            home / "replay.json",
            {
                "cutoff": t,
                "engine": engine,
                "scores": {str(n): summarize(v) for n, v in stats.items()},
                "earlier": {str(n): summarize(v) for n, v in earlier.items()},
            },
        )
    report = {
        "cutoff": t,
        "issued": issued,
        "origin": mode,
        "engine": engine,
        "rows": rows,
    }
    path = home / f"{engine}-{t}.json"
    if not path.exists():
        atomic(path, report)
    atomic(home / "latest.json", json.loads(path.read_text()))
    settle(b, variant)


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

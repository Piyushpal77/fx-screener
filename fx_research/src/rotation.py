"""H4 regime and currency rotation study. Signals use completed bars only."""

import json
import sqlite3
import time
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import horizon
from .feed import CCY, PAIRS, ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

ENGINE = "rotation-v2"
HOME = ROOT / "rotation"
PAIRED = PAIRS[:-1]
REGIMES = ("Breakout", "Exhaustion risk", "Trend", "Compression", "Range", "Transition")


def basket(moves, currency, exclude=None):
    # Compare the same signed constituents at both timestamps.
    legs = {
        p: moves[p] * (1 if p.startswith(currency) else -1)
        for p in moves
        if p != exclude and currency in p
    }
    q = pd.DataFrame(legs, index=moves.index)
    prior = q.shift(3)
    both = q.notna() & prior.notna()
    q = q.where(both)
    count = both.sum(axis=1)
    return pd.DataFrame(
        {
            "strength": q.mean(axis=1),
            "prior": prior.where(both).mean(axis=1),
            "breadth": np.sign(q).mean(axis=1),
            "legs": count,
        }
    ).where(count >= 5, axis=0)


def leadership(moves):
    leaders = pd.DataFrame({c: basket(moves, c).iloc[-1] for c in CCY}).T.dropna()
    leaders["rank"] = leaders.strength.rank(ascending=False, method="min")
    leaders["change"] = (
        leaders.prior.rank(ascending=False, method="min") - leaders["rank"]
    )
    leaders["currency"] = leaders.index
    return leaders.sort_values("rank").to_dict("records")


def classify(b, atr):
    c = b.Close
    high = b.High.shift().rolling(20).max()
    low = b.Low.shift().rolling(20).min()
    efficiency = c.diff(14).abs() / c.diff().abs().rolling(14).sum().replace(0, np.nan)
    extension = (c - c.rolling(20).mean()) / atr
    vol = atr / atr.rolling(40).mean()
    regime = np.select(
        [
            (c > high) | (c < low),
            extension.abs() >= 2.5,
            efficiency >= 0.45,
            vol < 0.75,
            efficiency <= 0.2,
        ],
        REGIMES[:-1],
        default=REGIMES[-1],
    )
    return pd.DataFrame(
        {
            "regime": regime,
            "price": c,
            "atr": atr,
            "upper": high,
            "lower": low,
            "efficiency": efficiency,
            "extension": extension,
            "vol": vol,
            "momentum": np.sign(c.diff(6)),
        }
    )


def detect(p, b, atr, moves):
    left = basket(moves, p[:3], p)
    right = basket(moves, p[3:], p)
    x = classify(b, atr)
    x["spread"] = left.strength - right.strength
    x["rotation"] = x.spread - (left.prior - right.prior)
    x["participation"] = (left.breadth - right.breadth) / 2
    x["legs"] = left.legs + right.legs
    x["previous"] = x.regime.shift()
    d = np.sign(x.spread)
    valid = x.notna().all(axis=1)
    ready = (
        (x.spread.abs() >= 0.5)
        & (d * x.rotation >= 0.35)
        & (d * x.participation >= 0.33)
        & (x.extension.abs() < 1.5)
        & x.regime.isin(["Compression", "Range", "Transition"])
        & (d * b.Close.diff() / atr > 0)
    )
    candidate = d.where(ready, 0).where(valid)
    x["direction"] = candidate.where(candidate != candidate.shift(), 0)
    x["phase"] = np.select(
        [x.direction.eq(0), d * (left.prior - right.prior) <= 0],
        ["Monitor", "Reversal"],
        default="Acceleration",
    )
    return x[valid & valid.shift(fill_value=False)]


def evaluate(row, c, atr, i, n, core):
    d = row["direction"]
    result = {"call": int(bool(d))}
    if not d:
        return result
    future = c[i + 1 : i + 1 + n]
    path = d * (future - c[i]) / atr[i]
    first = np.flatnonzero(abs(path) >= 0.5)
    success = bool(len(first) and path[first[0]] > 0)
    hit = int(path[-1] > 0)
    result.update(
        hit=hit,
        momentum_hit=int(row["momentum"] * (future[-1] - c[i]) > 0),
        success=int(success),
        false_start=int(bool(len(first)) and not success),
        unresolved=int(not len(first)),
        gross=float(path[-1] - path[0]),
        breakout=int(
            bool(np.any(future > row["upper"] if d > 0 else future < row["lower"]))
        ),
    )
    if success:
        result["onset"] = int(first[0] + 1)
    for tag in ("Reversal", "Acceleration", "Range", "Transition", "Compression"):
        matches = tag in (row["phase"], row["regime"])
        result[tag + "_share"] = int(matches)
        if matches:
            result[tag + "_hit"] = hit
            result[tag + "_gross"] = result["gross"]
    return result


def analyze(bars, signals, t, development):
    idx = pd.to_datetime(grid("H4", t - 270 * 86400, t), unit="s", utc=True)
    frames = {p: b.reindex(idx) for p, b in bars.items()}
    # A missing scheduled price invalidates that leg until its lookback is complete.
    atr = {
        p: signals[p].atr.reindex(idx).where(b.Close.rolling(15).count() == 15)
        for p, b in frames.items()
    }
    moves = pd.DataFrame(
        {p: b.Close.diff(3) / atr[p] for p, b in frames.items()}, index=idx
    )
    rows = []
    history = {name: {n: [] for n in horizon.STEPS} for name in ("recent", "earlier")}
    for p, b in frames.items():
        x = detect(p, b, atr[p], moves)
        if x.empty:
            continue
        if idx[-1] in x.index:
            rows.append({"symbol": p, "core": 0, **x.loc[idx[-1]].to_dict()})
        if not development:
            continue
        c = b.Close.to_numpy()
        scale = atr[p].to_numpy()
        for stamp, r in x.loc[idx[-721] :].iterrows():
            i = idx.get_loc(stamp)
            age = len(idx) - 1 - i
            for n in horizon.STEPS:
                if (
                    age < n
                    or 360 < age < 360 + n
                    or not np.isfinite(c[i : i + n + 1]).all()
                ):
                    continue
                window = "recent" if age <= 360 else "earlier"
                history[window][n].append(
                    {"cycle": stamp, **evaluate(r, c, scale, i, n, 0)}
                )
    scores = {
        w: {str(n): horizon.summarize(records) for n, records in v.items()}
        for w, v in history.items()
    }
    rows.sort(key=lambda r: (-abs(r["direction"]), -abs(r["rotation"]), r["symbol"]))
    return rows, leadership(moves), scores


def build(db, development=False):
    cycle = db.execute(
        "select cutoff,kind,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    if not cycle:
        return
    t, kind, snapshot = cycle
    log = {
        s + ".H4": {"file": f} for s, f in json.loads(snapshot).items() if s in PAIRED
    }
    bars, _, signals = load(log, "H4")
    rows, leaders, scores = analyze(bars, signals, t, development)
    issued = int(time.time())
    origin = (
        "prospective"
        if not development and kind == "prospective" and 0 <= issued - t <= 900
        else "snapshot"
    )
    HOME.mkdir(parents=True, exist_ok=True)
    if development:
        atomic(HOME / "replay.json", {"engine": ENGINE, "cutoff": t, **scores})
    path = HOME / f"{ENGINE}-{t}.json"
    if not path.exists():
        atomic(
            path,
            {
                "engine": ENGINE,
                "cutoff": t,
                "issued": issued,
                "origin": origin,
                "leaders": leaders,
                "rows": [{**r, "bars": n} for r in rows for n in horizon.STEPS],
            },
        )
    report = json.loads(path.read_text())
    report["rows"] = [r for r in report["rows"] if r["bars"] == 6]
    atomic(HOME / "latest.json", report)
    if not development:
        horizon.settle(
            {p: b.loc[: pd.Timestamp(t, unit="s", tz="UTC")] for p, b in bars.items()},
            SimpleNamespace(HOME=HOME, ENGINE=ENGINE, evaluate=evaluate),
        )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

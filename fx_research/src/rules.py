"""Deterministic baseline rules. Every signal uses only bars through its own close."""

import duckdb
import numpy as np
import pandas as pd

from .feed import CCY, PAIRS, read

VERSION = "baseline-1"
HOLDOUT = pd.Timestamp("2026-07-01", tz="UTC")
NAMES = [
    "Random direction",
    "Historical frequency",
    "Momentum",
    "Moving average",
    "Currency differential",
    "Mean reversion",
    "Donchian",
    "Volatility breakout",
]
STEPS = {"H4": [1, 3, 6, 12, 18, 30], "D1": [1, 3, 5, 10, 15, 20]}


def scores(series):
    # Six-bar percent movement, signed by currency. Require the full basket.
    moves = {
        s: b.Close.pct_change(6, fill_method=None) * 100 for s, b in series.items()
    }
    result = {}
    for c in CCY:
        parts = [
            moves[s] * (1 if s.startswith(c) else -1)
            for s in PAIRS[:-1]
            if c in s and s in moves
        ]
        if len(parts) == 7:
            result[c] = pd.concat(parts, axis=1).mean(axis=1, skipna=False)
    return pd.DataFrame(result)


def signals(s, b, strength):
    c = b.Close
    prev = c.shift()
    tr = pd.concat(
        [b.High - b.Low, (b.High - prev).abs(), (b.Low - prev).abs()], axis=1
    ).max(axis=1)
    atr = tr.rolling(14).mean()
    ma = c.rolling(20).mean()
    delta = c.diff(6)
    high = b.High.shift().rolling(20).max()
    low = b.Low.shift().rolling(20).min()
    score = pd.DataFrame(index=c.index)
    # Stable across restarts, independent of row order and window size.
    seed = pd.util.hash_pandas_object(
        pd.Series(s + ":" + c.index.astype(str)), index=False
    )
    score[NAMES[0]] = np.where(seed.to_numpy() % 2, 1, -1)
    score[NAMES[1]] = np.sign(np.sign(c.diff()).rolling(60).mean())
    score[NAMES[2]] = np.sign(delta)
    score[NAMES[3]] = np.sign(c.rolling(5).mean() - ma)
    a, z = s[:3], s[3:]
    score[NAMES[4]] = (
        np.sign(strength[a] - strength[z])
        if a in strength and z in strength
        else np.nan
    )
    score[NAMES[5]] = np.sign(ma - c)
    score[NAMES[6]] = np.select([c > high, c < low], [1, -1], 0)
    score[NAMES[7]] = np.sign(c.diff()).where(c.diff().abs() > atr.shift(), 0)
    score["atr"] = atr
    score["momentum"] = delta / atr
    score["ma"] = ma
    score["close"] = c
    score["high"] = high
    score["low"] = low
    return score[(atr > 0) & score[NAMES[1]].notna() & score.momentum.notna()]


def load(log, frame, limit=None):
    db = duckdb.connect(config={"threads": 2})
    bars = {}
    for s in PAIRS:
        info = log.get(s + "." + frame, {})
        if info.get("file") and not info.get("error"):
            data = read(db, info)
            bars[s] = data.tail(limit) if limit else data
    db.close()
    strength = scores(bars)
    return bars, strength, {s: signals(s, b, strength) for s, b in bars.items()}


def baseline(row):
    # Simple momentum is the displayed reference until independent model validation.
    return {k: None if pd.isna(v) else float(v) for k, v in row.items()}


def select(rows):
    ordered = sorted(
        [s for s, r in rows.items() if r["Momentum"]],
        key=lambda s: (-abs(rows[s]["momentum"]), s),
    )
    for i, s in enumerate(ordered, 1):
        r = rows[s]
        r["rank"] = i
        r["qualified"] = (
            abs(r["momentum"]) >= 1 and r["Moving average"] == r["Momentum"]
        )
        r["groups"] = [f"Top {n}" for n in (3, 5, 10) if i <= n]
    qualifying = [s for s in ordered if rows[s]["qualified"]]
    for i, s in enumerate(qualifying):
        rows[s]["groups"].append("Threshold")
        if i < 5:
            rows[s]["groups"].append("Hybrid")

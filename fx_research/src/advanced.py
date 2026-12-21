"""Causal price factors and a separate, prospective USD macro experiment."""

import math

import numpy as np
import pandas as pd

from .feed import PAIRS
from .rules import HOLDOUT, STEPS

CORE = "core-1"
MACRO = "usd-macro-1"
FACTORS = ("trend", "impulse", "structure", "breadth", "acceleration")
TARGETS = (1, 1.5, 2, 3)


def unavailable_reason(symbol, bars, t):
    if symbol not in bars or t not in bars[symbol].index:
        return "No verified reference candle"
    idx = bars[symbol].loc[:t].index
    if len(idx) < 7:
        return "Insufficient price history"
    missing = []
    for other in PAIRS[:-1]:
        if other == symbol or not (symbol[:3] in other or symbol[3:] in other):
            continue
        if other not in bars or not idx[[-1, -4, -7]].isin(bars[other].index).all():
            missing.append(other)
    return (
        "Missing peers: " + ", ".join(missing)
        if missing
        else "Insufficient technical history"
    )


def features(symbol, bars, signal):
    """All peers use exactly the target's timestamps. Never fill a missing leg."""
    b = bars[symbol]
    c = b.Close
    atr = signal.atr.reindex(c.index)
    avg = signal.ma.reindex(c.index)
    z = (c - avg) / atr
    trend = np.tanh((c.ewm(span=8, adjust=False).mean() - avg) / atr)
    impulse = np.tanh(c.diff(3) / atr)
    high = signal.high.reindex(c.index)
    low = signal.low.reindex(c.index)
    structure = ((2 * c - high - low) / (high - low).replace(0, np.nan)).clip(-1, 1)
    travel = c.diff().abs().rolling(14).sum()
    efficiency = c.diff(14).abs() / travel.replace(0, np.nan)
    relative_vol = atr / atr.rolling(40).mean()
    breakout = (c > high) | (c < low)
    regime = np.select(
        [
            breakout,
            z.abs() > 2.5,
            relative_vol < 0.75,
            efficiency > 0.45,
            efficiency < 0.2,
        ],
        ["Breakout", "Extended", "Compression", "Trend", "Range"],
        default="Transition",
    )
    exhaustion = np.clip((z.abs() - 0.75) / 2.5, 0, 1)
    pullback = np.tanh((c - c.ewm(span=5, adjust=False).mean()) / atr)
    # Compare each currency with all six OTHER G8 members.
    # INR has no independent basket, so only the USD side is used there.
    legs = []
    for currency, sign in [(symbol[:3], 1), (symbol[3:], -1)]:
        if currency == "INR":
            continue
        for other in PAIRS[:-1]:
            if other == symbol or currency not in other:
                continue
            if other not in bars:
                return pd.DataFrame()
            leg = bars[other].Close.reindex(c.index)
            legs.append(
                sign * (1 if other.startswith(currency) else -1) * np.log(leg).diff(3)
            )
    moves = pd.concat(legs, axis=1)
    breadth = np.sign(moves).mean(axis=1, skipna=False)
    change = moves - moves.shift(3)
    acceleration = np.sign(change).mean(axis=1, skipna=False)
    # A range tests reversion, while a breakout gives structure an extra vote.
    votes = pd.DataFrame(
        {
            "trend": trend,
            "impulse": impulse,
            "structure": structure,
            "breadth": breadth,
            "acceleration": acceleration,
        },
        index=c.index,
    )
    directional = votes.mean(axis=1, skipna=False)
    score = directional.where(
        regime != "Range", (breadth + acceleration - structure - pullback) / 4
    )
    score = score.where(~breakout, (directional * 5 + structure) / 6)
    votes["score"] = score
    votes["atr"] = atr
    votes["close"] = c
    votes["regime"] = regime
    votes["efficiency"] = efficiency
    votes["exhaustion"] = exhaustion
    votes["extension"] = pullback
    votes["volatility"] = relative_vol
    votes["upper"] = high
    votes["lower"] = low
    return votes.replace([np.inf, -np.inf], np.nan).dropna()


def macro_inputs(db, cutoff):
    """Current receipt is never applied retroactively, even to revised observations."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='macro'").fetchone():
        return {}, "No releases captured"
    inputs = {}
    for key, days in [("DFF", 8), ("DGS10", 8), ("UNRATE", 75), ("CPIAUCSL", 75)]:
        rows = db.execute(
            """SELECT period,value,received FROM macro
            WHERE series=? AND received<=? ORDER BY received DESC LIMIT 20""",
            (key, cutoff),
        ).fetchall()
        if not rows:
            return {}, f"{key} unavailable at cutoff"
        period, value, received = rows[0]
        age = cutoff - pd.Timestamp(period, tz="UTC").timestamp()
        if not math.isfinite(value) or not 0 <= age <= days * 86400:
            return {}, f"{key} stale or invalid"
        prior = next((r for r in rows if r[0] < period), None)
        item = {"period": period, "value": value, "received": received}
        if prior and math.isfinite(prior[1]) and (key != "CPIAUCSL" or prior[1] > 0):
            lag = (pd.Timestamp(period) - pd.Timestamp(prior[0])).days
            if (key in ("UNRATE", "CPIAUCSL") and 28 <= lag <= 31) or (
                key in ("DFF", "DGS10") and lag <= 7
            ):
                item["prior"] = {
                    "period": prior[0],
                    "value": prior[1],
                    "received": prior[2],
                }
                item["delta"] = (
                    100 * (value / prior[1] - 1)
                    if key == "CPIAUCSL"
                    else value - prior[1]
                )
        inputs[key] = item
    if inputs["DFF"]["period"] != inputs["DGS10"]["period"]:
        return {}, "Rate dates differ"
    return inputs, ""


def overlay(symbol, score, inputs):
    # Research hypothesis only. No fitted weights or historical macro data.
    if "USD" not in symbol or not inputs:
        return None
    slope = inputs["DGS10"]["value"] - inputs["DFF"]["value"]
    terms = {"slope": math.tanh(slope)}
    for key, scale in [
        ("DGS10", 0.15),
        ("DFF", 0.25),
        ("CPIAUCSL", 0.3),
        ("UNRATE", -0.2),
    ]:
        if "delta" in inputs[key]:
            terms[key] = math.tanh(inputs[key]["delta"] / scale)
    adjustment = (
        (1 if symbol.startswith("USD") else -1) * sum(terms.values()) / len(terms)
    )
    return (4 * score + adjustment) / 5, terms


def analogs(frame, x, b, t, direction):
    """Summarise past price paths. No macro or held-out data enter this reference."""
    if not direction:
        return None
    n = STEPS[frame][-1]
    history = b.loc[(b.index < t) & (b.index < HOLDOUT)]
    if len(history) < n + 20:
        return None
    current = x.loc[t]
    eligible = x.reindex(history.index[:-n]).dropna()
    if eligible.empty:
        return None
    distance = (
        (eligible[list(FACTORS)] - current[list(FACTORS)].astype(float))
        .pow(2)
        .sum(axis=1)
    )
    distance += (eligible.regime != current.regime).astype(float)
    # Greedy nearest non-overlapping outcome windows.
    locations = history.index.get_indexer(distance.sort_values(kind="stable").index)
    picked = []
    for k in locations:
        if all(abs(k - j) >= n for j in picked):
            picked.append(k)
        if len(picked) == 40:
            break
    if len(picked) < 12:
        return None
    k = np.asarray(picked)
    offsets = k[:, None] + np.arange(1, n + 1)
    ref = history.Close.to_numpy()[k, None]
    scale = x.atr.reindex(history.index).to_numpy()[k, None]
    hi = (history.High.to_numpy()[offsets] - ref) / scale
    lo = (history.Low.to_numpy()[offsets] - ref) / scale
    fav, adv = (hi, -lo) if direction > 0 else (-lo, hi)

    def first(mask):
        return np.where(mask.any(axis=1), mask.argmax(axis=1) + 1, n + 1)

    milestones = {}
    for level in (0.25, 0.5, 1, 1.5, 2):
        hit = first(fav >= level)
        milestones[str(level)] = {
            "hits": int(sum(hit <= n)),
            "onset": float(np.median(hit[hit <= n])) if any(hit <= n) else None,
        }
    level_price = x.loc[t, "upper" if direction > 0 else "lower"]
    gap = direction * (level_price - current.close) / current.atr
    if gap > 0:
        hit = first(fav >= gap)
        milestones["structure"] = {
            "hits": int(sum(hit <= n)),
            "onset": float(np.median(hit[hit <= n])) if any(hit <= n) else None,
        }
    stop = first(adv >= 1)
    outcomes = {}
    for a in TARGETS:
        target = first(fav >= a)
        outcomes[str(a)] = {
            "target": int(sum(target < stop)),
            "stop": int(sum(stop < target)),
            "ambiguous": int(sum((stop == target) & (stop <= n))),
            "open": int(sum((stop == target) & (stop > n))),
        }
    terminal = direction * (history.Close.to_numpy()[k + n] - ref[:, 0]) / scale[:, 0]
    return {
        "samples": len(k),
        "bars": n,
        "median_atr": float(np.median(terminal)),
        "excursion": float(np.median(fav.max(axis=1).clip(min=0))),
        "milestones": milestones,
        **milestones["0.5"],
        "brackets": outcomes,
    }


def predict(frame, x, b, t, macro=None):
    row = x.loc[t]
    score = float(row.score if macro is None else macro[0])
    direction = int(np.sign(score)) if abs(score) >= 0.1 else 0
    ready = (1 - row.exhaustion) * (1 - 0.5 * max(0, direction * row.extension))
    path = analogs(frame, x, b, t, direction)
    return {
        "direction": direction,
        "score": score,
        "strength": abs(score),
        "readiness": float(ready),
        "exhaustion": float(row.exhaustion),
        "regime": row.regime,
        "confidence": None,
        "close": float(row.close),
        "atr": float(row.atr),
        "upper": float(row.upper),
        "lower": float(row.lower),
        "factors": {k: float(row[k]) for k in FACTORS},
        "path": path,
        "magnitude": path["excursion"] * float(row.atr) if path else None,
        "macro_terms": macro[1] if macro else None,
        "groups": [],
        "rank": None,
    }


def rank(rows):
    # Keep the five measurements separate. Sort by strength only during research.
    ordered = sorted(
        (s for s, r in rows.items() if r["direction"]),
        key=lambda s: (-rows[s]["strength"], s),
    )
    qualified = 0
    for i, s in enumerate(ordered, 1):
        r = rows[s]
        r["rank"] = i
        r["groups"] = [f"Top {n}" for n in (3, 5, 10) if i <= n]
        if r["strength"] >= 0.35 and r["readiness"] >= 0.5 and r["exhaustion"] <= 0.5:
            qualified += 1
            r["groups"].append("Threshold")
            if qualified <= 5:
                r["groups"].append("Hybrid")

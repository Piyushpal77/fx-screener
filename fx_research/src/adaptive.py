"""Milestone 11. Regularized H4 forecasts with a momentum prior and confirmed entries."""

import sqlite3

import numpy as np

from . import horizon
from .feed import ROOT

ENGINE = "h4-adaptive-v2"
HOME = ROOT / "adaptive"
MODES = ("Immediate", "Reclaim", "Continuation")


def entries(paths, d):
    x = d * paths
    width = min(x.shape[1] - 1, 3 if x.shape[1] == 6 else 6)
    recent = x[:, :width]
    prev = np.column_stack((np.zeros(len(x)), recent[:, :-1]))
    pull = (
        (np.minimum.accumulate(recent, axis=1) <= -0.25)
        & (recent > prev)
        & (recent >= 0)
    )
    advance = (prev >= 0.25) & (recent > prev) & (recent <= 1.5)
    values = [x[:, -1] - x[:, 0]]
    for mask in (pull, advance):
        t = mask.argmax(axis=1) + 1
        values.append(
            np.where(mask.any(axis=1), x[:, -1] - x[np.arange(len(x)), t], np.nan)
        )
    return np.column_stack(values)


def estimate(z, c, atr, i, n, valid):
    if i < n + 18:
        return None
    # Overlapping labels have at most 1/n weight. Never include a label ending after i.
    k = np.flatnonzero(valid[max(0, i - 1500) : i - n + 1]) + max(0, i - 1500)
    k = k[k >= 18]
    if len(k) < max(180, 12 * n):
        return None
    idx = np.append(k, i)
    trend, impulse, structure, breadth, acceleration, extension, eff, vol = z[idx].T
    fast, slow = [
        np.tanh((c[idx] - c[idx - lag]) / (atr[idx] * np.sqrt(lag))) for lag in (6, 18)
    ]
    x = np.column_stack(
        [
            trend,
            impulse,
            structure,
            breadth,
            acceleration,
            extension,
            fast,
            slow,
            trend * eff,
            fast * (vol - 1).clip(-1, 1),
            fast * breadth * slow,
        ]
    )
    prior = np.zeros(x.shape[1])
    if n == 6:
        prior[5] = -0.10
        prior[4] = 0.06
    else:
        prior[6] = 0.15
        prior[7] = 0.08
    train = x[:-1]
    labels = np.sign(c[k + n] - c[k])
    weights = np.exp2((k - i) / 750) / n
    gram = train.T * weights
    beta = prior + np.linalg.solve(
        gram @ train + 32 * np.eye(x.shape[1]), gram @ (labels - train @ prior)
    )
    return float(np.clip(x[-1] @ beta, -0.8, 0.8))


def adjust(row, paths, state, c, atr, i, n, valid):
    edge = estimate(state, c, atr, i, n, valid)
    if edge is None:
        return None
    # Give the short-term empirical distribution more weight.
    weight = 0.4 if n == 6 else 0.1
    blend = weight * (2 * row["up"] - 1) + (1 - weight) * edge
    row["previous"] = row["direction"]
    row["previous_entry"] = row["entry"]
    row["up"] = (1 + blend) / 2
    row["direction"] = int(np.sign(blend)) if abs(blend) >= 0.08 else 0
    if n == 6 and row["previous"] * edge <= 0:
        row["direction"] = 0
    row["median"] = blend * row["size"]
    row["lower"] = min(row["lower"], row["median"])
    row["upper"] = max(row["upper"], row["median"])
    row.update(entry="Wait", hits=0, timing=None, methods=[])
    d = row["direction"]
    if not d:
        return row
    hit = paths * d >= 0.5
    reached = hit.any(axis=1)
    row["hits"] = int(reached.sum())
    if reached.any():
        row["timing"] = float(np.median(hit[reached].argmax(axis=1) + 1))
    for mode, values in zip(MODES, entries(paths, d).T):
        row["methods"].append(
            {
                "mode": mode,
                "fills": int(np.isfinite(values).sum()),
                "mean": float(np.nan_to_num(values).mean()),
            }
        )
    # Fixed timing policy. Do not select the highest in-sample return.
    extension = state[i, 5] * d
    if extension > 0.4:
        row["entry"] = "Reclaim"
    elif state[i, 3] * d > 0 and extension >= 0:
        row["entry"] = "Immediate"
    else:
        row["entry"] = "Continuation"
    return row


def evaluate(row, c, atr, i, n, core):
    result = horizon.score({**row, "entry": "Wait"}, c, atr, i, n, core)
    future = ((c[i + 1 : i + n + 1] - c[i]) / atr[i])[None, :]
    old, d = row["previous"], row["direction"]
    old_return = 0.0
    if old:
        result["old_hit"] = float(old * future[0, -1] > 0)
        if row["previous_entry"] in horizon.MODES:
            old_return = horizon.entries(future, old)[
                0, horizon.MODES.index(row["previous_entry"])
            ]
    result["old_per_estimate"] = float(np.nan_to_num(old_return))
    if d:
        r = entries(future, d)[0, MODES.index(row["entry"])]
        result["filled"] = float(np.isfinite(r))
        result["chosen"] = float(np.nan_to_num(r))
        if old:
            result["shared_old"] = result["old_hit"]
            result["shared_new"] = result["hit"]
    result["new_per_estimate"] = result.get("chosen", 0.0)
    return result


def build(db, replay=False):
    from types import SimpleNamespace

    horizon.build(
        db,
        replay,
        variant=SimpleNamespace(
            HOME=HOME, ENGINE=ENGINE, adjust=adjust, evaluate=evaluate
        ),
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

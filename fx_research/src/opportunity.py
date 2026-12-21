"""M13 pre-entry screening and causal 30-bar direction challenger."""

import sqlite3
from types import SimpleNamespace

import numpy as np

from . import adaptive, horizon
from .feed import ROOT

HOME = ROOT / "opportunities"
ENGINE = "opportunity-v2"


def entry_edge(z, c, atr, i, n, valid, d):
    """Fit signed close-to-close payoff from bar one through n using matured examples."""
    k = np.flatnonzero(valid[: max(0, i - n + 1)])[-1500:]
    if len(k) < 12 * n:
        return None
    idx = np.append(k, i)
    trend, impulse, structure, breadth, accel, ext, eff, vol = z[idx].T
    design = np.column_stack(
        (
            trend,
            impulse,
            structure,
            breadth,
            accel,
            ext,
            trend * eff,
            ext * (vol - 1).clip(-1, 1),
        )
    )
    target = np.clip((c[k + n] - c[k + 1]) / atr[k], -3, 3)
    weighted = design[:-1].T * (np.exp2((k - i) / 750) / n)
    coefficients = np.linalg.solve(
        weighted @ design[:-1] + 16 * np.eye(design.shape[1]), weighted @ target
    )
    return float(d * (design[-1] @ coefficients))


def direction30(z, c, atr, i, valid):
    # Fixed experts: trend, basket strength, and contrarian extension.
    # Evaluate on at most 40 non-overlapping paths that ended by this close.
    k = np.arange(i - 30, max(17, i - 1230), -30)
    k = k[valid[k]]
    if len(k) < 12:
        return None
    idx = np.append(k, i)
    trend = np.tanh((c[idx] - c[idx - 18]) / (atr[idx] * np.sqrt(18)))
    basket = (z[idx, 3] + z[idx, 4]) / 2
    reversal = -z[idx, 5]
    votes = np.column_stack((trend, basket, reversal))
    labels = np.sign(c[k + 30] - c[k])
    decay = np.exp2((k - i) / 360)
    skill = (decay * labels) @ votes[:-1] / (decay.sum() + 8)
    weights = np.exp(4 * skill)
    weights /= weights.sum()
    return float(votes[-1] @ weights), weights.tolist(), len(k)


def screen(paths, d):
    # Same next-close reference for kept and rejected paths.
    signed = d * (paths[:, 1:] - paths[:, [0]])
    terminal = signed[:, -1]
    loss = float(np.mean(terminal <= 0))
    adverse = float(np.mean(signed.min(axis=1) <= -1))
    edge = float(np.mean(np.clip(terminal, -2, 2)))
    flags = []
    if loss >= 0.5:
        flags.append("No majority of profitable paths")
    if edge <= 0:
        flags.append("Nonpositive capped mean")
    if adverse >= 0.5:
        flags.append("Frequent 1 ATR adverse closes")
    return {
        "loss": loss,
        "adverse": adverse,
        "edge": edge,
        "flags": flags,
        "selected": not flags,
    }


def adjust(row, paths, state, c, atr, i, n, valid):
    if n == 6:
        return None
    baseline = adaptive.adjust(row, paths, state, c, atr, i, n, valid)
    if baseline is None:
        return None
    d = baseline["direction"]
    out = {
        "bars": n,
        "price": baseline["price"],
        "atr": baseline["atr"],
        "samples": len(paths),
        "baseline": d,
        "method": baseline["entry"],
    }
    if n == 30:
        result = direction30(state, c, atr, i, valid)
        if result is None:
            return None
        value, weights, count = result
        out.update(signal=value, weights=weights, windows=count)
        d = int(np.sign(value)) if abs(value) >= 0.15 else 0
    out["direction"] = d
    out["estimate"] = None
    if d:
        out.update(screen(paths, d))
        out["estimate"] = entry_edge(state, c, atr, i, n, valid, d)
        out["path_pass"] = out["selected"]
        out["selected"] = out["estimate"] is not None and out["estimate"] > 0
    else:
        out.update(
            selected=False,
            flags=["No directional conviction"],
            edge=None,
            loss=None,
            adverse=None,
        )
    return out


def evaluate(row, c, atr, i, n, core):
    move = (c[i + n] - c[i]) / atr[i]
    gross = (c[i + n] - c[i + 1]) / atr[i]
    momentum = row["momentum"] if "momentum" in row else np.sign(c[i] - c[i - 6])
    d = row["direction"]
    base = row["baseline"]
    out = {
        "call": int(bool(d)),
        "retain": int(row["selected"]),
        "base_call": int(bool(base)),
    }
    if base:
        out["base_hit"] = int(base * move > 0)
    if not d:
        return out
    pnl = float(d * gross)
    kept = row["selected"]
    out.update(
        hit=int(d * move > 0),
        momentum_hit=int(momentum * move > 0),
        gross=pnl,
        path_policy=pnl if row["path_pass"] else 0.0,
        path_keep=int(row["path_pass"]),
        policy=pnl if kept else 0.0,
        lift=0.0 if kept else -pnl,
    )
    if base:
        out.update(shared_old=out["base_hit"], shared_new=out["hit"])
    if kept:
        out.update(
            kept_hit=out["hit"], kept_gross=pnl, kept_momentum=out["momentum_hit"]
        )
    else:
        out.update(rejected_gross=pnl, rejected_loss=int(pnl <= 0))
    if n == 12:
        # M11 confirmation as an additional matched comparator on every original call.
        path = ((c[i + 1 : i + n + 1] - c[i]) / atr[i])[None, :]
        trade = adaptive.entries(path, d)[0, adaptive.MODES.index(row["method"])]
        out["confirmed"] = float(np.nan_to_num(trade))
        out["combined"] = out["confirmed"] if kept else 0.0
    return out


def build(db, replay=False):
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

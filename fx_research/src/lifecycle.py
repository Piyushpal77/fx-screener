"""Provisional H4 entry observations and final ledger outcomes."""

import math

from .consolidation import DELAY
from .ledger import grid


def observe(t, row, cutoff, closes, result):
    n = row["n"]
    dates = [t, *grid("H4", t, t + 14 * 86400)[:n]]
    elapsed = sum(d <= cutoff for d in dates[1:])
    prices = [closes.get(d) for d in dates[: elapsed + 1]]
    valid = prices[0] == row["price"] and all(
        p is not None and math.isfinite(p) for p in prices
    )
    engines = {}
    for name, direction in row["directions"].items():
        entry = None
        if result is not None:
            fill = result[name]
            entry = fill["entry"] if fill else None
            state = "Settled" if fill else "Unconfirmed" if direction else "Skipped"
        elif not direction:
            state = "Skipped"
        elif elapsed == n:
            state = "Unresolved"
        elif elapsed and not valid:
            state = "Price gap"
        else:
            if name == DELAY:
                path = (
                    [direction * (p - row["price"]) / row["atr"] for p in prices]
                    if valid
                    else []
                )
                entry = next(
                    (
                        j + 1
                        for j in (2, 3)
                        if j < len(path)
                        and path[j - 2] < path[j - 1] < path[j]
                        and path[j] - min(path[:j]) >= 0.5
                    ),
                    None,
                )
            else:
                entry = 1
            if entry is None:
                state = "Confirming" if elapsed < 3 else "Unconfirmed"
            elif entry > elapsed:
                state = "Awaiting entry"
            else:
                state = "Open"
        engines[name] = {
            "state": state,
            "entry": dates[entry] if entry else None,
            "direction": direction,
            "net": result[name]["net"] if result and result[name] else None,
        }
    return {"t": t, "expiry": dates[-1], "elapsed": elapsed, "engines": engines}

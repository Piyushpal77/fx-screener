"""Read-only H4 calendar reconciliation for the command centre."""

import json
import sqlite3
import time

import pandas as pd

from . import consolidation as base
from . import move_lab
from .feed import ROOT, atomic
from .ledger import grid
from .rules import scores, signals

HOME = ROOT / "command_centre"


def normalize(bars, t):
    starts = [f.index[0] for f in bars.values() if not f.empty]
    if not starts:
        return {}
    dates = grid("H4", int(min(starts).timestamp()) - 1, t)
    idx = pd.to_datetime(dates, unit="s", utc=True)
    return {s: f.loc[f.index.isin(idx)] for s, f in bars.items()}


def restore(batch, bars):
    t = batch["cutoff"]
    issued = {(r["symbol"], r["n"]) for r in batch["rows"]}
    clean = normalize(bars, t)
    recent = pd.to_datetime(grid("H4", t - 15 * 86400, t)[-21:], unit="s", utc=True)
    eligible = {
        s
        for s, f in clean.items()
        if recent.isin(f.index).all()
        and len(bars[s].loc[recent[0] : recent[-1]]) > len(recent)
    }
    rows = []
    if eligible:
        strength = scores(clean)
        refs = {s: signals(s, b, strength) for s, b in clean.items()}
        for r in move_lab.lab.predictions(clean, refs, t, False):
            if r["symbol"] in eligible and (r["symbol"], r["n"]) not in issued:
                rows.append(
                    {
                        **r,
                        "directions": base.signals(r),
                        "cost": move_lab.cross.cost(r),
                        "calls": {},
                        "reconstructed": True,
                    }
                )
    return rows


def coverage(batch, pairs, bars, restored):
    """Compare archived timestamps with the last 21 scheduled H4 closes."""
    t = batch["cutoff"]
    expected = pd.to_datetime(grid("H4", t - 15 * 86400, t)[-21:], unit="s", utc=True)
    original = {(r["symbol"], r["n"]) for r in batch["rows"]}
    recovered = {(r["symbol"], r["n"]) for r in restored}
    report = []
    for symbol in sorted(pairs):
        states = [
            "Original"
            if (symbol, n) in original
            else "Recovered"
            if (symbol, n) in recovered
            else "Unavailable"
            for n in base.STEPS
        ]
        frame = bars.get(symbol)
        row = {
            "symbol": symbol,
            "states": states,
            "archive": False,
            "missing": [],
            "extra": [],
            "duplicates": [],
        }
        if frame is not None and not frame.empty:
            idx = frame.index
            idx = idx[(idx >= expected[0]) & (idx <= expected[-1])]
            row["archive"] = True
            for name, dates in (
                ("missing", expected.difference(idx)),
                ("extra", idx.difference(expected)),
                ("duplicates", idx[idx.duplicated()].unique()),
            ):
                row[name] = [int(d.timestamp()) for d in dates]
        report.append(row)
    return report


def refresh():
    data = json.loads((base.HOME / "latest.json").read_text())
    batch = data["batch"]
    t = batch["cutoff"]
    HOME.mkdir(exist_ok=True, parents=True)
    path = HOME / "latest.json"
    cached = json.loads(path.read_text()) if path.exists() else {}
    if (
        cached.get("issued") == batch["issued"]
        and cached.get("cutoff") == t
        and "coverage" in cached
    ):
        return
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        bars = base.snapshot(db, t)
    rows = restore(batch, bars)
    atomic(
        path,
        {
            "cutoff": t,
            "issued": batch["issued"],
            "computed": int(time.time()),
            "rows": rows,
            "coverage": coverage(batch, data["pairs"], bars, rows),
            "dates": grid("H4", t, t + 14 * 86400)[:30],
        },
    )


def combine(data, extra):
    b = data.get("batch", {})
    if (
        not b
        or extra.get("cutoff") != b["cutoff"]
        or extra.get("issued") != b["issued"]
    ):
        return {**data, "restored": [], "dates": [], "coverage": None}
    return {
        **data,
        "restored": extra["rows"],
        "dates": extra["dates"],
        "coverage": extra.get("coverage"),
    }


if __name__ == "__main__":
    refresh()

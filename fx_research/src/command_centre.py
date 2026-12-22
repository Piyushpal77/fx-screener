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


def refresh():
    data = json.loads((base.HOME / "latest.json").read_text())
    batch = data["batch"]
    t = batch["cutoff"]
    HOME.mkdir(exist_ok=True, parents=True)
    path = HOME / "latest.json"
    if path.exists() and json.loads(path.read_text())["issued"] == batch["issued"]:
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
        return {**data, "restored": [], "dates": []}
    return {**data, "restored": extra["rows"], "dates": extra["dates"]}


if __name__ == "__main__":
    refresh()

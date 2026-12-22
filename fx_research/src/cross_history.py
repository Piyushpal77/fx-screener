"""Replay M15 on six consecutive 360-bar blocks, preserving matched votes and entry times."""

import json
import sqlite3

import pandas as pd

from . import regime_lab as lab
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "cross_engine"


def collect():
    if (HOME / "history.json").exists():
        return
    HOME.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        t, snapshot = db.execute(
            "select cutoff,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
            (VERSION,),
        ).fetchone()
    files = {
        s + ".H4": {"file": f}
        for s, f in json.loads(snapshot).items()
        if s in lab.rotation.PAIRED
    }
    bars, _, signals = load(files, "H4")
    dates = grid("H4", t - 900 * 86400, t)
    blocks = []
    for i in (0, 720, 1440):
        end = dates[-1 - i]
        stamp = pd.Timestamp(end, unit="s", tz="UTC")
        b = {s: x.loc[:stamp] for s, x in bars.items()}
        groups = {"earlier": [], "recent": []}
        for r in lab.predictions(b, signals, end, True):
            groups[r["window"]].append(r)
        for name, offset in (("recent", i), ("earlier", i + 360)):
            rows = groups[name]
            blocks.insert(
                0,
                {
                    "start": dates[-1 - offset - 360],
                    "end": dates[-1 - offset],
                    "rows": rows,
                },
            )
            print(name, offset, len(rows), flush=True)
    atomic(
        HOME / "history.json", {"asof": t, "blocks": blocks, "sources": lab.sources()}
    )


if __name__ == "__main__":
    collect()

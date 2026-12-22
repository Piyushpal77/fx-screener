"""Replay M15 on six consecutive 360-bar blocks, retaining the three M16 cohorts."""

import json
import sqlite3

import pandas as pd

from . import regime_lab as lab
from .feed import ROOT, atomic
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "confidence"
SETUPS = {
    "Compression": (6, "Mean reversion"),
    "Exhaustion risk": (6, "Mean reversion"),
    "Moving average": (30, "Moving average"),
}


def observation(r):
    k = "Moving average" if r["n"] == 30 else r["regime"]
    if k not in SETUPS or SETUPS[k][0] != r["n"]:
        return None
    d = r["votes"][SETUPS[k][1]]
    if not d:
        return None
    row = {"symbol": r["symbol"], "t": r["t"], "setup": k, "d": d, "n": r["n"]}
    if "move" in r:
        row.update(
            hit=int(d * r["move"] > 0),
            momentum=int(r["votes"]["Momentum"] * r["move"] > 0),
            gross=d * r["payoff"],
        )
    return row


def collect():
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
            row = observation(r)
            if row:
                groups[r["window"]].append(row)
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

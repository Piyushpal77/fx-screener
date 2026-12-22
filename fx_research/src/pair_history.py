"""Pair-level views of the frozen M30 replay and prospective audit."""

import json
import math
import sqlite3
from collections import defaultdict
from contextlib import closing

import pandas as pd

from . import consolidation as audit
from .feed import ROOT, atomic
from .ledger import grid
from .lifecycle import observe

CACHE = ROOT / "command_centre" / "pair_history.json"


def readonly(path):
    return closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True))


def summarize(records, n):
    settled = [(t, n, result) for t, _, result, _ in records if result is not None]
    latest = sorted(records, key=lambda item: item[0], reverse=True)[:12]
    return {
        "stats": audit.report(settled)[str(n)],
        "settled": len(settled),
        "pending": sum(state == "Pending" for _, _, _, state in records),
        "gaps": sum(state == "Unresolved" for _, _, _, state in records),
        "recent": [
            {"t": t, "directions": directions, "result": result, "state": state}
            for t, directions, result, state in latest
        ],
    }


def reconcile(rows, expected):
    actual = audit.report(rows)
    for n, table in expected.items():
        if actual[n].keys() != table.keys():
            raise ValueError("Replay engine mismatch")
        for engine, metrics in table.items():
            for key, value in metrics.items():
                observed = actual[n][engine][key]
                if observed != value and (
                    observed is None
                    or value is None
                    or not math.isclose(observed, value, abs_tol=1e-12)
                ):
                    raise ValueError(f"Replay mismatch for {n} {engine} {key}")


def refresh():
    plan = json.loads((audit.HOME / "plan.json").read_text())
    if (
        CACHE.exists()
        and json.loads(CACHE.read_text())["registered"] == plan["registered"]
    ):
        return
    history = json.loads((audit.source.cross.HOME / "history.json").read_text())
    t = plan["asof"]
    if history["asof"] != t or plan["signature"] != audit.signature():
        raise ValueError("Incompatible replay")
    with readonly(ROOT / "ledger.sqlite") as db:
        bars = audit.snapshot(db, t)
    dates = grid("H4", t - 900 * 86400, t)
    index = pd.to_datetime(dates, unit="s", utc=True)
    position = {date: i for i, date in enumerate(dates)}
    closes = {s: f.Close.reindex(index).to_numpy() for s, f in bars.items()}
    groups = defaultdict(list)
    all_rows = []
    for block, expected in zip(history["blocks"][2:], plan["periods"], strict=True):
        sample = []
        for row in block["rows"]:
            s, n, start = row["symbol"], row["n"], row["t"]
            i = position[start]
            path = slice(i, i + n + 1)
            result = audit.score(row, closes[s][path], dates[path])
            groups[s, n].append((start, audit.signals(row), result, "Settled"))
            sample.append((start, n, result))
        reconcile(sample, expected)
        all_rows.extend(sample)
    reconcile(all_rows, plan["test"])
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    atomic(
        CACHE,
        {
            "registered": plan["registered"],
            "asof": t,
            "pairs": {
                s + str(n): summarize(rows, n) for (s, n), rows in groups.items()
            },
        },
    )


def prospective(db, symbol, n, registered, cutoff, load_closes=None):
    records = []
    observations = []
    for t, raw, outcome in db.execute(
        """SELECT b.t,b.payload,s.payload FROM batches b
           LEFT JOIN settled s ON s.t=b.t AND s.s=? AND s.n=?
           WHERE b.t>? AND b.t<=?""",
        (symbol, n, registered, cutoff),
    ):
        batch = json.loads(raw)
        if (
            batch["origin"] != "prospective"
            or batch["cutoff"] != t
            or not t <= batch["issued"] <= t + 900
        ):
            continue
        for row in batch["rows"]:
            if row["symbol"] != symbol or row["n"] != n or row.get("reconstructed"):
                continue
            dates = grid("H4", t, min(cutoff, t + 14 * 86400))
            mature = len(dates) >= n
            result = json.loads(outcome) if mature and outcome else None
            state = (
                "Settled"
                if result is not None
                else "Unresolved"
                if mature
                else "Pending"
            )
            records.append((t, row["directions"], result, state))
            if load_closes is not None:
                observations.append((t, row, result, mature))
            break
    summary = summarize(records, n)
    observations.sort(key=lambda item: item[0], reverse=True)
    visible = [item for i, item in enumerate(observations) if i < 12 or not item[3]]
    closes = (
        load_closes()
        if any(not mature and t < cutoff for t, _, _, mature in visible)
        else {}
    )
    summary["lifecycle"] = [
        observe(t, row, cutoff, closes, result) for t, row, result, _ in visible
    ]
    return summary


def read(data, symbol, n, load_closes=None):
    cutoff = data["batch"]["cutoff"]
    registered = data["registered"]
    history = None
    if CACHE.exists():
        cache = json.loads(CACHE.read_text())
        if cache["registered"] == registered and cache["asof"] == data["asof"]:
            history = cache["pairs"].get(symbol + str(n))
    with readonly(audit.HOME / "audit.sqlite") as db:
        forward = prospective(db, symbol, n, registered, cutoff, load_closes)
    return {
        "forward": forward,
        "history": history,
        "asof": data["asof"],
        "cutoff": cutoff,
    }


if __name__ == "__main__":
    refresh()

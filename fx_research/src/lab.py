"""Low-priority historical entry studies and read-only prospective replay."""

import hashlib
import json
import os
import sqlite3
import time

import duckdb
import pandas as pd

from .advanced import CORE, MACRO, features
from .feed import PAIRS, ROOT, atomic, manifest, read
from .lab_feed import LAB, prices, refresh
from .rules import HOLDOUT, VERSION, load
from .simulation import COLUMNS, Bar, Forecast, Tape, simulate_set

LAB_VERSION = "entry-1"
FOLDS = {
    "Development": ("2025-01-01", "2025-07-01"),
    "Walk 1": ("2025-07-01", "2025-10-01"),
    "Walk 2": ("2025-10-01", "2026-01-01"),
    "Exit test": ("2026-01-01", "2026-07-01"),
}


def utc(s):
    return int(pd.Timestamp(s, tz="UTC").timestamp())


def tape_for(hourly, finer, until):
    def rows(frame):
        return [
            Bar(int(t.timestamp()), o, h, l, c)
            for t, o, h, l, c in frame.itertuples()
            if t.timestamp() < until
        ]

    bars = rows(hourly)
    gaps = []
    for i in range(1, len(bars)):
        prev = bars[i - 1].end
        if bars[i].end - prev == 3600:
            continue
        a = pd.Timestamp(prev, unit="s", tz="UTC").tz_convert("Europe/London")
        b = pd.Timestamp(bars[i].end - 3600, unit="s", tz="UTC").tz_convert(
            "Europe/London"
        )
        # Recognise only the normal weekend closure, not a midweek missing quote.
        if (
            a.weekday() == 4
            and a.hour >= 21
            and b.weekday() == 0
            and b.hour == 0
            and (b.date() - a.date()).days == 3
        ):
            continue
        gaps.append(i)
    return Tape(bars, rows(finer) if finer is not None else (), gaps)


def histories(df, lo, hi):
    return [
        Forecast(
            int(r.Index.timestamp()),
            1 if r.score > 0 else -1,
            r.close,
            r.atr,
            r.lower,
            r.upper,
            int(r.Index.timestamp()),
        )
        for r in df.itertuples()
        if lo <= r.Index.timestamp() < hi and abs(r.score) >= 0.10
    ]


def prospects(db, s, f, engine):
    data = db.execute(
        """SELECT f.id,e.issued,e.payload FROM experiments e JOIN forecasts f ON f.id=e.forecast
        WHERE f.symbol=? AND f.frame=? AND f.version=? AND e.engine=? AND f.kind='prospective'
        AND e.origin='prospective' AND e.payload IS NOT NULL ORDER BY e.issued""",
        (s, f, VERSION, engine),
    )
    result = []
    for key, issued, payload in data:
        x = json.loads(payload)
        if x["direction"]:
            result.append(
                Forecast(
                    issued,
                    x["direction"],
                    x["close"],
                    x["atr"],
                    x["lower"],
                    x["upper"],
                    key,
                )
            )
    return result


def qualify(data):
    # Compare on identical forecast IDs and targets in the unrestricted lane only.
    closed = data[(data.policy == "All") & data.gross.notna()]
    base = closed[closed.variant == 0][["forecast", "target", "gross"]]
    paired = closed[closed.variant != 0].merge(
        base, on=["forecast", "target"], suffixes=("", "_base")
    )
    paired["delta"] = paired.gross - paired.gross_base
    groups = paired.groupby(["variant", "target"]).agg(
        n=("delta", "size"), edge=("delta", "mean"), expectancy=("gross", "mean")
    )
    return {
        k: float(r.edge)
        for k, r in groups.iterrows()
        if r.n >= 8 and r.edge > 0 and r.expectancy > 0
    }


def shortlist(studies):
    if len(studies) != 3:
        return []
    common = set.intersection(*(set(x) for x in studies))
    return sorted(common, key=lambda k: (-min(x[k] for x in studies), k))[:3]


def write(db, path, tape, forecasts, f, allowed=None):
    df = pd.DataFrame.from_records(
        simulate_set(tape, forecasts, f, allowed), columns=COLUMNS
    )
    if df.empty:
        return {}
    for col in ("entry_time", "end_time"):
        df[col] = df[col].astype("Int64")
    for col in ("entry", "gross", "mfe", "mae", "mark", "risk", "atr", "target"):
        df[col] = df[col].astype("float64")
    tmp = path.with_suffix(".part")
    db.from_df(df).write_parquet(str(tmp), compression="zstd")
    tmp.replace(path)
    return qualify(df) if allowed is None else {}


def input_frames(db, log, s):
    item = log.get(s + ".60", {})
    if not item.get("file") or item.get("error"):
        return None, None
    fine = log.get(s + ".15", {})
    return read(db, item), read(db, fine) if fine.get("file") and not fine.get(
        "error"
    ) else None


def background():
    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x40)
    LAB.mkdir(exist_ok=True, parents=True)
    return duckdb.connect(config={"threads": 1, "memory_limit": "512MB"})


def study(symbols=None):
    db = background()
    log = manifest()
    cache = prices()
    if not cache:
        raise ValueError("Run src.lab_feed first")
    inputs = {
        "bars": log,
        "execution": cache,
        "version": LAB_VERSION,
        "engine": CORE,
        "folds": FOLDS,
    }
    key = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()[:16]
    folder = LAB / key
    folder.mkdir(exist_ok=True)
    atomic(folder / "inputs.json", inputs)
    instruments = symbols or ["EURUSD", "GBPUSD", "USDJPY"] + [
        s for s in PAIRS if s not in ("EURUSD", "GBPUSD", "USDJPY", "USDINR")
    ]
    frames = {f: load(log, f) for f in ("H4", "D1")}
    files = []
    for s in instruments:
        hour, fine = input_frames(db, cache, s)
        if hour is None:
            continue
        tapes = {
            name: tape_for(hour, fine, utc(end)) for name, (_, end) in FOLDS.items()
        }
        for f, (bars, _, rules) in frames.items():
            if s not in rules:
                continue
            checkpoint = folder / f"{s}-{f}.json"
            if checkpoint.exists():
                files.extend(json.loads(checkpoint.read_text()))
                continue
            x = features(s, bars, rules[s].loc[rules[s].index < HOLDOUT])
            if x.empty:
                continue
            studies = []
            completed = []
            for phase, (start, end) in FOLDS.items():
                assert utc(end) <= HOLDOUT.timestamp()
                fs = histories(x, utc(start), utc(end))
                if not fs:
                    continue
                tape = tapes[phase]
                if not tape.bars:
                    continue
                allowed = shortlist(studies) if phase == "Exit test" else None
                p = folder / f"{s}-{f}-{phase.replace(' ', '')}.parquet"
                scores = write(db, p, tape, fs, f, allowed)
                studies.append(scores)
                completed.append(
                    {
                        "symbol": s,
                        "frame": f,
                        "phase": phase,
                        "file": p.relative_to(LAB).as_posix(),
                        "count": len(fs),
                        "asof": tape.bars[-1].end,
                        "shortlist": allowed or [],
                    }
                )
            atomic(checkpoint, completed)
            files.extend(completed)
            print(
                s,
                f,
                [(a["phase"], a["count"], len(a["shortlist"])) for a in completed],
                flush=True,
            )
        if not symbols:
            atomic(
                LAB / "historical.json",
                {
                    "key": key,
                    "files": files,
                    "updated": int(time.time()),
                    "complete": False,
                },
            )
    if not symbols:
        atomic(
            LAB / "historical.json",
            {"key": key, "files": files, "updated": int(time.time()), "complete": True},
        )
    db.close()
    return files


def live(fetch=False):
    db = background()
    log = prices()
    stamp = int(time.time())
    files = []
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as source:
        source.execute("BEGIN")
        if not source.execute(
            "select 1 from sqlite_master where name='experiments'"
        ).fetchone():
            return
        batches = [
            (s, f, e, prospects(source, s, f, e))
            for s in PAIRS[:-1]
            for f in ["H4", "D1"]
            for e in (CORE, MACRO)
        ]
    source.close()
    symbols = sorted({s for s, _, _, fs in batches if fs})
    if fetch and symbols:
        log = refresh(symbols)
        stamp = int(time.time())
    for s, f, e, fs in batches:
        if not fs:
            continue
        hour, fine = input_frames(db, log, s)
        if hour is None:
            continue
        tape = tape_for(hour, fine, stamp + 1)
        if not tape.bars or tape.starts[0] > fs[0].issued:
            continue
        p = LAB / f"{s}-{f}-{e}-{stamp}.parquet"
        write(db, p, tape, fs, f)
        files.append(
            {
                "symbol": s,
                "frame": f,
                "phase": "Live core" if e == CORE else "Live macro",
                "file": p.name,
                "count": len(fs),
                "asof": tape.bars[-1].end,
                "shortlist": [],
            }
        )
    db.close()
    atomic(LAB / "live.json", {"updated": stamp, "files": files, "prices": log})


if __name__ == "__main__":
    import sys

    if "--live" in sys.argv:
        live("--refresh" in sys.argv)
    else:
        study()

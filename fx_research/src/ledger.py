"""One writer. Replaying a cycle cannot promote a reconstruction or replace a forecast."""

import json
import sqlite3
import time

import pandas as pd

from .feed import ROOT
from .rules import STEPS, VERSION, baseline, select


def connect(root=ROOT):
    root.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(root / "ledger.sqlite", timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA journal_mode=WAL;
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS cycles(frame TEXT,cutoff INTEGER,version TEXT,issued INTEGER,kind TEXT,snapshot TEXT,primary key(frame,cutoff,version));
    CREATE TABLE IF NOT EXISTS forecasts(id INTEGER PRIMARY KEY,symbol TEXT,frame TEXT,cutoff INTEGER,version TEXT,kind TEXT,payload TEXT,
    UNIQUE(symbol,frame,cutoff,version),FOREIGN KEY(frame,cutoff,version) REFERENCES cycles);
    CREATE TABLE IF NOT EXISTS outcomes(forecast INTEGER REFERENCES forecasts,step INTEGER,observed INTEGER,change REAL,mfe REAL,mae REAL,PRIMARY KEY(forecast,step));
    CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY,value TEXT);
    CREATE INDEX IF NOT EXISTS timeline ON forecasts(frame,cutoff);
    """)
    return db


def backup(db, path):
    with sqlite3.connect(path) as target:
        db.backup(target)
        if target.execute("pragma integrity_check").fetchone()[0] != "ok":
            raise ValueError("Invalid backup")
    target.close()


def grid(frame, start, end):
    zone = "Europe/London" if frame == "D1" else "UTC"
    last = pd.Timestamp(end, unit="s", tz=zone)
    first = pd.Timestamp(start, unit="s", tz=zone).normalize()
    dates = pd.date_range(first, last, freq="D" if frame == "D1" else "4h")
    return [
        int(t.timestamp())
        for t in dates
        if t.timestamp() > start
        and (t - pd.Timedelta(seconds=1)).weekday() < 5
        and not (frame == "H4" and t.weekday() == 5)
    ]


def latest(frame, ts):
    return grid(frame, ts - 7 * 86400, ts)[-1]


def capture(db, frame, cutoff, issued, log, signals, initial=False):
    stamp = pd.Timestamp(cutoff, unit="s", tz="UTC")
    if issued < cutoff:
        raise ValueError("Future close")
    rows = {}
    snapshot = {}
    for s, df in signals.items():
        meta = log[s + "." + frame]
        if stamp in df.index and not meta.get("error") and meta["checked"] >= cutoff:
            rows[s] = baseline(df.loc[stamp])
            snapshot[s] = meta["file"]
    select(rows)
    kind = (
        "prospective"
        if issued - cutoff <= 900
        else ("snapshot" if initial else "reconstructed")
    )
    other = "D1" if frame == "H4" else "H4"
    for s, row in rows.items():
        prior = db.execute(
            """select f.cutoff,f.payload from forecasts f join cycles c using(frame,cutoff,version)
        where f.symbol=? and f.frame=? and f.version=? and f.cutoff<=? and c.issued<=? and f.kind='prospective'
        order by f.cutoff desc limit 1""",
            (s, other, VERSION, cutoff, issued),
        ).fetchone()
        if prior and prior["cutoff"] == latest(other, cutoff):
            row["other_cutoff"] = prior["cutoff"]
            row["other_direction"] = json.loads(prior["payload"])["Momentum"]
    if not rows:
        kind = "missed"
    with db:
        fresh = db.execute(
            "INSERT OR IGNORE INTO cycles VALUES(?,?,?,?,?,?)",
            (frame, cutoff, VERSION, issued, kind, json.dumps(snapshot)),
        )
        if not fresh.rowcount:
            return
        for s, row in rows.items():
            db.execute(
                "INSERT INTO forecasts(symbol,frame,cutoff,version,kind,payload) VALUES(?,?,?,?,?,?)",
                (s, frame, cutoff, VERSION, kind, json.dumps(row, allow_nan=False)),
            )


def settle(db, frame, bars, asof):
    steps = STEPS[frame]
    pending = db.execute(
        """SELECT f.id,symbol,cutoff,payload,coalesce(max(step),0) done
       FROM forecasts f LEFT JOIN outcomes o ON f.id=o.forecast WHERE frame=? AND f.kind!='snapshot'
       GROUP BY f.id HAVING done<?""",
        (frame, steps[-1]),
    ).fetchall()
    with db:
        for x in pending:
            s = x["symbol"]
            if s not in bars:
                continue
            df = bars[s]
            ref = json.loads(x["payload"])["close"]
            t = pd.Timestamp(x["cutoff"], unit="s", tz="UTC")
            future = df[
                (df.index > t) & (df.index <= pd.Timestamp(asof, unit="s", tz="UTC"))
            ]
            for n in steps:
                if n <= x["done"] or n > len(future):
                    continue
                window = future.iloc[:n]
                db.execute(
                    "INSERT OR IGNORE INTO outcomes VALUES(?,?,?,?,?,?)",
                    (
                        x["id"],
                        n,
                        int(window.index[-1].timestamp()),
                        float(window.Close.iloc[-1] / ref - 1),
                        float(window.High.max() / ref - 1),
                        float(window.Low.min() / ref - 1),
                    ),
                )


def update(db, frame, log, bars, signals, ts=None):
    ts = ts or int(time.time())
    last = db.execute(
        "SELECT max(cutoff) FROM cycles WHERE frame=? AND version=?", (frame, VERSION)
    ).fetchone()[0]
    due = latest(frame, ts - 30)
    for t in grid(frame, last or due - 1, due):
        capture(db, frame, t, ts, log, signals, not last)
    settle(db, frame, bars, ts)


def summary(db, method="Momentum", group="All instruments"):
    return [
        dict(r)
        for r in db.execute(
            """WITH sample AS
       (SELECT frame,kind,step,change,json_extract(payload,?) direction
       FROM forecasts f JOIN outcomes o ON o.forecast=f.id
       WHERE version=? AND (?='All instruments' OR EXISTS
       (SELECT 1 FROM json_each(payload,'$.groups') WHERE value=?)))
       SELECT frame,kind,step,count(*) n,
       round(avg(case when change*direction>0 then 100.0 else 0 end),1) hit,
       round(100*avg(change*direction),4) gross
       FROM sample WHERE direction!=0
       GROUP BY frame,kind,step ORDER BY frame,kind,step""",
            ('$."' + method + '"', VERSION, group, group),
        )
    ]

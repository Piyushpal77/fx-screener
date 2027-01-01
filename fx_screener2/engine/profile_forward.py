"""Forward-only profile experiment. Never writes to the production tracker."""
import math
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from .scorer import classify_signal

DB = Path(__file__).resolve().parents[2] / ".fx_profile_forward.sqlite3"


def adjusted(score, migration, points=5):
    direction = {"Rising": 1, "Falling": -1}.get(migration, 0)
    if not score or not direction:
        return score
    magnitude = abs(score) + (points if score * direction > 0 else -points)
    return math.copysign(min(100, max(0, magnitude)), score)


def compare(pair, config, points=5):
    score = adjusted(pair.composite_score, pair.d1.indicators.value_migration, points)
    signal = classify_signal(score, config, "PULLBACK" in pair.signal, pair.is_early_entry)
    return {"score": round(score, 1), "signal": signal}


def qualifies(signal):
    return "STRONG" in signal or "EARLY" in signal


def record(pairs, universe, config, source, path=DB, now=None):
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    provider = config.provider.active.lower()
    if "synthetic" in (provider + source).lower():
        return None
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS observations (
            provider TEXT, pair TEXT, bar INTEGER, observed INTEGER, migration TEXT,
            base REAL, shadow REAL, base_label TEXT, shadow_label TEXT,
            baseline INTEGER, profile INTEGER, risk REAL, outcome REAL, closed INTEGER,
            PRIMARY KEY(provider,pair,bar))""")
        # A fresh cohort prevents legacy observations from biasing the comparison.
        db.execute("""CREATE TABLE IF NOT EXISTS three_way (
            provider TEXT, pair TEXT, bar INTEGER, observed INTEGER, migration TEXT,
            base REAL, shadow REAL, base_label TEXT, shadow_label TEXT,
            baseline INTEGER, profile INTEGER, risk REAL, one_score REAL,
            one_label TEXT, one_active INTEGER, outcome REAL, closed INTEGER,
            PRIMARY KEY(provider,pair,bar))""")
        for p in pairs:
            name = p.spec.pair
            frames = universe[name]
            h = frames["H4"]
            if h.empty or any(f.attrs.get("is_synthetic") for f in frames.values()):
                continue
            times = pd.to_datetime(h.index, utc=True)
            bar = times[-1]
            for table in ("observations", "three_way"):
                for key, seen, risk, score in db.execute(
                    f"SELECT bar,observed,risk,base FROM {table} WHERE provider=? AND pair=? AND closed IS NULL",
                    (provider, name)).fetchall():
                    if key < times[0].timestamp():
                        db.execute(f"UPDATE {table} SET closed=-1 WHERE provider=? AND pair=? AND bar=?",
                                   (provider, name, key))
                        continue
                    start = times.searchsorted(pd.Timestamp(seen, unit="s", tz="UTC"), side="right")
                    # Require a subsequent bar as confirmation that bar six is complete.
                    if start + 6 >= len(h) or times[start + 6] > now:
                        continue
                    move = float(h.Close.iloc[start + 5]) - float(h.Open.iloc[start])
                    result = move * (1 if score > 0 else -1) / risk
                    if math.isfinite(result):
                        db.execute(f"""UPDATE {table} SET outcome=?,closed=?
                            WHERE provider=? AND pair=? AND bar=?""",
                            (result, int(times[start+6].timestamp()), provider, name, key))
            if not pd.Timedelta(0) <= now - bar < pd.Timedelta(hours=4):
                continue
            one = compare(p, config, 1)
            alt = compare(p, config)
            base, profile = qualifies(p.signal), qualifies(alt["signal"])
            if not (base or profile or qualifies(one["signal"])):
                continue
            risk = abs(p.trade_plan.entry_price - p.trade_plan.stop_loss_price)
            if not math.isfinite(risk) or risk <= 0:
                continue
            db.execute("INSERT OR IGNORE INTO three_way VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
                       (provider, name, int(bar.timestamp()), int(now.timestamp()),
                        p.d1.indicators.value_migration, p.composite_score, alt["score"],
                        p.signal, alt["signal"], base, profile, risk,
                        one["score"], one["signal"], qualifies(one["signal"])))
        stats = {}
        for label, condition in {"Original":"baseline", "One":"one_active", "Profile":"profile",
                                 "OneAdded":"one_active AND NOT baseline",
                                 "OneDropped":"baseline AND NOT one_active",
                                 "Added":"profile AND NOT baseline", "Dropped":"baseline AND NOT profile"}.items():
            n, pending, avg, hit, expired = db.execute(f"""SELECT count(outcome),
                count(*) FILTER(WHERE closed IS NULL), avg(outcome), avg(outcome>0),
                count(*) FILTER(WHERE closed=-1) FROM three_way WHERE provider=? AND {condition}""",
                (provider,)).fetchone()
            stats[label] = dict(n=n, pending=pending, avg=avg, hit=hit, expired=expired)
        return stats

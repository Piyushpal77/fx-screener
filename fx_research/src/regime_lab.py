"""Matched H4 engine comparison and frozen, prospective regime routing."""

import hashlib
import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import adaptive, horizon, opportunity, rotation, trial
from .advanced import features
from .feed import ROOT, atomic
from .ledger import grid
from .rules import NAMES, VERSION, load

HOME = ROOT / "regime_lab"
ENGINE = "regime-v1"
ROUTE = "Regime choice"
MIN_CALLS = 20
MIN_DATES = 6


def sources():
    modules = (
        "regime_lab",
        "adaptive",
        "horizon",
        "opportunity",
        "rotation",
        "trial",
        "advanced",
        "rules",
        "feed",
        "ledger",
    )
    return {
        m: hashlib.sha256(
            Path(__file__).with_name(m + ".py").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for m in modules
    }


def compare(rows):
    if not rows:
        return {}
    result = {}
    for name in rows[0]["votes"]:
        calls = [r for r in rows if r["votes"][name]]
        hits = sum(r["votes"][name] * r["move"] > 0 for r in calls)
        count = len(calls)
        dates = len({r["t"] for r in calls})
        result[name] = {
            "calls": count,
            "dates": dates,
            "accuracy": hits / count if count else None,
            "matched": sum(r["votes"]["Momentum"] * r["move"] > 0 for r in calls)
            / count
            if count
            else None,
            "score": (2 * hits - count) / len(rows),
            "gross": sum(r["votes"][name] * r["payoff"] for r in calls) / len(rows),
            "eligible": count >= MIN_CALLS and dates >= MIN_DATES,
        }
    return result


def leader(metrics):
    eligible = {
        k: v["score"]
        for k, v in metrics.items()
        if v["eligible"] and k not in (ROUTE, "Random direction")
    }
    winners = [k for k, v in eligible.items() if v == max(eligible.values()) and v > 0]
    return winners[0] if len(winners) == 1 else None


def route(row, choices):
    engine = choices[str(row["n"])][row["regime"]]
    return {
        **row,
        "engine": engine,
        "votes": {**row["votes"], ROUTE: row["votes"].get(engine, 0)},
    }


def report(rows):
    out = {}
    for n in horizon.STEPS:
        group = [r for r in rows if r["n"] == n]
        out[str(n)] = {}
        for regime in (*rotation.REGIMES, "All"):
            sample = [r for r in group if regime == "All" or r["regime"] == regime]
            metrics = compare(sample)
            out[str(n)][regime] = {
                "count": len(sample),
                "metrics": metrics,
                "leader": leader(metrics),
            }
    return out


def predictions(bars, signals, t, development):
    idx = pd.to_datetime(grid("H4", t - 270 * 86400, t), unit="s", utc=True)
    frames = {p: b.reindex(idx) for p, b in bars.items()}
    scales = {
        p: signals[p].atr.reindex(idx).where(b.Close.rolling(15).count() == 15)
        for p, b in frames.items()
    }
    moves = pd.DataFrame(
        {p: b.Close.diff(3) / scales[p] for p, b in frames.items()}, index=idx
    )
    for p, b in bars.items():
        if b.empty:
            continue
        x = features(p, bars, signals[p])
        if x.empty:
            continue
        regimes = rotation.detect(p, frames[p], scales[p], moves)
        for n in horizon.STEPS:
            z, c, atr, good, intact = horizon.inputs(b, x, n)
            eligible = good & intact
            ages = range(n, 721, n) if development else (0,)
            for age in ages:
                stamp = idx[-1 - age]
                if stamp not in regimes.index or stamp not in b.index:
                    continue
                j = b.index.get_loc(stamp)
                if not good[j] or (
                    development
                    and (not intact[j] or b.index[j + n] != idx[-1 - age + n])
                ):
                    continue
                ref = signals[p].loc[stamp, NAMES]
                if ref.isna().any():
                    continue
                eligible[j] = True
                model = adaptive if n == 6 else opportunity
                pred = horizon.forecast(z, c, atr, j, n, eligible, model)
                if not pred:
                    continue
                votes = {name: int(ref[name]) for name in NAMES}
                core = float(x.at[stamp, "score"])
                votes["Core"] = int(np.sign(core)) if abs(core) >= 0.1 else 0
                votes["M10"] = pred["previous"] if n == 6 else pred.get("m10", 0)
                votes["M11"] = pred["direction"] if n == 6 else pred["baseline"]
                if n != 6:
                    # The M13 adapter does not carry the original M10 direction.
                    votes["M10"] = horizon.forecast(z, c, atr, j, n, eligible)[
                        "direction"
                    ]
                    agrees = trial.agrees(
                        {
                            "direction": votes["M11"],
                            "core": core,
                            "momentum": votes["Momentum"],
                            "previous": votes["M10"],
                        }
                    )
                    votes["M12"] = votes["M11"] if agrees else 0
                    if n == 30:
                        votes["M13 direction"] = pred["direction"]
                    votes["M13 selected"] = pred["direction"] if pred["selected"] else 0
                votes["M14"] = int(regimes.at[stamp, "direction"])
                r = {
                    "symbol": p,
                    "t": int(stamp.timestamp()),
                    "n": n,
                    "price": float(c[j]),
                    "atr": float(atr[j]),
                    "regime": regimes.at[stamp, "regime"],
                    "votes": votes,
                }
                if development:
                    r.update(
                        window="earlier" if age > 360 else "recent",
                        move=float(c[j + n] - c[j]),
                        payoff=float((c[j + n] - c[j + 1]) / atr[j]),
                    )
                yield r


def replay(rows):
    earlier = report([r for r in rows if r["window"] == "earlier"])
    choices = {
        n: {k: v["leader"] for k, v in regimes.items() if k != "All"}
        for n, regimes in earlier.items()
    }
    recent = report([route(r, choices) for r in rows if r["window"] == "recent"])
    return {"choices": choices, "earlier": earlier, "recent": recent}


def track(db, batch, bars):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS batches(t INTEGER PRIMARY KEY,payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS results(t INTEGER,s TEXT,n INTEGER,payload TEXT,PRIMARY KEY(t,s,n));
    """)
    with db:
        db.execute(
            "insert or ignore into batches values(?,?)",
            (batch["cutoff"], json.dumps(batch, allow_nan=False)),
        )
        done = set(db.execute("select t,s,n from results"))
        pending = 0
        for t, raw in db.execute("select t,payload from batches"):
            stored = json.loads(raw)
            if stored["origin"] != "prospective":
                continue
            dates = grid("H4", t, batch["cutoff"])[:30]
            for r in stored["rows"]:
                s, n = r["symbol"], r["n"]
                if (t, s, n) in done:
                    continue
                pending += 1
                if len(dates) < n or s not in bars:
                    continue
                idx = pd.to_datetime([t, *dates[:n]], unit="s", utc=True)
                path = bars[s].Close.reindex(idx).to_numpy(float)
                if not np.isfinite(path).all() or path[0] != r["price"]:
                    continue
                r.update(
                    move=float(path[-1] - path[0]),
                    payoff=float((path[-1] - path[1]) / r["atr"]),
                )
                db.execute(
                    "insert into results values(?,?,?,?)",
                    (t, s, n, json.dumps(r, allow_nan=False)),
                )
                pending -= 1
    saved = json.loads(
        db.execute(
            "select payload from batches where t=?", (batch["cutoff"],)
        ).fetchone()[0]
    )
    return {
        "batch": saved,
        "pending": pending,
        "forward": report(
            [json.loads(p) for (p,) in db.execute("select payload from results")]
        ),
    }


def build(db, development=False):
    t, kind, snapshot = db.execute(
        "select cutoff,kind,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    files = {
        s + ".H4": {"file": f}
        for s, f in json.loads(snapshot).items()
        if s in rotation.PAIRED
    }
    bars, _, signals = load(files, "H4")
    bars = {s: b.loc[: pd.Timestamp(t, unit="s", tz="UTC")] for s, b in bars.items()}
    HOME.mkdir(exist_ok=True, parents=True)
    lock = HOME / "frozen.json"
    if development and not lock.exists():
        study = replay(list(predictions(bars, signals, t, True)))
        atomic(
            lock,
            {
                **study,
                "sources": sources(),
                "engine": ENGINE,
                "asof": t,
                "registered": int(time.time()),
            },
        )
    study = json.loads(lock.read_text())
    if study["sources"] != sources():
        raise ValueError("Registered model changed")
    rows = [route(r, study["choices"]) for r in predictions(bars, signals, t, False)]
    issued = int(time.time())
    live = (
        not development
        and kind == "prospective"
        and study["registered"] < t <= issued <= t + 900
    )
    batch = {
        "cutoff": t,
        "issued": issued,
        "origin": "prospective" if live else "snapshot",
        "rows": rows,
    }
    with sqlite3.connect(HOME / "study.sqlite") as store:
        atomic(HOME / "latest.json", track(store, batch, bars))


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

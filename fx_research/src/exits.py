"""M18 walk-forward exits for the registered M17 confirmation entry."""

import json
import sqlite3
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from . import reversal as rev
from .feed import COLS, ROOT, atomic, read, valid
from .ledger import grid
from .rules import VERSION, load

HOME = ROOT / "exits"
MODES = ("M17", "Target", "Stop", "Timer", "Bracket", "Combined")


def levels(history):
    fills = [x for x in history if x is not None]
    if len(fills) < 20:
        raise ValueError("Too few confirmation fills")
    return {
        "fills": len(fills),
        "target": float(np.median([x.High.max() for x in fills])),
        "stop": float(np.quantile([-x.Low.min() for x in fills], 0.75)),
        "timer": int(
            np.ceil(np.median([x.High.to_numpy().argmax() + 1 for x in fills]))
        ),
    }


def normalize(b, price, scale, d):
    x = d * (b[COLS] - price) / scale
    if d < 0:
        x[["High", "Low"]] = x[["Low", "High"]].to_numpy()
    return x


def path(r, bars, end):
    t = r["t"]
    dates = grid("H4", t, min(t + 12 * 86400, end))[:6]
    if len(dates) < 6 or r["symbol"] not in bars:
        return False
    b = bars[r["symbol"]].reindex(pd.to_datetime([t, *dates], unit="s", utc=True))
    if not valid(b).all() or b.Close.iloc[0] != r["price"]:
        return False
    entry = rev.simulate(r["d"] * (b.Close.to_numpy() - r["price"]) / r["atr"])[
        "Confirmation"
    ]["entry"]
    if entry is None:
        return None
    price = b.Close.iloc[entry]
    x = normalize(b.iloc[entry + 1 :], price, r["atr"], r["d"])
    x.attrs.update(price=price, scale=r["atr"], d=r["d"], symbol=r["symbol"])
    return x


def touch(bar, tp, sl):
    if bar.Open <= -sl:
        return "stop", float(bar.Open)
    if bar.Open >= tp:
        return "target", tp
    if bar.High >= tp and bar.Low <= -sl:
        return "ambiguous", None
    if bar.Low <= -sl:
        return "stop", -sl
    if bar.High >= tp:
        return "target", tp
    return None


def finer(x, stamp, hours, tp, sl):
    a = x.attrs
    if a["symbol"] not in hours:
        return None
    b = hours[a["symbol"]].reindex(pd.date_range(end=stamp, periods=4, freq="h"))
    if not valid(b).all():
        return None
    q = normalize(b, a["price"], a["scale"], a["d"])
    if not np.allclose(
        [q.Open.iloc[0], q.High.max(), q.Low.min(), q.Close.iloc[-1]],
        x.loc[stamp, ["Open", "High", "Low", "Close"]],
        rtol=0,
        atol=0.0001,
    ):
        return None
    for bar in q.itertuples():
        result = touch(bar, tp, sl)
        if result:
            return result
    return None


def simulate(x, plan, hours):
    if x is None:
        return {m: ("miss", 0.0) for m in MODES}
    out = {}
    for m in MODES:
        tp = plan["target"] if m in ("Target", "Bracket", "Combined") else np.inf
        sl = plan["stop"] if m in ("Stop", "Bracket", "Combined") else np.inf
        window = x.iloc[: plan["timer"]] if m in ("Timer", "Combined") else x
        for bar in window.itertuples():
            result = touch(bar, tp, sl)
            if result:
                if result[0] == "ambiguous":
                    result = finer(x, bar.Index, hours, tp, sl) or result
                out[m] = result
                break
        else:
            out[m] = ("time", float(window.Close.iloc[-1]))
    return out


def summary(rows):
    stats = {}
    for m in MODES:
        paired = [r for r in rows if r[m][1] is not None]
        count = len(paired)
        gross = sum(r[m][1] for r in paired)
        fills = sum(r[m][0] != "miss" for r in paired)
        stats[m] = {
            "calls": len(rows),
            "resolved": count,
            "fills": fills,
            "gross": gross / count if count else None,
            "stress": (gross - 0.05 * fills) / count if count else None,
            "lift": sum(r[m][1] - r["M17"][1] for r in paired) / count
            if count
            else None,
            **{
                k: sum(r[m][0] == k for r in rows)
                for k in ("time", "stop", "target", "ambiguous")
            },
        }
    return stats


def register(bars, signals, hours):
    data = json.loads((rev.conf.HOME / "history.json").read_text())
    history = []
    periods = []
    test = []
    for i, block in enumerate(data["blocks"]):
        plan = levels(history) if i >= 2 else None
        paths = []
        for r in block["rows"]:
            if r["setup"] != rev.SETUP:
                continue
            s = r["symbol"]
            stamp = pd.Timestamp(r["t"], unit="s", tz="UTC")
            x = path(
                {
                    **r,
                    "price": bars[s].at[stamp, "Close"],
                    "atr": signals[s].at[stamp, "atr"],
                },
                bars,
                block["end"],
            )
            if x is False:
                raise ValueError("Missing historical path")
            paths.append(x)
        if plan:
            results = [simulate(x, plan, hours) for x in paths]
            test.extend(results)
            periods.append({"plan": plan, "stats": summary(results)})
        history.extend(paths)
    stats = summary(test)
    ref = json.loads((rev.HOME / "frozen.json").read_text())["test"]["Confirmation"]
    if (
        not np.isclose(stats["M17"]["gross"], ref["gross"])
        or stats["M17"]["fills"] != ref["fills"]
    ):
        raise ValueError("M17 mismatch")
    atomic(
        HOME / "plan.json",
        {
            "levels": levels(history),
            "periods": periods,
            "test": stats,
            "registered": int(time.time()),
            "digest": digest(),
        },
    )


def digest():
    return rev.conf.digest(Path(__file__)) + rev.digest()


def build(ledger, preview=False):
    HOME.mkdir(parents=True, exist_ok=True)
    t, snapshot = ledger.execute(
        "select cutoff,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    source = json.loads((rev.HOME / "latest.json").read_text())["batch"]
    if source["t"] != t:
        raise ValueError("Stale reversal cycle")
    bars, _, signals = load(
        {s + ".H4": {"file": f} for s, f in json.loads(snapshot).items()}, "H4"
    )
    hours = {}
    metadata = ROOT / "lab/prices.json"
    if metadata.exists():
        with duckdb.connect(config={"threads": 2}) as db:
            for key, item in json.loads(metadata.read_text()).items():
                if (
                    key.endswith(".60")
                    and item.get("file")
                    and not item.get("error")
                    and (ROOT / item["file"]).exists()
                ):
                    hours[key.split(".")[0]] = read(db, item)
    if preview and not (HOME / "plan.json").exists():
        register(bars, signals, hours)
    study = json.loads((HOME / "plan.json").read_text())
    if study["digest"] != digest():
        raise ValueError("Study changed")
    now = int(time.time())
    batch = {
        **source,
        "live": not preview
        and source["live"]
        and study["registered"] < t <= source["issued"] <= now <= t + 900,
        "issued": now,
    }
    with sqlite3.connect(HOME / "study.sqlite") as db:
        db.executescript(
            "create table if not exists batches(t integer primary key,p text);create table if not exists results(t integer,s text,p text,primary key(t,s));"
        )
        db.execute("insert or ignore into batches values(?,?)", (t, json.dumps(batch)))
        done = set(db.execute("select t,s from results"))
        pending = 0
        for key, p in db.execute("select t,p from batches"):
            saved = json.loads(p)
            if key == t:
                batch = saved
            if not saved["live"]:
                continue
            for r in saved["calls"]:
                if (key, r["symbol"]) in done:
                    continue
                x = path(r, bars, t)
                if x is False:
                    pending += 1
                    continue
                result = simulate(x, study["levels"], hours)
                db.execute(
                    "insert into results values(?,?,?)",
                    (key, r["symbol"], json.dumps(result, allow_nan=False)),
                )
        forward = summary(
            [json.loads(p) for (p,) in db.execute("select p from results")]
        )
    atomic(
        HOME / "latest.json",
        {**study, "batch": batch, "pending": pending, "forward": forward},
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

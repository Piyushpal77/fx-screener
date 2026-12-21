"""Frozen gross validation. Development, one holdout and post-freeze monitoring."""

import hashlib
import json
import math
import sqlite3
import sys
import time
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from .advanced import CORE, features
from .feed import PAIRS, ROOT, atomic, read
from .lab import FOLDS, LAB, background, histories, tape_for, utc
from .rules import HOLDOUT, NAMES, VERSION, scores, signals
from .simulation import TARGETS, VARIANTS, Forecast, entries, simulate

HOME = ROOT / "validation"
END = "2026-12-01"
FAMILY = 28 * 2 * 31 * 4 * 2 * 7 * 8
EDGE = 0.10
Z = NormalDist().inv_cdf(1 - 0.05 / (2 * FAMILY))
WEEK = 7 * 86400
GROUPS = ("USD pairs", "Crosses")
TRAIN = list(FOLDS)[:3]
PHASES = [*FOLDS, "Holdout", "Prospective"]
COLUMNS = [
    "strategy",
    "symbol",
    "frame",
    "phase",
    "issued",
    "regime",
    "state",
    "gross",
    "near",
    "far",
    *NAMES,
]


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def sources():
    return {
        n: digest(Path(__file__).with_name(n + ".py"))
        for n in (
            "validation",
            "simulation",
            "rules",
            "advanced",
            "lab",
            "experiments",
            "feed",
            "lab_feed",
        )
    }


def read_json(path):
    return json.loads(path.read_text())


def group(s):
    return GROUPS[0] if "USD" in s else GROUPS[1]


def plans(h):
    if not h["complete"]:
        raise ValueError("Incomplete study")
    rules = {}
    for item in h["files"]:
        if item["phase"] != "Exit test":
            continue
        key = item["symbol"] + "." + item["frame"]
        rules[key] = {"Immediate": [0, 2.0]}
        if item["shortlist"]:
            rules[key]["Shortlist"] = item["shortlist"][0]
    if set(rules) != {s + "." + f for s in PAIRS[:-1] for f in ("H4", "D1")}:
        raise ValueError("Missing development checkpoints")
    return rules


def replay(tape, forecasts, plans_for_pair, s, f, phase):
    """Compare directions at the same issue time using identical order rules."""
    for call, regime, bench in forecasts:
        fills = {}
        for name, (variant, target) in plans_for_pair.items():
            adjacent = [v for v in TARGETS if v != target]
            lower = max((a for a in adjacent if a < target), default=min(adjacent))
            upper = min((a for a in adjacent if a > target), default=max(adjacent))
            cache = {}

            def trade(
                direction, level, variant=variant, cache=cache, call=call, fills=fills
            ):
                if direction not in (-1, 1):
                    return None, "Flat"
                if (direction, level) not in cache:
                    forecast = replace(call, direction=int(direction))
                    if direction not in fills:
                        fills[direction] = list(entries(tape, forecast, f))
                    fill = fills[direction][variant]
                    if isinstance(fill, str):
                        cache[direction, level] = (None, fill)
                    else:
                        outcome = simulate(tape, forecast, fill, level, "ATR", f)
                        cache[direction, level] = (outcome.result, outcome.state)
                return cache[direction, level]

            gross, state = trade(call.direction, target)
            yield [
                name,
                s,
                f,
                phase,
                call.issued,
                regime,
                state,
                gross,
                trade(call.direction, lower)[0],
                trade(call.direction, upper)[0],
                *(trade(d, target)[0] for d in bench),
            ]


def batches(db, inputs, plan, folds, completed):
    # Slice all signal inputs before computing any features.
    bound = utc(list(folds.values())[-1][1])

    def limited(item):
        if not item.get("file") or item.get("error"):
            raise ValueError("Missing verified history")
        path = ROOT / item["file"]
        data = (
            db.execute(
                "select * from read_parquet(?) where epoch(ts) < ? order by ts",
                [str(path), bound],
            )
            .df()
            .set_index("ts")
        )
        data.index = data.index.tz_convert("UTC")
        return data

    for frame in ("H4", "D1"):
        bars = {s: limited(inputs["bars"][s + "." + frame]) for s in PAIRS[:-1]}
        strength = scores(bars)
        for s, b in bars.items():
            key = s + "." + frame
            if key in completed:
                continue
            signal = signals(s, b, strength)
            x = features(s, bars, signal)
            hour = limited(inputs["execution"][s + ".60"])
            if hour.empty or hour.index[0].timestamp() > utc(
                next(iter(folds.values()))[0]
            ):
                raise ValueError("Insufficient execution history: " + s)
            values = {
                int(t.timestamp()): list(v)
                for t, *v in signal[NAMES].itertuples(name=None)
            }
            regimes = {int(t.timestamp()): r for t, r in x.regime.items()}
            records = []
            for phase, (start, end) in folds.items():
                fs = histories(x, utc(start), utc(end))
                stream = ((a, regimes[a.key], values[a.key]) for a in fs)
                records.extend(
                    replay(
                        tape_for(hour, None, utc(end)),
                        stream,
                        plan[key],
                        s,
                        frame,
                        phase,
                    )
                )
            yield key, records


def cluster(data):
    """Synchronized UTC week clusters and Bartlett autocovariance on clustered scores."""
    n = len(data)
    if not n:
        return {
            "weeks": 0,
            "effective": 0,
            "edge": None,
            "low": None,
            "high": None,
            "sd": None,
        }
    values = data.to_numpy(dtype=float)
    avg = float(values.mean())
    ids = data.index.to_numpy(dtype=np.int64) // WEEK
    blocks = np.bincount(ids - ids.min(), weights=values - avg)
    weeks = len(np.unique(ids))
    sd = float(values.std(ddof=1)) if n > 1 else 0.0
    result = {
        "weeks": weeks,
        "effective": 0,
        "edge": avg,
        "low": None,
        "high": None,
        "sd": sd,
    }
    if weeks < 3 or sd == 0:
        return result
    lag = min(4, len(blocks) - 1)
    variance = blocks @ blocks
    for k in range(1, lag + 1):
        variance += 2 * (1 - k / (lag + 1)) * (blocks[:-k] @ blocks[k:])
    se = math.sqrt(
        max(max(variance, blocks @ blocks) * weeks / (weeks - 1) / n**2, sd**2 / n)
    )
    return {
        **result,
        "effective": math.floor((sd / se) ** 2),
        "low": avg - Z * se,
        "high": avg + Z * se,
    }


def paired(df, name):
    pair = df.dropna(subset=["gross", name])
    delta = pair.gross - pair[name]
    delta.index = pair.issued
    return {
        "name": name,
        "matched": len(pair),
        "candidate": mean(pair.gross),
        "reference": mean(pair[name]),
        **cluster(delta),
    }


def mean(x):
    return float(x.mean()) if x.count() else None


def primary(df):
    # Pick the strongest worst-fold matched reference with broad coverage.
    candidates = {}
    for name in NAMES:
        scores = []
        for phase in TRAIN:
            fold = df[df.phase == phase].dropna(subset=["gross"])
            common = fold[name].dropna()
            if len(common) and len(common) >= 0.6 * len(fold):
                scores.append(float(common.mean()))
        if len(scores) == len(TRAIN):
            candidates[name] = min(scores)
    if not candidates:
        raise ValueError("No sufficiently covered benchmark")
    return max(candidates, key=candidates.get), candidates


def split(df):
    return df.groupby(["frame", df.symbol.map(group), "strategy"], sort=True)


def calibrate(df):
    config = {}
    for (frame, basket, strategy), x in split(df):
        key = frame + " / " + basket
        if key not in config:
            primary_name, scores = primary(x[x.strategy == "Immediate"])
            config[key] = {"primary": primary_name, "selection": scores, "required": {}}
        b = config[key]["primary"]
        metric = paired(x[x.phase.isin(TRAIN)], b)
        sd = metric["sd"]
        config[key]["required"][strategy] = (
            math.ceil(((Z + NormalDist().inv_cdf(0.80)) * sd / EDGE) ** 2)
            if sd
            else None
        )
    return config


def describe(x, b):
    comparison = [paired(x, name) for name in NAMES]
    primary_row = next(m for m in comparison if m["name"] == b)
    regimes = {
        k: {"n": int(v.gross.count()), "mean": mean(v.gross)}
        for k, v in x.groupby("regime")
    }
    return {
        "calls": len(x),
        "closed": int(x.gross.count()),
        "mean": mean(x.gross),
        "states": x.state.value_counts().to_dict(),
        "regimes": regimes,
        "sensitivity": [mean(x.near), mean(x.far)],
        "comparison": comparison,
        "primary": primary_row,
    }


def decision(stages, required):
    def enough(row):
        return bool(
            row
            and required
            and row["primary"]["weeks"] >= 20
            and row["primary"]["effective"] >= required
            and row["primary"]["low"] is not None
        )

    def positive(row):
        return bool(row and row["mean"] is not None and row["mean"] > 0)

    def stable(row):
        return (
            positive(row)
            and all(v is not None and v > 0 for v in row["sensitivity"])
            and sum(a["n"] >= 10 and a["mean"] > 0 for a in row["regimes"].values())
            >= 3
        )

    hold = stages.get("Holdout")
    live = stages.get("Prospective")
    checks = {
        "Net expectancy": "Blocked · costs excluded",
        "Primary advantage": "Inconclusive",
        "Stability": "Inconclusive",
        "Independent evidence": "Inconclusive",
        "Prospective confirmation": "Inconclusive" if live else "Pending",
    }
    if hold:
        if enough(hold):
            checks["Primary advantage"] = (
                "Pass" if hold["primary"]["low"] > EDGE else "Below threshold"
            )
        checks["Stability"] = (
            "Pass"
            if all(stable(stages.get(p)) for p in [*FOLDS, "Holdout"])
            else "Not established"
        )
    if enough(hold) and enough(live):
        checks["Independent evidence"] = "Pass"
    if enough(live):
        checks["Prospective confirmation"] = (
            "Pass"
            if positive(live) and live["primary"]["low"] > EDGE
            else "Below threshold"
        )
    return {
        "checks": checks,
        "accepted": False,
        "status": "Inconclusive"
        if not enough(hold) or not enough(live)
        else "Gross only",
    }


def report(df, lock):
    rows = []
    for key, config in lock["config"].items():
        frame, basket = key.split(" / ")
        for strategy, required in config["required"].items():
            part = df[
                (df.frame == frame)
                & (df.symbol.map(group) == basket)
                & (df.strategy == strategy)
            ]
            stages = {
                p: describe(part[part.phase == p], config["primary"])
                for p in PHASES
                if p in set(part.phase)
            }
            rules = {
                s.split(".")[0]: [VARIANTS[v[strategy][0]], v[strategy][1]]
                for s, v in lock["plans"].items()
                if s.endswith(frame) and group(s) == basket and strategy in v
            }
            rows.append(
                {
                    "frame": frame,
                    "basket": basket,
                    "strategy": strategy,
                    "required": required,
                    "rules": rules,
                    "primary": config["primary"],
                    "stages": stages,
                    **decision(stages, required),
                }
            )
    return {
        "updated": int(time.time()),
        "frozen": lock["frozen"],
        "key": lock["key"],
        "study": lock["study"],
        "edge": EDGE,
        "family": FAMILY,
        "start": str(HOLDOUT.date()),
        "end": END,
        "rows": rows,
    }


def hash_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fingerprint(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def snapshot(inputs):
    return {
        item["file"]: hash_file(ROOT / item["file"])
        for section in ("bars", "execution")
        for k, item in inputs[section].items()
        if k.split(".")[0] in PAIRS[:-1] and k.endswith((".60", ".H4", ".D1"))
    }


def frame_of(rows):
    df = pd.DataFrame(rows, columns=COLUMNS)
    for col in ["gross", "near", "far", *NAMES]:
        df[col] = df[col].astype(float)
    return df


def study(db, base, folds):
    folder = HOME / fingerprint([base["sources"], base["files"], base["plans"], folds])
    folder.mkdir(exist_ok=True)
    completed = {}
    for key in base["plans"]:
        path = folder / (key + ".parquet")
        marker = path.with_suffix(".json")
        if (
            marker.exists()
            and path.exists()
            and read_json(marker)["digest"] == hash_file(path)
        ):
            completed[key] = str(path)
    paths = list(completed.values())
    for key, records in batches(db, base["inputs"], base["plans"], folds, completed):
        path = folder / (key + ".parquet")
        if not records:
            raise ValueError("Empty checkpoint " + key)
        frame = frame_of(records)
        if frame.duplicated(["strategy", "issued"]).any():
            raise ValueError("Duplicate forecasts")
        temp = path.with_suffix(".part")
        db.from_df(frame).write_parquet(str(temp), compression="zstd")
        temp.replace(path)
        atomic(path.with_suffix(".json"), {"digest": hash_file(path)})
        paths.append(str(path))
    if len(paths) != len(base["plans"]):
        raise ValueError("Incomplete run")
    return db.execute(
        "select * from read_parquet(?) order by issued,symbol,strategy", [paths]
    ).df()


def seal(path, data):
    # Publish a complete file without replacing an existing registration.
    tmp = path.with_suffix(f".{time.time_ns()}.tmp")
    atomic(tmp, data)
    path.hardlink_to(tmp)
    tmp.unlink()


def freeze(db):
    if (HOME / "freeze.json").exists() or (HOME / "opened.json").exists():
        raise ValueError("This holdout is already reserved")
    if utc(FOLDS["Exit test"][1]) != HOLDOUT.timestamp() or utc(END) > time.time():
        raise ValueError("Invalid periods")
    history = read_json(LAB / "historical.json")
    inputs = read_json(LAB / history["key"] / "inputs.json")
    if inputs["engine"] != CORE or inputs["folds"] != json.loads(json.dumps(FOLDS)):
        raise ValueError("Mismatched study")
    lock = {
        "study": history["key"],
        "plans": plans(history),
        "inputs": inputs,
        "files": snapshot(inputs),
        "sources": sources(),
        "engine": CORE,
        "baseline": VERSION,
        "holdout": [str(HOLDOUT.date()), END],
        "edge": EDGE,
        "family": FAMILY,
        "power": 0.8,
        "alpha": 0.05,
        "policy": "All",
        "stop": 1,
        "style": "ATR",
    }
    data = study(db, lock, FOLDS)
    lock["config"] = calibrate(data)
    lock["frozen"] = int(time.time())
    lock["key"] = fingerprint(lock)
    seal(HOME / "freeze.json", lock)
    print("Registered", lock["key"], lock["config"], flush=True)


def verify(lock):
    if (
        fingerprint({k: v for k, v in lock.items() if k != "key"}) != lock["key"]
        or lock["sources"] != sources()
    ):
        raise ValueError(
            "Registration or scoring code changed. Independent replay disabled."
        )


def open_holdout(db, lock):
    verify(lock)
    path = HOME / "opened.json"
    if path.exists() and read_json(path)["key"] != lock["key"]:
        raise ValueError("Period consumed by another registration")
    if (HOME / "independent.json").exists():
        if read_json(HOME / "independent.json")["key"] != lock["key"]:
            raise ValueError("Study mismatch")
        return
    if snapshot(lock["inputs"]) != lock["files"]:
        raise ValueError("Price snapshot changed")
    development = study(db, lock, FOLDS)
    if calibrate(development) != lock["config"]:
        raise ValueError("Calibration drift")
    if not path.exists():
        seal(path, {"key": lock["key"], "opened": int(time.time())})
    held = study(db, lock, {"Holdout": lock["holdout"]})
    data = pd.concat([development, held], ignore_index=True)
    result = report(data, lock)
    if len(result["rows"]) != sum(len(c["required"]) for c in lock["config"].values()):
        raise ValueError("Missing results")
    seal(HOME / "independent.json", result)
    print("Historical validation complete", len(result["rows"]))


def future(db, lock):
    return db.execute(
        """SELECT f.id,f.symbol,f.frame,f.payload,e.issued,e.payload
       FROM forecasts f JOIN experiments e ON f.id=e.forecast
       WHERE f.kind='prospective' AND e.origin='prospective' AND e.engine=? AND f.version=?
       AND f.cutoff>? AND e.issued>? AND e.issued>=f.cutoff AND e.issued<=f.cutoff+900
       AND e.payload IS NOT NULL ORDER BY e.issued,f.id""",
        (CORE, VERSION, lock["frozen"], lock["frozen"]),
    )


def monitor(db, lock):
    verify(lock)
    independent = read_json(HOME / "independent.json")
    if independent["key"] != lock["key"]:
        raise ValueError("Invalid study")
    pool = defaultdict(list)
    source = sqlite3.connect((ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True)
    try:
        for key, s, f, raw, issued, payload in future(source, lock):
            x = json.loads(payload)
            if not x["direction"] or s + "." + f not in lock["plans"]:
                continue
            baseline = json.loads(raw)
            call = Forecast(
                issued,
                x["direction"],
                x["close"],
                x["atr"],
                x["lower"],
                x["upper"],
                key,
            )
            pool[s, f].append((call, x["regime"], [baseline.get(n) for n in NAMES]))
    finally:
        source.close()
    live = read_json(LAB / "prices.json")
    rows = []
    missing = []
    now = int(time.time())
    for (s, f), calls in pool.items():
        item = live.get(s + ".60", {})
        if (
            not item.get("file")
            or item.get("error")
            or item["first"] - 3600 > calls[0][0].issued
        ):
            missing.append(s + "." + f)
            continue
        tape = tape_for(read(db, item), None, now + 1)
        rows.extend(
            replay(tape, calls, lock["plans"][s + "." + f], s, f, "Prospective")
        )
    data = frame_of(rows)
    for row in independent["rows"]:
        if len(rows):
            part = data[
                (data.frame == row["frame"])
                & (data.symbol.map(group) == row["basket"])
                & (data.strategy == row["strategy"])
            ]
            if len(part):
                row["stages"]["Prospective"] = describe(part, row["primary"])
        row.update(decision(row["stages"], row["required"]))
    independent.update(
        updated=now, missing=missing, eligible=sum(map(len, pool.values()))
    )
    atomic(HOME / "latest.json", independent)


def main(mode):
    HOME.mkdir(exist_ok=True)
    with background() as db:
        if mode == "freeze":
            freeze(db)
            return
        lock = read_json(HOME / "freeze.json")
        if mode == "holdout":
            open_holdout(db, lock)
        elif mode != "monitor":
            raise ValueError("Choose freeze, holdout or monitor")
        monitor(db, lock)


if __name__ == "__main__":
    main(sys.argv[1])

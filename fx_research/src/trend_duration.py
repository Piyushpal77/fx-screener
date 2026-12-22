"""M25 pre-entry trend persistence and conditional exit study."""

import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import capture, horizon
from . import followthrough as f
from . import quality as q
from .feed import ROOT, atomic
from .rules import VERSION, load

HOME = ROOT / "trend_duration_v2"
ENGINE = "trend_duration-v2"


def label(r, c):
    moves = r["d"] * (c[1:] - c[1]) / r["atr"]
    if max(moves[: r["bars"] // 2]) < 0.75:
        return "Other"
    return "Extended" if min(moves[-2:]) >= 0.5 * max(moves) else "Brief"


def models(training):
    result = {}
    for n, rows in training.items():
        early = q.fit([(r, int(y["state"] != "Other")) for r, y in rows])
        hold = q.fit(
            [
                (r, int(y["state"] == "Extended"))
                for r, y in rows
                if y["state"] != "Other"
            ]
        )
        if not early or not hold:
            raise ValueError("Insufficient persistence history")
        result[str(n)] = {"early": early, "hold": hold}
    return result


def predict(r, models):
    m = models[str(r["bars"])]
    early = q.predict(r, m["early"])["score"]
    hold = q.predict(r, m["hold"])["score"]
    prior = m["early"]["prior"]
    base = m["hold"]["prior"]
    if early < prior:
        route = "Timed"
    else:
        route = "Protect" if hold >= base else "Fixed"
    return {
        **r,
        "extended": early * hold,
        "brief": early * (1 - hold),
        "route": route,
        "keep": r["bars"] != 6 or (early * hold >= prior * base and r["edge"]),
        "reference": [prior * base, prior * (1 - base), 1 - prior],
    }


def evaluate(r, c, atr, i, n, core):
    exits = capture.evaluate(r, c, atr, i, n, core)
    state = label(r, c[i : i + n + 1])
    actual = np.array([int(state == k) for k in ("Extended", "Brief", "Other")])
    p = np.array([r["extended"], r["brief"], 1 - r["extended"] - r["brief"]])
    return {
        **r,
        "state": state,
        "error": float(sum((p - actual) ** 2)),
        "baseError": float(sum((r["reference"] - actual) ** 2)),
        **{k: exits[k][0] for k in ("Timed", "Protect", "Fixed")},
        "Conditional": exits[r["route"]][0],
    }


def summarize(rows, n):
    groups = {k: (rows, k) for k in ("Timed", "Fixed", "Protect", "Conditional")}
    if n == 6:
        kept = [r for r in rows if r["keep"]]
        groups.update(
            {
                "Screen + timed": (kept, "Timed"),
                "Screen + conditional": (kept, "Conditional"),
                "Skipped control": ([r for r in rows if not r["keep"]], "Conditional"),
            }
        )
    result = {}
    for name, (subset, rule) in groups.items():

        def avg(fn, items=subset):
            return float(np.mean([fn(r) for r in items])) if items else None

        result[name] = {
            "count": len(rows),
            "fills": len(subset),
            "gross": sum(r[rule] for r in subset) / len(rows) if rows else None,
            "avg": avg(lambda r, k=rule: r[k]),
            "wins": avg(lambda r, k=rule: r[k] > 0),
            "extended": avg(lambda r: r["extended"]),
            "held": avg(lambda r: r["state"] == "Extended"),
            "brief": avg(lambda r: r["brief"]),
            "faded": avg(lambda r: r["state"] == "Brief"),
            "error": avg(lambda r: r["error"]),
            "reference": avg(lambda r: r["baseError"]),
        }
    for route in ("Timed", "Protect", "Fixed"):
        group = [r for r in rows if r["route"] == route]
        result[route].update(
            {
                "routed": len(group),
                "persist": avg(lambda r: r["state"] == "Extended", group),
                "short": avg(lambda r: r["state"] == "Brief", group),
                "delta": avg(lambda r: r["Conditional"] - r["Timed"], group),
            }
        )
    return result


def report(records):
    return {
        str(n): {
            group: summarize(
                [r for k, r in records if k == n and (group == "All" or r["selected"])],
                n,
            )
            for group in ("All", "Selected")
        }
        for n in horizon.STEPS
    }


def replay(periods):
    training = {}
    windows = []
    test = []
    for j, period in enumerate(periods):
        quality = {
            k: q.fit([(r, y["held"]) for r, y in rows]) for k, rows in training.items()
        }
        frozen = models(training) if j >= 2 else {}
        follow = f.models(training) if j >= 2 else {}
        records = []
        for r, c in period:
            if r["kind"] != 3:
                continue
            n = r["bars"]
            y = {**f.outcome(r, c), "state": label(r, c)}
            if j >= 2:
                scored = predict(
                    f.forecast(q.predict(r, quality[n]), follow[str(n)]), frozen
                )
                records.append((n, evaluate(scored, c, None, 0, n, 0)))
            training.setdefault(n, []).append((r, y))
        if j >= 2:
            windows.append(report(records))
            test.extend(records)
    return {"test": report(test), "periods": windows, "models": models(training)}


def register(ledger):
    m21 = json.loads((q.HOME / "plan.json").read_text())
    t = m21["asof"]
    snapshot = ledger.execute(
        "select snapshot from cycles where frame='H4' and version=? and cutoff=?",
        (VERSION, t),
    ).fetchone()[0]
    files = {
        s + ".H4": {"file": f}
        for s, f in json.loads(snapshot).items()
        if s in q.base.rotation.PAIRED
    }
    bars, _, _ = load(files, "H4")
    periods, _ = q.collect(bars, t, True)
    study = replay(periods)
    prior = json.loads((capture.HOME / "plan.json").read_text())
    for section, baseline in zip(
        [study["test"], *study["periods"]],
        [prior["test"], *prior["periods"]],
        strict=True,
    ):
        for n, groups in section.items():
            for cohort, table in groups.items():
                old = baseline[n][cohort]["Timed"]
                timed = table["Timed"]
                if timed["count"] != old["count"] or (
                    old["count"] and not np.isclose(timed["gross"], old["gross"])
                ):
                    raise ValueError("Unmatched M24 sample")
    atomic(
        HOME / "plan.json",
        {**study, "registered": int(time.time()), "digest": digest()},
    )


def digest():
    return [
        q.digest(Path(p))
        for p in (__file__, capture.__file__, f.__file__, q.__file__, horizon.__file__)
    ]


def build(ledger, preview=False):
    HOME.mkdir(exist_ok=True, parents=True)
    if preview and not (HOME / "plan.json").exists():
        register(ledger)
    plan = json.loads((HOME / "plan.json").read_text())
    if plan["digest"] != digest():
        raise ValueError("Protocol changed")
    t, snapshot = ledger.execute(
        "select cutoff,snapshot from cycles where frame='H4' and version=? order by cutoff desc limit 1",
        (VERSION,),
    ).fetchone()
    source = json.loads((f.HOME / "latest.json").read_text())["batch"]
    if source["cutoff"] != t:
        raise ValueError("Stale M23 forecasts")
    bars, _, _ = load(
        {s + ".H4": {"file": f} for s, f in json.loads(snapshot).items()}, "H4"
    )
    bars = {s: b.loc[: pd.Timestamp(t, unit="s", tz="UTC")] for s, b in bars.items()}
    now = int(time.time())
    live = (
        not preview
        and source["origin"] == "prospective"
        and plan["registered"] < t <= source["issued"] <= now <= t + 900
    )
    path = HOME / f"{ENGINE}-{t}.json"
    if not path.exists():
        atomic(
            path,
            {
                "origin": "prospective" if live else "snapshot",
                "cutoff": t,
                "issued": now,
                "rows": [
                    predict(r, plan["models"]) for r in source["rows"] if r["kind"] == 3
                ],
            },
        )
    horizon.settle(bars, SimpleNamespace(HOME=HOME, ENGINE=ENGINE, evaluate=evaluate))
    with sqlite3.connect(HOME / "results.sqlite") as db:
        records = [
            (n, json.loads(p))
            for n, p in db.execute(
                "select n,payload from results where engine=?", (ENGINE,)
            )
        ]
    atomic(
        HOME / "latest.json",
        {
            **plan,
            "forward": report(records),
            "batch": json.loads(path.read_text()),
        },
    )


if __name__ == "__main__":
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        build(db, True)

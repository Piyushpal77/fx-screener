"""Shadow H4 path agreement policy, scored from immutable core forecasts."""

import json
import sqlite3
import time
from datetime import UTC, datetime

import pandas as pd

from .feed import ROOT, atomic

HOME = ROOT / "forecast_watch"
POLICY = "core-1-positive-terminal-30-v1"


def classify(p):
    if not p["direction"]:
        return "neutral"
    path = p.get("path")
    if not path or path["bars"] != 30:
        return "unknown"
    return "agree" if path["median_atr"] > 0 else "conflict"


def run():
    HOME.mkdir(exist_ok=True)
    reg = HOME / (POLICY + ".json")
    if not reg.exists():
        atomic(
            reg,
            {
                "after": int(time.time()),
                "policy": POLICY,
                "primary": 30,
                "rule": "Keep core-1 H4 directional forecasts only when direction-adjusted analogue median at bar 30 is strictly positive. No re-ranking.",
            },
        )
    after = json.loads(reg.read_text())["after"]
    with sqlite3.connect(
        (ROOT / "ledger.sqlite").as_uri() + "?mode=ro", uri=True
    ) as db:
        rows = db.execute("""select f.id,f.symbol,f.cutoff,e.payload,o.step,o.change,o.mfe,o.mae
        from forecasts f join experiments e on e.forecast=f.id
        left join outcomes o on o.forecast=f.id and o.observed>e.issued
        where f.frame='H4' and f.kind='prospective' and e.origin='prospective'
        and e.engine='core-1' and e.reason='' and e.issued between f.cutoff and f.cutoff+900
        order by f.cutoff desc,f.symbol,o.step""").fetchall()
    signals = {}
    results = []
    for key, s, t, data, step, change, hi, lo in rows:
        p = json.loads(data)
        d = p["direction"]
        path = p.get("path") or {}
        milestone = path.get("milestones", {}).get("1", {})
        row = {
            "id": key,
            "cutoff_utc": datetime.fromtimestamp(t, UTC).isoformat(),
            "symbol": s,
            "rank": p["rank"],
            "direction": d,
            "policy": classify(p),
            "eligible": t > after,
            "close": p["close"],
            "atr": p["atr"],
            "median_signed_atr": path.get("median_atr"),
            "favorable_excursion_atr": path.get("excursion"),
            "one_atr_hits": milestone.get("hits"),
            "samples": path.get("samples"),
            "median_bars_if_hit": milestone.get("onset"),
        }
        signals[key] = row
        if not (d and t > after and step):
            continue
        scale = p["close"] / p["atr"]
        for model in ["core"] + (
            ["agreement"] if row["policy"] == "agree" else ["withheld"]
        ):
            results.append(
                {
                    "model": model,
                    "step": step,
                    "cycle": t,
                    "hit": int(d * change > 0),
                    "signed_atr": d * change * scale,
                    "favorable_atr": max(0, d * hi, d * lo) * scale,
                    "adverse_atr": max(0, -d * hi, -d * lo) * scale,
                }
            )
    if signals:
        frame = pd.DataFrame(signals.values()).sort_values(
            ["cutoff_utc", "rank"], ascending=[False, True]
        )
        tmp = HOME / "signals.tmp"
        frame.to_csv(tmp, index=False)
        tmp.replace(HOME / "signals.csv")
    scores = []
    if results:
        scores = (
            pd.DataFrame(results)
            .groupby(["model", "step"])
            .agg(
                cycles=("cycle", "nunique"),
                calls=("hit", "size"),
                hit_rate=("hit", "mean"),
                mean_signed_atr=("signed_atr", "mean"),
                mean_favorable_atr=("favorable_atr", "mean"),
                mean_adverse_atr=("adverse_atr", "mean"),
            )
            .reset_index()
            .to_dict("records")
        )
    atomic(
        HOME / "scores.json",
        {
            "policy": POLICY,
            "after": after,
            "updated": int(time.time()),
            "scores": scores,
        },
    )


if __name__ == "__main__":
    run()

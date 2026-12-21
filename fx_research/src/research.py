"""Resumable development-only benchmark study. No writes to operational records."""

import hashlib
import json
import os

import duckdb
import pandas as pd

from .feed import ROOT, atomic, manifest
from .rules import HOLDOUT, NAMES, STEPS, VERSION, load

# Fixed before first experiment. Outcomes at or beyond boundary are not queried for scoring.


def evaluate(s, f, x):
    x = x.loc[x.index < HOLDOUT]
    results = []
    for step in STEPS[f]:
        ret = x.close.shift(-step) / x.close - 1
        for name in NAMES + (["Advanced core"] if "Advanced core" in x else []):
            pnl = (ret * x[name]).where(x[name] != 0).dropna()
            if len(pnl):
                reference = (
                    (ret * x["Momentum"])
                    .where(x["Momentum"] != 0)
                    .reindex(pnl.index)
                    .dropna()
                )
                diff = pnl.loc[reference.index] - reference
                results.append(
                    {
                        "symbol": s,
                        "frame": f,
                        "name": name,
                        "step": step,
                        "n": len(pnl),
                        "wins": int((pnl > 0).sum()),
                        "total": float(pnl.sum()),
                        "matched": len(diff),
                        "difference": float(diff.sum()),
                        "start": str(pnl.index[0].date()),
                        "end": str(pnl.index[-1].date()),
                    }
                )
    return results


def main():
    from .advanced import CORE, features

    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x40)
    log = manifest()
    if not log:
        raise RuntimeError("Fetch bars first")
    key = hashlib.sha256(
        (
            "paired-v1"
            + CORE
            + VERSION
            + str(HOLDOUT)
            + json.dumps(log, sort_keys=True)
        ).encode()
    ).hexdigest()[:16]
    folder = ROOT / "research" / key
    folder.mkdir(parents=True, exist_ok=True)
    atomic(folder / "inputs.json", log)
    db = duckdb.connect(config={"threads": 1})
    for f in STEPS:
        bars, _, rules = load(log, f)
        for s, x in rules.items():
            p = folder / f"{s}-{f}.parquet"
            if p.exists():
                continue
            dev = x.loc[x.index < HOLDOUT].copy()
            factors = features(s, bars, dev)
            if not factors.empty:
                dev["Advanced core"] = factors.score.where(
                    factors.score.abs() >= 0.1, 0
                ).apply(lambda a: int(a > 0) - int(a < 0))
            rows = evaluate(s, f, dev)
            if not rows:
                continue
            tmp = p.with_suffix(".tmp")
            db.from_df(pd.DataFrame(rows)).write_parquet(str(tmp))
            tmp.replace(p)
    data = db.execute(
        """select frame,name,step,sum(n) observations,round(100*sum(wins)/sum(n),1) hit,round(100*sum(total)/sum(n),4) gross,
    sum(matched) paired, round(100*sum(difference)/nullif(sum(matched),0),4) excess
    from read_parquet(?) group by all order by frame,step,gross desc""",
        [str(folder / "*.parquet")],
    ).df()
    atomic(
        ROOT / "study.json",
        {"id": key, "until": str(HOLDOUT.date()), "rows": data.to_dict("records")},
    )
    print(key, len(data), "benchmark summaries")


if __name__ == "__main__":
    main()

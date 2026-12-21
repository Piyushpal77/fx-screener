"""Read only published Parquet checkpoints. No client-supplied paths."""

import json

import duckdb

from .lab_feed import LAB
from .simulation import STYLES, TARGETS, VARIANTS, WINDOWS


def read_index(name):
    path = LAB / (name + ".json")
    return json.loads(path.read_text()) if path.exists() else {"files": []}


def index():
    h = read_index("historical")
    live = read_index("live")
    return {
        "files": [
            {k: v for k, v in item.items() if k != "file"}
            for item in h["files"] + live["files"]
        ],
        "variants": VARIANTS,
        "styles": STYLES,
        "windows": WINDOWS,
        "targets": TARGETS,
        "complete": h.get("complete", False),
        "key": h.get("key"),
        "updated": h.get("updated"),
        "live": live.get("updated"),
    }


def report(symbol, frame, phase, policy, target, variant, style):
    manifest = read_index("live" if phase.startswith("Live") else "historical")
    item = next(
        (
            a
            for a in manifest["files"]
            if (a["symbol"], a["frame"], a["phase"]) == (symbol, frame, phase)
        ),
        None,
    )
    if not item:
        return None
    path = (LAB / item["file"]).resolve()
    if not path.is_relative_to(LAB.resolve()) or path.suffix != ".parquet":
        return None
    with duckdb.connect(config={"threads": 1}) as db:
        db.execute(
            """create temp table lanes as
           select * from read_parquet(?) where policy=? and target=?""",
            [str(path), policy, target],
        )

        def query(sql, params):
            res = db.execute(sql, params)
            keys = [a[0] for a in res.description]
            return [dict(zip(keys, r)) for r in res.fetchall()]

        results = query(
            """select a.variant,a.style,count(*) signals,
           count(a.entry_time) fills,count(a.gross) closed,
           count(*) filter(a.state='Open') active,
           count(*) filter(a.state='Expired') expired,
           count(*) filter(a.state='Waiting') waiting,
           count(*) filter(a.state='Blocked') blocked,
           count(*) filter(a.state='Ineligible') ineligible,
           count(*) filter(a.state in ('Gap','Missing')) missing,
           count(*) filter(a.state='Unresolved') uncertain,
           count(*) filter(a.gross>0) wins,
           count(*) filter(a.state='Target') targets,
           count(*) filter(a.state='Stop') stops,
           avg(a.gross) expectancy,avg(a.mark) filter(a.state='Open') open_r,
           avg(a.mfe) filter(a.gross is not null) mfe,avg(a.mae) filter(a.gross is not null) mae,
           avg((a.entry_time-a.issued)/3600) delay,
           count(a.gross-b.gross) matched,avg(a.gross-b.gross) edge,
           avg(case when a.state='Unresolved' then a.target/a.risk else a.gross end) best_case,
           avg(case when a.state='Unresolved' then -1 else a.gross end) worst_case
           from lanes a left join lanes b on a.forecast=b.forecast and b.style='ATR' and b.variant=0
           where a.style='ATR' or a.variant=? group by a.variant,a.style order by a.variant,a.style""",
            [variant],
        )
        records = query(
            """select forecast,issued,side,entry_time,entry,atr,risk,end_time,state,gross,mark,mfe,mae,minutes
                from lanes where variant=? and style=? order by issued desc""",
            [variant, style],
        )
        return {
            "summary": results,
            "trades": records,
            "asof": item["asof"],
            "shortlist": item["shortlist"],
        }

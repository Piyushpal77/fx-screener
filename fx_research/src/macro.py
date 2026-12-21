"""Prospective-only economic observations. A release date never stands in for receipt time."""

import csv
import io
import re
import time

import httpx

SERIES = ("DFF", "CPIAUCSL", "UNRATE", "DGS10")


def capture_macro(db, client=None):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS macro(series TEXT,period TEXT,value REAL,received INTEGER,PRIMARY KEY(series,period,received));
    CREATE TABLE IF NOT EXISTS source_checks(series TEXT PRIMARY KEY,checked INTEGER,error TEXT);
    """)
    for s in SERIES:
        if db.execute(
            "SELECT 1 FROM source_checks WHERE series=? and checked+case when error='' then 3600 else 600 end>?",
            (s, int(time.time())),
        ).fetchone():
            continue
        error = ""
        try:
            url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + s
            response = (client or httpx).get(url, timeout=12, follow_redirects=True)
            if response.is_success:
                rows = csv.DictReader(io.StringIO(response.text))
                pairs = [
                    (r.get("observation_date") or r["DATE"], r[s])
                    for r in rows
                    if r.get(s) not in (None, "", ".")
                ]
            else:
                response = (client or httpx).get(
                    f"https://fred.stlouisfed.org/data/{s}.txt",
                    timeout=12,
                    follow_redirects=True,
                )
                response.raise_for_status()
                pairs = re.findall(
                    r"(?m)^\s*#?(\d{4}-\d{2}-\d{2})\|\s*(-?\d+(?:\.\d+)?)\s*$",
                    response.text,
                )
                if not pairs:
                    pairs = re.findall(
                        r'<th[^>]*scope="row"[^>]*>\s*(\d{4}-\d{2}-\d{2})\s*</th>\s*<td[^>]*>\s*(-?\d+(?:\.\d+)?)\s*</td>',
                        response.text,
                    )
            period, raw = max(pairs)
            value = float(raw)
            last = db.execute(
                "select period,value from macro where series=? order by received desc limit 1",
                (s,),
            ).fetchone()
            if last and period < last[0]:
                raise ValueError("Stale release")
            if not last or tuple(last) != (period, value):
                db.execute(
                    "insert into macro values(?,?,?,?)",
                    (s, period, value, int(time.time())),
                )
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
            error = type(exc).__name__
        with db:
            db.execute(
                "insert or replace into source_checks values(?,?,?)",
                (s, int(time.time()), error),
            )

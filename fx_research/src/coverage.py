"""Isolated authenticated source audit. Never replaces the original publication."""

import re
import uuid
from datetime import datetime, timedelta

import httpx
import numpy as np
import pandas as pd

from .daily import (
    BASE,
    COLS,
    FIRST,
    ROOT,
    SYMBOLS,
    ZONE,
    atomic,
    background,
    gap,
    hash_file,
    implied,
    read_json,
    references,
    sessions,
    valid,
    verify_day,
)
from .mirror import EXT, REV, catalog, checked

URLS = {
    "brent.html": "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RBRTE&f=D",
    **{
        f"cu{y}.html": f"https://www.westmetall.com/en/markdaten.php?action=table&field=LME_Cu_stock&year={y}"
        for y in (2025, 2026)
    },
}


def reference_rows(text, brent):
    label = "Europe Brent Spot Price FOB" if brent else "LME Copper Cash-Settlement"
    if label not in text:
        raise ValueError(label)
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.DOTALL | re.IGNORECASE):
        cells = [
            v.replace("&nbsp;", "").strip()
            for v in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.DOTALL | re.IGNORECASE)
        ]
        if not cells:
            continue
        if brent:
            if not re.match(r"^20(24|25|26) [A-Z][a-z]{2}-", cells[0]):
                continue
            date = datetime.strptime(
                cells[0].split(" to ")[0].replace("- ", "-"), "%Y %b-%d"
            )
            if date.weekday() != 0 or len(cells) != 6:
                raise ValueError("Wrong EIA week")
            values = cells[1:]
        else:
            if not re.fullmatch(r"\d+\. [A-Za-z]+ 20\d\d", cells[0]):
                continue
            date = datetime.strptime(cells[0], "%d. %B %Y")
            if len(cells) != 4:
                raise ValueError("Wrong copper columns")
            values = [cells[2].replace(",", "")]
        for offset, v in enumerate(values):
            day = date + timedelta(days=offset)
            if v in ("", "-", "NA") or day.year < 2025:
                continue
            if not 0 < float(v) < 1e6:
                raise ValueError("Invalid price")
            yield day, float(v)


def load(db, path, mirror=False):
    sql = (
        "select to_timestamp(timestamp_ms/1000)+interval '1 hour' ts,Open,High,Low,Close from read_parquet(?) where timestamp_ms>=1733011200000 and volume>0"
        if mirror
        else "select ts,Open,High,Low,Close from read_parquet(?)"
    )
    h = db.execute(sql, [str(path)]).df().set_index("ts").sort_index()
    h.index = h.index.tz_convert("UTC")
    if h.empty or not valid(h).all() or not np.isfinite(h).all().all():
        raise ValueError(path.name)
    if mirror and not h.index.equals(h.index.floor("h")):
        raise ValueError("Misaligned mirror")
    return h


def window(h, zone, end, step, n):
    # Only aggregate explicitly requested slots. Never trim an unexpected active metal hour.
    dates = pd.bdate_range(FIRST, h.index.max().tz_convert(zone).date())
    stamps = (dates + pd.Timedelta(end)).tz_localize(zone).tz_convert("UTC")
    slots = pd.DatetimeIndex(
        [t - i * pd.Timedelta(step) for t in stamps for i in reversed(range(n))]
    )
    g = h.reindex(slots).groupby(dates.repeat(n))
    out = g.agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"})
    out["ts"] = stamps
    good = g.Close.count() == n
    if zone == ZONE:
        good &= ~((stamps - pd.Timedelta(hours=23)).isin(h.index))
    return out.loc[good].rename_axis("day")


def envelopes(s, quotes, index):
    """Bound possible extrema from simultaneous positive FX legs without assuming coincident highs."""
    from .feed import CCY

    def leg(a, b):
        if a + b in quotes:
            q = quotes[a + b].reindex(index)
            return q.Low, q.High
        q = quotes[b + a].reindex(index)
        return 1 / q.High, 1 / q.Low

    lows, highs = {}, {}
    for c in CCY:
        if c in (s[:3], s[3:]):
            continue
        l1, h1 = leg(s[:3], c)
        l2, h2 = leg(c, s[3:])
        lows[c] = l1 * l2
        highs[c] = h1 * h2
    return pd.DataFrame(lows), pd.DataFrame(highs)


def discrepancies(s, h, y, original, paths, quotes):
    common = original.index.intersection(y.index)
    common = common[common >= pd.Timestamp(FIRST, tz="UTC")]
    a, b = original.loc[common], y.loc[common]
    err = gap(a, b)
    fail = (err.max(axis=1) > 35) | (err.Close > 20)
    out = err.loc[fail].copy()
    out["symbol"] = s
    out["ny_end_hour"] = out.index.tz_convert(ZONE).hour
    out["mirror_exact"] = a.eq(h.reindex(common)).all(axis=1).reindex(out.index)
    out["mirror_present"] = out.index.isin(h.index)
    out["field"] = out[COLS].idxmax(axis=1)
    legs = implied(s, paths).reindex(out.index)
    mid = legs.median(axis=1).where(legs.count(axis=1) >= 3)
    lo, hi = envelopes(s, quotes, out.index)
    out["paths"] = lo.count(axis=1)
    for name, q in (("bid", a), ("yahoo", b)):
        sample = q.reindex(out.index)
        out[name + "_close_bp"] = gap(sample.Close, mid)
        out[name + "_low_outside"] = (
            lo.mul(1 - 0.0012).gt(sample.Low, axis=0).sum(axis=1)
        )
        out[name + "_high_outside"] = (
            hi.mul(1 + 0.0012).lt(sample.High, axis=0).sum(axis=1)
        )
    return out


def build():
    pub = read_json(BASE / "published.json")
    run = BASE / "runs" / pub["folder"]
    for k, v in pub["hashes"].items():
        if hash_file(run / k) != v:
            raise ValueError(k)
    folder = BASE / "coverage" / uuid.uuid4().hex
    folder.mkdir(parents=True)
    sources = read_json(run / "inputs.json")["reference"]
    items = catalog()
    rates, _ = references(run / "ecb.zip")
    meta = {"publication": run.name, "revision": REV, "urls": URLS, "inputs": {}}

    def record(p):
        meta["inputs"][p.relative_to(ROOT).as_posix()] = hash_file(p)
        return p

    def save(data, name):
        if data.empty:
            raise ValueError(name)
        data.to_csv(folder / (name + ".csv"))
        meta[name] = len(data)

    with background() as db:
        h = {
            s: load(db, record(checked(s, items)), True)
            for s in (*SYMBOLS, "XAUUSD", "XAGUSD")
        }
        limit = min(h[s].index.max() for s in SYMBOLS)
        bars = {s: sessions(h[s], "New York", limit).loc[FIRST:] for s in SYMBOLS}
        peers = pd.DataFrame({s: b.Close for s, b in bars.items()})
        y = {}
        for s, v in sources.items():
            p = record(ROOT / v["source"])
            if hash_file(p) != v["digest"]:
                raise ValueError(s)
            y[s] = load(db, p)
        paths = pd.DataFrame({s: t.Close for s, t in y.items()})
        audit = []
        chf = []
        for s in SYMBOLS:
            old = load(db, run / (s + ".H1.parquet"))
            if "CHF" in s:
                chf.append(discrepancies(s, h[s], y[s], old, paths, y))
            detail = verify_day(s, bars[s], h[s], y[s], peers, rates)
            same = h[s].eq(old.reindex(h[s].index)).all(axis=1)
            matches = h[s].loc[same]
            # Count exact hourly OHLC matches in each right-closed NY session.
            detail["exact_hours"] = [
                int(
                    matches.index.searchsorted(t, side="right")
                    - matches.index.searchsorted(start, side="right")
                )
                for start, t in zip(detail.start, detail.ts)
            ]
            detail["symbol"] = s
            audit.append(detail)
        a = pd.concat(audit)
        save(a, "audit")
        save(
            a.loc[
                (a.status == "Verified") & (a.exact_hours == 24),
                ["symbol", "ts", *COLS],
            ],
            "corroborated",
        )
        save(pd.concat(chf), "chf")
        for s in ("XAUUSD", "XAGUSD"):
            save(window(h[s], ZONE, "17h", "1h", 23), s)
        lab = read_json(ROOT / "lab" / "prices.json")
        for interval, n in ((15, 26), (60, 6)):
            h1 = load(db, record(ROOT / lab[f"USDINR.{interval}"]["file"]))
            save(
                window(h1, "Asia/Kolkata", "15h30min", f"{interval}min", n),
                "USDINR_session" if interval == 15 else "USDINR_partial_0930",
            )
        raw = pd.read_csv(
            record(run / "ecb.zip"),
            compression="zip",
            usecols=["Date", "INR", "USD"],
            index_col="Date",
            parse_dates=True,
        )
        fx = (raw.INR / raw.USD).sort_index().loc[FIRST:].rename("INR_per_USD")
        if not np.isfinite(fx).all() or not (fx > 0).all() or fx.index.has_duplicates:
            raise ValueError("ECB")
        save(fx, "USDINR_ECB")
    rows = {"Brent": [], "Copper": []}
    for name, url in URLS.items():
        path = EXT / name
        if not path.exists():
            r = httpx.get(url, timeout=40)
            r.raise_for_status()
            path.write_bytes(r.content)
        brent = name == "brent.html"
        rows["Brent" if brent else "Copper"].extend(
            reference_rows(record(path).read_text(encoding="latin1"), brent)
        )
    for name, data in rows.items():
        prices = (
            pd.DataFrame(
                data,
                columns=[
                    "day",
                    "USD_per_barrel" if name == "Brent" else "USD_per_tonne",
                ],
            )
            .set_index("day")
            .sort_index()
        )
        if len(prices) < 400 or prices.index.has_duplicates:
            raise ValueError(name)
        save(prices, name)
    meta["hashes"] = {f.name: hash_file(f) for f in folder.glob("*.csv")}
    atomic(folder / "manifest.json", meta)
    print(folder, {k: v for k, v in meta.items() if isinstance(v, int)})


if __name__ == "__main__":
    build()

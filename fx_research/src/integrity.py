"""Read-only D1 reconciliation and isolated, strict hourly-derived session bars."""

import sys
import time
import uuid

import httpx
import numpy as np
import pandas as pd

from .feed import CCY, COLS, PAIRS, ROOT, atomic, read, valid
from .validation import (
    HOME,
    background,
    batches,
    fingerprint,
    frame_of,
    group,
    hash_file,
    read_json,
    snapshot,
    verify,
)

STORE = ROOT / "integrity"
ECB_URL = "https://data-api.ecb.europa.eu/service/data/EXR/D.AUD+CAD+CHF+GBP+JPY+NZD+USD.EUR.SP00.A?startPeriod=2026-07-01&endPeriod=2026-11-30&format=csvdata"
VERSION = "sessions-1"
SESSIONS = {
    "London": ("Europe/London", 0),
    "UTC": ("UTC", 0),
    "New York": ("America/New_York", 17),
}
DAY = pd.Timedelta(days=1)
HOUR = pd.Timedelta(hours=1)


def boundaries(days, name):
    """Trading date is the weekday ending at 17 NY or the civil day for midnight sessions."""
    zone, hour = SESSIONS[name]
    wall = days + pd.Timedelta(hours=hour or 24)
    # Localize both boundaries separately so each uses the correct UTC offset.
    return [
        (wall - offset).tz_localize(zone).tz_convert("UTC")
        for offset in (DAY, pd.Timedelta(0))
    ]


def sessions(hourly, name, asof):
    if hourly.index.tz is None or asof.tz is None:
        raise ValueError("UTC timestamps required")
    h = hourly.loc[hourly.index <= asof, COLS].sort_index()
    if h.empty:
        raise ValueError("No hourly history")
    # Reject both copies of a duplicate. A malformed off-grid quote taints its hour.
    invalid = ~valid(h) | ~np.isfinite(h).all(axis=1) | (h.index != h.index.floor("h"))
    bad = h.index[invalid].ceil("h")
    h = h[~invalid & ~h.index.isin(bad)]
    if h.empty:
        raise ValueError("No verified hourly observations")
    first = (hourly.index.min() - HOUR).tz_convert("UTC").date()
    days = pd.bdate_range(first, asof.tz_convert("UTC").date())
    start, end = boundaries(days, name)
    keep = (end <= asof) & (start >= hourly.index.min() - HOUR)
    start, end, days = start[keep], end[keep], days[keep]
    # Assign by right edge. No weekend prices leak into the next civil day.
    ts = h.index
    i = end.searchsorted(ts, side="left")
    mask = i < len(end)
    i = i[mask]
    h = h.iloc[mask]
    mask = h.index > start.take(i)
    g = h.iloc[mask].groupby(i[mask])
    result = g.agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last"}
    ).reindex(range(len(days)))
    result["hours"] = g.size().reindex(result.index, fill_value=0).astype(int)
    result["expected"] = ((end - start) / HOUR).astype(int)
    result["complete"] = result.hours == result.expected
    result.loc[~result.complete, COLS] = np.nan
    result["start"] = start
    result["ts"] = end
    result.index = days.rename("day")
    return result


def atr(b):
    previous = b.Close.shift()
    return (
        pd.concat(
            [b.High - b.Low, (b.High - previous).abs(), (b.Low - previous).abs()],
            axis=1,
        )
        .max(axis=1)
        .rolling(14)
        .mean()
        .replace(0, np.nan)
    )


def align(daily, hourly, issued):
    data = daily.reindex(issued).copy()
    data["atr"] = atr(daily).reindex(issued)
    data["current"] = hourly.Close.reindex(issued)
    data["prior"] = hourly.Close.reindex(issued - DAY).to_numpy()
    data["distance"] = (data.Close - data.current).abs() / data.atr
    data["lag"] = (data.Close - data.prior).abs() / data.atr
    return data


def paired(data):
    z = data.dropna(subset=["distance", "lag"])
    return {
        "total": len(data),
        "paired": len(z),
        "closer": int((z.lag < z.distance).sum()),
        "same": median(z.distance),
        "prior": median(z.lag),
        "large": int((z.distance > 0.5).sum()),
    }


def median(series):
    return float(series.median()) if series.count() else None


def compare(session, daily):
    # Keep all provider fields on their original assigned date, including the high and low.
    _, assigned = boundaries(session.index, "London")
    original = daily.reindex(assigned).set_axis(session.index)
    scale = atr(daily).reindex(assigned).set_axis(session.index)
    diff = session[COLS].sub(original).abs().div(scale, axis=0)
    return {
        "expected": len(session),
        "complete": int(session.complete.sum()),
        "matched": int(diff.Close.count()),
        "errors": {k: median(diff[k]) for k in COLS},
        "atOpen": median((original.Close - session.Open).abs() / scale),
        "gaps": session.loc[~session.complete].index.strftime("%Y-%m-%d").tolist(),
    }


def frozen_records(lock, db):
    start, end = lock["holdout"]
    folder = HOME / fingerprint(
        [lock["sources"], lock["files"], lock["plans"], {"Holdout": [start, end]}]
    )
    data = []
    for key in lock["plans"]:
        file = folder / (key + ".parquet")
        if hash_file(file) != read_json(file.with_suffix(".json"))["digest"]:
            raise ValueError("Checkpoint digest mismatch")
        data.append(str(file))
    df = db.execute(
        "select * from read_parquet(?) order by issued,symbol,strategy", [data]
    ).df()
    if (
        set(df.phase) != {"Holdout"}
        or df.duplicated(["frame", "symbol", "strategy", "issued"]).any()
    ):
        raise ValueError("Invalid validation checkpoints")
    return df


def summary(frame):
    x = frame.gross.dropna()
    return {
        "calls": len(frame),
        "closed": len(x),
        "gross": float(x.mean()) if len(x) else None,
        "sum": float(x.sum()) if len(x) else None,
    }


def controls(db, lock, df):
    """Replay only selected pairs. Match the frozen target on each immediate control."""
    plans = {
        k: {"Shortlist": v["Shortlist"], "Control": [0, v["Shortlist"][1]]}
        for k, v in lock["plans"].items()
        if "Shortlist" in v
    }
    skip = set(lock["plans"]) - set(plans)
    rows = [
        r
        for _, batch in batches(
            db, lock["inputs"], plans, {"Holdout": lock["holdout"]}, skip
        )
        for r in batch
    ]
    replay = frame_of(rows)
    keys = ["symbol", "frame", "issued"]

    def ordered(data):
        return (
            data.loc[data.strategy == "Shortlist", [*keys, "state", "gross"]]
            .sort_values(keys)
            .reset_index(drop=True)
        )

    pd.testing.assert_frame_equal(
        ordered(replay), ordered(df), check_dtype=False, check_exact=True
    )
    return replay.loc[replay.strategy == "Control", [*keys, "state", "gross"]]


def diagnose(d, control):
    frame = d.copy()
    frame["month"] = pd.to_datetime(frame.issued, unit="s", utc=True).dt.strftime(
        "%Y-%m"
    )
    frame["basket"] = frame.symbol.map(group)
    results = []
    for (f, basket, method), part in frame.groupby(["frame", "basket", "strategy"]):

        def slices(masks, part=part):
            return [
                {
                    "name": k,
                    **summary(part.loc[mask]),
                    "without": summary(part.loc[~mask])["gross"],
                }
                for k, mask in masks
            ]

        def by(col, part=part, slices=slices):
            return slices((k, part[col] == k) for k in sorted(part[col].unique()))

        currencies = sorted({c for s in part.symbol.unique() for c in (s[:3], s[3:])})
        months = sorted(part.month.unique())
        rolling = [
            {"name": m, **summary(part[part.month.isin(months[n - 2 : n + 1])])}
            for n, m in enumerate(months)
            if n >= 2
        ]
        result = {
            "frame": f,
            "basket": basket,
            "method": method,
            **summary(part),
            "Instrument": by("symbol"),
            "Month": by("month"),
            "Regime": by("regime"),
            "Currency": slices((c, part.symbol.str.contains(c)) for c in currencies),
            "Rolling": rolling,
            "states": part.state.value_counts().to_dict(),
        }
        if method == "Shortlist":
            immediate = control.loc[
                control.frame == f, ["symbol", "issued", "state", "gross"]
            ]
            matched = part.merge(
                immediate,
                on=["symbol", "issued"],
                validate="one_to_one",
                how="left",
                suffixes=("", "_now"),
            )
            if matched.state_now.isna().any():
                raise ValueError("Missing immediate control")
            result["expired"] = (
                matched.loc[matched.state == "Expired", "state_now"]
                .value_counts()
                .to_dict()
            )
            # Only a confirmed expiry represents a no-trade zero.
            matched["policy"] = matched.gross.mask(matched.state == "Expired", 0.0)
            valid_pairs = matched.dropna(subset=["gross_now", "policy"])
            result["paired"] = {
                "n": len(valid_pairs),
                "now": float(valid_pairs.gross_now.mean())
                if len(valid_pairs)
                else None,
                "wait": float(valid_pairs.policy.mean()) if len(valid_pairs) else None,
            }
        results.append(result)
    return results


def save_parquet(db, df, path):
    temp = path.with_suffix(".part")
    db.from_df(df.reset_index()).write_parquet(str(temp), compression="zstd")
    temp.replace(path)


def references(path):
    data = pd.read_csv(path)
    ok = (
        (data.FREQ == "D")
        & (data.CURRENCY_DENOM == "EUR")
        & (data.EXR_TYPE == "SP00")
        & (data.EXR_SUFFIX == "A")
        & (data.OBS_STATUS == "A")
        & (data.OBS_VALUE > 0)
        & np.isfinite(data.OBS_VALUE)
    )
    rates = data.loc[ok].pivot(
        index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE"
    )
    if set(rates.columns) != set(CCY) - {"EUR"}:
        raise ValueError("Incomplete ECB currency set")
    rates["EUR"] = 1.0
    rates.index = pd.to_datetime(rates.index, format="%Y-%m-%d")
    if (
        not len(rates)
        or rates.index.min() < pd.Timestamp("2026-07-01")
        or rates.index.max() >= pd.Timestamp("2026-12-01")
    ):
        raise ValueError("Wrong reference period")
    return rates


def crosscheck(rates, s, h):
    # A contemporaneous range check only. ECB reference prices are not executable closes.
    stamp = (
        (rates.index + pd.Timedelta(hours=15))
        .tz_localize("Europe/Berlin")
        .tz_convert("UTC")
    )
    ref = (rates[s[3:]] / rates[s[:3]]).set_axis(stamp)
    bars = h.reindex(stamp)
    outside = (
        pd.concat([bars.Low - ref, ref - bars.High], axis=1)
        .max(axis=1, skipna=False)
        .clip(lower=0)
        * 10000
        / ref
    )
    return {
        "available": int(ref.count()),
        "matched": int(outside.count()),
        "inside": int((outside == 0).sum()),
        "median": median(outside),
        "p95": float(outside.quantile(0.95)) if outside.count() else None,
    }


def historical(db, lock, folder):
    verify(lock)
    if snapshot(lock["inputs"]) != lock["files"]:
        raise ValueError("Frozen price history changed")
    df = frozen_records(lock, db)
    day, end = [pd.Timestamp(t, tz="UTC") for t in lock["holdout"]]
    all_rows = []
    all_h4 = []
    rows = {}
    source = STORE / "sources" / "ecb.csv"
    rates = references(source) if source.exists() else None
    for s in PAIRS[:-1]:
        d = read(db, lock["inputs"]["bars"][s + ".D1"])
        h = read(db, lock["inputs"]["execution"][s + ".60"])
        h4 = read(db, lock["inputs"]["bars"][s + ".H4"])

        def dates(frame, s=s):
            return pd.DatetimeIndex(
                pd.to_datetime(
                    df.loc[
                        (df.frame == frame)
                        & (df.symbol == s)
                        & (df.strategy == "Immediate"),
                        "issued",
                    ],
                    unit="s",
                    utc=True,
                )
            )

        a = align(d, h, dates("D1"))
        control = dates("H4")
        check = h4.Close.reindex(control) == h.Close.reindex(control)
        all_h4.extend(check)
        all_rows.append(a)
        row = {
            "ecb": crosscheck(rates, s, h) if rates is not None else None,
            "reference": paired(a),
            "h4": len(check),
            "exact": int(check.sum()),
            "sessions": {},
        }
        for name in SESSIONS:
            series = sessions(h, name, end - pd.Timedelta(seconds=1))
            # Compare one common set of assigned dates for the OHLC diagnostics.
            _, labels = boundaries(series.index, "London")
            subset = series.loc[(labels >= day) & (labels < end)]
            row["sessions"][name] = compare(subset, d)
            subset = subset.copy()
            subset["assigned"] = labels[(labels >= day) & (labels < end)]
            original = d.reindex(subset.assigned)
            for col in COLS:
                subset["provider" + col] = original[col].to_numpy()
            subset["atr"] = atr(d).reindex(subset.assigned).to_numpy()
            save_parquet(db, subset, folder / f"{s}-{name}.parquet")
        save_parquet(db, a.rename_axis("ts"), folder / f"{s}-reference.parquet")
        rows[s] = row
    return {
        "ecbSource": hash_file(source) if rates is not None else None,
        "reference": paired(pd.concat(all_rows)),
        "h4": len(all_h4),
        "exact": int(sum(all_h4)),
        "rows": rows,
        "diagnostics": diagnose(df, controls(db, lock, df)),
        "period": lock["holdout"],
        "key": lock["key"],
    }


def refresh():
    """Maintain separate research files only after a completed session boundary."""
    path = ROOT / "lab" / "prices.json"
    if not path.is_file():
        return
    inputs = read_json(path)
    stamp = pd.Timestamp.now(tz="UTC")
    current = STORE / "shadow.json"
    previous = read_json(current) if current.exists() else {}
    files = {}
    with background() as db:
        for s in PAIRS[:-1]:
            meta = inputs.get(s + ".60", {})
            if not meta.get("file") or meta.get("error"):
                files[s] = {"error": meta.get("error") or "No hourly history"}
                continue
            try:
                h = read(db, meta)
                stop = min(stamp, pd.Timestamp(meta["last"], unit="s", tz="UTC"))
                entry = {
                    "source": meta["file"],
                    "through": int(stop.timestamp()),
                    "sessions": {},
                }
                for name in SESSIONS:
                    days = sessions(h, name, stop)
                    if days.empty:
                        continue
                    last = days.iloc[-1]
                    closed = days.loc[days.complete]
                    # A later backfill creates a new version even if the latest date is unchanged.
                    key = fingerprint(
                        [
                            VERSION,
                            name,
                            days.to_json(date_format="iso", double_precision=15),
                        ]
                    )
                    old = (
                        previous.get("files", {})
                        .get(s, {})
                        .get("sessions", {})
                        .get(name, {})
                    )
                    if old.get("key") == key and (STORE / old["file"]).is_file():
                        entry["sessions"][name] = old
                        continue
                    dest = STORE / "shadow" / f"{s}.{key}.parquet"
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if not dest.exists():
                        save_parquet(db, closed.set_index("ts")[COLS], dest)
                    entry["sessions"][name] = {
                        "key": key,
                        "file": dest.relative_to(STORE).as_posix(),
                        "latest": int(last.ts.timestamp()),
                        "hours": int(last.hours),
                        "complete": bool(last.complete),
                        "count": len(closed),
                        "expected": len(days),
                        "close": float(last.Close) if last.complete else None,
                    }
                files[s] = entry
            except (ValueError, KeyError, OSError) as exc:
                files[s] = {"error": str(exc)[:120]}
    atomic(
        current, {"updated": int(stamp.timestamp()), "version": VERSION, "files": files}
    )


def build():
    lock = read_json(HOME / "freeze.json")
    folder = STORE / uuid.uuid4().hex
    folder.mkdir(exist_ok=False, parents=True)
    with background() as db:
        report = historical(db, lock, folder)
        report.update(version=VERSION, updated=int(time.time()), folder=folder.name)
        atomic(folder / "report.json", report)
        atomic(STORE / "audit.json", report)
    refresh()


if __name__ == "__main__":
    if "--ecb" in sys.argv:
        dest = STORE / "sources" / "ecb.csv"
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            response = httpx.get(ECB_URL, timeout=45)
            response.raise_for_status()
            temp = dest.with_suffix(".part")
            temp.write_bytes(response.content)
            references(temp)
            temp.replace(dest)
    build()

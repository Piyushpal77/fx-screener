"""Independent, end-stamped bid bars. No reads or writes to the trading ledger."""

import sys
import uuid
import zipfile
from datetime import UTC, datetime

import httpx
import numpy as np
import pandas as pd

from .duka import BASE, SYMBOLS, address, decode
from .feed import CCY, COLS, ROOT, atomic, read, valid
from .integrity import save_parquet, sessions
from .validation import HOME, background, hash_file, read_json

VERSION = "ny-bid-1"
ZONE = "America/New_York"
RULES = {
    "min_overlap": 20,
    "median_bp": 5,
    "max_bp": 20,
    "ohlc_bp": 35,
    "close_bp": 10,
    "min_paths": 3,
    "triangle_bp": 12,
    "ecb_outside_bp": 10,
}
FIRST = "2025-01-01"


def archive(s, now):
    folder = BASE / "raw" / s
    parts = []
    metadata = []
    check = []
    files = sorted(folder.glob("*.json"))
    months = {p.stem for p in files if len(p.stem) == 7}
    for p in files:
        meta = read_json(p)
        month = p.stem
        if (
            meta["symbol"] != s
            or meta["month"] != month
            or meta["url"] != address(s, month, meta["scheme"])
            or not meta["final"]
            or pd.Timestamp(month, tz="UTC") >= now
        ):
            raise ValueError("Invalid source metadata " + p.name)
        file = folder / (month + "-" + meta["digest"] + ".bi5")
        if file.parent != folder or hash_file(file) != meta["digest"]:
            raise ValueError("Source hash mismatch")
        frame = decode(file.read_bytes(), s, month)
        if len(frame) != meta["count"]:
            raise ValueError("Source count mismatch")
        if len(month) == 10 and month[:7] in months:
            check.append(frame)
            continue
        frame["source"] = "M1" if len(month) == 10 else "H1"
        metadata.append(meta)
        parts.append(frame)
    if not parts:
        raise ValueError("No independent observations for " + s)
    data = pd.concat(parts, verify_integrity=True).sort_index()
    data = data[data.index <= now]
    if not valid(data).all():
        raise ValueError("Bad hourly observations")
    comparison = None
    if check:
        other = pd.concat(check).sort_index()
        common = data.index.intersection(other.index)
        error = (data.loc[common, COLS] - other.loc[common, COLS]).abs().max(axis=1)
        comparison = {
            "matched": len(common),
            "exact": int((error == 0).sum()),
            "max": float(error.max()) if len(common) else None,
        }
    return data, metadata, comparison


def references(path=None):
    path = path or BASE / "ecb.zip"
    with zipfile.ZipFile(path) as archive_file:
        if (
            archive_file.namelist() != ["eurofxref-hist.csv"]
            or archive_file.infolist()[0].file_size > 16_000_000
        ):
            raise ValueError("Invalid ECB archive")
    rates = pd.read_csv(
        path,
        compression="zip",
        index_col="Date",
        usecols=["Date", *(c for c in CCY if c != "EUR")],
    )
    rates.index = pd.to_datetime(rates.index, format="%Y-%m-%d")
    rates = rates.sort_index().loc[FIRST:]
    if (
        rates.empty
        or rates.index.has_duplicates
        or not (np.isfinite(rates) & (rates > 0)).all().all()
    ):
        raise ValueError("Invalid ECB reference history")
    rates["EUR"] = 1.0
    return rates, {path.name: hash_file(path)}


def fetch_reference():
    BASE.mkdir(exist_ok=True, parents=True)
    url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
    res = httpx.get(url, timeout=100)
    res.raise_for_status()
    temp = BASE / (uuid.uuid4().hex + ".zip")
    temp.write_bytes(res.content)
    rates, _ = references(temp)
    dest = BASE / "ecb.zip"
    if dest.exists() and rates.index.max() < references(dest)[0].index.max():
        raise ValueError("ECB history regressed")
    temp.replace(dest)


def check_rebuild(db, folder, s):
    """Verify published rows independently using a SQL time window and the original H1 quotes."""
    records = db.execute(
        """
        with checked as (
        select d.ts,timezone('America/New_York',d.ts) as local_end,
           count(distinct h.ts) as n,
           arg_min(h.Open,h.ts)=d.Open as o,max(h.High)=d.High as hi,
           min(h.Low)=d.Low as lo,arg_max(h.Close,h.ts)=d.Close as c
        from read_parquet(?) d left join read_parquet(?) h
        on h.ts>d.ts-interval '24 hours' and h.ts<=d.ts
        group by d.ts,d.Open,d.High,d.Low,d.Close)
        select count(*) from checked where n!=24 or not (o and hi and lo and c)
        or hour(local_end)<>17 or minute(local_end)<>0 or isodow(local_end)>5
    """,
        [str(folder / (s + ".D1.parquet")), str(folder / (s + ".H1.parquet"))],
    ).fetchone()
    if records[0]:
        raise ValueError("Session reconstruction failed for " + s)


def implied(s, prices):
    base, quote = s[:3], s[3:]

    def leg(a, b):
        if a + b in prices:
            return prices[a + b]
        return 1 / prices[b + a]

    return pd.DataFrame(
        {c: leg(base, c) * leg(c, quote) for c in CCY if c not in (base, quote)}
    )


def gap(x, y):
    return (x / y - 1).abs() * 10000


def verify_day(s, bars, h, yahoo, peers, rates):
    out = bars.copy()
    days = out.index
    idx = pd.DatetimeIndex(out.ts)
    ref = yahoo.reindex(h.index)
    common = gap(h.Close, ref.Close)
    extremes = gap(h[COLS], ref[COLS]).max(axis=1, skipna=False)
    # Map hour end timestamps into right-closed New York sessions, without rolling over weekends.
    pos = idx.searchsorted(h.index)
    use = pos < len(idx)
    time = h.index[use]
    groups = pos[use]
    in_session = time > pd.DatetimeIndex(out.start).take(groups)
    selected = time[in_session]
    g = days.take(groups[in_session])
    samples = common.reindex(selected).groupby(g)
    out["overlap"] = samples.count().reindex(days, fill_value=0)
    out["median_bp"] = samples.median()
    out["max_bp"] = samples.max()
    out["ohlc_bp"] = extremes.reindex(selected).groupby(g).max()
    out["close_bp"] = gap(h.Close.reindex(idx), yahoo.Close.reindex(idx)).to_numpy()
    paths = implied(s, peers)
    out["paths"] = paths.count(axis=1)
    out["triangle_bp"] = gap(out.Close, paths.median(axis=1))
    ecb = (rates[s[3:]] / rates[s[:3]]).reindex(days)
    stamp = (
        (days + pd.Timedelta(hours=15)).tz_localize("Europe/Berlin").tz_convert("UTC")
    )
    mid = h.reindex(stamp).set_axis(days)
    out["ecb_bp"] = (
        pd.concat([mid.Low - ecb, ecb - mid.High], axis=1)
        .max(axis=1, skipna=False)
        .clip(lower=0)
        * 10000
        / ecb
    )
    flags = {
        "Incomplete session": ~out.complete,
        "Too few common hours": out.overlap < RULES["min_overlap"],
        "No closing reference": out.close_bp.isna(),
        "Closing gap": out.close_bp > RULES["close_bp"],
        "Hourly divergence": (out.median_bp > RULES["median_bp"])
        | (out.max_bp > RULES["max_bp"])
        | (out.ohlc_bp > RULES["ohlc_bp"]),
        "Cross-rate check": (out.paths < RULES["min_paths"])
        | (out.triangle_bp > RULES["triangle_bp"]),
        "ECB check": ecb.notna()
        & (out.ecb_bp.isna() | (out.ecb_bp > RULES["ecb_outside_bp"])),
    }
    out["status"] = np.select(list(flags.values()), list(flags), default="Verified")
    return out


def build():
    now = pd.Timestamp.now(tz="UTC").floor("h")
    # Only settled UTC dates are downloadable. Do not include the developing day.
    limit = now.normalize()
    inputs = read_json(ROOT / "lab" / "prices.json")
    original = read_json(HOME / "freeze.json")["inputs"]["execution"]
    stamp = uuid.uuid4().hex
    folder = BASE / "runs" / stamp
    folder.mkdir(exist_ok=False, parents=True)
    (folder / "ecb.zip").write_bytes((BASE / "ecb.zip").read_bytes())
    rates, refs = references(folder / "ecb.zip")
    frames = {}
    daily = {}
    sources = {}
    checks = {}
    for s in SYMBOLS:
        frames[s], sources[s], checks[s] = archive(s, limit)
        if checks[s] and checks[s]["exact"] != checks[s]["matched"]:
            raise ValueError("Overlapping minute and hourly bars disagree: " + s)
        d = sessions(frames[s], "New York", limit)
        daily[s] = d.loc[FIRST:]
    peers = pd.DataFrame({s: d.Close for s, d in daily.items()})
    if any(not a.index.equals(peers.index) for a in daily.values()):
        raise ValueError("Unequal calendar coverage")
    rows = {}
    evidence = {}
    all_days = []
    with background() as db:
        for s in SYMBOLS:
            h = frames[s]
            name = s + ".60"
            item = inputs.get(name, {})
            fallback = bool(item.get("error") or not item.get("file"))
            if fallback:
                item = original[name]
            if item.get("error"):
                raise ValueError("Missing reference")
            yahoo = read(db, item)
            if not valid(yahoo).all():
                raise ValueError("Invalid reference")
            evidence[s] = {
                "source": item["file"],
                "digest": hash_file(ROOT / item["file"]),
                "fallback": fallback,
            }
            detail = verify_day(s, daily[s], h, yahoo, peers, rates)
            good = detail.status == "Verified"
            accepted = detail[good]
            if len(accepted) == 0:
                raise ValueError("No verified sessions for " + s)
            save_parquet(db, h, folder / (s + ".H1.parquet"))
            save_parquet(db, detail, folder / (s + ".audit.parquet"))
            save_parquet(
                db, accepted.set_index("ts")[COLS], folder / (s + ".D1.parquet")
            )
            check_rebuild(db, folder, s)
            all_days.append(accepted.assign(symbol=s))
            rows[s] = {
                "hours": len(h),
                "complete": int(detail.complete.sum()),
                "accepted": len(accepted),
                "scheduled": len(detail),
                "start": str(accepted.index.min().date()),
                "last": str(accepted.index.max().date()),
                "median": float(accepted.close_bp.median()),
                "p95": float(accepted.close_bp.quantile(0.95)),
                "ecb": int(accepted.ecb_bp.count()),
                "paths": int(accepted.paths.min()),
                "monday": int((accepted.index.day_of_week == 0).sum()),
                "friday": int((accepted.index.day_of_week == 4).sum()),
                "reasons": detail.loc[~good, "status"].value_counts().to_dict(),
                "fallback": fallback,
                "minuteCheck": checks[s],
            }
    combined = pd.concat(all_days).sort_values(["ts", "symbol"])
    counts = combined.groupby("ts").size()
    combined["universe"] = combined.ts.map(counts)
    export = combined[
        ["ts", "symbol", *COLS, "universe", "close_bp", "ecb_bp"]
    ].reset_index()
    export["ts"] = export.ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    export.to_csv(folder / "verified-daily.csv", index=False)
    with background() as db:
        save_parquet(
            db,
            combined[["ts", "symbol", *COLS, "universe", "close_bp", "ecb_bp"]],
            folder / "daily.parquet",
        )
    info = {
        "version": VERSION,
        "folder": stamp,
        "created": int(datetime.now(UTC).timestamp()),
        "rules": RULES,
        "through": str((limit - pd.Timedelta(days=1)).date()),
        "rows": rows,
        "scheduled": len(peers),
        "common": int((counts == len(SYMBOLS)).sum()),
        "covered": len(counts),
        "last": str(combined.index.max().date()),
        "ecbThrough": str(rates.index.max().date()),
        "median": float(combined.close_bp.median()),
        "accepted": len(combined),
        "hours": sum(len(h) for h in frames.values()),
        "ecb": int(combined.ecb_bp.count()),
        "plain": sum(
            x["scheme"] == "http" for group in sources.values() for x in group
        ),
    }
    atomic(folder / "inputs.json", {"raw": sources, "reference": evidence, "ecb": refs})
    info["hashes"] = {p.name: hash_file(p) for p in folder.iterdir()}
    atomic(folder / "manifest.json", info)
    atomic(BASE / "published.json", info)
    print({k: v for k, v in info.items() if k not in ("hashes", "rows")})


if __name__ == "__main__":
    if "--ecb" in sys.argv:
        fetch_reference()
    build()

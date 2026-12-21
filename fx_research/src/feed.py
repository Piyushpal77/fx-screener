"""Yahoo FX spot adapter. All bar indexes represent close time in UTC."""

import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import pandas as pd
import yfinance as yf

ROOT = Path(
    os.environ.get("FX_HOME", Path(__file__).resolve().parents[1] / "runtime")
).resolve()
CCY = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"]
PAIRS = [a + b for i, a in enumerate(CCY) for b in CCY[i + 1 :]] + ["USDINR"]
METALS = {"Gold": "XAUUSD=X", "Silver": "XAGUSD=X", "Brent": None, "Copper": None}
SYMBOLS = {**{s: s + "=X" for s in PAIRS}, **METALS}
COLS = ["Open", "High", "Low", "Close"]


def now():
    return pd.Timestamp.now(tz="UTC")


def atomic(path, data):
    tmp = path.with_suffix("." + uuid.uuid4().hex)
    tmp.write_text(json.dumps(data, allow_nan=False))
    tmp.replace(path)


def valid(df):
    o, h, l, c = (df[k] for k in COLS)
    return (
        (l > 0)
        & (h >= o)
        & (h >= c)
        & (l <= o)
        & (l <= c)
        & (h < float("inf"))
        & ~df.index.duplicated(keep=False)
    )


def bars(df, frame, cutoff):
    d = df[COLS].copy().sort_index()
    d = d.loc[valid(d)]
    if frame == "H4":
        d.index = d.index.tz_convert("UTC")
        d = d[d.index == d.index.floor("h")]
        groups = d.resample("4h", closed="left", label="right")
        d = groups.agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"})[
            groups.size() == 4
        ]
    else:
        d.index = (d.index.normalize() + pd.DateOffset(days=1)).tz_convert("UTC")
    return d[d.index <= cutoff].rename_axis("ts")


def check_meta(m, s):
    if (
        s not in PAIRS
        or m.get("symbol") != SYMBOLS[s]
        or m.get("instrumentType") != "CURRENCY"
        or m.get("currency") != s[3:]
    ):
        raise ValueError("Unverified spot identity")


def fetch(s, full, frames):
    symbol = SYMBOLS[s]
    results = {}
    if not symbol or s in METALS:
        return {f: "No verified spot OHLC" for f in frames}
    for f in frames:
        try:
            ticker = yf.Ticker(symbol)
            period = (
                ("2y" if f == "H4" else "max")
                if full
                else ("1mo" if f == "H4" else "3mo")
            )
            df = ticker.history(
                period=period,
                interval="1h" if f == "H4" else "1d",
                auto_adjust=False,
                actions=False,
                timeout=12,
            )
            if df.empty:
                raise ValueError("No source data")
            check_meta(ticker.history_metadata, s)
            data = bars(df, f, now() - pd.Timedelta(seconds=30))
            if data.empty:
                raise ValueError("No complete bars")
            results[f] = data
        except (ValueError, RuntimeError, KeyError, TypeError, OSError) as e:
            results[f] = str(e)[:130]
        except Exception as e:  # noqa: BLE001 - isolate provider-specific errors by feed
            results[f] = type(e).__name__
    return results


def manifest():
    p = ROOT / "latest.json"
    return json.loads(p.read_text()) if p.exists() else {}


def read(db, item):
    df = (
        db.execute(
            "select * from read_parquet(?) order by ts", [str(ROOT / item["file"])]
        )
        .df()
        .set_index("ts")
    )
    df.index = df.index.tz_convert("UTC")
    return df


def collect(full=False, frames=("H4", "D1"), symbols=None):
    folder = ROOT / "bars"
    folder.mkdir(exist_ok=True, parents=True)
    yf.set_tz_cache_location(str(ROOT / "yahoo"))
    log = manifest()
    db = duckdb.connect(config={"threads": 2})
    with ThreadPoolExecutor(3) as pool:
        for s, result in zip(
            symbols or SYMBOLS,
            pool.map(lambda s: fetch(s, full, frames), symbols or SYMBOLS),
        ):
            for f, new in result.items():
                key = s + "." + f
                old = log.get(key, {})
                info = {**old, "checked": int(time.time()), "error": ""}
                if isinstance(new, str):
                    info["error"] = new
                else:
                    if old.get("file"):
                        previous = read(db, old)
                        if new.index[-1] < previous.index[-1]:
                            info["error"] = "Feed moved backwards"
                            log[key] = info
                            continue
                        # Keep the original version for audit. Replace the refreshed interval including gaps.
                        new = pd.concat(
                            [previous[previous.index < new.index.min()], new]
                        )
                        if new.equals(previous):
                            log[key] = info
                            continue
                    path = folder / (key + "." + uuid.uuid4().hex + ".parquet")
                    db.from_df(new.reset_index()).write_parquet(
                        str(path), compression="zstd"
                    )
                    info.update(
                        file=path.relative_to(ROOT).as_posix(),
                        count=len(new),
                        first=int(new.index[0].timestamp()),
                        last=int(new.index[-1].timestamp()),
                    )
                log[key] = info
            print(
                s,
                [
                    (f, log[s + "." + f].get("count"), log[s + "." + f]["error"])
                    for f in frames
                ],
                flush=True,
            )
    db.close()
    atomic(ROOT / "latest.json", log)
    return log


if __name__ == "__main__":
    collect(True)

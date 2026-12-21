"""Independent, immutable execution-price cache. No writes to operational data."""

import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import duckdb
import pandas as pd
import yfinance as yf

from .feed import COLS, PAIRS, ROOT, SYMBOLS, atomic, check_meta, now, read, valid

LAB = ROOT / "lab"


def prices():
    file = LAB / "prices.json"
    return json.loads(file.read_text()) if file.exists() else {}


def pull(s, full):
    result = {}
    for minutes, period in [
        (60, "2y" if full else "5d"),
        (15, "1mo" if full else "5d"),
    ]:
        try:
            obj = yf.Ticker(SYMBOLS[s])
            df = obj.history(
                period=period,
                interval="1h" if minutes == 60 else "15m",
                auto_adjust=False,
                actions=False,
                timeout=12,
            )
            if df.empty:
                raise ValueError("No bars")
            check_meta(obj.history_metadata, s)
            df = df[COLS].sort_index()
            df.index = df.index.tz_convert("UTC")
            df = df[valid(df) & (df.index == df.index.floor(f"{minutes}min"))]
            df.index += pd.Timedelta(minutes=minutes)
            df = df.loc[df.index <= now() - pd.Timedelta(seconds=30)].rename_axis("ts")
            if df.empty:
                raise ValueError("No complete candles")
            result[minutes] = df
        except Exception as error:  # noqa: BLE001
            result[minutes] = str(error)[:120]
    return result


def refresh(symbols=PAIRS):
    LAB.mkdir(exist_ok=True, parents=True)
    yf.set_tz_cache_location(str(LAB / "yahoo"))
    data = prices()

    def acquire(s):
        return pull(
            s,
            any(
                time.time() - data.get(f"{s}.{n}", {}).get("last", 0) > 3 * 86400
                for n in (60, 15)
            ),
        )

    with ThreadPoolExecutor(3) as pool, duckdb.connect(config={"threads": 1}) as db:
        for s, series in zip(symbols, pool.map(acquire, symbols)):
            for n, frame in series.items():
                key = f"{s}.{n}"
                old = data.get(key, {})
                if isinstance(frame, str):
                    data[key] = {**old, "error": frame}
                    continue
                if old.get("file"):
                    history = read(db, old)
                    # Preserve the original price observation on overlap.
                    frame = pd.concat(
                        [history, frame.loc[~frame.index.isin(history.index)]]
                    ).sort_index()
                    if frame.equals(history):
                        old.pop("error", None)
                        continue
                path = LAB / f"{key}.{uuid.uuid4().hex}.parquet"
                db.from_df(frame.reset_index()).write_parquet(
                    str(path), compression="zstd"
                )
                data[key] = {
                    "file": path.relative_to(ROOT).as_posix(),
                    "first": int(frame.index[0].timestamp()),
                    "last": int(frame.index[-1].timestamp()),
                    "count": len(frame),
                }
            print(
                s,
                [
                    (n, data[f"{s}.{n}"].get("count"), data[f"{s}.{n}"].get("error"))
                    for n in series
                ],
                flush=True,
            )
    atomic(LAB / "prices.json", data)
    return data


if __name__ == "__main__":
    refresh()

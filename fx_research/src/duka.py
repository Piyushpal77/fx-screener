"""Public Dukascopy monthly H1 bid archives. Cache data only, never execute downloads."""

import calendar
import hashlib
import json
import lzma
import math
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime

import httpx
import pandas as pd

from .feed import PAIRS, ROOT, atomic

BASE = ROOT / "independent"
RECORD = struct.Struct(">IIIIIf")
SYMBOLS = tuple(PAIRS[:-1])
START = "2024-12"
MAX_ATTEMPTS = 5


def retry_delay(exc, attempt):
    """Return backoff seconds for transient errors or raise on permanent HTTP codes."""
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code in (403, 404):
            raise exc
        if code in (429, 503):
            header = exc.response.headers.get("Retry-After", "")
            try:
                wait = float(header)
                if math.isfinite(wait) and wait >= 0:
                    return min(max(wait, 1.0), 30.0)
            except ValueError:
                pass
            return float(min(2 * (2**attempt), 20))
    return float(1 + attempt)


def decode(raw, s, month):
    if s not in SYMBOLS or not 13 <= len(raw) <= 65536:
        raise ValueError("Invalid instrument or archive length")
    daily = len(month) == 10
    base = pd.Timestamp(month if daily else month + "-01", tz="UTC")
    count = 1440 if daily else calendar.monthrange(base.year, base.month)[1] * 24
    seconds = 60 if daily else 3600
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE, memlimit=32 * 1024**2)
    buf = decoder.decompress(raw, max_length=count * RECORD.size + 1)
    if (
        not decoder.eof
        or decoder.unused_data
        or not buf
        or len(buf) % RECORD.size
        or len(buf) > count * RECORD.size
    ):
        raise ValueError("Invalid monthly payload")
    scale = 1000 if s.endswith("JPY") else 100000
    rows = []
    last = -1
    for offset, o, c, l, h, vol in RECORD.iter_unpack(buf):
        if (
            offset <= last
            or offset % seconds
            or offset >= count * seconds
            or not math.isfinite(vol)
            or vol < 0
        ):
            raise ValueError("Invalid hour or volume")
        last = offset
        if vol == 0:
            continue
        if not (0 < l <= o <= h and l <= c <= h):
            raise ValueError("Inconsistent hourly prices")
        rows.append((offset + seconds, o / scale, h / scale, l / scale, c / scale, vol))
    if not rows:
        raise ValueError("No trading hours")
    frame = pd.DataFrame(
        rows, columns=["end", "Open", "High", "Low", "Close", "volume"]
    )
    frame.index = (base + pd.to_timedelta(frame.pop("end"), unit="s")).rename("ts")
    if daily:
        if len(buf) != count * RECORD.size:
            raise ValueError("Incomplete minute archive")
        frame["minute"] = frame.index
        grouped = frame.resample("1h", label="right", closed="right")
        result = grouped.agg(
            {
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "volume": "sum",
                "minute": "last",
            }
        )
        recent = (result.index - result.minute) <= pd.Timedelta(minutes=5)
        frame = result.loc[(grouped.size() >= 30) & recent].drop(columns="minute")
        if frame.empty:
            raise ValueError("No qualifying hourly observations")
    return frame


def address(s, month, scheme):
    year, m, *day = month.split("-")
    if s not in SYMBOLS or scheme not in ("https", "http"):
        raise ValueError("Unknown feed")
    suffix = day[0] + "/BID_candles_min_1.bi5" if day else "BID_candles_hour_1.bi5"
    return (
        f"{scheme}://datafeed.dukascopy.com/datafeed/{s}/{year}/{int(m) - 1:02}/"
        + suffix
    )


def get_one(client, s, month, scheme, current):
    folder = BASE / "raw" / s
    folder.mkdir(parents=True, exist_ok=True)
    pointer = folder / (month + ".json")
    if pointer.exists():
        prior = json.loads(pointer.read_text())
        if (prior["scheme"] == "https" or scheme == "http") and (
            prior["final"]
            or (month == current and time.time() - prior["received"] < 3600)
        ):
            return "cached"
    url = address(s, month, scheme)
    for attempt in range(MAX_ATTEMPTS):
        try:
            with client.stream("GET", url) as response:
                response.raise_for_status()
                content = bytearray()
                for chunk in response.iter_bytes(8192):
                    content.extend(chunk)
                    if len(content) > 65536:
                        raise ValueError("Oversized file")
            data = decode(bytes(content), s, month)
            digest = hashlib.sha256(content).hexdigest()
            file = folder / f"{month}-{digest}.bi5"
            if not file.exists():
                with file.open("xb") as handle:
                    handle.write(content)
            if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
                raise ValueError("Bad archive checksum")
            item = {
                "url": url,
                "scheme": scheme,
                "symbol": s,
                "month": month,
                "digest": digest,
                "received": int(time.time()),
                "count": len(data),
                "final": month < current,
            }
            atomic(pointer, item)
            return "received"
        except (httpx.HTTPError, lzma.LZMAError, ValueError) as exc:
            if attempt == MAX_ATTEMPTS - 1:
                raise
            time.sleep(retry_delay(exc, attempt))
    return "missing"


def collect(scheme="https", recent=False, minutes=False):
    current = datetime.now(UTC).strftime("%Y-%m")
    months = pd.period_range(START, current, freq="M").astype(str).tolist()[:-1][::-1]
    if recent:
        months = months[:1]
    if minutes:
        today = pd.Timestamp.now(tz="UTC").normalize()
        months = [
            t.strftime("%Y-%m-%d")
            for t in pd.date_range(today.replace(day=1), today - pd.Timedelta(days=1))
            if t.weekday() != 5
        ]
        current = today.strftime("%Y-%m-%d")
    BASE.mkdir(exist_ok=True, parents=True)
    failures = {}
    counts = {}
    workers = 2 if scheme == "https" else 5
    with (
        httpx.Client(timeout=16, trust_env=True) as client,
        ThreadPoolExecutor(workers) as pool,
    ):
        jobs = {
            pool.submit(get_one, client, s, m, scheme, current): s + "." + m
            for m in months
            for s in SYMBOLS
        }
        for i, future in enumerate(as_completed(jobs), 1):
            try:
                outcome = future.result()
                counts[outcome] = counts.get(outcome, 0) + 1
            except (OSError, httpx.HTTPError, lzma.LZMAError, ValueError) as exc:
                failures[jobs[future]] = str(exc)[:175]
            if i % 28 == 0 or i == 1:
                print(
                    i,
                    len(jobs),
                    counts,
                    len(failures),
                    list(failures.items())[-1:],
                    flush=True,
                )
    atomic(
        BASE / ("minutes.json" if minutes else "collection.json"),
        {"counts": counts, "errors": failures, "updated": int(time.time())},
    )


if __name__ == "__main__":
    collect(
        "http" if "--public-http" in sys.argv else "https",
        "--recent" in sys.argv,
        "--minutes" in sys.argv,
    )

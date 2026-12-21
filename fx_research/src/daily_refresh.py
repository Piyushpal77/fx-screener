"""Daily HTTPS updates in the background research process. Preserve the published snapshot on errors."""

import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pandas as pd

from . import daily
from .duka import BASE, SYMBOLS, get_one
from .feed import atomic
from .validation import read_json


def pending(last, now):
    # Daily minute files cover full UTC dates. A Monday starts on Sunday in New York.
    if now.hour < 3:
        return []
    dates = pd.date_range(
        pd.Timestamp(last) + pd.Timedelta(days=1),
        now.tz_convert("UTC").tz_localize(None).normalize() - pd.Timedelta(days=1),
    )
    return [t.strftime("%Y-%m-%d") for t in dates if t.weekday() != 5]


def run():
    published = BASE / "published.json"
    if not published.is_file():
        return
    now = pd.Timestamp.now(tz="UTC")
    status = BASE / "refresh.json"
    dates = pending(read_json(published)["through"], now)
    if not dates or (
        status.exists() and read_json(status)["attempt"] == str(now.date())
    ):
        return
    note = {
        "attempt": str(now.date()),
        "started": int(time.time()),
        "state": "Fetching",
    }
    atomic(status, note)
    try:
        with httpx.Client(timeout=15) as client, ThreadPoolExecutor(3) as pool:
            for day in dates:
                # Probe one source before scheduling a batch. Never downgrade to HTTP.
                get_one(client, SYMBOLS[0], day, "https", str(now.date()))
                for start in range(1, len(SYMBOLS), 3):
                    jobs = [
                        pool.submit(get_one, client, s, day, "https", str(now.date()))
                        for s in SYMBOLS[start : start + 3]
                    ]
                    for job in jobs:
                        job.result()
        daily.fetch_reference()
        daily.build()
    except Exception as exc:
        atomic(status, {**note, "state": "Update failed", "error": str(exc)[:160]})
        raise
    atomic(status, {**note, "state": "Published"})

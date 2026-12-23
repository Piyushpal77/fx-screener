"""Daily HTTPS updates in the background research process. Preserve the published snapshot on errors."""

import time

import httpx
import pandas as pd

from . import daily
from .duka import BASE, SYMBOLS, get_one
from .feed import atomic
from .validation import read_json

RETRY_COOLDOWN = 6 * 3600
PACE_SECONDS = 0.35


def pending(last, now):
    # Daily minute files cover full UTC dates. A Monday starts on Sunday in New York.
    if now.hour < 3:
        return []
    dates = pd.date_range(
        pd.Timestamp(last) + pd.Timedelta(days=1),
        now.tz_convert("UTC").tz_localize(None).normalize() - pd.Timedelta(days=1),
    )
    return [t.strftime("%Y-%m-%d") for t in dates if t.weekday() != 5]


def _should_skip(status, today, current_ts):
    if not status.exists():
        return False
    prior = read_json(status)
    if prior.get("attempt") != today:
        return False
    if prior.get("state") in ("Published", "Fetching"):
        return current_ts - prior.get("started", 0) < RETRY_COOLDOWN or (
            prior.get("state") == "Published"
        )
    return current_ts - prior.get("started", 0) < RETRY_COOLDOWN


def run():
    published = BASE / "published.json"
    if not published.is_file():
        return
    now = pd.Timestamp.now(tz="UTC")
    today = str(now.date())
    current_ts = int(time.time())
    status = BASE / "refresh.json"
    dates = pending(read_json(published)["through"], now)
    if not dates or _should_skip(status, today, current_ts):
        return
    note = {
        "attempt": today,
        "started": current_ts,
        "state": "Fetching",
    }
    atomic(status, note)
    try:
        with httpx.Client(timeout=15) as client:
            for day in dates:
                # Probe and pace over HTTPS sequentially to avoid Dukascopy 429 bursts.
                for s in SYMBOLS:
                    outcome = get_one(client, s, day, "https", today)
                    if outcome == "received" and PACE_SECONDS > 0:
                        time.sleep(PACE_SECONDS)
        daily.fetch_reference()
        daily.build()
    except Exception as exc:
        atomic(status, {**note, "state": "Update failed", "error": str(exc)[:160]})
        raise
    atomic(status, {**note, "state": "Published"})

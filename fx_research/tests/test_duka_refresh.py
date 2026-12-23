import hashlib
import json
import lzma

import httpx
import pandas as pd
import pytest

from src import authenticate, daily_refresh, duka
from src.feed import atomic


def _bi5_payload():
    return lzma.compress(
        duka.RECORD.pack(0, 123450, 123460, 123400, 123500, 10.0),
        format=lzma.FORMAT_ALONE,
    )


class _StreamResponse:
    def __init__(self, url, status_code=200, body=b"", headers=None):
        self.url = url
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            req = httpx.Request("GET", self.url)
            resp = httpx.Response(self.status_code, headers=self.headers, request=req)
            raise httpx.HTTPStatusError("HTTP error", request=req, response=resp)

    def iter_bytes(self, chunk_size=8192):
        yield self._body


class _SequenceClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def stream(self, method, url):
        item = self.responses[self.calls]
        self.calls += 1
        return _StreamResponse(url, *item)


def test_retry_delay_respects_retry_after_and_permanent_codes():
    req = httpx.Request("GET", "https://example.test")
    for permanent in (403, 404):
        exc = httpx.HTTPStatusError(
            "perm", request=req, response=httpx.Response(permanent, request=req)
        )
        with pytest.raises(httpx.HTTPStatusError):
            duka.retry_delay(exc, 0)

    limited = httpx.HTTPStatusError(
        "rate",
        request=req,
        response=httpx.Response(429, headers={"Retry-After": "7"}, request=req),
    )
    assert duka.retry_delay(limited, 0) == 7.0

    fallback = httpx.HTTPStatusError(
        "rate", request=req, response=httpx.Response(429, request=req)
    )
    assert duka.retry_delay(fallback, 0) == 2.0
    assert duka.retry_delay(fallback, 2) == 8.0


def test_duka_and_authenticate_recover_from_429(tmp_path, monkeypatch):
    monkeypatch.setattr(duka, "BASE", tmp_path)
    sleeps = []
    monkeypatch.setattr(duka.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setattr(authenticate.time, "sleep", lambda s: sleeps.append(s))

    raw = _bi5_payload()
    client = _SequenceClient(
        [
            (429, b"", {"Retry-After": "3"}),
            (503, b"", {}),
            (200, raw, {}),
        ]
    )
    outcome = duka.get_one(client, "EURUSD", "2026-07", "https", "2026-08")
    assert outcome == "received"
    assert client.calls == 3
    assert sleeps == [3.0, 4.0]

    # Authenticate TLS check also retries on 429 and verifies SHA-256 digest
    cache = tmp_path / "tls"
    cache.mkdir()
    auth_client = _SequenceClient([(429, b"", {"Retry-After": "2"}), (200, raw, {})])
    authenticate.confirm(
        auth_client,
        {
            "symbol": "EURUSD",
            "month": "2026-07",
            "digest": hashlib.sha256(raw).hexdigest(),
        },
        cache,
    )
    assert auth_client.calls == 2
    assert (cache / "EURUSD-2026-07.bi5").is_file()


def test_daily_refresh_cooldown_allows_retry_after_window(tmp_path, monkeypatch):
    monkeypatch.setattr(daily_refresh, "BASE", tmp_path)
    monkeypatch.setattr(daily_refresh, "PACE_SECONDS", 0)
    monkeypatch.setattr(daily_refresh, "pending", lambda *_: ["2026-03-09"])
    now = pd.Timestamp("2026-03-10 12:00:00", tz="UTC")
    now_ts = int(now.timestamp())
    monkeypatch.setattr(daily_refresh.pd.Timestamp, "now", lambda tz=None: now)
    monkeypatch.setattr(daily_refresh.time, "time", lambda: now_ts)

    atomic(tmp_path / "published.json", {"through": "2026-03-06"})
    calls = []
    monkeypatch.setattr(
        daily_refresh, "get_one", lambda *args: calls.append(args[1]) or "cached"
    )
    monkeypatch.setattr(daily_refresh.daily, "fetch_reference", lambda: None)
    monkeypatch.setattr(daily_refresh.daily, "build", lambda: None)

    # Recent failure within 6h cooldown skips
    atomic(
        tmp_path / "refresh.json",
        {"attempt": "2026-03-10", "started": now_ts - 1800, "state": "Update failed"},
    )
    daily_refresh.run()
    assert not calls

    # Failure older than 6h retries and publishes
    atomic(
        tmp_path / "refresh.json",
        {
            "attempt": "2026-03-10",
            "started": now_ts - daily_refresh.RETRY_COOLDOWN - 10,
            "state": "Update failed",
        },
    )
    daily_refresh.run()
    assert len(calls) == len(duka.SYMBOLS)
    json_state = json.loads((tmp_path / "refresh.json").read_text())
    assert json_state["state"] == "Published"

    # Once published today, never re-runs today even after 6h
    calls.clear()
    atomic(
        tmp_path / "refresh.json",
        {
            **json_state,
            "started": now_ts - daily_refresh.RETRY_COOLDOWN - 100,
            "state": "Published",
        },
    )
    daily_refresh.run()
    assert not calls

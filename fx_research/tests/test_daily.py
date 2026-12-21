import lzma

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src import api, daily, daily_refresh, duka
from src.feed import atomic
from src.integrity import sessions
from src.validation import hash_file


def bundle(*records):
    return lzma.compress(
        b"".join(duka.RECORD.pack(*r) for r in records), format=lzma.FORMAT_ALONE
    )


def test_bid_order_scale_and_empty_weekend():
    first = (0, 123450, 123460, 123400, 123500, 41.0)
    flat = (3600, 123460, 123460, 123460, 123460, 0.0)
    raw = bundle(first, flat)
    f = duka.decode(raw, "EURUSD", "2026-07")
    assert f.index.tolist() == [pd.Timestamp("2026-07-01 01:00", tz="UTC")]
    assert f.iloc[0].tolist() == [1.2345, 1.235, 1.234, 1.2346, 41.0]
    assert duka.decode(raw, "USDJPY", "2026-07").Close.iloc[0] == 123.46
    assert "/2026/00/" in duka.address("EURUSD", "2026-01", "https")
    for bad in [
        raw + b"x",
        bundle(first, first),
        bundle((1, *first[1:])),
        bundle((0, 1, 2, 3, 4, 1.0)),
    ]:
        with pytest.raises(ValueError):
            duka.decode(bad, "EURUSD", "2026-07")


def test_minute_windows_must_be_complete_and_active():
    rows = [
        (i * 60, 100000, 100001, 99999, 100002, float(i < 60 or 60 <= i < 103))
        for i in range(1440)
    ]
    h = duka.decode(bundle(*rows), "EURUSD", "2026-12-01")
    assert len(h) == 1 and h.index[0].hour == 1
    with pytest.raises(ValueError, match="Incomplete"):
        duka.decode(bundle(*rows[:-1]), "EURUSD", "2026-12-01")


def sample():
    ts = pd.date_range("2026-03-08 22:00", periods=24, freq="h", tz="UTC", name="ts")
    h = pd.DataFrame({"Open": 1.0, "High": 1.001, "Low": 0.999, "Close": 1.0}, index=ts)
    days = sessions(h, "New York", ts[-1])
    peers = pd.DataFrame(1.0, index=days.index, columns=duka.SYMBOLS)
    rates = pd.DataFrame(1.0, index=days.index, columns=daily.CCY)
    return h, days, peers, rates


def test_monday_and_friday_clock():
    h, days, peers, rates = sample()
    assert days.ts.iloc[0].hour == 21 and days.index[0].weekday() == 0
    assert (
        daily.verify_day("EURUSD", days, h, h, peers, rates).status.iloc[0]
        == "Verified"
    )
    friday = h.copy()
    friday.index = pd.date_range(
        "2026-03-05 23:00", periods=24, freq="h", tz="UTC", name="ts"
    )
    f = sessions(friday, "New York", friday.index[-1])
    assert f.ts.iloc[0].hour == 22 and f.index[0].weekday() == 4 and f.complete.iloc[0]


@pytest.mark.parametrize(
    "error",
    [
        "Incomplete session",
        "Too few common hours",
        "No closing reference",
        "Closing gap",
        "Hourly divergence",
        "Cross-rate check",
        "ECB check",
    ],
)
def test_separate_exclusions(error):
    h, d, p, r = sample()
    y = h.copy()
    if error == "Incomplete session":
        h = h.drop(h.index[4])
        d = sessions(h, "New York", h.index[-1])
    if error == "Too few common hours":
        y = y.iloc[5:]
    if error == "No closing reference":
        y = y.iloc[:-1]
    if error == "Closing gap":
        y.iloc[-1, 3] = 1.002
    if error == "Hourly divergence":
        y.iloc[2, 1] = 1.1
    if error == "Cross-rate check":
        p.loc[:, :] = float("nan")
    if error == "ECB check":
        r["USD"] = 0.90
    assert daily.verify_day("EURUSD", d, h, y, p, r).status.iloc[0] == error


def test_refresh_dates_and_interrupted_download(tmp_path, monkeypatch):
    assert daily_refresh.pending(
        "2026-03-06", pd.Timestamp("2026-03-10 04:00", tz="UTC")
    ) == ["2026-03-08", "2026-03-09"]
    monkeypatch.setattr(daily_refresh, "BASE", tmp_path)
    monkeypatch.setattr(daily_refresh, "pending", lambda *_: ["2026-03-09"])

    def broken(*args):
        raise ValueError("Download unavailable")

    monkeypatch.setattr(daily_refresh, "get_one", broken)
    file = tmp_path / "published.json"
    atomic(file, {"through": "2026-03-06"})
    original = hash_file(file)
    with pytest.raises(ValueError, match="unavailable"):
        daily_refresh.run()
    assert hash_file(file) == original
    assert daily.read_json(tmp_path / "refresh.json")["state"] == "Update failed"


def test_publication_version_and_checksum(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "ROOT", tmp_path)
    p = tmp_path / "independent" / "runs" / "a"
    p.mkdir(parents=True)
    export = p / "verified-daily.csv"
    export.write_text("example")
    atomic(
        p.parents[1] / "published.json",
        {"folder": "a", "hashes": {export.name: hash_file(export)}},
    )
    client = TestClient(api.app)
    url = "/api/independent/export"
    assert client.get(url).text == "example"
    assert client.get(url + "?version=b").status_code == 409
    export.write_text("damaged")
    assert client.get(url).status_code == 409
    assert client.get("/api/independent/Gold").status_code == 404

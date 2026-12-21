import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src import api
from src import integrity as m


def hour(start="2026-07-01", periods=24):
    idx = pd.date_range(start, periods=periods, freq="h", tz="UTC") + m.HOUR
    a = pd.Series(range(periods), index=idx) + 100.0
    return pd.DataFrame({"Open": a, "High": a + 2, "Low": a - 1, "Close": a + 1})


def test_complete_window_and_future_exclusion():
    h = hour(periods=48)
    x = m.sessions(h, "UTC", h.index[23])
    assert len(x) == 1 and x.iloc[0].complete
    assert x.iloc[0][m.COLS].tolist() == [100, 125, 99, 124]
    assert m.sessions(h, "UTC", h.index[22]).empty
    assert m.sessions(h, "UTC", h.index[24]).equals(x)


@pytest.mark.parametrize("issue", ["missing", "duplicate", "invalid", "offgrid"])
def test_refuse_damaged_hour(issue):
    h = hour()
    if issue == "duplicate":
        h = pd.concat([h, h.iloc[[5]]])
    elif issue == "missing":
        h = h.drop(h.index[3])
    elif issue == "invalid":
        h.iloc[4, 1] = 10
    else:
        h = pd.concat([h, h.iloc[[6]].shift(freq="20min")])
    x = m.sessions(h, "UTC", pd.Timestamp("2026-07-02", tz="UTC"))
    assert x.iloc[0].hours == 23
    assert not x.iloc[0].complete and x.iloc[0][m.COLS].isna().all()


def test_local_boundaries_and_weekend():
    days = pd.to_datetime(
        ["2026-03-06", "2026-03-09", "2026-03-30", "2026-10-26", "2026-11-02"]
    )
    assert m.boundaries(days, "London")[1].hour.tolist() == [0, 0, 23, 0, 0]
    assert m.boundaries(days, "New York")[1].hour.tolist() == [22, 21, 21, 21, 22]
    h = hour("2026-03-06", 96)
    x = m.sessions(h, "UTC", h.index[-1])
    assert x.index.day_of_week.tolist() == [4, 0]
    assert x.iloc[1].Open == 172


def test_reference_requires_both_observations():
    d = hour(periods=480).iloc[23::24].copy()
    h = hour(periods=480)
    d.loc[d.index[-1], "Close"] = h.Close.iloc[-25]
    obs = m.align(d, h.drop(h.index[-49]), d.index[-2:])
    r = m.paired(obs)
    assert r["total"] == 2 and r["paired"] == 1 and r["closer"] == 1
    assert r["prior"] == 0 and r["same"] > 0


def test_ecb_cross_direction_and_missing_quotes():
    rates = pd.DataFrame(
        {"GBP": [0.8, 0.8], "USD": [1.2, 1.2]},
        index=pd.to_datetime(["2026-07-01", "2026-07-02"]),
    )
    h = hour(periods=24)
    h.iloc[12] = [1.5, 1.51, 1.49, 1.5]
    result = m.crosscheck(rates, "GBPUSD", h)
    assert result["inside"] == result["matched"] == 1 and result["available"] == 2


def test_diagnostic_joins_use_instrument_and_issue():
    frame = pd.DataFrame(
        [
            ["GBPUSD", 1, "Immediate", "Stop", -1.0],
            ["EURUSD", 1, "Immediate", "Target", 2.0],
            ["GBPUSD", 1, "Shortlist", "Expired", None],
        ],
        columns=["symbol", "issued", "strategy", "state", "gross"],
    )
    frame["frame"] = "H4"
    frame["regime"] = "Trend"
    base, short = m.diagnose(frame, frame[frame.strategy == "Immediate"])
    assert short["paired"] == {"n": 1, "now": -1.0, "wait": 0.0}
    assert short["expired"] == {"Stop": 1}
    assert base["gross"] == 0.5 and base["Instrument"][0]["without"] == -1
    assert next(x for x in base["Currency"] if x["name"] == "USD")["without"] is None


def test_api_scope(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "ROOT", tmp_path)
    client = TestClient(api.app)
    assert client.get("/api/integrity").json()["state"] == "Awaiting audit"
    assert client.get("/api/integrity/EURUSD?session=bad").status_code == 400
    (tmp_path / "integrity").mkdir()
    m.atomic(
        tmp_path / "integrity" / "audit.json", {"key": "invalid", "version": m.VERSION}
    )
    assert client.get("/api/integrity").status_code == 409


def test_reconstruction_refresh_is_separate_and_repeatable(tmp_path, monkeypatch):
    root = tmp_path / "integrity"
    root.mkdir()
    lab = tmp_path / "lab"
    lab.mkdir()
    monkeypatch.setattr(m, "ROOT", tmp_path)
    monkeypatch.setattr(m, "STORE", root)
    monkeypatch.setattr(m, "PAIRS", ["EURUSD", "USDINR"])
    h = hour(periods=48)
    monkeypatch.setattr(m, "read", lambda *_: h)
    m.atomic(
        lab / "prices.json",
        {"EURUSD.60": {"file": "example", "last": int(h.index[-1].timestamp())}},
    )
    m.refresh()
    first = m.read_json(root / "shadow.json")["files"]["EURUSD"]["sessions"]["UTC"]
    assert first["count"] == 2 and first["complete"]
    original = m.hash_file(root / first["file"])
    m.refresh()
    assert (
        m.read_json(root / "shadow.json")["files"]["EURUSD"]["sessions"]["UTC"] == first
    )
    h = h.drop(h.index[-2])
    m.refresh()
    changed = m.read_json(root / "shadow.json")["files"]["EURUSD"]["sessions"]["UTC"]
    assert (
        changed["file"] != first["file"]
        and changed["close"] is None
        and changed["count"] == 1
    )
    assert m.hash_file(root / first["file"]) == original

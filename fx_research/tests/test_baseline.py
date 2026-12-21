import sqlite3

import httpx
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src import api, feed, ledger, macro, research, rules


def candles(n=140):
    idx = pd.date_range("2026-01-05", periods=n, freq="4h", tz="UTC", name="ts")
    c = np.arange(n) * 0.001 + 1
    return pd.DataFrame(
        {"Open": c, "High": c + 0.002, "Low": c - 0.001, "Close": c + 0.001}, index=idx
    )


def test_candle_integrity():
    raw = candles(9)
    raw.index = pd.date_range("2026-01-05", periods=9, freq="h", tz="UTC")
    before = raw.index[7]
    assert len(feed.bars(raw, "H4", before)) == 1
    assert feed.bars(raw.drop(raw.index[2]), "H4", before).empty
    raw.loc[raw.index[1], "Low"] = 10
    assert feed.bars(raw, "H4", before).empty
    assert feed.bars(raw, "D1", before).empty
    with pytest.raises(ValueError):
        feed.check_meta({"symbol": "GC=F", "instrumentType": "FUTURE"}, "Gold")


def test_no_future_information():
    df = candles()
    a = rules.signals("EURUSD", df, pd.DataFrame())
    b = rules.signals("EURUSD", df.iloc[:100], pd.DataFrame())
    pd.testing.assert_frame_equal(a.loc[b.index], b)
    assert b["Currency differential"].isna().all()
    assert b["Momentum"].iloc[-1] == 1
    assert len(rules.NAMES) == 8


def test_strength_requires_complete_basket():
    bars = {s: candles() for s in feed.PAIRS[:-1]}
    assert len(rules.scores(bars).iloc[-1].dropna()) == 8
    del bars["EURJPY"]
    assert "EUR" not in rules.scores(bars)


def test_selections():
    rows = {
        str(i): {"Momentum": 1, "momentum": i / 2, "Moving average": 1}
        for i in range(12)
    }
    rules.select(rows)
    assert rows["11"]["groups"] == ["Top 3", "Top 5", "Top 10", "Threshold", "Hybrid"]
    assert rows["0"]["groups"] == []


def test_ledger(tmp_path):
    db = ledger.connect(tmp_path)
    b = candles()
    t = int(b.index[80].timestamp())
    log = {"EURUSD.H4": {"file": "fixture", "checked": t + 100000}}
    scores = {"EURUSD": rules.signals("EURUSD", b, pd.DataFrame())}
    for delay in (90, 1500):
        ledger.capture(db, "H4", t, t + delay, log, scores)
    ledger.capture(db, "H4", t + 14400, t + 19000, log, scores)
    ledger.capture(db, "H4", t + 28800, t + 30000, log, {})
    assert [r[0] for r in db.execute("select kind from cycles order by cutoff")] == [
        "prospective",
        "reconstructed",
        "missed",
    ]
    ledger.settle(db, "H4", {"EURUSD": b}, t)
    assert not ledger.summary(db)
    for _ in range(2):
        ledger.settle(db, "H4", {"EURUSD": b}, t + 40 * 14400)
    assert len(ledger.summary(db)) == 12
    ledger.backup(db, tmp_path / "copy.db")
    copy = sqlite3.connect(tmp_path / "copy.db")
    assert copy.execute("pragma integrity_check").fetchone()[0] == "ok"
    assert not copy.execute("pragma foreign_key_check").fetchall()
    assert copy.execute("select count(*) from forecasts").fetchone()[0] == 2
    copy.close()
    db.close()


def test_automatic_recovery(tmp_path):
    db = ledger.connect(tmp_path)
    b = candles()
    t = int(b.index[100].timestamp())
    log = {"EURUSD.H4": {"file": "fixture", "checked": t + 100000}}
    scores = {"EURUSD": rules.signals("EURUSD", b, pd.DataFrame())}
    for time in (t, t + 12 * 3600, t + 12 * 3600):
        ledger.update(db, "H4", log, {"EURUSD": b}, scores, time + 100)
    assert [r[0] for r in db.execute("select kind from cycles order by cutoff")] == [
        "prospective",
        "reconstructed",
        "reconstructed",
        "prospective",
    ]


def test_holdout():
    x = rules.signals("EURUSD", candles(), pd.DataFrame())
    x.index = pd.date_range("2026-06-01", periods=len(x), freq="D", tz="UTC")
    assert max(r["n"] for r in research.evaluate("EURUSD", "D1", x)) == 29


def test_macro(tmp_path):
    db = ledger.connect(tmp_path)

    def reply(req):
        s = req.url.params["id"]
        return httpx.Response(
            200,
            text=f"observation_date,{s}\\n2026-01-01,1\\n2026-02-01,2".replace(
                "\\n", chr(10)
            ),
        )

    with httpx.Client(transport=httpx.MockTransport(reply)) as c:
        macro.capture_macro(db, c)
        macro.capture_macro(db, c)
    assert db.execute("select count(*) from macro where value=2").fetchone()[0] == 4


def test_readonly_api(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "ROOT", tmp_path)
    monkeypatch.setattr(api, "manifest", dict)
    ledger.connect(tmp_path).close()
    c = TestClient(api.app)
    assert len(c.get("/api/terminal").json()["frames"]["D1"]["rows"]) == 33
    assert c.post("/api/terminal").status_code == 405
    assert c.get("/api/chart/BAD/D1").status_code == 404

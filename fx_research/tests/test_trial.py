import sqlite3

import numpy as np
import pandas as pd
import pytest

from src import trial as t


def batch(stamp):
    return {
        "cutoff": stamp,
        "issued": stamp + 60,
        "engine": t.model.ENGINE,
        "origin": "prospective",
        "rows": [
            {
                "symbol": "EURUSD",
                "price": 100,
                "atr": 1,
                "direction": 1,
                "momentum": 1,
                "previous": 0,
                "core": 0.15,
                "bars": 12,
                "entry": "Reclaim",
            }
        ],
    }


def test_registration_and_capture(monkeypatch):
    db = sqlite3.connect(":memory:")
    assert t.register(db, 100) == t.register(db, 300) == 100
    for b, now in [
        (batch(100), 160),
        (batch(200), 1101),
        ({**batch(200), "origin": "snapshot"}, 300),
        (batch(200), 259),
    ]:
        t.capture(db, b, 100, now)
    assert not db.execute("select * from calls").fetchall()
    t.capture(db, batch(200), 100, 300)
    t.capture(db, batch(200), 100, 301)
    assert db.execute("select count(*) from calls").fetchone()[0] == 1
    with pytest.raises(ValueError):
        t.capture(db, {**batch(200), "rows": []}, 100, 301)
    monkeypatch.setitem(t.PLAN, "version", "changed")
    with pytest.raises(ValueError):
        t.register(db, 400)


def test_skip_and_missing_hour():
    db = sqlite3.connect(":memory:")
    idx = pd.date_range("2026-01-05 04:00", periods=13, freq="4h", tz="UTC")
    start = int(idx[0].timestamp())
    end = int(idx[-1].timestamp())
    t.register(db, start - 1)
    t.capture(db, batch(start), start - 1, start + 90)
    bars = pd.DataFrame({"Close": 100.0 + np.arange(13)}, index=idx)
    t.settle(db, {"EURUSD": bars.drop(idx[3])}, end)
    assert t.report(db, start, end)["scores"]["12"]["overdue"] == 1
    t.settle(db, {"EURUSD": bars}, end)
    bars.iloc[-1, 0] = 80
    t.settle(db, {"EURUSD": bars}, end)
    score = t.report(db, start, end)["scores"]["12"]
    assert score["delta"] == score["skipped"] == -11 and score["selected"] == 0
    assert score["kept"] == score["calls"] == 1 and score["timing"] is None


def test_agreement_is_separate_from_timing():
    r = {**batch(0)["rows"][0], "core": -0.3, "keep": False}
    assert not t.agrees(r)
    x = t.outcome(r, np.array([100, 99, 100, 101] + [102] * 9))
    assert x["selected"] == 1 and x["immediate"] == 3 and x["delta"] == -2
    assert t.summary([x])["calls"] == 1 and t.summary([x])["kept"] == 0


def test_weekly_interval():
    rows = [{"t": w * 604800, "delta": 0.5} for w in range(1, 13)]
    assert t.interval(rows, 14 * 604800, 0, {1}) is None
    assert t.interval(rows, 14 * 604800, 0, set()) == [0.5, 0.5]

import sqlite3

import pandas as pd

from src import regime_lab as lab


def row(i):
    return {
        "t": i,
        "n": 6,
        "symbol": "EURUSD",
        "regime": "Range",
        "votes": {"Momentum": 1, "Core": -1},
        "move": 1,
        "payoff": 0.5,
    }


def test_later_reversal_cannot_change_choice():
    rows = [{**row(i), "window": "earlier"} for i in range(25)]
    rows.extend(
        {**row(i), "window": "recent", "move": -1, "payoff": -0.5}
        for i in range(25, 50)
    )
    result = lab.replay(rows)
    assert result["choices"]["6"]["Range"] == "Momentum"
    later = result["recent"]["6"]["Range"]
    assert later["leader"] == "Core"
    assert later["metrics"][lab.ROUTE]["accuracy"] == 0
    assert later["metrics"][lab.ROUTE]["gross"] == -0.5


def test_sparse_tied_and_clustered():
    rows = [row(i) for i in range(20)]
    assert lab.leader(lab.compare(rows[:-1])) is None
    assert lab.leader(lab.compare([row(1)] * 50)) is None
    for r in rows:
        r["votes"]["Core"] = 1
    assert lab.leader(lab.compare(rows)) is None
    rows[0]["votes"]["Core"] = 0
    metrics = lab.compare(rows)
    assert metrics["Core"]["score"] == 0.95
    assert lab.leader(metrics) == "Momentum"
    assert lab.route(rows[0], {"6": {"Range": None}})["votes"][lab.ROUTE] == 0


def test_forecast_preserved_and_no_snapshot_results():
    idx = pd.date_range("2026-01-05 04:00", periods=7, freq="4h", tz="UTC")
    t = int(idx[0].timestamp())
    end = int(idx[-1].timestamp())
    b = pd.DataFrame({"Close": range(100, 107)}, index=idx)
    batch = {
        "cutoff": t,
        "origin": "snapshot",
        "rows": [{**row(t), "price": 100, "atr": 1}],
    }
    with sqlite3.connect(":memory:") as db:
        lab.track(db, batch, {"EURUSD": b})
        assert (
            lab.track(db, {**batch, "origin": "prospective"}, {"EURUSD": b})["batch"][
                "origin"
            ]
            == "snapshot"
        )
        assert (
            lab.track(
                db, {"cutoff": end, "origin": "snapshot", "rows": []}, {"EURUSD": b}
            )["forward"]["6"]["All"]["count"]
            == 0
        )
    with sqlite3.connect(":memory:") as db:
        assert (
            lab.track(db, {**batch, "origin": "prospective"}, {"EURUSD": b})["pending"]
            == 1
        )
        latest = {"cutoff": end, "origin": "snapshot", "rows": []}
        assert lab.track(db, latest, {"EURUSD": b.drop(idx[3])})["pending"] == 1
        assert (
            lab.track(db, latest, {"EURUSD": b})["forward"]["6"]["All"]["metrics"][
                "Momentum"
            ]["gross"]
            == 5
        )
        b.iloc[-1, 0] = 1
        assert (
            lab.track(db, latest, {"EURUSD": b})["forward"]["6"]["All"]["metrics"][
                "Momentum"
            ]["gross"]
            == 5
        )

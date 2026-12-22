import json
import sqlite3

import pytest

from src import forecast_monitor as m


def row(s, net, cost):
    return {
        "symbol": s,
        "n": 6,
        "directions": {"M11": 1},
        "calls": {"M11": {"net": net}},
        "cost": cost,
    }


def test_rank_cost_and_invalid():
    ranks = m.rank(
        {
            "rows": [
                row("EURUSD", 0.12, 0.1),
                row("GBPUSD", 0.2, 0.3),
                row("AUDUSD", 0.2, 0.02),
                row("USDJPY", None, 0.1),
            ]
        },
        6,
    )
    assert [r["symbol"] for r in ranks] == ["AUDUSD", "EURUSD", "GBPUSD"]
    assert ranks[-1]["reason"] == "Cost sensitive"
    assert ranks[0]["stress"] == pytest.approx(0.18)


def test_prospective_lock_and_complete_matched_cohorts():
    db = sqlite3.connect(":memory:")
    db.executescript(
        "create table rankings(t primary key,issued,payload);create table batches(t,payload);create table settled(t,s,n,payload);"
    )
    b = {
        "origin": "snapshot",
        "cutoff": 100,
        "issued": 110,
        "rows": [row("AUDUSD", 0.2, 0.02), row("GBPUSD", 0.3, 0.4)],
    }
    ranks = {"6": m.rank(b, 6)}
    assert not m.freeze(db, b, 120, 50, ranks)[1]
    b["origin"] = "prospective"
    assert not m.freeze(db, b, 1001, 50, ranks)[1]
    assert not m.freeze(db, b, 120, 100, ranks)[1]
    assert m.freeze(db, b, 120, 50, ranks)[1]
    assert m.freeze(db, b, 121, 50, {"6": []})[0] == ranks
    db.execute("insert into batches values(100,?)", (json.dumps(b),))

    def settle(s, x):
        db.execute(
            "insert into settled values(100,?,6,?)",
            (s, json.dumps({"M11": {"net": x, "stress": x - 0.1}})),
        )

    settle("AUDUSD", 1)
    assert m.performance(db, db, 500)["6"]["Rank 1"]["total"] == 0
    settle("GBPUSD", -2)
    stats = m.performance(db, db, 500)["6"]
    assert stats["Rank 1"]["recent"]["net"] == 0.5
    assert stats["Matched M11"]["recent"]["net"] == -0.5


def test_window_alerts():
    def cycles(net):
        return [[{"net": net, "stress": net - 0.1}]] * 12

    assert m.compare(cycles(1)[:11])["flag"] == "Collecting"
    assert m.compare([[None]] * 12)["flag"] == "Collecting"
    assert m.compare(cycles(1) + cycles(0.5))["flag"] == "Slowing"
    assert m.compare(cycles(-1))["flag"] == "Net loss"
    assert m.compare(cycles(0.05))["flag"] == "Cost sensitive"


def test_stale_blocks_rankings():
    now = 1797934802
    t = m.latest("H4", now - 90)
    data = {"batch": {"cutoff": t, "origin": "prospective", "rows": []}}
    monitor = {"cutoff": t, "recorded": True, "checked": now}
    assert m.status(data, monitor, {"last": now}, now)["current"]
    assert not m.status(data, monitor, {"last": now - 181}, now)["healthy"]
    assert not m.status(data, {**monitor, "cutoff": 0}, {"last": now}, now)["healthy"]
    assert not m.status({**data, "gaps": 1}, monitor, {"last": now}, now)["current"]

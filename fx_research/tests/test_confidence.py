import json
import sqlite3

import pytest

from src import confidence as c


def call(t, hit=1):
    return {
        "symbol": "EURUSD",
        "t": t,
        "n": 6,
        "setup": "Compression",
        "hit": hit,
        "gross": 1 if hit else -1,
        "momentum": 0,
        "d": 1,
    }


def test_cluster_and_currency_support():
    rows = [call(1)] * 10 + [call(2, 0)]
    assert c.evidence(rows) == (1, 2)
    buckets = c.groups(rows)
    assert len(buckets["All"]) == len(buckets["EUR"]) == len(buckets["USD"]) == 11
    assert not buckets["JPY"]
    assert c.predict(call(9), c.fit(rows))["reason"] == "Limited history"


def test_no_future_or_current_outcomes_used():
    blocks = [
        {
            "start": 10 * i,
            "end": 10 * i + 10,
            "rows": [call(10 * i + j) for j in range(10)],
        }
        for i in range(4)
    ]
    first = c.replay(blocks)
    blocks[2]["rows"] = [call(20 + j, 0) for j in range(10)]
    second = c.replay(blocks)

    def score(r, i):
        return r["periods"][i]["table"]["Compression"]["All"]["score"]

    assert score(first, 2) == score(second, 2)
    assert score(first, 3) > score(second, 3)
    assert second["periods"][2]["table"]["Compression"]["All"]["selected"] == 0
    blocks[2]["rows"].append(call(30))
    with pytest.raises(ValueError):
        c.replay(blocks)


def test_threshold_and_denominator():
    model = c.fit([call(i) for i in range(10)])
    yes = c.predict(call(10), model)
    no = c.predict(call(11, 0), c.fit([]))
    stats = c.summary([yes, no])
    assert stats["kept"] == 1 and stats["selected"] == 1
    assert stats["policy"] == 0.5 and stats["gross"] == 0


def test_forward_capture_and_immutable_scores():
    db = sqlite3.connect(":memory:")
    source = sqlite3.connect(":memory:")
    source.execute("create table results(t,s,n,payload)")
    study = {"registered": 100, "model": c.fit([call(i) for i in range(10)])}

    def update(t, now, preview=False):
        row = {
            "symbol": "EURUSD",
            "regime": "Compression",
            "n": 6,
            "t": t,
            "votes": {"Mean reversion": 1, "Momentum": -1},
        }
        batch = {"rows": [row], "cutoff": t, "issued": t + 10, "origin": "prospective"}
        return c.track(db, source, batch, study, now, preview)

    assert update(100, 120)["pending"] == 0
    assert update(200, 1200)["pending"] == 0
    assert update(2000, 2020, True)["pending"] == 0
    assert update(2000, 2020)["pending"] == 0
    assert update(3000, 3020)["pending"] == 1
    record = {
        "symbol": "EURUSD",
        "regime": "Compression",
        "n": 6,
        "t": 3000,
        "votes": {"Mean reversion": 1, "Momentum": -1},
        "move": 1,
        "payoff": 0.4,
    }
    source.execute(
        "insert into results values(3000,'EURUSD',6,?)", (json.dumps(record),)
    )
    assert update(100000, 100010)["forward"]["Compression"]["All"]["selected"] == 1
    source.execute("delete from results")
    assert update(100000, 100020)["forward"]["Compression"]["All"]["calls"] == 1

import numpy as np
import pandas as pd
import pytest

from src import quality as q


@pytest.mark.parametrize(
    "path,name",
    [
        ([2, 3, 4, 3, 2, 3], "Held"),
        ([0, 1, 2, 3, 2, 3], "Recovered"),
        ([0, 1, 2, 3, 2, 1], "Failed"),
        ([0, 1, 0, 1, 1, 2], "Unconfirmed"),
    ],
)
def test_states(path, name):
    for d in (-1, 1):
        r = {"price": 100, "level": 100 - d, "bars": 6, "kind": 3, "d": d, "atr": 1}
        c = 100 + d * (np.array([2, *path]) - 2)
        assert q.outcome(r, c)["state"] == name


def test_replay_freezes_before_scoring():
    r = {
        "price": 100,
        "level": 105,
        "bars": 6,
        "kind": 1,
        "d": 1,
        "atr": 1,
        "x": [0.0] * 6,
    }
    win = (r, 100 + np.arange(7))
    lose = (r, 100 - np.arange(7))
    history = [[win] * 40, [win] * 40, [lose] * 200]
    result = q.replay(history)["test"]["6"]["Resumption"]
    assert result["kept"] == 200 and result["selected"] == 0


def test_settlement(tmp_path, monkeypatch):
    monkeypatch.setattr(q, "HOME", tmp_path)
    idx = pd.date_range("2026-01-05 04:00", periods=7, freq="4h", tz="UTC")
    b = pd.DataFrame({"Close": 100 + np.arange(7)}, index=idx)
    row = {
        "symbol": "EURUSD",
        "bars": 6,
        "price": 100,
        "core": 0,
        "atr": 1,
        "d": 1,
        "kind": 3,
        "level": 99,
        "selected": True,
        "score": 0.7,
        "prior": 0.5,
    }
    q.atomic(
        tmp_path / (q.ENGINE + "-test.json"),
        {"cutoff": int(idx[0].timestamp()), "origin": "prospective", "rows": [row]},
    )
    q.horizon.settle({"EURUSD": b}, q)
    with q.sqlite3.connect(tmp_path / "results.sqlite") as db:
        outcome = q.json.loads(db.execute("select payload from results").fetchone()[0])
        assert outcome["success"] == 1 and outcome["gross"] == 5

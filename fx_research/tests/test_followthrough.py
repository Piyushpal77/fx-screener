import numpy as np
import pytest

from src import followthrough as f


@pytest.mark.parametrize("d", [1, -1])
def test_peak_after_entry(d):
    r = {
        "symbol": "EURUSD",
        "d": d,
        "kind": 3,
        "level": 100 - d,
        "price": 100,
        "atr": 2,
        "bars": 6,
    }
    c = 100 + d * np.array([0, 4, 6, 5, 4, 3, 2])
    assert f.outcome(r, c) == {"gross": -1, "held": 1, "peak": 1, "follow": 1}
    assert f.legs(r) == (("EUR", "USD") if d == 1 else ("USD", "EUR"))


def test_directional_limits_and_skips():
    rows = [
        (
            {"symbol": "EURUSD", "d": d, "x": [0, 0, x, 0, 0, 0]},
            {"gross": 1, "peak": 2, "follow": 1},
        )
        for d, x in [(1, 2), (-1, 4)]
        for _ in range(40)
    ]
    model = f.fit(rows)
    assert model["limits"]["longEUR"] == 2
    assert model["limits"]["shortEUR"] == 4
    r = f.forecast({**rows[0][0], "x": [0, 0, 3, 0, 0, 0]}, model)
    assert not r["regular"]
    y = {**r, **rows[0][1], "held": 1}
    summary = f.summarize([y, {**y, "regular": True}])
    assert summary["Within currency limit"]["gross"] == 0.5
    assert summary["Immediate"]["avg"] == 1
    assert f.summarize([])["Both"]["gross"] is None

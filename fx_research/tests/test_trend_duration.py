import numpy as np
import pytest

from src import trend_duration as t


@pytest.mark.parametrize("d", [1, -1])
def test_states(d):
    r = {"bars": 6, "d": d, "atr": 1}
    for path, expected in [
        ([0, 0, 0, 0.75, 1, 0.5, 0.5], "Extended"),
        ([0, 0, 0, 1, 1, 0.25, 1], "Brief"),
        ([0, 0, 0, 0, 1, 1, 1], "Other"),
    ]:
        assert t.label(r, 100 + d * np.array(path)) == expected


@pytest.mark.parametrize(
    ("early", "hold", "route", "keep"),
    [
        (0.3, 0.5, "Timed", False),
        (0.6, 0.2, "Fixed", False),
        (0.6, 0.6, "Protect", True),
    ],
)
def test_routes(monkeypatch, early, hold, route, keep):
    monkeypatch.setattr(t.q, "predict", lambda r, m: m)
    models = {
        "6": {
            "early": {"score": early, "prior": 0.4},
            "hold": {"score": hold, "prior": 0.5},
        }
    }
    row = {
        "bars": 6,
        "edge": True,
        "kind": 3,
        "price": 100,
        "level": 99,
        "d": 1,
        "atr": 1,
        "remaining": 1,
        "selected": True,
    }
    r = t.predict(row, models)
    assert r["route"] == route and r["keep"] == keep
    assert not t.predict({**row, "edge": False}, models)["keep"]
    y = t.evaluate(r, np.array([100, 100, 101, 102, 101, 100, 99]), None, 0, 6, 0)
    assert y["Conditional"] == y[route]
    stats = t.summarize([y], 6)
    assert (
        stats["Screen + conditional"]["gross"] + stats["Skipped control"]["gross"]
        == y[route]
    )

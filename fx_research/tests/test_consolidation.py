import sqlite3

import numpy as np
import pandas as pd
import pytest

from src import consolidation as m

T = 1704067200


def call(d=1):
    return {
        "t": T,
        "n": 6,
        "symbol": "USDJPY",
        "price": 100,
        "atr": 1,
        "regime": "Exhaustion risk",
        "votes": {"M11": d, "Momentum": -d, "Mean reversion": d},
    }


@pytest.mark.parametrize("d", [1, -1])
def test_independent_confirmation(d):
    dates = [T + i * 14400 for i in range(7)]
    c = 100 + d * np.array([0, -1, -0.75, -0.5, 0.25, 2, 1])
    result = m.score(call(d), c, dates)
    assert result[m.DELAY]["entry"] == 4
    assert result[m.DELAY]["net"] == pytest.approx(
        0.75 - 0.014 - 100 * 0.03 * 8 / (365 * 24)
    )
    assert result["M11"]["gross"] == 2
    assert "M13 selected" not in result
    assert m.score(call(d), np.full(7, 100), dates)[m.DELAY] is None


def test_only_registered_ontime_calls_and_first_write():
    db = sqlite3.connect(":memory:")
    batch = {"origin": "snapshot", "cutoff": T, "issued": T + 1, "rows": [call()]}
    assert not m.track(db, batch, {}, T - 1)["cycles"]
    batch["origin"] = "prospective"
    assert not m.track(db, batch, {}, T)["cycles"]
    assert not m.track(db, {**batch, "issued": T + 901}, {}, T - 1)["cycles"]
    assert m.track(db, batch, {}, T - 1)["pending"] == 1
    m.track(db, {**batch, "rows": [call(-1)]}, {}, T - 1)
    end = T + 6 * 14400
    latest = {"origin": "snapshot", "cutoff": end, "rows": []}
    assert m.track(db, latest, {}, T - 1)["gaps"] == 1
    prices = pd.DataFrame(
        {"Close": np.arange(100, 107)},
        index=pd.to_datetime([T, *m.grid("H4", T, end)], unit="s", utc=True),
    )
    result = m.track(db, latest, {"USDJPY": prices}, T - 1)
    assert result["settled"] == 1
    assert result["forward"]["6"]["M11"]["gross"] == 5
    assert m.track(db, latest, {}, T - 1)["settled"] == 1

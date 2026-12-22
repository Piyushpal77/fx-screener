import numpy as np
import pandas as pd

from src import continuation as m


def test_boundary_and_recovery():
    r = {
        "d": 1,
        "bars": 6,
        "momentum": 1,
        "level": 101,
        "price": 100,
        "atr": 1,
        "kind": 2,
        "aligned": True,
    }
    q = m.outcome(r, np.array([100, 100, 102, 101, 101, 102, 103]))
    assert q["onset"] == 2 and q["reentry"] == 1 and q["held"] == 1
    r.update(d=-1, level=99)
    q = m.outcome(r, np.array([100, 100, 100, 100, 100, 100, 98]))
    assert q["onset"] == 6 and "reentry" not in q and q["gross"] == 2


def test_breakout_is_causal_and_not_repeated():
    c = np.arange(40, dtype=float) + 100
    b = pd.DataFrame({"High": c + 1, "Low": c - 1, "Close": c})
    b.loc[30:, "Close"] += np.arange(1, 11) * 2
    b.loc[30:, "High"] = b.Close[30:] + 0.5
    assert m.signals(b).loc[30, "kind"] == 3
    assert 31 not in m.signals(b).index
    pd.testing.assert_frame_equal(m.signals(b.iloc[:31]), m.signals(b).loc[:30])


def test_prior_only():
    r = {
        "d": 1,
        "bars": 6,
        "momentum": 1,
        "level": 101,
        "price": 100,
        "atr": 1,
        "kind": 2,
        "aligned": True,
    }
    path = np.arange(7) + 100
    study = m.replay([[(r, path)] * 10, [(r, path)] * 10, [(r, 200 - path)]])
    assert study["test"]["6"]["Pressure"]["error"] == 12

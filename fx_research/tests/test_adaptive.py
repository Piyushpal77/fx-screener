import numpy as np
import pandas as pd

from src import adaptive as a
from src import horizon as h


def test_confirmation_after_trigger_and_expiration():
    x = np.array(
        [
            [-0.3, -0.1, 0.1, 0.2, 0.3, 0.8],
            [0.3, 0.5, 0.2, 0.7, 0.4, 0.9],
            [0.1, 0.1, 0.3, 0.5, 0.6, 0.7],
        ]
    )
    got = a.entries(x, 1)
    np.testing.assert_allclose(got[:, 0], [1.1, 0.6, 0.6])
    np.testing.assert_allclose(got[:, 1], [0.6, np.nan, np.nan])
    np.testing.assert_allclose(got[:, 2], [np.nan, 0.7, np.nan])
    np.testing.assert_allclose(a.entries(-x, -1), got)


def test_maturity_and_future_invariance():
    rng = np.random.default_rng(21)
    z = rng.normal(size=(1000, 8))
    c = rng.normal(size=1000).cumsum()
    atr = np.ones(1000)
    valid = np.ones(1000, dtype=bool)
    assert a.estimate(z, c, atr, 110, 30, valid) is None
    for n in h.STEPS:
        row = h.forecast(z, c, atr, 900, n, valid, a)
        assert row is not None
        assert row == h.forecast(z[:901], c[:901], atr[:901], 900, n, valid[:901], a)
        if n == 6 and row["direction"]:
            assert row["previous"] == row["direction"]


def test_forward_scope_and_baseline_comparison(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "HOME", tmp_path)
    idx = pd.date_range("2026-01-05 04:00", periods=7, freq="4h", tz="UTC")
    b = pd.DataFrame({"Close": np.arange(7) + 100.0}, index=idx)
    r = {
        "price": 100,
        "atr": 1,
        "core": 0.2,
        "momentum": 1,
        "direction": 1,
        "entry": "Continuation",
        "symbol": "EURUSD",
        "bars": 6,
        "size": 1,
        "reference_size": 1,
        "median": 1,
        "lower": 0,
        "upper": 2,
        "up": 0.6,
        "timing": 1,
        "previous": -1,
        "previous_entry": "Immediate",
    }
    batch = {"cutoff": int(idx[0].timestamp()), "origin": "prospective", "rows": [r]}
    h.atomic(tmp_path / (a.ENGINE + "-test.json"), batch)
    h.settle({"EURUSD": b}, a)
    import json

    stats = json.loads((tmp_path / "forward.json").read_text())["6"]
    assert stats["shared_new"] == 1 and stats["shared_old"] == 0
    assert stats["old_per_estimate"] == -5 and stats["new_per_estimate"] == 0

import json

import numpy as np
import pandas as pd

from src import horizon as h


def test_forecast_uses_mature_paths_only():
    rng = np.random.default_rng(7)
    state = rng.normal(size=(800, 8))
    c = np.arange(800, dtype=float) * 0.1
    atr = np.ones(800)
    good = np.ones(800, dtype=bool)
    a = h.forecast(state, c, atr, 700, 12, good)
    c[701:] = -400
    state[701:] = 0
    assert a == h.forecast(state, c, atr, 700, 12, good)
    assert a["direction"] == 1 and a["samples"] == 32
    assert h.forecast(state, c, atr, 50, 12, good) is None


def test_trigger_uses_following_close():
    p = np.array([[-0.3, 0.2, 0.4, 0.1, 0.6, 0.9], [0, 0, 0, 0, 0.2, 0.4]])
    v = h.entries(p, 1)
    np.testing.assert_allclose(v[0], [1.2, 0.7, 0.8])
    assert np.isnan(v[1, 1:]).all()
    np.testing.assert_allclose(h.entries(-p, -1), v)


def test_forward_requires_complete_path_and_is_immutable(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "HOME", tmp_path)
    idx = pd.date_range("2026-01-05 04:00", periods=7, freq="4h", tz="UTC")
    b = pd.DataFrame({"Close": np.arange(7) + 100.0}, index=idx)
    r = {
        "price": 100,
        "atr": 1,
        "core": 0.2,
        "momentum": 1,
        "direction": 1,
        "entry": "Immediate",
        "symbol": "EURUSD",
        "bars": 6,
        "size": 1,
        "reference_size": 1,
        "median": 1,
        "lower": 0,
        "upper": 2,
        "up": 0.6,
        "timing": 1,
    }
    batch = {"cutoff": int(idx[0].timestamp()), "origin": "snapshot", "rows": [r]}
    f = tmp_path / (h.ENGINE + "-test.json")

    def check(data):
        f.write_text(json.dumps(batch))
        h.settle({"EURUSD": data})
        return json.loads((tmp_path / "forward.json").read_text())["6"]

    assert not check(b)
    batch["origin"] = "prospective"
    assert not check(b.drop(idx[1]))
    result = check(b)
    assert result["hit"] == 1 and result["immediate"] == 5
    b.iloc[-1, 0] = 1
    assert result == check(b)

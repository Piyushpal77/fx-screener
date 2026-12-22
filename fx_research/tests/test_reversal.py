import numpy as np

from src.reversal import simulate, summarize


def test_delayed_fills_and_exit():
    r = simulate(np.array([0, 0.3, 0.9, 0.4, -0.1, 0, 1]))
    assert r["Confirmation"]["entry"] == 2
    assert r["Early exit"]["exit"] == 3
    assert r["Pullback"]["entry"] is None
    assert r["Next close"]["peak"] == 5
    assert np.isclose(r["Confirmation"]["gross"], 0.1)


def test_miss_and_cost():
    a = simulate(np.array([0, -0.4, -0.3, 0, 1, 1, 1]))
    b = simulate(np.array([0, 0, 0, 0, -0.4, 0.5, 0.7]))
    out = summarize([a, b])["Pullback"]
    assert out["fills"] == 1 and out["gross"] == 0.65
    assert out["stress"] == 0.625

import numpy as np
import pytest

from src import capture as m


def simulate(moves, d=1):
    c = 100 + d * np.array([0, *moves])
    n = len(moves)
    r = {
        "kind": 3,
        "bars": n,
        "price": 100,
        "level": 100 - d,
        "atr": 1,
        "d": d,
        "selected": True,
        "remaining": 1,
    }
    return m.evaluate(r, c, None, 0, n, 0)


@pytest.mark.parametrize("d", [1, -1])
def test_next_close_and_protection_gap(d):
    r = simulate([0, 0.75, 1.25, 0.25, -1, 2], d)
    assert r["Adaptive"][:2] == [1.25, 2]
    assert r["Fixed"][:2] == [0.25, 3]
    assert r["Protect"][:2] == [-1, 4]
    assert r["Trail"] == r["Protect"]
    assert r["Combined"] == r["Adaptive"]
    assert r["Timed"][:2] == [2, 5]
    t = m.summarize([r])["Protect"]
    assert t["giveback"] == 2.25
    assert t["missed"] == 0.75
    assert t["loss"] == 1


def test_fade_and_expiry():
    r = simulate([0, 0.5, 0.25, 0.125, 0.625, 2])
    assert r["Fade"][:2] == [0.625, 4]
    assert r["Fixed"] == r["Timed"]
    assert r["Protect"] == r["Timed"]
    assert m.target({"remaining": 10}) == 2
    assert m.target({"remaining": 0}) == 0.5
    assert m.summarize([])["Trail"]["lift"] is None

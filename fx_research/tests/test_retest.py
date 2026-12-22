import numpy as np
import pytest

from src import retest as r


def signal(d=1):
    return {
        "d": d,
        "kind": 2,
        "atr": 1,
        "price": 100 + d,
        "level": 100,
        "bars": 6,
        "selected": True,
        "x": [0, 0, 1],
    }


@pytest.mark.parametrize("d", [1, -1])
def test_retest_delayed_fill_and_symmetry(d):
    row = signal(d)
    c = 100 + d * np.array([1, 0.1, 0.4, 0.5, 0.6, 0.8, 1.5])
    assert r.timing(row, c[:2], "Retest") == (None, "Await rebound")
    assert r.timing(row, c[:3], "Retest") == (None, "Next close")
    assert r.timing(row, c, "Hybrid") == (3, "Filled")
    assert r.evaluate(row, c, None, 0, 6, 0)["Retest gross"] == 1


def test_invalidation_expiry_and_skip():
    row = signal()
    assert r.timing(row, [101, 99.7, 100, 100.5], "Retest")[1] == "Invalidated"
    assert r.timing(row, [101, 101, 101, 101, 100, 100.5], "Retest")[1] == "Expired"
    assert r.timing(row, [101], "Skip stretched")[1] == "Excluded"
    row["price"] = 100.5
    assert r.timing(row, [100.5, 101], "Hybrid")[0] == 1
    row["x"][2] = 2.6
    assert r.stretched(row)


def test_effects_reconcile():
    rows = [
        r.evaluate(signal(), np.array(x), None, 0, 6, 0)
        for x in (
            [101, 100, 100.5, 101, 101, 102, 103],
            [101, 102, 101, 101, 101, 100, 99],
        )
    ]
    stats = r.summarize(rows)
    assert stats["Retest"]["fills"] == 1
    for v in stats.values():
        assert v["gross"] == pytest.approx(
            stats["Immediate"]["gross"] + v["timing"] + v["avoid"]
        )

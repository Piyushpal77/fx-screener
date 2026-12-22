import numpy as np
import pytest

from src import move_lab as m


@pytest.mark.parametrize("d", [1, -1])
def test_confirmation_next_close_and_cost(d):
    r = {
        "calls": {"M11": {"family": "M11", "d": d, "keep": True}},
        "n": 6,
        "price": 100,
        "atr": 1,
        "symbol": "USDJPY",
        "t": 1704067200,
    }
    r["cost"] = m.cross.cost(r)
    c = 100 + d * np.array([0, -1, -0.75, -0.5, 0.25, 2, 1])
    row = m.evaluate(r, c)[0]
    a = row["Confirm 3"]
    assert a["entry"] == 4
    assert a["gross"] == 0.75 and a["peak"] == 1.75
    assert a["net"] == pytest.approx(0.75 - 0.014 - 100 * 0.03 * 8 / (365 * 24))
    assert row["Screen + confirm"] == a
    with pytest.raises(ValueError):
        m.evaluate(r, c[:-1])


def test_window_and_no_terminal_entry():
    assert m.confirmation([0, -1, -2, -1.5, -1], 3, 6) is None
    assert m.confirmation([0, -1, -2, -1.5, -1], 6, 6) == 5
    assert m.confirmation([0, -1, -2, -3, -2, -1, 0], 6, 6) is None
    assert m.confirmation([0, 0.1, 0.2], 3, 6) is None


def test_screen_uses_only_pre_entry_data():
    r = {
        "n": 6,
        "t": 1704067200,
        "symbol": "EURUSD",
        "price": 1.1,
        "atr": 0.002,
        "regime": "Range",
        "votes": dict.fromkeys(
            [
                "M11",
                "Momentum",
                "Moving average",
                "Mean reversion",
                "M10",
                "Core",
                "M14",
            ],
            1,
        ),
    }
    missing = m.predict(r, None)["calls"]["M11"]
    assert not missing["keep"]
    model = {
        "6": {
            "M11": {"beta": [[1, 2, 0.6]] + [[0, 0, 0]] * len(missing["x"]), "mean": 1}
        }
    }
    a = m.predict(r, model)["calls"]
    assert a["M11"]["keep"]
    assert m.predict({**r, "payoff": -2}, model)["calls"] == a

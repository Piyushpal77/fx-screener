import numpy as np
import pytest

from src import persistence as p


@pytest.mark.parametrize(
    "end,name",
    [
        ([1, 0.8, 1], "Sustained"),
        ([1, 1, 0], "Pullback"),
        ([0, 0, -0.5], "Continuation"),
        ([0, 0, 1], "Mixed"),
    ],
)
def test_outcomes(end, name):
    assert p.label(np.array([0] * 9 + end)) == name


def test_currency_signs_and_abstention():
    r = {"symbol": "EURUSD", "d": -1, "fading": True, "actual": "Sustained"}
    model = p.fit([r] * 20)
    assert p.predict(r, model)["support"] == [20, 20]
    assert not p.predict({**r, "d": 1}, model)["selected"]
    assert p.predict(r, model)["selected"]


def test_checkpoint_ignores_future():
    r = {"price": 100, "atr": 1, "d": -1}
    assert p.checkpoint(r, np.array([100, 99, 100, 100, 95])) == "Pullback"
    assert p.checkpoint(r, np.array([100, 99, 100, 100, 110])) == "Pullback"
    with pytest.raises(ValueError):
        p.label(np.ones(11))

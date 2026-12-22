import pandas as pd

from src import exits as e

plan = {"target": 1, "stop": 1, "timer": 1}


def test_gap_and_ambiguity():
    x = pd.DataFrame(
        [[0, 2, -2, 0.3]],
        columns=e.COLS,
        index=pd.date_range("2026-01-05 04:00", periods=1, tz="UTC"),
    )
    x.attrs.update(symbol="EURUSD", d=1, price=100, scale=1)
    assert e.simulate(x, plan, {})["Bracket"] == ("ambiguous", None)
    h = pd.DataFrame(
        [
            [100, 102, 100, 101],
            [101, 101, 98, 99],
            [99, 100, 99, 100],
            [100, 101, 100, 100.3],
        ],
        columns=e.COLS,
        index=pd.date_range(end=x.index[0], periods=4, freq="h"),
    )
    assert e.simulate(x, plan, {"EURUSD": h})["Bracket"] == ("target", 1)
    x = x.astype(float)
    x.iloc[0, 0] = -1.5
    assert e.simulate(x, plan, {})["Combined"] == ("stop", -1.5)


def test_entry_candle_excluded_and_short():
    idx = pd.date_range("2026-01-05 04:00", periods=7, freq="4h", tz="UTC")
    b = pd.DataFrame(
        [[100, 101, 99, 100], [100, 101, 99, 99], [99, 110, 90, 99]]
        + [[99, 99, 98, 98]] * 4,
        columns=e.COLS,
        index=idx,
    )
    x = e.path(
        {"t": int(idx[0].timestamp()), "symbol": "X", "price": 100, "d": -1, "atr": 1},
        {"X": b},
        int(idx[-1].timestamp()),
    )
    assert len(x) == 4 and e.simulate(x, plan, {})["Bracket"] == ("target", 1)
    assert (
        e.summary([e.simulate(None, plan, {}), e.simulate(x, plan, {})])["Timer"][
            "gross"
        ]
        == 0.5
    )

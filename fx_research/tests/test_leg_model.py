from src import leg_model as m


def peers():
    return {
        "EURGBP": 1,
        "EURAUD": 1,
        "CADEUR": -1,
        "EURJPY": 1,
        "GBPUSD": 1,
        "AUDUSD": 1,
        "USDCAD": -1,
        "USDJPY": -1,
    }


def test_exclude_direct_inverse_and_missing():
    x = peers()
    x.update(EURUSD=-1, USDEUR=1)
    assert m.breadth("EURUSD", x) == 1
    assert m.breadth("USDEUR", x) == -1
    del x["EURGBP"]
    assert m.breadth("EURUSD", x) is None


def test_rotation_and_no_future_input():
    r = {
        "t": 1704067200,
        "symbol": "EURUSD",
        "n": 30,
        "price": 1.1,
        "atr": 0.002,
        "regime": "Exhaustion risk",
        "votes": {
            "Momentum": -1,
            "Moving average": -1,
            "Mean reversion": 1,
            "Donchian": 0,
            "M11": -1,
            "M13 selected": 1,
        },
    }
    model = {"30": [[0] * 5, [0, 0, 0.2] + [0] * (len(m.features(r)) - 3)]}
    x = peers()
    panel = {r["t"]: (x, {k: -v for k, v in x.items()})}
    y = m.forecast(r, model, panel)["votes"]
    assert y["Confirmed currency"] == y["Reversal + rotation"] == 1
    assert y["Confirmed M11"] == 0
    assert m.forecast({**r, "payoff": -10, "move": 2}, model, panel)["votes"] == y
    assert m.forecast(r, model, {r["t"]: (x, x)})["votes"]["Reversal + rotation"] == 0
    assert m.forecast(r, model, {r["t"]: ({}, x)})["votes"]["Confirmed currency"] == 0
    assert (
        m.forecast({**r, "regime": "Range"}, model, panel)["votes"][
            "Exhaustion reversal"
        ]
        == 0
    )

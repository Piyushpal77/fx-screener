import pytest

from src import cross_engine as x


def row(symbol="EURUSD"):
    return {
        "symbol": symbol,
        "t": 1704067200,
        "n": 6,
        "price": 1.1,
        "atr": 0.002,
        "payoff": 1,
        "votes": {k: int(i < 4) for i, k in enumerate(x.FAMILIES)},
    }


def test_cost_conversion_and_skip():
    a = x.prepare(row())
    b = x.prepare({**row("USDJPY"), "price": 110, "atr": 0.2})
    assert a["cost"] == pytest.approx(b["cost"])
    assert x.prepare(row("GBPNZD"))["cost"] > a["cost"]
    assert x.cost({**a, "n": 30}) > a["cost"]
    skip = {**a, "votes": dict.fromkeys(a["votes"], 0)}
    r = x.metrics([skip, a])[x.BLEND]
    assert r["calls"] == 1
    assert r["net"] == pytest.approx((1 - a["cost"]) / 2)
    assert r["stress"] == pytest.approx(0.5 - a["cost"])


def test_selection_and_abstention():
    a = x.prepare(row())

    def score(v):
        return {"calls": 20, "dates": 6, "net": v}

    m = {"Momentum": score(0.2), "Core": score(0.2)}
    tables = {"6": {"EUR": m, "USD": m}}
    assert x.select(a, tables)["choice"] is None
    m["Core"] = score(-1)
    assert x.select(a, tables)["votes"][x.FILTER] == 1
    a["votes"][x.BLEND] = -1
    assert x.select(a, tables)["votes"][x.FILTER] == 0
    m["Momentum"]["dates"] = 5
    assert x.select(a, tables)["choice"] is None


def test_walk_forward_ignores_future_outcomes():
    def block(sign):
        return {
            "rows": [
                {
                    **row(),
                    "t": 1704067200 + i * 86400,
                    "votes": {k: int(k == "Momentum") for k in x.FAMILIES},
                    "payoff": sign,
                }
                for i in range(21)
            ]
        }

    result = x.replay([block(1), block(1), block(-1)])
    assert result["test"]["6"]["USD"][x.CHOOSE]["calls"] == 21
    assert result["test"]["6"]["EUR"][x.CHOOSE]["net"] < 0
    assert not result["test"]["6"]["JPY"]

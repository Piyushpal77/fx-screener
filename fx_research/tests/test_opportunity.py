import json

import numpy as np
import pandas as pd
import pytest

from src import horizon as h
from src import opportunity as o


@pytest.mark.parametrize("n", [12, 30])
def test_no_future_leak(n):
    rng = np.random.default_rng(13)
    z = rng.normal(size=(1500, 8))
    c = 100 + np.cumsum(rng.normal(size=len(z)))
    valid = np.ones(len(z), bool)
    atr = np.ones(len(z))

    def generate(k):
        return (
            h.forecast(z[:k], c[:k], atr[:k], 1200, n, valid[:k], o),
            o.entry_edge(z[:k], c[:k], atr[:k], 1200, n, valid[:k], 1),
        )

    a = generate(1500)
    assert a[0] and a[1] is not None
    assert a == generate(1201)
    if n == 30:
        assert sum(a[0]["weights"]) == pytest.approx(1)


def test_adverse_and_ties():
    paths = np.array([[1, 2, 3], [2, 1, 2]])
    out = o.screen(paths, 1)
    assert not out["selected"] and out["loss"] == 0.5 and out["adverse"] == 0.5
    assert o.screen(-paths, -1) == out


def test_exclusion_preserves_counterfactual_and_untriggered():
    r = {
        "baseline": 1,
        "direction": 1,
        "selected": False,
        "path_pass": True,
        "method": "Reclaim",
        "momentum": 1,
    }
    c = np.arange(13, dtype=float)
    q = o.evaluate(r, c, [1], 0, 12, 0.2)
    assert q["gross"] == q["path_policy"] == q["rejected_gross"] == 11
    assert q["lift"] == -11 and q["policy"] == q["confirmed"] == 0


def test_forward_settlement(tmp_path, monkeypatch):
    monkeypatch.setattr(o, "HOME", tmp_path)
    idx = pd.date_range("2026-01-05 04:00", periods=38, freq="4h", tz="UTC")
    idx = idx[(idx.day_of_week < 5) & ~((idx.day_of_week == 0) & (idx.hour == 0))]
    idx = idx.append(pd.date_range("2026-01-12 04:00", periods=3, freq="4h", tz="UTC"))
    b = pd.DataFrame({"Close": 100.0 + np.arange(len(idx))}, index=idx)
    r = {
        "baseline": -1,
        "direction": 1,
        "selected": True,
        "path_pass": False,
        "momentum": 1,
        "price": 100,
        "atr": 1,
        "symbol": "EURUSD",
        "bars": 30,
        "core": 0,
    }
    f = tmp_path / (o.ENGINE + "-test.json")
    batch = {"cutoff": int(idx[0].timestamp()), "origin": "snapshot", "rows": [r]}

    def check(bars):
        h.atomic(f, batch)
        h.settle({"EURUSD": bars}, o)
        return json.loads((tmp_path / "forward.json").read_text())["30"]

    assert not check(b)
    batch["origin"] = "prospective"
    assert not check(b.drop(idx[1]))
    q = check(b)
    assert q["shared_new"] == 1 and q["shared_old"] == 0 and q["policy"] == 29
    b.iloc[30, 0] = 1
    assert check(b) == q

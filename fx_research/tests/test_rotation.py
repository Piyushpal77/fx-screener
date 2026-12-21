import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src import rotation as r


def test_matched_peers_and_no_self_influence():
    m = pd.DataFrame(1.0, index=range(6), columns=r.PAIRED)
    m.loc[2, "EURGBP"] = np.nan
    before = r.basket(m, "EUR", "EURUSD")
    m["EURUSD"] = 1000
    pd.testing.assert_frame_equal(before, r.basket(m, "EUR", "EURUSD"))
    assert before.legs.iloc[-1] == 5
    m.loc[5, "EURJPY"] = np.nan
    assert r.basket(m, "EUR", "EURUSD").iloc[-1].isna().all()


def test_regime_and_rotation_are_causal():
    idx = pd.date_range("2026-01-01", periods=100, freq="4h", tz="UTC")
    c = 100 + np.sin(np.arange(100))
    b = pd.DataFrame({"Close": c, "High": c + 0.5, "Low": c - 0.5}, index=idx)
    atr = pd.Series(1.0, index=idx)
    m = pd.DataFrame(0.0, index=idx, columns=r.PAIRED)
    for p in m:
        if "EUR" in p:
            m.loc[idx[75] :, p] = 1
    x = r.detect("EURUSD", b, atr, m)
    assert x.direction.abs().sum() == 1
    assert x.loc[idx[75], "phase"] == "Reversal"
    b.loc[idx[85] :, "Close"] = 150
    m.loc[idx[85] :] = 0
    y = r.detect("EURUSD", b, atr, m)
    pd.testing.assert_frame_equal(x.loc[: idx[84]], y.loc[: idx[84]])
    assert y.loc[idx[85], "regime"] == "Breakout"


@pytest.mark.parametrize(
    "path,label",
    [
        ([0, 0.6, -1], "success"),
        ([0, -0.6, 1], "false_start"),
        ([0, 0, 0.1], "unresolved"),
    ],
)
def test_first_close_and_short_symmetry(path, label):
    for d in (1, -1):
        row = {
            "direction": d,
            "momentum": d,
            "phase": "Acceleration",
            "regime": "Range",
            "upper": 101,
            "lower": 99,
        }
        result = r.evaluate(row, 100 + d * np.array(path), [1], 0, 2, 0)
        assert result[label] == 1
        assert sum(result[k] for k in ["success", "false_start", "unresolved"]) == 1


def test_forward_snapshot_and_gaps(tmp_path):
    v = SimpleNamespace(HOME=tmp_path, ENGINE=r.ENGINE, evaluate=r.evaluate)
    idx = pd.date_range("2026-01-05 04:00", periods=7, freq="4h", tz="UTC")
    bars = pd.DataFrame({"Close": 100.0 + np.arange(7)}, index=idx)
    row = {
        "symbol": "EURUSD",
        "bars": 6,
        "price": 100,
        "core": 0,
        "atr": 1,
        "direction": 1,
        "momentum": -1,
        "phase": "Reversal",
        "regime": "Range",
        "upper": 102,
        "lower": 98,
    }

    def check(b, origin):
        r.atomic(
            tmp_path / (r.ENGINE + "-example.json"),
            {"origin": origin, "cutoff": int(idx[0].timestamp()), "rows": [row]},
        )
        r.horizon.settle({"EURUSD": b}, v)
        return json.loads((tmp_path / "forward.json").read_text())["6"]

    assert not check(bars, "snapshot")
    assert not check(bars.drop(idx[2]), "prospective")
    a = check(bars, "prospective")
    assert a["onset"] == a["Reversal_hit"] == a["success"] == 1

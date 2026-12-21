import sqlite3

import numpy as np
import pandas as pd
import pytest

from src import advanced as a
from src import experiments as exp
from src import feed, ledger, rules


@pytest.fixture(scope="module")
def inputs():
    idx = pd.date_range("2025-01-01", periods=900, freq="4h", tz="UTC")
    rng = np.random.default_rng(331)
    bars = {}
    for s in feed.PAIRS:
        x = 1 + np.cumsum(rng.normal(0, 0.001, len(idx)))
        bars[s] = pd.DataFrame(
            {"Open": x, "High": x + 0.001, "Low": x - 0.001, "Close": x}, index=idx
        )
    strength = rules.scores(bars)
    signals = {
        s: rules.signals(s, bars[s], strength) for s in ("EURUSD", "USDJPY", "EURJPY")
    }
    return bars, signals, idx[840]


def db_for(tmp_path, inputs, delay=100):
    _bars, signals, t = inputs
    db = ledger.connect(tmp_path)
    cutoff = int(t.timestamp())
    log = {s + ".H4": {"checked": cutoff + 60, "file": s} for s in signals}
    ledger.capture(db, "H4", cutoff, cutoff + delay, log, signals)
    return db, cutoff


def macro(db, cutoff):
    db.execute(
        "create table macro(series text,period text,value real,received integer)"
    )
    period = pd.Timestamp(cutoff, unit="s", tz="UTC").strftime("%Y-%m-%d")
    for k, v in [("DFF", 4), ("DGS10", 5), ("UNRATE", 4.5), ("CPIAUCSL", 300)]:
        db.execute("insert into macro values(?,?,?,?)", (k, period, v, cutoff - 120))
    db.execute("insert into macro values(?,?,?,?)", ("DGS10", period, 1, cutoff + 1))
    db.commit()


def run(db, inputs, cutoff):
    exp.record(db, "H4", *inputs[:2], cutoff, clock=lambda: cutoff + 150)
    return exp.report(db, "H4", cutoff)


def test_macro_independence_and_paired_outcomes(inputs, tmp_path):
    left, t = db_for(tmp_path / "a", inputs)
    right, _ = db_for(tmp_path / "b", inputs)
    macro(right, t)
    before = run(left, inputs, t)
    after = run(right, inputs, t)
    assert before["core"] == after["core"]
    assert all(r["data"] is None for r in before["macro"].values())
    assert after["macro"]["EURJPY"]["reason"] == "USD pairs only"
    call = after["macro"]["EURUSD"]["data"]
    assert call["inputs"]["DGS10"]["value"] == 5
    assert call["score"] < after["core"]["EURUSD"]["data"]["score"]
    assert (
        after["macro"]["USDJPY"]["data"]["score"]
        > after["core"]["USDJPY"]["data"]["score"]
    )
    assert run(right, inputs, t) == after
    assert right.execute("select count(*) from experiments").fetchone()[0] == 6
    ledger.settle(right, "H4", inputs[0], t + 14400)
    results = exp.report(right, "H4", t)["metrics"]
    assert {r["name"]: r["n"] for r in results} == {
        "Core": 3,
        "Macro": 2,
        "Matched core": 2,
        "Matched macro": 2,
    }
    assert all(not r["n"] for r in exp.report(right, "H4", t, "Unknown")["metrics"])


def test_no_macro_replay_or_backdating(inputs, tmp_path):
    db, t = db_for(tmp_path, inputs, 2000)
    macro(db, t)
    view = run(db, inputs, t)
    assert view["core"]["EURUSD"]["origin"] == "reconstructed"
    assert not view["macro"]["EURUSD"]["data"]
    ledger.settle(db, "H4", inputs[0], t + 14400)
    assert not exp.report(db, "H4", t)["metrics"]


def test_input_freshness(tmp_path, inputs):
    db, t = db_for(tmp_path, inputs)
    macro(db, t)
    assert not a.macro_inputs(db, t - 121)[0]
    assert not a.macro_inputs(db, t + 86400 * 10)[0]
    assert a.macro_inputs(db, t)[0]["DGS10"]["value"] == 5
    assert a.macro_inputs(db, t + 1)[0]["DGS10"]["value"] == 1


def test_price_causality_and_missing_peer(inputs):
    bars, signals, t = inputs
    s = "EURUSD"
    x = a.features(s, bars, signals[s])
    early = {k: v.loc[:t] for k, v in bars.items()}
    y = a.features(s, early, signals[s].loc[:t])
    assert a.predict("H4", x, bars[s], t) == a.predict("H4", y, early[s], t)
    assert a.analogs("H4", x, bars[s], t, 1)["samples"] >= 12
    del early["EURJPY"]
    assert a.features(s, early, signals[s]).empty


def test_ties_excluded_from_reference_wins(inputs):
    bars, signals, t = inputs
    s = "EURUSD"
    x = a.features(s, bars, signals[s])
    b = bars[s].copy()
    b["High"] = 4
    b["Low"] = 0.1
    result = a.analogs("H4", x, b, t, 1)
    for r in result["brackets"].values():
        assert r["ambiguous"] == result["samples"] and r["target"] == r["stop"] == 0


def test_selection_methods():
    rows = {
        str(i): {
            "direction": 1,
            "strength": i / 11,
            "readiness": 0.8,
            "exhaustion": 0.2,
        }
        for i in range(12)
    }
    a.rank(rows)
    assert [
        sum(k in r["groups"] for r in rows.values())
        for k in ["Top 3", "Top 5", "Top 10", "Threshold", "Hybrid"]
    ] == [3, 5, 10, 8, 5]
    assert rows["0"]["groups"] == []


def test_macro_failure_after_core_commit(inputs, tmp_path, monkeypatch):
    db, t = db_for(tmp_path, inputs)

    def broken(*args):
        raise sqlite3.OperationalError("broken source")

    monkeypatch.setattr(exp, "macro_inputs", broken)
    view = run(db, inputs, t)
    assert view["core"]["EURUSD"]["data"]
    assert view["macro"]["EURUSD"]["reason"] == "Invalid release data"


def test_startup_cannot_claim_existing_forecast(inputs, tmp_path):
    db, t = db_for(tmp_path, inputs)
    macro(db, t)
    exp.record(db, "H4", *inputs[:2], t, preview=True, clock=lambda: t + 300)
    view = run(db, inputs, t)
    assert view["core"]["EURUSD"]["origin"] == "snapshot"
    assert not view["macro"]["EURUSD"]["data"]
    assert (
        db.execute("select distinct kind from forecasts").fetchone()[0] == "prospective"
    )
    ledger.settle(db, "H4", inputs[0], t + 14400)
    assert not exp.report(db, "H4", t)["metrics"]


def test_milestone_counts_and_holdout(inputs, monkeypatch):
    bars, signals, t = inputs
    s = "EURUSD"
    x = a.features(s, bars, signals[s])
    boundary = bars[s].index[755]
    monkeypatch.setattr(a, "HOLDOUT", boundary)
    before = a.analogs("H4", x, bars[s], t, 1)
    altered = bars[s].copy()
    altered.loc[boundary:, "High"] = 5
    assert a.analogs("H4", x, altered, t, 1) == before
    hits = [before["milestones"][str(n)]["hits"] for n in (0.25, 0.5, 1, 1.5, 2)]
    assert hits == sorted(hits, reverse=True)
    assert all(
        sum(r.values()) == before["samples"] for r in before["brackets"].values()
    )

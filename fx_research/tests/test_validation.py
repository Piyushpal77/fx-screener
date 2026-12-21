import json
import sqlite3
from copy import deepcopy

import pandas as pd
import pytest

from src import validation as v
from src.simulation import Bar, Forecast, Tape


def test_registration_and_holdout_reuse(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "HOME", tmp_path)
    lock = {"sources": v.sources(), "plans": {"EURUSD.H4": {"Immediate": [0, 2]}}}
    lock["key"] = v.fingerprint(lock)
    v.verify(lock)
    changed = deepcopy(lock)
    changed["plans"]["EURUSD.H4"]["Immediate"][1] = 3
    with pytest.raises(ValueError, match="changed"):
        v.verify(changed)
    v.atomic(tmp_path / "opened.json", {"key": "another"})
    with pytest.raises(ValueError, match="consumed"):
        v.open_holdout(None, lock)
    with pytest.raises(ValueError, match="reserved"):
        v.freeze(None)
    v.atomic(tmp_path / "opened.json", {"key": lock["key"]})
    v.atomic(tmp_path / "independent.json", {"key": lock["key"]})
    v.open_holdout(None, lock)


def test_matched_paths_and_exclusions():
    tape = Tape([Bar(3600, 100, 101, 99, 100), Bar(7200, 100, 102.1, 99.9, 102)])
    a = Forecast(20, 1, 100, 1, 98, 102, 1)
    rows = v.frame_of(
        v.replay(
            tape,
            [(a, "Trend", [1, -1, 0, None, 1, 1, 1, 1])],
            {"Immediate": [0, 2]},
            "EURUSD",
            "H4",
            "Holdout",
        )
    )
    summary = v.describe(rows, v.NAMES[1])
    assert summary["primary"]["edge"] == 3
    assert summary["comparison"][0]["edge"] == 0
    assert (
        summary["comparison"][2]["matched"] == summary["comparison"][3]["matched"] == 0
    )
    assert summary["primary"]["low"] is None
    assert not v.decision({"Holdout": summary}, 1)["accepted"]


def test_grouping_repeated_forecasts_does_not_multiply_evidence():
    one = pd.Series(
        [1.0, -1.0, 1.0, -1.0, 1.0, -1.0], index=[v.WEEK * i for i in range(6)]
    )
    base = v.cluster(one)
    repeated = v.cluster(pd.concat([one] * 50))
    assert repeated["weeks"] == base["weeks"] == 6
    assert repeated["effective"] <= base["effective"] + 1
    assert repeated["low"] < 0 < repeated["high"]


def test_primary_uses_only_development_and_walks():
    df = pd.DataFrame(
        [
            {
                **dict.fromkeys(v.NAMES, 0.0),
                "gross": 1.0,
                "phase": p,
                "Momentum": 0.2,
                "Donchian": 100 if p == "Holdout" else None,
            }
            for p in v.PHASES
        ]
    )
    assert v.primary(df)[0] == "Momentum"
    df.loc[df.phase == "Walk 2", "Momentum"] = -1
    assert v.primary(df)[0] != "Momentum"


def test_monitor_only_scores_timely_post_freeze_current_version(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "ROOT", tmp_path)
    monkeypatch.setattr(v, "HOME", tmp_path)
    monkeypatch.setattr(v, "LAB", tmp_path)
    db = sqlite3.connect(tmp_path / "ledger.sqlite")
    db.executescript(
        "create table forecasts(id,symbol,frame,cutoff,payload,kind,version);create table experiments(forecast,engine,issued,payload,origin);"
    )
    x = json.dumps(
        {
            "direction": 1,
            "close": 100,
            "atr": 1,
            "lower": 98,
            "upper": 102,
            "regime": "Trend",
        }
    )
    for i, (cut, issue, origin, engine) in enumerate(
        [
            (100, 110, "prospective", v.CORE),
            (200, 210, "snapshot", v.CORE),
            (210, 220, "reconstructed", v.CORE),
            (220, 240, "prospective", "other"),
            (230, 1500, "prospective", v.CORE),
            (250, 260, "prospective", v.CORE),
        ]
    ):
        db.execute(
            "insert into forecasts values(?,'EURUSD','H4',?,?,'prospective',?)",
            (i, cut, json.dumps({"Momentum": -1}), v.VERSION),
        )
        db.execute(
            "insert into experiments values(?,?,?,?,?)", (i, engine, issue, x, origin)
        )
    db.commit()
    lock = {
        "sources": v.sources(),
        "plans": {"EURUSD.H4": {"Immediate": [0, 2]}},
        "frozen": 100,
    }
    lock["key"] = v.fingerprint(lock)
    assert [a[0] for a in v.future(db, lock)] == [5]
    db.close()
    v.atomic(
        tmp_path / "prices.json", {"EURUSD.60": {"file": "fixture", "first": 3600}}
    )
    v.atomic(
        tmp_path / "independent.json",
        {
            "key": lock["key"],
            "rows": [
                {
                    "frame": "H4",
                    "basket": "USD pairs",
                    "strategy": "Immediate",
                    "stages": {},
                    "primary": "Momentum",
                    "required": 100,
                }
            ],
        },
    )
    monkeypatch.setattr(
        v,
        "read",
        lambda *_: pd.DataFrame(
            [[100, 101, 99, 100], [100, 102.5, 99.9, 102]],
            index=pd.to_datetime([3600, 7200], unit="s", utc=True),
        ),
    )
    original = v.hash_file(tmp_path / "independent.json")
    for _ in range(2):
        v.monitor(None, lock)
        report = v.read_json(tmp_path / "latest.json")
        assert report["eligible"] == 1
        assert report["rows"][0]["stages"]["Prospective"]["primary"]["edge"] == 3
        assert v.hash_file(tmp_path / "independent.json") == original


def test_gross_success_cannot_pass_cost_gate():
    row = {
        "mean": 0.2,
        "sensitivity": [0.1, 0.3],
        "regimes": {k: {"n": 30, "mean": 0.2} for k in "abc"},
        "primary": {"weeks": 30, "effective": 500, "low": 0.2},
    }
    verdict = v.decision(dict.fromkeys(v.PHASES, row), 400)
    assert not verdict["accepted"]
    assert verdict["checks"]["Net expectancy"].startswith("Blocked")
    assert verdict["checks"]["Prospective confirmation"] == "Pass"

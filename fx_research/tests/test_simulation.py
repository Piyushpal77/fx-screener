"""Milestone 6 regressions. All price paths here are isolated test fixtures."""

import json
import sqlite3

import pandas as pd
import pytest

from src import lab, lab_report
from src.advanced import CORE, MACRO
from src.feed import atomic
from src.rules import HOLDOUT, VERSION
from src.simulation import (
    COLUMNS,
    VARIANTS,
    Bar,
    Fill,
    Forecast,
    Tape,
    entries,
    simulate,
    simulate_set,
)


def call(t=0, d=1, key=1):
    return Forecast(t, d, 100, 1, 98, 102, key)


def tape(*rows):
    return Tape([Bar((n + 1) * 3600, *x) for n, x in enumerate(rows)])


QUIET = (100, 100.1, 99.9, 100)


def test_windows_no_backdating():
    x = tape(*([QUIET] * 8), (100, 101, 99.4, 100), *([QUIET] * 90))
    e = list(entries(x, call(), "H4"))
    assert len(e) == 31
    assert e[0] == Fill(1, 100, 0)
    assert e[4] == "Expired"
    assert e[5] == e[6] == Fill(8, 99.5, -1)
    assert e[7:10] == ["Expired"] * 3
    assert list(entries(x, call(), "D1"))[4].index == 8
    assert next(iter(entries(tape(QUIET), call(), "H4"))) == "Waiting"
    assert next(iter(entries(x, call(3600 + 3), "H4"))).index == 2


def test_independent_targets_and_gap_fill():
    x = tape(QUIET, (100, 101.1, 99.5, 100.9), (98, 98.2, 97, 98))
    fill = Fill(1, 100, 0)
    assert simulate(x, call(), fill, 1).result == 1
    assert simulate(x, call(), fill, 2).result == -2
    assert simulate(x, call(), fill, 2).state == "Stop"


def test_stop_does_not_move_back_in_time():
    x = tape(
        QUIET,
        (100, 100.5, 99.3, 100.2),
        (100.2, 101.2, 99.8, 101.1),
        (101.1, 101.3, 99.9, 100.1),
    )
    r = simulate(x, call(), Fill(1, 100, 0), 2, "Breakeven")
    assert r.state == "Stop" and r.result == 0 and r.end == 14400
    assert (
        simulate(Tape(x.bars[:3]), call(), Fill(1, 100, 0), 2, "Breakeven").state
        == "Open"
    )
    assert simulate(x, call(), Fill(1, 100, 0), 2, "Trailing").result == pytest.approx(
        0.2
    )


def test_ambiguous_uses_only_complete_consistent_finer_bars():
    base = Bar(3600, 100, 102, 98, 100)
    parts = [
        Bar(900, 100, 102, 100, 101),
        Bar(1800, 101, 101, 98, 99),
        Bar(2700, 99, 100, 99, 100),
        Bar(3600, *QUIET),
    ]
    for pieces in [[], parts[:-1], [*parts[:-1], Bar(3600, 100, 103, 98, 100)]]:
        assert (
            simulate(Tape([base], pieces), call(), Fill(0, 100, 0), 2).state
            == "Unresolved"
        )
    r = simulate(Tape([base], parts), call(), Fill(0, 100, 0), 2)
    assert (r.state, r.resolution, r.end) == ("Target", 15, 900)
    assert simulate(Tape([base], parts), call(d=-1), Fill(0, 100, 0), 2).state == "Stop"


def test_pre_entry_high_cannot_force_target():
    x = tape(QUIET, (100, 102, 99.4, 100))
    fill = list(entries(x, call(), "H4"))[4]
    assert simulate(x, call(), fill, 2).state == "Unresolved"


def test_unrestricted_and_single_include_opposing_trades():
    x = tape(*[QUIET] * 28)
    rows = pd.DataFrame(
        simulate_set(x, [call(), call(3600, -1, 2)], "H4"), columns=COLUMNS
    )
    assert len(rows) == 496
    immediate = rows[rows.variant == 0]
    assert (immediate[immediate.policy == "All"].state == "Open").all()
    assert (
        immediate[(immediate.policy == "Single") & (immediate.forecast == 2)].state
        == "Blocked"
    ).all()
    assert len(rows[rows.policy == "Single"]) == 248


def test_single_uses_trigger_order():
    x = tape(
        QUIET,
        (100, 100.5, 99.8, 100.4),
        (100.4, 100.6, 99.8, 100),
        (100, 100.2, 99.4, 100),
    )
    # Next forecast goes short and pulls back before the earlier long's pullback.
    later = Forecast(3600, -1, 99.8, 1, 98, 102, 2)
    early = call()
    rows = pd.DataFrame(simulate_set(x, [later, early], "H4"), columns=COLUMNS)
    group = rows[(rows.policy == "Single") & (rows.variant == 4) & (rows.target == 2)]
    assert len(group) == 2
    assert dict(zip(group.forecast, group.state, strict=True)) == {
        1: "Blocked",
        2: "Open",
    }


def test_no_automatic_expiry_and_gap_abstention():
    x = tape(*[QUIET] * 500)
    f = Fill(1, 100, 0)
    assert simulate(x, call(), f, 2).state == "Open"
    assert simulate(x, call(), f, 2, "Timed").state == "Timed"
    x.gaps.add(2)
    assert simulate(x, call(), f, 2).state == "Gap"
    assert list(entries(x, call(), "H4"))[1] == "Missing"


def test_momentum_requires_completed_confirmation():
    x = tape(
        QUIET,
        (100, 100.3, 99.5, 100.1),
        (100.2, 102.8, 100, 102.5),
        (102.6, 103, 102, 102.9),
    )
    rows = list(entries(x, call(), "H4"))
    assert rows[13].index == 2
    assert rows[28].index == 3
    assert rows[25].price == 102
    assert VARIANTS[13].startswith("Pullback · Momentum")


def test_shortlist_requires_all_earlier_partitions():
    assert not lab.shortlist([{(1, 2): 1}] * 2)
    assert lab.shortlist([{(1, 2): 1, (2, 2): 0.3}, {(1, 2): 0.1}, {(1, 2): 0.4}]) == [
        (1, 2)
    ]
    assert max(lab.utc(v[1]) for v in lab.FOLDS.values()) == HOLDOUT.timestamp()


def test_real_report_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(lab_report, "LAB", tmp_path)
    x = tape(QUIET, (100, 103, 98, 100))
    db = lab.background()
    lab.write(db, tmp_path / "trial.parquet", x, [call()], "H4", [(0, 2.0)])
    db.close()
    atomic(
        tmp_path / "historical.json",
        {
            "files": [
                {
                    "symbol": "EURUSD",
                    "frame": "H4",
                    "phase": "Exit test",
                    "file": "trial.parquet",
                    "asof": 7200,
                    "shortlist": [[0, 2]],
                }
            ]
        },
    )
    view = lab_report.report("EURUSD", "H4", "Exit test", "All", 2.0, 0, "ATR")
    assert len(view["summary"]) == 37
    immediate = next(
        a for a in view["summary"] if a["variant"] == 0 and a["style"] == "ATR"
    )
    assert immediate["uncertain"] == 1 and immediate["closed"] == 0
    assert immediate["worst_case"] == -1 and immediate["best_case"] == 2


def test_prospects_never_import_snapshot_or_reconstruction():
    db = sqlite3.connect(":memory:")
    db.executescript(
        "create table forecasts(id,symbol,frame,version,kind);create table experiments(forecast,engine,issued,origin,payload);"
    )
    for k, origin in enumerate(["snapshot", "reconstructed", "prospective"]):
        db.execute(
            "insert into forecasts values(?,?,?,?,?)",
            (k, "EURUSD", "H4", VERSION, "prospective"),
        )
        db.execute(
            "insert into experiments values(?,?,?,?,?)",
            (
                k,
                CORE,
                100,
                origin,
                '{"direction":1,"close":100,"atr":1,"lower":99,"upper":102}',
            ),
        )
    assert [x.key for x in lab.prospects(db, "EURUSD", "H4", CORE)] == [2]
    assert not lab.prospects(db, "EURUSD", "H4", MACRO)


def test_weekend_pause_and_missing_midweek_hour():
    hourly = pd.DataFrame(
        [QUIET] * 3,
        index=pd.to_datetime(
            ["2025-01-03 22:00", "2025-01-06 01:00", "2025-01-06 03:00"], utc=True
        ),
    )
    replay = lab.tape_for(hourly, None, lab.utc("2025-01-07"))
    assert replay.gaps == {2}
    assert len(lab.tape_for(hourly, None, lab.utc("2025-01-06 03:00")).bars) == 2


def test_live_replay_preserves_opposite_engine_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "ROOT", tmp_path)
    monkeypatch.setattr(lab, "LAB", tmp_path)
    monkeypatch.setattr(lab_report, "LAB", tmp_path)
    monkeypatch.setattr(lab, "prices", dict)
    hourly = pd.DataFrame(
        [QUIET, (100, 102.1, 99.9, 102)],
        index=pd.to_datetime([3600, 7200], unit="s", utc=True),
    )
    monkeypatch.setattr(lab, "input_frames", lambda *_: (hourly, None))
    db = sqlite3.connect(tmp_path / "ledger.sqlite")
    db.executescript(
        "create table forecasts(id,symbol,frame,version,kind);"
        "create table experiments(forecast,engine,issued,origin,payload);"
    )
    db.execute(
        "insert into forecasts values(7,'EURUSD','H4',?,'prospective')", (VERSION,)
    )
    for engine, side in [(CORE, 1), (MACRO, -1)]:
        db.execute(
            "insert into experiments values(7,?,300,'prospective',?)",
            (
                engine,
                json.dumps(
                    {
                        "direction": side,
                        "close": 100,
                        "atr": 1,
                        "lower": 99,
                        "upper": 102,
                    }
                ),
            ),
        )
    db.commit()
    db.close()
    lab.live()
    for phase, expected in [("Live core", 2), ("Live macro", -1)]:
        result = lab_report.report("EURUSD", "H4", phase, "All", 2, 0, "ATR")
        assert len(result["trades"]) == 1
        assert result["trades"][0]["gross"] == expected

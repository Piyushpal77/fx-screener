import pandas as pd

from src import command_centre as m


def test_calendar_removes_extra_rows_without_filling_missing():
    idx = pd.to_datetime(
        [
            "2026-12-18 20:00",
            "2026-12-19 00:00",
            "2026-12-21 04:00",
            "2026-12-21 12:00",
        ],
        utc=True,
    )
    f = pd.DataFrame({"Close": [1, 2, 3, 4]}, index=idx)
    assert m.normalize({"EURUSD": f}, int(idx[-1].timestamp()))[
        "EURUSD"
    ].Close.tolist() == [1, 3, 4]
    assert len(f) == 4


def test_recovery_is_separate_and_never_overwrites_original(monkeypatch):
    t = 1797926400
    idx = pd.to_datetime(m.grid("H4", t - 15 * 86400, t), unit="s", utc=True)
    f = pd.DataFrame({"Close": 1.0}, index=idx)
    extra = pd.Timestamp("2026-12-19 00:00", tz="UTC")
    f.loc[extra] = 1.0
    f = f.sort_index()
    batch = {"cutoff": t, "issued": t + 1, "rows": [{"symbol": "EURUSD", "n": 6}]}
    monkeypatch.setattr(m, "scores", lambda bars: None)
    monkeypatch.setattr(m, "signals", lambda *args: None)
    monkeypatch.setattr(
        m.move_lab.lab,
        "predictions",
        lambda *args: [{"symbol": "EURUSD", "n": n} for n in (6, 12, 30)],
    )
    monkeypatch.setattr(m.move_lab.cross, "cost", lambda r: 0.1)
    monkeypatch.setattr(m.base, "signals", lambda r: {})
    recovered = m.restore(batch, {"EURUSD": f})
    assert [r["n"] for r in recovered] == [12, 30]
    assert all(r["reconstructed"] for r in recovered)
    assert not m.restore(batch, {"EURUSD": f.drop(idx[-2])})
    assert not m.combine({"batch": batch}, {"cutoff": t, "issued": t - 1})["restored"]
    assert len(batch["rows"]) == 1


def test_coverage_distinguishes_calendar_issues_and_source():
    t = 1797926400
    dates = m.grid("H4", t - 15 * 86400, t)[-21:]
    extra = int(pd.Timestamp("2026-12-19", tz="UTC").timestamp())
    stamps = sorted([*dates[:-1], dates[-2], extra, t + 14400, dates[0] - 14400])
    frame = pd.DataFrame(
        {"Close": 1.0}, index=pd.to_datetime(stamps, unit="s", utc=True)
    )
    original = {"symbol": "EURUSD", "n": 6}
    batch = {"cutoff": t, "rows": [original]}
    row, absent = m.coverage(
        batch,
        ["EURUSD", "USDJPY"],
        {"EURUSD": frame},
        [original, {"symbol": "EURUSD", "n": 12}],
    )
    assert row["states"] == ["Original", "Recovered", "Unavailable"]
    assert row["extra"] == [extra]
    assert row["missing"] == [t]
    assert row["duplicates"] == [dates[-2]]
    assert not absent["archive"] and absent["states"] == ["Unavailable"] * 3
    assert len(frame) == len(stamps)


def test_coverage_matches_batch_and_excludes_other_issuances():
    data = {"batch": {"cutoff": 100, "issued": 110}}
    extra = {
        "cutoff": 100,
        "issued": 110,
        "coverage": [{"symbol": "EURUSD"}],
        "rows": [],
        "dates": [],
    }
    assert m.combine(data, extra)["coverage"] == extra["coverage"]
    for field in ("issued", "cutoff"):
        assert m.combine(data, {**extra, field: 90})["coverage"] is None


def test_clean_calendar_does_not_imply_forecast():
    t = 1797926400
    dates = m.grid("H4", t - 15 * 86400, t)
    frame = pd.DataFrame(
        {"Close": 1.0}, index=pd.to_datetime(dates, unit="s", utc=True)
    )
    (row,) = m.coverage({"cutoff": t, "rows": []}, ["EURUSD"], {"EURUSD": frame}, [])
    assert row["archive"] and not any(
        row[k] for k in ("missing", "extra", "duplicates")
    )
    assert row["states"] == ["Unavailable"] * 3

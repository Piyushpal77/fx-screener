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

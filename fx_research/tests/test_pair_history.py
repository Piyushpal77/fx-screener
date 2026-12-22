import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from src import api
from src import pair_history as history


def test_results_use_settled_denominators_and_limit_display_only():
    result = {"M11": {"gross": 1, "net": 0.5, "stress": 0}}
    rows = [(i, {}, {"M11": None}, "Settled") for i in range(19)]
    rows.append((19, {}, result, "Settled"))
    sample = history.summarize(rows, 6)
    assert sample["settled"] == 20
    assert [r["t"] for r in sample["recent"]] == list(range(19, 7, -1))
    stats = sample["stats"]["M11"]
    assert stats["accuracy"] == stats["wins"] == 1
    assert stats["net"] == 0.025
    assert stats["stress"] == 0


def test_prospective_filters_and_maturity():
    db = sqlite3.connect(":memory:")
    db.executescript(
        "CREATE TABLE batches(t,payload); CREATE TABLE settled(t,s,n,payload);"
    )
    start = 1797926400
    dates = history.grid("H4", start, start + 14 * 86400)
    for i, t in enumerate(dates[:11]):
        row = {
            "symbol": "EURUSD",
            "n": 6,
            "directions": {"M11": 0},
            "reconstructed": i == 3,
        }
        batch = {
            "cutoff": t,
            "issued": t + (901 if i == 2 else 1),
            "origin": "snapshot" if i == 1 else "prospective",
            "rows": [row],
        }
        db.execute("insert into batches values (?,?)", (t, json.dumps(batch)))
        db.execute(
            "insert into settled values (?,?,?,?)", (t, "EURUSD", 6, '{"M11":null}')
        )
    db.execute("delete from settled where t=?", (dates[5],))
    result = history.prospective(db, "EURUSD", 6, dates[0], dates[11])
    assert (result["settled"], result["pending"], result["gaps"]) == (1, 5, 1)
    assert result["stats"]["M11"]["wins"] is None
    assert result["recent"][-1]["t"] == dates[4]
    assert not history.prospective(db, "EURUSD", 12, start, dates[11])["recent"]
    assert not history.prospective(db, "GBPUSD", 6, start, dates[11])["recent"]
    db.close()


def test_replay_rejects_metric_drift():
    rows = [(1, 6, {"M11": None})]
    expected = history.audit.report(rows)
    history.reconcile(rows, expected)
    expected["6"]["M11"]["net"] = 0.1
    with pytest.raises(ValueError, match="Replay mismatch"):
        history.reconcile(rows, expected)


def test_api_rejects_unknown_pair_or_horizon(monkeypatch):
    monkeypatch.setattr(
        api, "cached", lambda *_: {"batch": {"cutoff": 1}, "pairs": ["EURUSD"]}
    )
    client = TestClient(api.app)
    for path in ["USDXXX/6", "EURUSD/7"]:
        assert client.get("/api/command/" + path).status_code == 404

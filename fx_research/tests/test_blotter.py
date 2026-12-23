import csv
import io
import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from src import api, blotter, consolidation, forecast_monitor, regime_lab, validation


def _sample_row(symbol="EURUSD", n=6, m11=1, delay=0, reconstructed=False):
    row = {
        "symbol": symbol,
        "n": n,
        "price": 1.1,
        "atr": 0.01,
        "cost": 0.02,
        "regime": "Exhaustion risk" if delay else "Trend",
        "votes": {
            "M11": m11,
            "M13 selected": m11,
            "Mean reversion": delay,
            "Momentum": m11,
        },
        "calls": {
            "M11": {"peak": 0.9, "win": 0.56, "net": 0.05},
        },
    }
    row["directions"] = consolidation.signals(row)
    if reconstructed:
        row["reconstructed"] = True
        row["calls"] = {}
    return row


def test_active_lifecycle_filters_and_states(tmp_path, monkeypatch):
    monkeypatch.setattr(consolidation, "HOME", tmp_path)
    t0 = 1797926400
    dates = consolidation.grid("H4", t0, t0 + 14 * 86400)
    db = sqlite3.connect(tmp_path / "audit.sqlite")
    db.executescript(
        "CREATE TABLE batches(t INTEGER PRIMARY KEY,payload TEXT);"
        "CREATE TABLE settled(t INTEGER,s TEXT,n INTEGER,payload TEXT,PRIMARY KEY(t,s,n));"
    )
    # 1. Pre-registration batch (excluded)
    db.execute(
        "INSERT INTO batches VALUES(?,?)",
        (
            t0,
            json.dumps(
                {
                    "origin": "prospective",
                    "cutoff": t0,
                    "issued": t0 + 10,
                    "rows": [_sample_row("AUDUSD", 6, 1)],
                }
            ),
        ),
    )
    # 2. Mature settled batch (excluded from active)
    t1 = dates[0]
    db.execute(
        "INSERT INTO batches VALUES(?,?)",
        (
            t1,
            json.dumps(
                {
                    "origin": "prospective",
                    "cutoff": t1,
                    "issued": t1 + 20,
                    "rows": [_sample_row("EURUSD", 6, 1)],
                }
            ),
        ),
    )
    db.execute(
        "INSERT INTO settled VALUES(?,?,?,?)",
        (
            t1,
            "EURUSD",
            6,
            json.dumps({"M11": {"gross": 0.5, "net": 0.4, "stress": 0.3, "entry": 1}}),
        ),
    )
    # 3. Mature unresolved batch (included as Unresolved)
    t2 = dates[1]
    db.execute(
        "INSERT INTO batches VALUES(?,?)",
        (
            t2,
            json.dumps(
                {
                    "origin": "prospective",
                    "cutoff": t2,
                    "issued": t2 + 30,
                    "rows": [_sample_row("GBPUSD", 6, -1)],
                }
            ),
        ),
    )
    # 4. Unexpired open batch + reconstructed row + snapshot batch
    t3 = dates[5]
    db.execute(
        "INSERT INTO batches VALUES(?,?)",
        (
            t3,
            json.dumps(
                {
                    "origin": "prospective",
                    "cutoff": t3,
                    "issued": t3 + 15,
                    "rows": [
                        _sample_row("USDJPY", 12, 1, delay=-1),
                        _sample_row("USDCAD", 12, 1, reconstructed=True),
                        _sample_row("EURGBP", 12, 0),
                    ],
                }
            ),
        ),
    )
    t4 = dates[6]
    db.execute(
        "INSERT INTO batches VALUES(?,?)",
        (
            t4,
            json.dumps(
                {
                    "origin": "snapshot",
                    "cutoff": t4,
                    "issued": t4 + 10,
                    "rows": [_sample_row("NZDUSD", 6, 1)],
                }
            ),
        ),
    )
    db.commit()
    db.close()

    cutoff = dates[7]
    closes = {"USDJPY": {t3: 1.1, dates[6]: 1.11, cutoff: 1.12}}
    active = blotter.active_lifecycle(
        {"registered": t0, "batch": {"cutoff": cutoff}},
        load_closes=lambda: closes,
    )
    assert [(a["symbol"], a["n"]) for a in active] == [("USDJPY", 12), ("GBPUSD", 6)]
    assert active[0]["engines"]["M11"]["state"] == "Open"
    assert active[0]["engines"]["Exhaustion + 3"]["state"] == "Confirming"
    assert active[1]["engines"]["M11"]["state"] == "Unresolved"


def test_forecast_and_prospective_exports_exclude_reconstructed_ranks(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(consolidation, "HOME", tmp_path)
    t0 = 1797926400
    t1 = consolidation.grid("H4", t0, t0 + 2 * 86400)[0]
    db = sqlite3.connect(tmp_path / "audit.sqlite")
    db.executescript(
        "CREATE TABLE batches(t INTEGER PRIMARY KEY,payload TEXT);"
        "CREATE TABLE settled(t INTEGER,s TEXT,n INTEGER,payload TEXT,PRIMARY KEY(t,s,n));"
    )
    db.execute(
        "INSERT INTO batches VALUES(?,?)",
        (
            t1,
            json.dumps(
                {
                    "origin": "prospective",
                    "cutoff": t1,
                    "issued": t1 + 12,
                    "rows": [
                        _sample_row("EURUSD", 6, 1),
                        _sample_row("AUDCAD", 6, 1, reconstructed=True),
                    ],
                }
            ),
        ),
    )
    db.commit()
    db.close()

    data = {
        "registered": t0,
        "pairs": ["AUDCAD", "EURUSD", "GBPUSD"],
        "batch": {
            "cutoff": t1,
            "issued": t1 + 12,
            "origin": "prospective",
            "rows": [_sample_row("EURUSD", 6, 1)],
        },
        "restored": [_sample_row("AUDCAD", 6, 1, reconstructed=True)],
        "operations": {
            "healthy": True,
            "current": True,
            "monitor": {
                "rankings": {
                    "6": [
                        {
                            "symbol": "EURUSD",
                            "net": 0.05,
                            "stress": 0.03,
                            "cost": 0.02,
                            "win": 0.56,
                            "peak": 0.9,
                            "side": 1,
                            "reason": "Clears double cost",
                        }
                    ],
                    "12": [],
                    "30": [],
                }
            },
        },
    }
    rows = blotter.forecast_rows(data)
    assert len(rows) == 9
    by_key = {(r["symbol"], r["horizon_bars"]): r for r in rows}
    assert by_key["EURUSD", 6]["source"] == "Original"
    assert by_key["EURUSD", 6]["m11_rank"] == 1
    assert by_key["AUDCAD", 6]["source"] == "Recovered"
    assert by_key["AUDCAD", 6]["m11_rank"] == ""
    assert by_key["GBPUSD", 6]["source"] == "Unavailable"

    # Unhealthy monitor pauses ranks in export too
    paused = blotter.forecast_rows(
        {**data, "operations": {**data["operations"], "healthy": False}}, horizon=6
    )
    assert len(paused) == 3 and all(r["m11_rank"] == "" for r in paused)

    monkeypatch.setattr(
        api,
        "consolidation",
        lambda: {k: v for k, v in data.items() if k != "restored"},
    )
    monkeypatch.setattr(
        api,
        "cached",
        lambda name, default: (
            {
                "cutoff": t1,
                "issued": t1 + 12,
                "rows": data["restored"],
                "dates": [],
                "coverage": [],
            }
            if name == "command_centre/latest.json"
            else default
        ),
    )
    client = TestClient(api.app)
    csv_resp = client.get("/api/command/export?scope=forecasts&format=csv")
    assert csv_resp.status_code == 200
    parsed = list(csv.DictReader(io.StringIO(csv_resp.text)))
    assert len(parsed) == 9
    prosp_resp = client.get("/api/command/export?scope=prospective&format=json&n=6")
    assert prosp_resp.status_code == 200
    prosp_rows = prosp_resp.json()["rows"]
    assert all(r["symbol"] == "EURUSD" for r in prosp_rows)
    assert any(r["engine"] == "M11" and r["status"] == "Pending" for r in prosp_rows)
    assert client.get("/api/command/export?scope=bad").status_code == 400
    assert client.get("/api/command/export?n=9").status_code == 400


def test_frozen_study_signatures_intact():
    """Verify all SHA-256 hash-locked research modules match registered runtime plans."""
    root = Path(__file__).resolve().parents[1] / "runtime"
    v_lock = root / "validation" / "freeze.json"
    if v_lock.is_file():
        assert json.loads(v_lock.read_text())["sources"] == validation.sources()
    r_lock = root / "regime_lab" / "frozen.json"
    if r_lock.is_file():
        assert json.loads(r_lock.read_text())["sources"] == regime_lab.sources()
    c_lock = root / "consolidation" / "plan.json"
    if c_lock.is_file():
        assert json.loads(c_lock.read_text())["signature"] == consolidation.signature()
    m_lock = root / "forecast_monitor" / "monitor.sqlite"
    if m_lock.is_file():
        with sqlite3.connect(m_lock.as_uri() + "?mode=ro", uri=True) as db:
            sig = db.execute("SELECT signature FROM plan WHERE id=1").fetchone()
            if sig:
                assert sig[0] == forecast_monitor.digest(
                    Path(forecast_monitor.__file__)
                )

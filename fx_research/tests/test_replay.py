"""Exercise a real Parquet snapshot, SQLite recovery and the HTTP read model together."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import duckdb
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from src import api, feed, ledger, research, rules


def test_replay_and_restore(tmp_path, monkeypatch):
    for module in (feed, api):
        monkeypatch.setattr(module, "ROOT", tmp_path)
    idx = pd.date_range(
        end="2026-01-20 08:00", periods=100, freq="4h", tz="UTC", name="ts"
    )
    a = np.linspace(1, 1.15, len(idx))
    values = pd.DataFrame(
        {"Open": a, "High": a + 0.002, "Low": a - 0.001, "Close": a + 0.001}, index=idx
    )
    t = int(idx[-1].timestamp())
    monkeypatch.setattr(api, "time", SimpleNamespace(time=lambda: t + 120))
    file = tmp_path / "eur.parquet"
    with duckdb.connect() as engine:
        engine.from_df(values.reset_index()).write_parquet(str(file))
    log = {
        "EURUSD.H4": {"file": file.name, "checked": t + 100, "last": t, "count": 100}
    }
    feed.atomic(tmp_path / "latest.json", log)
    bars, _, ruleset = rules.load(log, "H4")
    with ThreadPoolExecutor(1) as pool:
        run = pool.submit(research.evaluate, "EURUSD", "H4", ruleset["EURUSD"])
        db = ledger.connect(tmp_path)
        ledger.update(db, "H4", log, bars, ruleset, t + 120)
        ledger.backup(db, tmp_path / "saved.db")
        db.close()
        assert run.result()
    with sqlite3.connect(tmp_path / "saved.db") as source:
        restored = ledger.connect(tmp_path / "restored")
        source.backup(restored)
    ledger.update(restored, "H4", log, bars, ruleset, t + 180)
    assert restored.execute("select count(*) from forecasts").fetchone()[0] == 1
    assert restored.execute("pragma integrity_check").fetchone()[0] == "ok"
    ref = json.loads(restored.execute("select snapshot from cycles").fetchone()[0])
    assert (tmp_path / ref["EURUSD"]).is_file()
    restored.close()
    monkeypatch.setattr(api, "ROOT", tmp_path / "restored")
    with TestClient(api.app) as client:
        view = client.get("/api/terminal").json()
        row = view["frames"]["H4"]["rows"]["EURUSD"]
        assert row["data"]["kind"] == "prospective"
        assert row["data"]["time"] == t
        assert view["frames"]["D1"]["rows"]["EURUSD"]["data"] is None
        assert client.get("/api/chart/EURUSD/H4").json()[-1]["time"] == t


def test_london_dst():
    ts = int(pd.Timestamp("2026-07-08 01:00", tz="UTC").timestamp())
    assert ledger.latest("D1", ts) == int(
        pd.Timestamp("2026-07-07 23:00", tz="UTC").timestamp()
    )
    assert ledger.latest("H4", ts) == int(
        pd.Timestamp("2026-07-08 00:00", tz="UTC").timestamp()
    )

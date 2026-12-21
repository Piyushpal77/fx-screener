import json

import duckdb
import pytest
from fastapi.testclient import TestClient

from src import api, experiments, ledger
from src.advanced import CORE, MACRO
from src.rules import VERSION


@pytest.fixture
def archive(tmp_path, monkeypatch):
    db = ledger.connect(tmp_path)
    experiments.init(db)
    for n, kind in enumerate(
        ["snapshot", "prospective", "reconstructed", "prospective", "prospective"], 1
    ):
        cutoff = 100 * n
        db.execute(
            "insert into cycles values(?,?,?,?,?,?)",
            (
                "H4",
                cutoff,
                VERSION,
                cutoff + 1,
                kind,
                json.dumps({"EURUSD": f"bars/{n}.parquet"}),
            ),
        )
        x = {
            "Momentum": -1,
            "groups": ["Top 3", "Top 5"],
            "rank": 2,
            "close": 1,
            "atr": 0.1,
            "momentum": -0.6,
        }
        if n == 2:
            x.update(other_direction=-1, other_cutoff=99)
        if n == 4:
            x.update(Momentum=1, groups=[], rank=19, other_direction=-1)
        db.execute(
            "insert into forecasts values(?,?,?,?,?,?,?)",
            (n, "EURUSD", "H4", cutoff, VERSION, kind, json.dumps(x)),
        )
        if n != 5:
            db.execute(
                "insert into outcomes values(?,?,?,?,?,?)",
                (n, 1, cutoff + 60, -0.01, 0.01, -0.02),
            )
        for engine in (CORE, MACRO):
            missing = engine == MACRO and n == 4
            payload = json.dumps({"direction": 1, "groups": ["Hybrid"], "rank": 1})
            db.execute(
                "insert into experiments values(?,?,?,?,?,?)",
                (
                    n,
                    engine,
                    cutoff + 5,
                    "snapshot" if n == 2 else kind,
                    None if missing else payload,
                    "Missing source" if missing else "",
                ),
            )
    db.commit()
    db.close()
    monkeypatch.setattr(api, "ROOT", tmp_path)
    monkeypatch.setattr(api, "latest", lambda *_: 500)
    monkeypatch.setattr(api, "manifest", dict)
    return TestClient(api.app)


def test_frozen_membership_and_alignment(archive):
    path = "/api/evidence/EURUSD/H4"
    view = archive.get(path).json()
    cohorts = {x["name"]: x for x in view["metrics"]}
    assert cohorts["All"]["issued"] == 3 and cohorts["All"]["scored"] == 2
    assert cohorts["Top 3"]["gross"] == 1
    assert cohorts["Aligned"]["hit"] == 100
    assert cohorts["Conflict"]["hit"] == 0
    assert cohorts["Unassessed"]["hit"] is None
    assert archive.get(path + "?step=3").json()["metrics"][0]["scored"] == 0
    record = archive.get(path + "?before=200").json()["records"][0]
    assert record["baseline"]["other_cutoff"] == 99
    assert (
        record["input"] == "bars/2.parquet" and record["outcomes"][0]["observed"] == 260
    )
    assert archive.get(path + "?step=999").status_code == 400


def test_engine_origin_and_absence(archive):
    path = "/api/evidence/EURUSD/H4?engine="
    core = archive.get(path + "core").json()
    macro = archive.get(path + "macro").json()
    assert core["metrics"][0]["issued"] == 2
    assert core["metrics"][0]["scored"] == 1
    assert macro["metrics"][0]["issued"] == 1
    assert macro["metrics"][0]["scored"] == 0
    assert macro["records"][1]["macro"]["reason"] == "Missing source"
    missing = archive.get("/api/evidence/Gold/H4?local=true").json()
    assert missing["metrics"][0]["issued"] == 0
    assert all(r["baseline"] is None and not r["outcomes"] for r in missing["records"])


def test_previous_selection_is_immediately_preceding_cycle(archive):
    frame = archive.get("/api/terminal").json()["frames"]["H4"]
    assert frame["prior"] == 400
    assert frame["previous"]["EURUSD"]["baseline"]["groups"] == []
    assert frame["rows"]["EURUSD"]["data"]["groups"] == ["Top 3", "Top 5"]
    assert "macro" not in frame["previous"]["EURUSD"]


def test_replay_clips_snapshot_and_rejects_mismatched_reference(archive, tmp_path):
    path = "/api/chart/EURUSD/H4?cutoff=200"
    assert archive.get(path).json() == []
    bars = tmp_path / "bars"
    bars.mkdir()
    with duckdb.connect() as db:
        for n in [2, 3]:
            db.sql("""select to_timestamp(t) ts,1.0 as Open,2.0 as High,0.5 as Low,
                     case when t=300 then 1.5 else 1.0 end as Close
                     from range(100,401,100) x(t)""").write_parquet(
                str(bars / f"{n}.parquet")
            )
    assert [row["time"] for row in archive.get(path).json()] == [100, 200]
    assert archive.get("/api/chart/EURUSD/H4?cutoff=300").json() == []

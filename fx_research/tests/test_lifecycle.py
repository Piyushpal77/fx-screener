import json
import sqlite3

import pytest

from src import consolidation as audit
from src.lifecycle import observe
from src.pair_history import prospective

T = 1797940800
DATES = [T, *audit.grid("H4", T, T + 7 * 86400)[:6]]


def signal(d):
    row = {
        "symbol": "EURUSD",
        "n": 6,
        "price": 100,
        "atr": 2,
        "regime": "Exhaustion risk",
        "votes": {"M11": d, "Momentum": 0, "Mean reversion": d},
    }
    row["directions"] = audit.signals(row)
    return row


@pytest.mark.parametrize("direction", [1, -1])
@pytest.mark.parametrize(
    "moves,entry",
    [
        ([0, 0.5, 1, 1.5, 2, 2, 2], 3),
        ([0, -1, -0.5, 0, 1, 2, 3], 4),
        ([0, 0.1, 0.2, 0.3, 1, 2, 3], None),
    ],
)
def test_provisional_matches_frozen_settlement(direction, moves, entry):
    row = signal(direction)
    prices = [100 + direction * m for m in moves]
    closes = dict(zip(DATES, prices, strict=True))
    settled = audit.score(row, prices, DATES)
    for i in range(6):
        item = observe(T, row, DATES[i], closes, None)
        assert item["elapsed"] == i and item["expiry"] == DATES[-1]
        engines = item["engines"]
        assert engines["M11"]["state"] == ("Open" if i else "Awaiting entry")
        assert engines["Momentum"]["state"] == "Skipped"
        delayed = engines[audit.DELAY]
        assert delayed["net"] is None
        if entry and i >= entry - 1:
            assert delayed["entry"] == DATES[entry]
            assert delayed["state"] == ("Open" if i >= entry else "Awaiting entry")
        else:
            assert delayed["entry"] is None
            assert delayed["state"] == ("Confirming" if i < 3 else "Unconfirmed")
    final = observe(T, row, DATES[-1], {}, settled)["engines"][audit.DELAY]
    if entry:
        assert settled[audit.DELAY]["entry"] == entry
        assert final["net"] == settled[audit.DELAY]["net"]
        assert final["state"] == "Settled"
    else:
        assert settled[audit.DELAY] is None and final["state"] == "Unconfirmed"


def test_gaps_and_missing_outcome():
    for closes in ({}, {T: 99, DATES[1]: 101}, {T: 100, DATES[1]: float("nan")}):
        current = observe(T, signal(1), DATES[1], closes, None)
        assert current["engines"]["M11"]["state"] == "Price gap"
    expired = observe(T, signal(1), DATES[-1], {}, None)
    assert expired["engines"]["M11"]["state"] == "Unresolved"
    assert expired["engines"]["M11"]["net"] is None


def test_all_open_windows_survive_recent_limit():
    dates = audit.grid("H4", T, T + 7 * 86400)[:16]
    db = sqlite3.connect(":memory:")
    db.executescript(
        "CREATE TABLE batches(t,payload); CREATE TABLE settled(t,s,n,payload);"
    )
    for t in dates:
        row = {**signal(1), "n": 30}
        batch = {"origin": "prospective", "cutoff": t, "issued": t + 100, "rows": [row]}
        db.execute("insert into batches values(?,?)", (t, json.dumps(batch)))
    summary = prospective(
        db, "EURUSD", 30, T, dates[-1], lambda: dict.fromkeys(dates, 100)
    )
    assert len(summary["recent"]) == 12
    assert len(summary["lifecycle"]) == summary["pending"] == 16
    assert summary["lifecycle"][-1]["engines"]["M11"]["state"] == "Open"
    assert not summary["stats"]
    db.close()

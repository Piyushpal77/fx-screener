from datetime import UTC, datetime

import pytest

from src import capture_audit as audit

T = int(datetime(2026, 12, 22, 12, tzinfo=UTC).timestamp())
CYCLE = ("prospective", T + 90)
BATCH = {"cutoff": T, "origin": "prospective", "issued": T + 100, "rows": [{}]}


def test_registration_strict_and_no_early_misses():
    assert audit.reconcile(T, T, {}, {}, {})["rows"] == []
    before = audit.reconcile(T - 1, T - 60, {}, {}, {})
    assert before["upcoming"] == T and before["deadline"] == T + 900
    active = audit.reconcile(T + 900, T - 1, {}, {}, {})
    assert active["activeDeadline"] == T + 900 and active["missed"] == 0
    expired = audit.reconcile(T + 901, T - 1, {}, {}, {})
    assert expired["activeDeadline"] is None and expired["missed"] == 1


@pytest.mark.parametrize(
    "cycle,batch,ranked,state",
    [
        (None, None, None, "No H4 capture"),
        (("reconstructed", T + 1000), BATCH, T + 200, "H4 capture · reconstructed"),
        (CYCLE, None, None, "No forecast recorded"),
        (CYCLE, {**BATCH, "origin": "snapshot"}, T + 200, "Ineligible forecast"),
        (CYCLE, {**BATCH, "issued": T + 89}, T + 200, "Ineligible forecast"),
        (CYCLE, BATCH, None, "No ranking recorded"),
        (CYCLE, BATCH, T + 99, "Invalid ranking timing"),
        (CYCLE, BATCH, T + 901, "Invalid ranking timing"),
        (CYCLE, {**BATCH, "rows": []}, T + 200, "Empty forecast"),
        (CYCLE, BATCH, T + 900, "Recorded"),
    ],
)
def test_first_missing_or_invalid_stage(cycle, batch, ranked, state):
    row = audit.classify(T, T + 1000, cycle, batch, ranked)
    assert row["state"] == state and not row["open"]


def test_weekend_and_recent_window():
    friday = int(datetime(2026, 12, 18, 20, tzinfo=UTC).timestamp())
    monday = int(datetime(2026, 12, 21, 4, tzinfo=UTC).timestamp())
    result = audit.reconcile(friday + 86400, friday, {}, {}, {})
    assert result["upcoming"] == monday and not result["rows"]
    result = audit.reconcile(
        T + 901, T - 60 * 86400, {T: CYCLE}, {T: BATCH}, {T: T + 110}
    )
    assert len(result["rows"]) == 12
    assert result["rows"][0]["close"] == T
    assert result["recorded"] == 1 and result["missed"] == 11

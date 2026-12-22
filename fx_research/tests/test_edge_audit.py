import pytest

from src import edge_audit as a


def row(i):
    return {
        "regime": "Trend",
        "n": 6,
        "cost": 0.1,
        "t": i,
        "move": 1,
        "payoff": 0.5,
        "votes": dict.fromkeys(
            [
                "M11",
                "Momentum",
                "Moving average",
                "Currency differential",
                "Core",
                "M10",
                "M14",
            ],
            1,
        ),
    }


def test_pre_entry_and_cluster_gate():
    r = row(0)
    m = {"6": {"M11": a.fit([row(i % 10) for i in range(50)], "M11")}}
    signal = a.predict(r, m)["audit"]
    assert signal == a.predict({**r, "payoff": -10, "move": -5}, m)["audit"]
    assert signal["M11"]["reason"] == "Limited dates"
    assert (
        a.predict({**r, "cost": 2}, m)["audit"]["M11"]["reason"] == "Nonpositive edge"
    )
    assert a.predict({**r, "votes": {"M11": 0}}, m)["audit"] == {}


def test_failure_partition_and_avoided_return():
    rows = []
    for i, (move, payoff) in enumerate([(-1, -1), (1, -1), (1, 0.05), (1, 0.2)]):
        r = row(i)
        r.update(
            move=move,
            payoff=payoff,
            audit={
                "M11": {
                    "reason": "Keep" if i == 3 else "Uncertain",
                    "edge": 0.2,
                    "p": 0.5,
                    "prior": 0.4,
                }
            },
        )
        rows.append(r)
    stats = a.summarize(rows, "M11")
    original = stats["Original"]
    assert all(original[k] == 1 for k in ("Direction", "Delay", "Cost", "Win"))
    assert original["brier"] == 0.25
    assert original["net"] == pytest.approx(
        stats["Buffered"]["net"] + stats["Avoided"]["net"]
    )
    assert a.summarize([], "M11")["Buffered"]["net"] is None

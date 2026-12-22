"""Read-only reconciliation of recent scheduled H4 closes against three ledgers."""

import json
from contextlib import ExitStack

from .feed import ROOT
from .ledger import grid
from .pair_history import readonly
from .rules import VERSION

WINDOW = 900
LIMIT = 12


def classify(t, now, cycle, batch, ranked):
    deadline = t + WINDOW
    reason = None
    if not cycle:
        reason = "Awaiting H4 capture" if now <= deadline else "No H4 capture"
    elif cycle[0] != "prospective":
        reason = "H4 capture · " + cycle[0]
    elif not t <= cycle[1] <= min(now, deadline):
        reason = "Invalid H4 timing"
    elif not batch:
        reason = "Awaiting forecast" if now <= deadline else "No forecast recorded"
    elif (
        batch["origin"] != "prospective"
        or batch["cutoff"] != t
        or not cycle[1] <= batch["issued"] <= min(now, deadline)
    ):
        reason = "Ineligible forecast"
    elif ranked is None:
        reason = "Awaiting ranking" if now <= deadline else "No ranking recorded"
    elif not batch["issued"] <= ranked <= min(now, deadline):
        reason = "Invalid ranking timing"
    elif not batch["rows"]:
        reason = "Empty forecast"
    return {
        "close": t,
        "capture": cycle[1] if cycle else None,
        "forecast": batch["issued"] if batch else None,
        "ranking": ranked,
        "windows": len(batch["rows"]) if batch else 0,
        "state": reason or "Recorded",
        "open": bool(reason and reason.startswith("Awaiting")),
    }


def reconcile(now, registered, cycles, batches, rankings):
    if registered > now:
        raise ValueError("Future registration")
    dates = grid("H4", max(registered, now - 14 * 86400), now + 7 * 86400)
    due = [t for t in dates if t <= now][-LIMIT:]
    upcoming = next(t for t in dates if t > now)
    rows = [
        classify(t, now, cycles.get(t), batches.get(t), rankings.get(t))
        for t in reversed(due)
    ]
    return {
        "registered": registered,
        "upcoming": upcoming,
        "deadline": upcoming + WINDOW,
        "activeDeadline": due[-1] + WINDOW if rows and rows[0]["open"] else None,
        "rows": rows,
        "recorded": sum(r["state"] == "Recorded" for r in rows),
        "missed": sum(r["state"] != "Recorded" and not r["open"] for r in rows),
    }


def read(now):
    home = ROOT / "consolidation"
    plan = json.loads((home / "plan.json").read_text())
    with ExitStack() as stack:
        monitor = stack.enter_context(
            readonly(ROOT / "forecast_monitor" / "monitor.sqlite")
        )
        audit = stack.enter_context(readonly(home / "audit.sqlite"))
        ledger = stack.enter_context(readonly(ROOT / "ledger.sqlite"))
        reg = monitor.execute("select registered from plan where id=1").fetchone()
        if not reg:
            raise ValueError("Missing ranking registration")
        registered = max(plan["registered"], reg[0])
        start = max(registered, now - 14 * 86400)
        rankings = dict(
            monitor.execute(
                "select t,issued from rankings where t>? and t<=?", (start, now)
            )
        )
        batches = {
            t: json.loads(raw)
            for t, raw in audit.execute(
                "select t,payload from batches where t>? and t<=?", (start, now)
            )
        }
        cycles = {
            t: (kind, issued)
            for t, kind, issued in ledger.execute(
                "select cutoff,kind,issued from cycles where frame='H4' and version=? and cutoff>? and cutoff<=?",
                (VERSION, start, now),
            )
        }
    return reconcile(now, registered, cycles, batches, rankings)

"""Scheduled capture. Run independently of the HTTP server."""

import logging
import os
import sys
import time
from datetime import UTC, datetime

from .feed import ROOT, atomic, collect, manifest
from .ledger import backup, connect, latest, update
from .macro import capture_macro
from .rules import VERSION, load


def run(db, frames, refresh=True):
    cache = manifest()
    full = not cache or any(
        time.time() - v.get("last", 0) > 25 * 86400
        for k, v in cache.items()
        if v.get("file") and k.endswith(tuple(frames))
    )
    log = collect(full=full, frames=frames) if refresh else cache
    if refresh and not any(
        m.get("file") and not m.get("error")
        for k, m in log.items()
        if k.endswith(tuple(frames))
    ):
        raise RuntimeError(
            "No fresh source available. Leave cycles pending for recovery."
        )
    for f in frames:
        bars, _, rules = load(log, f)
        update(db, f, log, bars, rules)
    day = datetime.now(UTC).date().isoformat()
    dest = ROOT / ("backup-" + day + ".sqlite")
    if not dest.exists():
        backup(db, dest)
    atomic(ROOT / "heartbeat.json", {"last": int(time.time()), "version": VERSION})


def main():
    ROOT.mkdir(exist_ok=True, parents=True)
    if os.name == "nt":
        import msvcrt

        lock = (ROOT / "worker.lock").open("a+b")
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    db = connect()
    if "--cache" in sys.argv:
        run(db, ["H4", "D1"], False)
        return
    if "--backup" in sys.argv:
        backup(db, ROOT / ("backup-" + str(int(time.time())) + ".sqlite"))
        return
    while True:
        try:
            t = int(time.time()) - 90
            frames = [
                f
                for f in ("H4", "D1")
                if not db.execute(
                    "SELECT 1 FROM cycles WHERE frame=? AND cutoff=? AND version=?",
                    (f, latest(f, t), VERSION),
                ).fetchone()
            ]
            if frames:
                run(db, frames)
            atomic(
                ROOT / "heartbeat.json", {"last": int(time.time()), "version": VERSION}
            )
            capture_macro(db)
        except Exception:
            logging.getLogger(__name__).exception("Cycle failed")
            if "--once" in sys.argv:
                raise
            time.sleep(120)
        if "--once" in sys.argv:
            return
        time.sleep(30)


if __name__ == "__main__":
    main()

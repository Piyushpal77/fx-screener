"""Scheduled capture. Run independently of the HTTP server."""

import json
import logging
import os
import subprocess
import sys
import time
from datetime import UTC, datetime

from .experiments import CORE, MACRO, init, process, record
from .feed import PAIRS, ROOT, atomic, collect, manifest
from .ledger import backup, connect, latest, update
from .macro import capture_macro
from .rules import VERSION, load

ZERO_FEED_WAIT = 780
FULL_BASKET_WAIT = 360


def feed_ready(log, frame, due, now):
    """Defer locking a cycle while Yahoo is still publishing the just-closed bar."""
    g8 = PAIRS[:-1]
    ready = sum(
        not log.get(f"{s}.{frame}", {}).get("error")
        and log.get(f"{s}.{frame}", {}).get("last", 0) >= due
        for s in g8
    )
    elapsed = now - due
    if ready == 0 and 0 <= elapsed <= ZERO_FEED_WAIT:
        return False
    return not (ready < len(g8) and 0 <= elapsed <= FULL_BASKET_WAIT)


def run(db, frames, refresh=True, clock=time.time):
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
    completed = []
    for f in frames:
        now = int(clock())
        due = latest(f, now - 30)
        if refresh and not feed_ready(log, f, due, now):
            logging.getLogger(__name__).info(
                "Waiting for complete %s bars at cutoff %s before locking cycle",
                f,
                due,
            )
            continue
        bars, _, rules = load(log, f)
        previous = db.execute(
            "SELECT max(cutoff) FROM cycles WHERE frame=? AND version=?", (f, VERSION)
        ).fetchone()[0]
        update(db, f, log, bars, rules)
        completed.append(f)
        try:
            process(db, f, bars, rules, previous, preview=not refresh)
        except Exception:
            logging.getLogger(__name__).exception(
                "Experiment failed for %s. Baseline preserved.", f
            )
    if refresh and "H4" in completed:
        try:
            from .horizon import build

            build(db)
        except Exception:
            logging.getLogger(__name__).exception("H4 forecast experiment unavailable")
        try:
            from . import adaptive

            adaptive.build(db)
        except Exception:
            logging.getLogger(__name__).exception("Adaptive H4 experiment unavailable")
        try:
            from . import trial

            trial.run(db)
        except Exception:
            logging.getLogger(__name__).exception(
                "H4 prospective entry study unavailable"
            )
        try:
            from . import opportunity

            opportunity.build(db)
        except Exception:
            logging.getLogger(__name__).exception("H4 opportunity study unavailable")
        try:
            from . import rotation

            rotation.build(db)
        except Exception:
            logging.getLogger(__name__).exception("H4 leadership study unavailable")
        try:
            from . import regime_lab

            regime_lab.build(db)
        except Exception:
            logging.getLogger(__name__).exception("Regime comparison unavailable")
        else:
            try:
                from . import cross_engine

                cross_engine.build(db)
            except Exception:
                logging.getLogger(__name__).exception("Cross-engine study unavailable")
            else:
                try:
                    from . import edge_audit

                    edge_audit.build(db)
                except Exception:
                    logging.getLogger(__name__).exception("Forecast audit unavailable")
                try:
                    from . import leg_model

                    leg_model.build(db)
                except Exception:
                    logging.getLogger(__name__).exception(
                        "Currency directions unavailable"
                    )
                try:
                    from . import move_lab

                    move_lab.build(db)
                except Exception:
                    logging.getLogger(__name__).exception("Movement study unavailable")
                else:
                    try:
                        from . import consolidation

                        consolidation.build(db)
                    except Exception:
                        logging.getLogger(__name__).exception(
                            "Forecast dashboard unavailable"
                        )
                    else:
                        try:
                            from . import forecast_monitor

                            forecast_monitor.refresh()
                        except Exception:
                            logging.getLogger(__name__).exception(
                                "Immediate ranking record failed"
                            )
            try:
                from . import confidence

                confidence.build()
            except Exception:
                logging.getLogger(__name__).exception(
                    "Confidence comparison unavailable"
                )
            else:
                try:
                    from . import reversal

                    reversal.build(db)
                except Exception:
                    logging.getLogger(__name__).exception("Reversal study unavailable")
                else:
                    try:
                        from . import exits

                        exits.build(db)
                    except Exception:
                        logging.getLogger(__name__).exception("Exit study unavailable")
                    try:
                        from . import persistence

                        persistence.build(db)
                    except Exception:
                        logging.getLogger(__name__).exception(
                            "Reversal persistence unavailable"
                        )
        try:
            from . import continuation

            continuation.build(db)
        except Exception:
            logging.getLogger(__name__).exception("H4 continuation study unavailable")
        try:
            from . import quality

            quality.build(db)
        except Exception:
            logging.getLogger(__name__).exception("H4 setup quality study unavailable")
        else:
            try:
                from . import retest

                retest.build(db)
            except Exception:
                logging.getLogger(__name__).exception(
                    "Breakout entry study unavailable"
                )
            try:
                from . import followthrough

                followthrough.build(db)
            except Exception:
                logging.getLogger(__name__).exception(
                    "Follow-through study unavailable"
                )
            else:
                try:
                    from . import capture

                    capture.build(db)
                except Exception:
                    logging.getLogger(__name__).exception(
                        "Profit capture study unavailable"
                    )
                try:
                    from . import trend_duration

                    trend_duration.build(db)
                except Exception:
                    logging.getLogger(__name__).exception("Trend duration unavailable")
    day = datetime.now(UTC).date().isoformat()
    dest = ROOT / ("backup-" + day + ".sqlite")
    if not dest.exists():
        backup(db, dest)
    atomic(ROOT / "heartbeat.json", {"last": int(time.time()), "version": VERSION})


def recover_experiments(db):
    """Only replay archived price inputs. Never create retrospective macro calls."""
    init(db)
    for frame in ("H4", "D1"):
        cycle = db.execute(
            """SELECT cutoff,snapshot FROM cycles WHERE frame=? AND version=?
             ORDER BY cutoff DESC LIMIT 1""",
            (frame, VERSION),
        ).fetchone()
        if not cycle:
            continue
        cutoff = cycle["cutoff"]
        missing = db.execute(
            """SELECT 1 FROM forecasts f WHERE frame=? AND cutoff=? AND version=?
           AND (SELECT count(*) FROM experiments e WHERE e.forecast=f.id AND engine IN (?,?))<2""",
            (frame, cutoff, VERSION, CORE, MACRO),
        ).fetchone()
        if not missing:
            continue
        files = json.loads(cycle["snapshot"])
        log = {s + "." + frame: {"file": p} for s, p in files.items()}
        bars, _, rules = load(log, frame)
        record(db, frame, bars, rules, cutoff, preview=True)


def launch_lab():
    # A read-only ledger consumer. Never wait on network or replay in the capture loop.
    with (ROOT / "lab.log").open("a", encoding="utf8") as output:
        return subprocess.Popen(
            [sys.executable, "-m", "src.hourly"],
            cwd=os.path.dirname(os.path.dirname(__file__)),
            stdout=output,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )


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
    try:
        recover_experiments(db)
    except Exception:
        logging.getLogger(__name__).exception("Could not recover archived experiment")
    job = None
    last_lab = None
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
            try:
                from . import forecast_monitor

                forecast_monitor.refresh()
            except Exception:
                logging.getLogger(__name__).exception("Forecast monitoring failed")
            try:
                from . import command_centre

                command_centre.refresh()
            except Exception:
                logging.getLogger(__name__).exception(
                    "Calendar reconciliation unavailable"
                )
            try:
                from . import pair_history

                pair_history.refresh()
            except Exception:
                logging.getLogger(__name__).exception("Pair replay unavailable")
            atomic(
                ROOT / "heartbeat.json", {"last": int(time.time()), "version": VERSION}
            )
            if (
                "--once" not in sys.argv
                and t // 3600 != last_lab
                and (job is None or job.poll() is not None)
            ):
                last_lab = t // 3600
                try:
                    job = launch_lab()
                except OSError:
                    logging.getLogger(__name__).exception(
                        "Could not start hourly lab replay"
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

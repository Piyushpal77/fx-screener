from src import feed, ledger, worker


def test_feed_ready_waits_for_delayed_yahoo_candles_before_locking():
    due = 1798041600
    g8 = feed.PAIRS[:-1]
    empty_log = {
        f"{s}.H4": {"file": f"{s}.parquet", "last": due - 14400, "error": ""}
        for s in g8
    }
    partial_log = {
        **empty_log,
        "EURUSD.H4": {"file": "EURUSD.parquet", "last": due, "error": ""},
    }
    full_log = {
        f"{s}.H4": {"file": f"{s}.parquet", "last": due, "error": ""} for s in g8
    }

    # 0 pairs updated at +95s: wait rather than permanently inserting a 'missed' cycle
    assert not worker.feed_ready(empty_log, "H4", due, due + 95)
    # 0 pairs updated after +780s grace window: proceed before 900s deadline
    assert worker.feed_ready(empty_log, "H4", due, due + 800)

    # Partial update (1/28 pairs) at +120s: wait for full G8 basket
    assert not worker.feed_ready(partial_log, "H4", due, due + 120)
    # Partial update after +360s: proceed with available feeds well inside 900s deadline
    assert worker.feed_ready(partial_log, "H4", due, due + 390)

    # Full G8 basket ready at +95s: proceed immediately
    assert worker.feed_ready(full_log, "H4", due, due + 95)


def test_worker_defers_update_when_feed_lags(tmp_path, monkeypatch):
    db = ledger.connect(tmp_path)
    due = 1798041600
    g8 = feed.PAIRS[:-1]
    lagging_log = {
        f"{s}.H4": {"file": f"{s}.parquet", "last": due - 14400, "error": ""}
        for s in g8
    }
    monkeypatch.setattr(worker, "ROOT", tmp_path)
    monkeypatch.setattr(worker, "manifest", lambda: lagging_log)
    monkeypatch.setattr(worker, "collect", lambda **_: lagging_log)
    monkeypatch.setattr(worker, "latest", lambda frame, ts: due)
    updates = []
    monkeypatch.setattr(worker, "update", lambda *args: updates.append(args[1]))

    worker.run(db, ["H4"], refresh=True, clock=lambda: due + 100)
    assert not updates
    db.close()

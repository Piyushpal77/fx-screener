"""Read-only cross-pair active lifecycle blotter and research exports."""

import csv
import io
import json

from . import consolidation as audit
from .feed import ROOT
from .ledger import grid
from .lifecycle import observe
from .pair_history import readonly

FORECAST_COLUMNS = (
    "cutoff_utc",
    "origin",
    "ranking_recorded",
    "symbol",
    "horizon_bars",
    "source",
    "regime",
    "price",
    "atr",
    "cost_atr",
    "m11_direction",
    "m13_direction",
    "exhaustion3_direction",
    "momentum_direction",
    "m11_peak_atr",
    "m11_net_win",
    "m11_net_atr",
    "m11_stress_2x_atr",
    "m11_rank",
    "assessment",
)

PROSPECTIVE_COLUMNS = (
    "signal_utc",
    "symbol",
    "horizon_bars",
    "regime",
    "engine",
    "direction",
    "status",
    "entry_bar",
    "gross_atr",
    "net_atr",
    "stress_2x_atr",
)


def _utc(ts):
    return (
        ""
        if ts is None
        else __import__("datetime")
        .datetime.fromtimestamp(int(ts), __import__("datetime").UTC)
        .strftime("%Y-%m-%d %H:%M:%S")
    )


def _side(d):
    return "" if d is None else ("Long" if d > 0 else "Short" if d < 0 else "Skip")


def _num(v, digits=6):
    return "" if v is None else round(float(v), digits)


def _default_closes(cutoff):
    with readonly(ROOT / "ledger.sqlite") as db:
        bars = audit.snapshot(db, cutoff)
    out = {}
    for symbol, frame in bars.items():
        series = frame.Close.loc[
            : __import__("pandas").Timestamp(cutoff, unit="s", tz="UTC")
        ]
        out[symbol] = {int(ts.timestamp()): float(val) for ts, val in series.items()}
    return out


def active_lifecycle(data, load_closes=None):
    """Return unexpired or unresolved prospective directional windows across pairs."""
    batch = data.get("batch")
    if not batch or "registered" not in data:
        return []
    cutoff = batch["cutoff"]
    registered = data["registered"]
    db_path = audit.HOME / "audit.sqlite"
    if not db_path.is_file():
        return []
    candidates = []
    with readonly(db_path) as db:
        has_tables = db.execute(
            "SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN ('batches','settled')"
        ).fetchone()[0]
        if has_tables < 2:
            return []
        settled = {
            (t, s, n): json.loads(p)
            for t, s, n, p in db.execute(
                "SELECT t,s,n,payload FROM settled WHERE t>? AND t<=?",
                (registered, cutoff),
            )
        }
        for t, raw in db.execute(
            "SELECT t,payload FROM batches WHERE t>? AND t<=? ORDER BY t DESC",
            (registered, cutoff),
        ):
            saved = json.loads(raw)
            if (
                saved.get("origin") != "prospective"
                or saved.get("cutoff") != t
                or not t <= saved.get("issued", -1) <= t + 900
            ):
                continue
            for row in saved.get("rows", ()):
                if row.get("reconstructed"):
                    continue
                s, n = row["symbol"], row["n"]
                if not any(row.get("directions", {}).values()):
                    continue
                dates = grid("H4", t, min(cutoff, t + 14 * 86400))
                mature = len(dates) >= n
                if mature and (t, s, n) in settled:
                    continue
                candidates.append((t, row, mature))
    if not candidates:
        return []
    needs_prices = any(not mature and t < cutoff for t, _, mature in candidates)
    closes = (
        (load_closes or (lambda: _default_closes(cutoff)))() if needs_prices else {}
    )
    items = []
    for t, row, _ in candidates:
        observed = observe(t, row, cutoff, closes.get(row["symbol"], {}), None)
        engines = {
            name: info
            for name, info in observed["engines"].items()
            if info["direction"] and info["state"] not in ("Skipped", "Settled")
        }
        if engines:
            items.append(
                {
                    "t": t,
                    "symbol": row["symbol"],
                    "n": row["n"],
                    "regime": row.get("regime"),
                    "expiry": observed["expiry"],
                    "elapsed": observed["elapsed"],
                    "engines": engines,
                }
            )
    return sorted(items, key=lambda r: (-r["t"], r["symbol"], r["n"]))


def forecast_rows(data, horizon=None):
    """Flatten the current 84 pair-horizon slots with ranking metadata."""
    batch = data["batch"]
    cutoff = batch["cutoff"]
    origin = batch["origin"]
    ops = data.get("operations", {})
    healthy = bool(ops.get("healthy"))
    monitor = ops.get("monitor") if healthy else None
    recorded = bool(ops.get("current"))
    original = {(r["symbol"], r["n"]): r for r in batch.get("rows", ())}
    recovered = {
        (r["symbol"], r["n"]): r
        for r in data.get("restored", ())
        if (r["symbol"], r["n"]) not in original
    }
    ranks = {}
    if monitor and monitor.get("rankings"):
        for n in audit.STEPS:
            entries = (
                monitor["rankings"].get(str(n)) or monitor["rankings"].get(n) or ()
            )
            for idx, item in enumerate(entries, 1):
                ranks[item["symbol"], n] = (idx, item)
    steps = (horizon,) if horizon is not None else audit.STEPS
    rows = []
    for symbol in sorted(data.get("pairs", ())):
        for n in steps:
            row = original.get((symbol, n))
            source = "Original"
            if row is None:
                row = recovered.get((symbol, n))
                source = "Recovered" if row is not None else "Unavailable"
            directions = row.get("directions", {}) if row else {}
            m11_call = (
                row.get("calls", {}).get("M11", {})
                if row and source == "Original"
                else {}
            )
            ranked = ranks.get((symbol, n)) if source == "Original" else None
            cost = row.get("cost") if row else None
            net = m11_call.get("net")
            stress = (
                ranked[1]["stress"]
                if ranked
                else (net - cost if net is not None and cost is not None else None)
            )
            rows.append(
                {
                    "cutoff_utc": _utc(cutoff),
                    "origin": origin,
                    "ranking_recorded": recorded,
                    "symbol": symbol,
                    "horizon_bars": n,
                    "source": source,
                    "regime": row.get("regime", "") if row else "",
                    "price": _num(row.get("price")) if row else "",
                    "atr": _num(row.get("atr")) if row else "",
                    "cost_atr": _num(cost),
                    "m11_direction": _side(directions.get("M11")) if row else "",
                    "m13_direction": (
                        _side(directions.get("M13 selected")) if row and n != 6 else ""
                    ),
                    "exhaustion3_direction": (
                        _side(directions.get(audit.DELAY)) if row else ""
                    ),
                    "momentum_direction": (
                        _side(directions.get("Momentum")) if row else ""
                    ),
                    "m11_peak_atr": _num(m11_call.get("peak")),
                    "m11_net_win": _num(m11_call.get("win")),
                    "m11_net_atr": _num(net),
                    "m11_stress_2x_atr": _num(stress),
                    "m11_rank": ranked[0] if ranked else "",
                    "assessment": ranked[1]["reason"] if ranked else "",
                }
            )
    return rows


def prospective_rows(data, horizon=None):
    """Flatten post-registration prospective records from consolidation/audit.sqlite."""
    batch = data["batch"]
    cutoff = batch["cutoff"]
    registered = data.get("registered", cutoff)
    db_path = audit.HOME / "audit.sqlite"
    if not db_path.is_file():
        return []
    rows = []
    with readonly(db_path) as db:
        has_tables = db.execute(
            "SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN ('batches','settled')"
        ).fetchone()[0]
        if has_tables < 2:
            return []
        settled = {
            (t, s, n): json.loads(p)
            for t, s, n, p in db.execute(
                "SELECT t,s,n,payload FROM settled WHERE t>? AND t<=?",
                (registered, cutoff),
            )
        }
        for t, raw in db.execute(
            "SELECT t,payload FROM batches WHERE t>? AND t<=? ORDER BY t DESC",
            (registered, cutoff),
        ):
            saved = json.loads(raw)
            if (
                saved.get("origin") != "prospective"
                or saved.get("cutoff") != t
                or not t <= saved.get("issued", -1) <= t + 900
            ):
                continue
            for item in sorted(
                saved.get("rows", ()), key=lambda r: (r["symbol"], r["n"])
            ):
                if item.get("reconstructed"):
                    continue
                s, n = item["symbol"], item["n"]
                if horizon is not None and n != horizon:
                    continue
                dates = grid("H4", t, min(cutoff, t + 14 * 86400))
                mature = len(dates) >= n
                outcome = settled.get((t, s, n)) if mature else None
                for engine, d in item.get("directions", {}).items():
                    fill = outcome.get(engine) if outcome else None
                    if outcome is not None:
                        status = (
                            "Settled" if fill else ("Unconfirmed" if d else "Skipped")
                        )
                    else:
                        status = (
                            "Skipped"
                            if not d
                            else ("Unresolved" if mature else "Pending")
                        )
                    rows.append(
                        {
                            "signal_utc": _utc(t),
                            "symbol": s,
                            "horizon_bars": n,
                            "regime": item.get("regime", ""),
                            "engine": engine,
                            "direction": _side(d),
                            "status": status,
                            "entry_bar": fill["entry"] if fill else "",
                            "gross_atr": _num(fill["gross"]) if fill else "",
                            "net_atr": _num(fill["net"]) if fill else "",
                            "stress_2x_atr": _num(fill["stress"]) if fill else "",
                        }
                    )
    return rows


def to_csv(rows, columns):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(columns), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()

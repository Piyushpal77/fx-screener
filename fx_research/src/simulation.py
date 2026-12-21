"""Chronological gross price research. No mutable trade flags survive a replay."""

import math
from bisect import bisect_right
from dataclasses import dataclass
from typing import NamedTuple

TARGETS = (1.0, 1.5, 2.0, 3.0)
STYLES = ("ATR", "Fixed 2R", "Structure", "Trailing", "Breakeven", "Reversal", "Timed")
WINDOWS = {"H4": (4, 12, 24), "D1": (24, 48, 72)}
RULES = ("0.25 ATR", "0.50 ATR", "0.75 ATR", "Structure", "Momentum")
VARIANTS = ["Immediate"] + [
    f"{kind} · {rule} · {slot}"
    for kind in ("Pullback", "Breakout")
    for rule in RULES
    for slot in ("Early", "Standard", "Extended")
]
assert len(VARIANTS) == 31


@dataclass(frozen=True, slots=True)
class Forecast:
    issued: int
    direction: int
    price: float
    atr: float
    low: float
    high: float
    key: int

    def __post_init__(self):
        if (
            self.direction not in (-1, 1)
            or self.atr <= 0
            or self.price <= 0
            or self.low >= self.high
            or not all(map(math.isfinite, (self.price, self.atr, self.low, self.high)))
        ):
            raise ValueError("Invalid forecast")


class Bar(NamedTuple):
    end: int
    o: float
    h: float
    l: float
    c: float


class Fill(NamedTuple):
    index: int
    price: float
    trigger: int  # +1 crossing upward, -1 downward, 0 first print


class Result(NamedTuple):
    state: str
    end: int | None = None
    result: float | None = None
    mfe: float = 0.0
    mae: float = 0.0
    mark: float | None = None
    resolution: int = 60
    risk: float = 1.0


class Tape:
    def __init__(self, bars, fine=(), gaps=()):
        self.bars = bars
        self.starts = [b.end - 3600 for b in bars]
        self.gaps = set(gaps)
        self.fine = {}
        if fine:
            by_end = {x.end: x for x in fine}
            for i, b in enumerate(bars):
                if b.end not in by_end:
                    continue
                parts = [by_end.get(b.end - k * 900) for k in (3, 2, 1, 0)]
                if None in parts:
                    continue
                expected = (
                    parts[0].o,
                    max(p.h for p in parts),
                    min(p.l for p in parts),
                    parts[-1].c,
                )
                if all(
                    math.isclose(a, z, rel_tol=1e-7) for a, z in zip(expected, b[1:])
                ):
                    self.fine[i] = parts


def touch(b, level, way):
    if way * b.o >= way * level:
        return b.o, 0
    if b.h >= level if way > 0 else b.l <= level:
        return level, way
    return None


def entries(tape, f, frame):
    """Generate first fill once per trigger, then apply each deadline independently."""
    data = tape.bars
    start = bisect_right(tape.starts, f.issued)
    windows = WINDOWS[frame]
    waiting = ["Waiting" if len(data) - start + 1 < w else "Expired" for w in windows]
    found = [None] * 10
    gap = None
    d = f.direction
    extreme = f.high if d == 1 else f.low
    support = f.low if d == 1 else f.high
    opposite = f.price - d * 0.25 * f.atr
    levels = []
    for way, structure in [(-d, support), (d, extreme)]:
        for a in (0.25, 0.5, 0.75):
            levels.append((f.price + way * a * f.atr, way))
        levels.append((structure, way) if (structure - f.price) * way > 0 else None)
        levels.append(None)
    pulled = False
    for i in range(start, min(len(data), start + windows[-1] - 1)):
        if i in tape.gaps:
            gap = i
            break
        b = data[i]
        for j, value in enumerate(levels):
            if value is None or found[j] is not None:
                continue
            hit = touch(b, *value)
            if hit:
                found[j] = Fill(i, *hit)
        # A technical signal is known only on close. Fill on the next available open.
        if i > start:
            prev = data[i - 1]
            if (
                pulled
                and found[4] is None
                and d * (prev.c - prev.o) > 0
                and d * (prev.c - f.price) >= 0
            ):
                found[4] = Fill(i, b.o, 0)
            if (
                found[9] is None
                and d * (prev.c - extreme) > 0
                and d * (prev.c - prev.o) > 0.25 * f.atr
            ):
                found[9] = Fill(i, b.o, 0)
        pulled = pulled or bool(touch(b, opposite, -d))
    yield (
        "Waiting"
        if start == len(data)
        else "Missing"
        if gap == start
        else Fill(start, data[start].o, 0)
    )
    for j, fill in enumerate(found):
        for pos, w in enumerate(windows):
            if j in (3, 8) and levels[j] is None:
                yield "Ineligible"
            elif fill and fill.index - start + 1 < w:
                yield fill
            elif gap is not None and gap - start + 1 < w:
                yield "Missing"
            else:
                yield waiting[pos]


def simulate(tape, f, fill, target, style="ATR", frame="H4"):
    """Prices are oriented in the direction of the trade and scaled by frozen ATR."""
    d = f.direction
    price = fill.price
    unit = f.atr
    stop = -1.0
    if style == "Fixed 2R":
        stop = -target / 2
    elif style == "Structure":
        support = f.low if d == 1 else f.high
        stop = d * (support - price) / unit - 0.1
        if stop >= 0:
            return Result("Ineligible")
    risk = -stop
    best = worst = 0.0
    exit_next = False
    data = tape.bars
    mark = 0.0
    for i in range(fill.index, len(data)):
        if i in tape.gaps:
            return Result("Gap", data[i].end, None, best, worst, mark, 60, risk)
        bar = data[i]
        waiting = fill.trigger if i == fill.index else 0
        parts = tape.fine.get(i)
        resolution = 15 if parts else 60
        for p in parts or (bar,):
            cross = 0
            if waiting:
                hit = touch(p, price, waiting)
                if not hit:
                    continue
                # If a finer bar gaps beyond the level the assumed entry cannot be proven.
                if hit[0] != price:
                    return Result(
                        "Unresolved", p.end, None, best, worst, None, resolution, risk
                    )
                cross = waiting * d
                waiting = 0
            opening = d * (p.o - price) / unit
            up = d * ((p.h if d > 0 else p.l) - price) / unit
            down = d * ((p.l if d > 0 else p.h) - price) / unit
            mark = d * (p.c - price) / unit

            def closed(label, r, p=p, best=best, worst=worst, resolution=resolution):
                return Result(
                    label,
                    p.end,
                    r / risk,
                    max(best, r),
                    min(worst, r),
                    None,
                    resolution,
                    risk,
                )

            if not cross:
                if opening <= stop:
                    return closed("Stop", opening)
                if opening >= target:
                    return closed("Target", target)
                if exit_next:
                    return closed("Reversal", opening)
            top = up >= target - 1e-10
            bottom = down <= stop + 1e-10
            # The opposite extreme may predate a trigger inside the same candle.
            if (
                (top and bottom)
                or (cross == 1 and bottom and mark > stop)
                or (cross == -1 and top and mark < target)
            ):
                return Result(
                    "Unresolved", p.end, None, best, worst, None, resolution, risk
                )
            if top:
                return closed("Target", target)
            if bottom:
                return closed("Stop", stop)
            best = max(best, up if cross != -1 else mark)
            worst = min(worst, down if cross != 1 else mark)
        # Stops only change AFTER the completed hour, never on an earlier high or low.
        if style == "Breakeven" and best >= 1 - 1e-10:
            stop = 0.0
        if style == "Trailing":
            stop = max(stop, best - 1)
        if style == "Reversal" and i >= fill.index + 3:
            exit_next = d * (bar.c - data[i - 3].c) < -0.5 * unit
        if style == "Timed" and i - fill.index + 1 >= (120 if frame == "H4" else 480):
            return Result("Timed", bar.end, mark / risk, best, worst, None, 60, risk)
    return Result("Open", None, None, best, worst, mark / risk, 60, risk)


COLUMNS = [
    "forecast",
    "issued",
    "side",
    "variant",
    "target",
    "style",
    "policy",
    "state",
    "entry_time",
    "entry",
    "end_time",
    "gross",
    "mfe",
    "mae",
    "mark",
    "minutes",
    "risk",
    "atr",
]


def simulate_set(tape, forecasts, frame, shortlist=None):
    """Order exclusions by actual fill time, including competing long/short calls."""
    busy = {}
    pending = []

    def drain(before):
        while pending and pending[0][0] <= before:
            _, _, v, target, style, f, fill, result = heappop(pending)
            lane = (v, target, style)
            if tape.starts[fill.index] < busy.get(lane, -1):
                yield row(f, v, target, style, "Single", "Blocked")
                continue
            busy[lane] = (
                math.inf if result.state in ("Open", "Gap") else result.end or -1
            )
            yield row(f, v, target, style, "Single", result, fill)

    def row(f, v, target, style, policy, r, fill=None):
        if isinstance(r, str):
            r = Result(r)
        return (
            f.key,
            f.issued,
            f.direction,
            v,
            target,
            style,
            policy,
            r.state,
            tape.starts[fill.index] if fill else None,
            fill.price if fill else None,
            r.end,
            r.result,
            r.mfe,
            r.mae,
            r.mark,
            r.resolution,
            r.risk,
            f.atr,
        )

    from heapq import heappop, heappush

    for f in sorted(forecasts, key=lambda x: (x.issued, x.key)):
        yield from drain(f.issued)
        cache = {}
        for v, fill in enumerate(entries(tape, f, frame)):
            for target in TARGETS:
                styles = STYLES if shortlist and (v, target) in shortlist else ("ATR",)
                for style in styles:
                    if isinstance(fill, str):
                        for pol in ("All", "Single"):
                            yield row(f, v, target, style, pol, fill)
                        continue
                    k = (fill, target, style)
                    if k not in cache:
                        cache[k] = simulate(tape, f, fill, target, style, frame)
                    result = cache[k]
                    yield row(f, v, target, style, "All", result, fill)
                    heappush(
                        pending,
                        (
                            tape.starts[fill.index],
                            f.key,
                            v,
                            target,
                            style,
                            f,
                            fill,
                            result,
                        ),
                    )
    yield from drain(math.inf)

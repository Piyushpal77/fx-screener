import { useEffect, useState, useRef } from "react";
import {
  createChart,
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  LineStyle,
  type CandlestickData,
} from "lightweight-charts";
import type { Operations } from "./Monitor";
import "./command.css";
import PairHistory from "./PairHistory";
import Coverage, { type CoverageRow } from "./Coverage";
import CurrencyBreakdown from "./CurrencyBreakdown";
import { compareHorizons, steps } from "./horizonComparison";
import CaptureAudit, { type Capture } from "./CaptureAudit";
import Blotter, { type ActiveWindow } from "./Blotter";
import { isPlainLeftClick, navigateUrl, readParams } from "./nav";

type Row = {
  symbol: string;
  n: number;
  price: number;
  atr: number;
  cost: number;
  regime: string;
  reconstructed?: boolean;
  directions: Record<string, number>;
  calls: Record<string, { net: number; win: number; peak: number }>;
};
type Data = {
  active: ActiveWindow[] | null;
  coverage: CoverageRow[] | null;
  capture: Capture | null;
  batch: { origin: string; rows: Row[]; cutoff: number };
  pairs: string[];
  operations: Operations;
  restored: Row[];
  dates: number[];
  settled: number;
  pending: number;
  gaps: number;
};
const stamp = (t?: number) =>
  t
    ? new Date(t * 1000).toISOString().slice(5, 16).replace("T", " ") + " UTC"
    : "—";
const side = (d?: number) =>
  d == null ? "—" : d > 0 ? "Long" : d < 0 ? "Short" : "Skip";
const pair = (s: string) => s.slice(0, 3) + "/" + s.slice(3);
const num = (v?: number) => (v == null ? "—" : v.toFixed(3));
function Chart({
  s,
  t,
  price,
  atr,
  scale,
  lines,
}: {
  s: string;
  t: number;
  price?: number;
  atr?: number;
  scale: number;
  lines: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [msg, set] = useState("Loading candles…"),
    [bar, inspect] = useState<CandlestickData>();
  const digits = s.endsWith("JPY") ? 3 : 5;
  useEffect(() => {
    let live = true;
    const chart = createChart(ref.current!, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#000000" },
        textColor: "#9fb4ca",
        fontSize: 11,
      },
      grid: {
        vertLines: { visible: false },
        horzLines: { visible: false },
      },
      rightPriceScale: { borderVisible: false },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        borderVisible: false,
        rightOffset: 10,
      },
      crosshair: { mode: CrosshairMode.Normal },
    });
    const series = chart.addSeries(CandlestickSeries, {
      upColor: "#41d8b2",
      downColor: "#ff7988",
      wickUpColor: "#41d8b2",
      wickDownColor: "#ff7988",
      borderVisible: false,
      priceFormat: { type: "price", precision: digits, minMove: 10 ** -digits },
    });
    set("Loading candles…");
    inspect(undefined);
    fetch("/api/chart/" + s + "/H4?cutoff=" + t)
      .then((r) => r.json())
      .then((rows: CandlestickData[]) => {
        if (!live) return;
        const last = rows.at(-1);
        if (
          !last ||
          Number(last.time) !== t ||
          (price != null && last.close !== price)
        ) {
          set("No matching archived chart");
          return;
        }
        series.setData(rows);
        if (lines && price && atr)
          for (const d of [-1, 1])
            series.createPriceLine({
              price: price + d * atr,
              color: "#8b9fce",
              lineWidth: 1,
              lineStyle: LineStyle.Dashed,
              title: d > 0 ? "+1 ATR" : "−1 ATR",
            });
        chart.timeScale().setVisibleLogicalRange({
          from: Math.max(0, rows.length - scale),
          to: rows.length + 10,
        });
        chart.subscribeCrosshairMove((e) => {
          if (live)
            inspect(
              (e.seriesData.get(series) as CandlestickData | undefined) ?? last,
            );
        });
        inspect(last);
        set("");
      })
      .catch(() => {
        if (live) set("Chart unavailable");
      });
    return () => {
      live = false;
      chart.remove();
    };
  }, [s, t, scale, lines, price, atr, digits]);
  return (
    <>
      <div className="quoteLine">
        {bar && (
          <>
            {stamp(Number(bar.time))} · O {bar.open.toFixed(digits)} · H{" "}
            {bar.high.toFixed(digits)} · L {bar.low.toFixed(digits)} · C{" "}
            {bar.close.toFixed(digits)}
          </>
        )}
      </div>
      <div className="chart">
        <div ref={ref} style={{ width: "100%", height: "100%" }} />
        {msg && <div className="overlay">{msg}</div>}
      </div>
    </>
  );
}

export default function Command() {
  const [data, set] = useState<Data>(),
    [error, failed] = useState(false),
    [n, step] = useState(() => {
      const h = Number(readParams().get("n"));
      return steps.includes(h as 6 | 12 | 30) ? h : 12;
    }),
    [selected, pick] = useState(
      () => readParams().get("pair")?.toUpperCase() || "",
    ),
    [query, search] = useState(""),
    [filter, change] = useState("All"),
    [compare, setCompare] = useState(false),
    [scale, zoom] = useState(72),
    [lines, toggle] = useState(true);
  useEffect(() => {
    const sync = () => {
      const p = readParams();
      if ((p.get("view") || "command") !== "command") return;
      const h = Number(p.get("n"));
      if (steps.includes(h as 6 | 12 | 30)) step(h);
      const sym = p.get("pair")?.toUpperCase();
      if (sym) {
        change("All");
        search("");
        pick(sym);
      }
    };
    window.addEventListener("popstate", sync);
    return () => window.removeEventListener("popstate", sync);
  }, []);
  const [pins, pin] = useState<string[]>(() => {
    try {
      const a = JSON.parse(localStorage.getItem("fx.pins") || "[]");
      return Array.isArray(a) ? a : [];
    } catch {
      return [];
    }
  });
  useEffect(() => {
    let active = true;
    let timer: number;
    async function load() {
      try {
        const r = await fetch("/api/command", {
          cache: "no-store",
          signal: AbortSignal.timeout(12000),
        });
        const d = await r.json();
        if (!r.ok || !d.batch) throw Error();
        if (active) {
          set(d);
          failed(false);
        }
      } catch {
        if (active) failed(true);
      } finally {
        if (active) timer = window.setTimeout(load, 30000);
      }
    }
    load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, []);
  if (!data)
    return (
      <p>
        {error
          ? "Forecast service unavailable · retrying"
          : "Loading forecast archive…"}
      </p>
    );
  const b = data.batch,
    ops = data.operations,
    ok = ops.healthy && !error;
  const rows = new Map(
    [...b.rows, ...data.restored].map((r) => [r.symbol + r.n, r]),
  );
  const ranks = ok ? (ops.monitor?.rankings[n] ?? []) : [];
  const comparisons = new Map(
    data.pairs.map((k) => [k, compareHorizons(rows, k)]),
  );
  const tabs = compare
    ? ["All", "Aligned", "Conflict", "Single", "Pinned"]
    : ["All", "Signals", "Pinned", "Recovered"];
  const rank = (s: string) => ranks.findIndex((v) => v.symbol === s);
  const has = (r?: Row) =>
    !!r &&
    (!!r.directions.M11 ||
      !!r.directions["M13 selected"] ||
      !!r.directions["Exhaustion + 3"]);
  const list = data.pairs
    .filter((s) => {
      const r = rows.get(s + n);
      return (
        s.includes(query.toUpperCase().replace(/[^A-Z]/g, "")) &&
        (filter === "All" ||
          (compare && comparisons.get(s)?.status === filter) ||
          (filter === "Pinned" && pins.includes(s)) ||
          (filter === "Signals" && has(r)) ||
          (filter === "Recovered" && r?.reconstructed))
      );
    })
    .sort(
      (a, b) =>
        Number(pins.includes(b)) - Number(pins.includes(a)) ||
        (compare
          ? comparisons.get(b)!.active - comparisons.get(a)!.active ||
            a.localeCompare(b)
          : 0) ||
        (rank(a) + 1 || 99) - (rank(b) + 1 || 99) ||
        Number(has(rows.get(b + n))) - Number(has(rows.get(a + n))) ||
        a.localeCompare(b),
    );
  const s = selected || list[0] || "EURUSD",
    r = rows.get(s + n),
    v = r?.directions,
    a = r?.calls.M11,
    opportunity = ranks[rank(s)];
  const px = (value: number) => value.toFixed(s.endsWith("JPY") ? 3 : 5);
  const save = (key: string) => {
    const next = pins.includes(key)
      ? pins.filter((k) => k !== key)
      : [...pins, key];
    pin(next);
    try {
      localStorage.setItem("fx.pins", JSON.stringify(next));
    } catch {
      /* Session only */
    }
  };
  return (
    <div className="command">
      <div className="commandBar">
        <div>
          <b className={ok ? "pos" : "warn"}>
            {!ok ? "STALE" : ops.current ? "PROSPECTIVE" : "PREVIEW"}
          </b>{" "}
          · {stamp(b.cutoff)}
        </div>
        <div className="switch">
          {steps.map((k) => (
            <button
              key={k}
              className={k === n ? "on" : ""}
              onClick={() => step(k)}
            >
              {k} bars
            </button>
          ))}
        </div>
      </div>
      {!ok && (
        <p role="alert" className="warn">
          {error
            ? "Refresh failed. Showing last snapshot."
            : ops.alerts.join(" · ")}{" "}
          Rankings paused.
        </p>
      )}
      <Coverage
        rows={data.coverage}
        original={b.rows.length}
        recovered={data.restored.length}
        total={data.pairs.length * steps.length}
        inspect={(symbol, h) => {
          change("All");
          search("");
          pick(symbol);
          step(h);
          document
            .querySelector(".command .instrument")
            ?.scrollIntoView({ block: "start" });
        }}
      />
      <CaptureAudit capture={error ? null : data.capture} armed={ok} />
      <CurrencyBreakdown
        calls={ok && ops.monitor ? ranks : null}
        n={n}
        current={ops.current}
        inspect={(symbol) => {
          change("All");
          search("");
          pick(symbol);
          document
            .querySelector(".command .instrument")
            ?.scrollIntoView({ block: "start" });
        }}
      />
      <Blotter
        ops={ops}
        ok={ok}
        n={n}
        active={error ? null : (data.active ?? null)}
        inspect={(symbol, h) => {
          change("All");
          search("");
          pick(symbol);
          step(h);
          document
            .querySelector(".command .instrument")
            ?.scrollIntoView({ block: "start" });
        }}
      />
      <div className="commandGrid">
        <section className="roster">
          <div className="cmdLine">
            <h2>
              Watchlist <small>{list.length}</small>
            </h2>
            <input
              aria-label="Search pairs"
              placeholder="Find pair"
              value={query}
              onChange={(e) => {
                search(e.target.value);
                pick("");
              }}
            />
          </div>
          <div className="cmdTabs rosterMode">
            {[false, true].map((mode) => (
              <button
                key={String(mode)}
                className={compare === mode ? "on" : ""}
                aria-pressed={compare === mode}
                onClick={() => {
                  if (mode === compare) return;
                  setCompare(mode);
                  if (filter !== "Pinned") change("All");
                  pick(list.length ? s : "");
                }}
              >
                {mode ? "M11 by horizon" : "By engine"}
              </button>
            ))}
          </div>
          <div className="cmdTabs">
            {tabs.map((k) => (
              <button
                key={k}
                className={filter === k ? "on" : ""}
                onClick={() => {
                  change(k);
                  pick("");
                }}
              >
                {k}
              </button>
            ))}
          </div>
          <div className="rosterHead">
            <span />
            <span>Pair</span>
            {compare ? (
              steps.map((h) => (
                <span key={h} className={n === h ? "pos" : ""}>
                  {h} bars
                </span>
              ))
            ) : (
              <>
                <span>M11</span>
                <span>M13</span>
                <span>Turn</span>
              </>
            )}
          </div>
          <div className="rosterRows">
            {list.map((k) => {
              const q = rows.get(k + n);
              const comparison = comparisons.get(k)!;
              return (
                <div key={k} className={k === s ? "picked" : ""}>
                  <button
                    aria-label={(pins.includes(k) ? "Unpin " : "Pin ") + k}
                    onClick={() => save(k)}
                    className={pins.includes(k) ? "warn" : ""}
                  >
                    {pins.includes(k) ? "★" : "☆"}
                  </button>
                  {compare ? (
                    <>
                      <button
                        className="comparePair"
                        onClick={() => pick(k)}
                        aria-label={"Inspect " + k}
                      >
                        <strong>{pair(k)}</strong>
                        <small
                          className={
                            comparison.status === "Conflict" ? "warn" : "dim"
                          }
                        >
                          {comparison.status}
                        </small>
                      </button>
                      {comparison.cells.map(
                        ({ n: h, direction: d, recovered }) => (
                          <button
                            key={h}
                            aria-label={
                              k +
                              " " +
                              h +
                              " bars " +
                              (recovered
                                ? "reconstructed"
                                : d == null
                                  ? "missing"
                                  : side(d))
                            }
                            className={
                              "horizonCell " +
                              (h === n ? "focusHorizon " : "") +
                              (d === 1 ? "pos" : d === -1 ? "neg" : "dim")
                            }
                            onClick={() => {
                              pick(k);
                              step(h);
                            }}
                          >
                            {recovered ? "—*" : side(d)}
                          </button>
                        ),
                      )}
                    </>
                  ) : (
                    <button
                      className="pairButton"
                      onClick={() => pick(k)}
                      aria-label={"Inspect " + k}
                    >
                      <strong>
                        {pair(k)}
                        {q?.reconstructed ? " *" : ""}
                      </strong>
                      {["M11", "M13 selected", "Exhaustion + 3"].map((name) => {
                        const d = q?.directions[name];
                        return (
                          <span
                            key={name}
                            className={d ? (d > 0 ? "pos" : "neg") : "dim"}
                          >
                            {side(d)}
                          </span>
                        );
                      })}
                    </button>
                  )}
                </div>
              );
            })}
            {!list.length && (
              <p>
                {filter === "Pinned"
                  ? "No matching pins. Use ☆ to pin a pair."
                  : "No matching pairs."}
              </p>
            )}
          </div>
          {compare ? (
            <p>
              Aligned means at least two original calls agree and none oppose.
              Conflict means both directions occur. Skip is an abstention. —
              missing · —* reconstructed and excluded. Select a cell to inspect
              that horizon. Overlapping horizons share price moves.
            </p>
          ) : (
            <p>
              Turn = exhaustion watch. * Calendar reconstruction, excluded from
              ranking and forward results. A dash means unavailable.
            </p>
          )}
        </section>
        <section className="instrument">
          <div className="cmdLine">
            <div>
              <small>H4 · {r?.regime ?? "Unavailable"}</small>
              <h2>
                {pair(s)} <strong>{r ? px(r.price) : "—"}</strong>
              </h2>
            </div>
            <div className="cmdTabs">
              {[36, 72, 180].map((k) => (
                <button
                  key={k}
                  className={scale === k ? "on" : ""}
                  onClick={() => zoom(k)}
                >
                  {k}H4
                </button>
              ))}
              <button
                aria-pressed={lines}
                className={lines ? "on" : ""}
                onClick={() => toggle(!lines)}
              >
                ± ATR
              </button>
              <a
                className="chartExpand"
                target="_blank"
                rel="noopener noreferrer"
                aria-label={`Open ${pair(s)} full screen chart`}
                href={
                  "?" +
                  new URLSearchParams({
                    view: "chart",
                    pair: s,
                    frame: "H4",
                    cutoff: String(b.cutoff),
                    scale: String(scale),
                    atr: lines ? "1" : "0",
                    ...(r?.price != null ? { price: String(r.price) } : {}),
                    ...(r?.atr != null ? { atrValue: String(r.atr) } : {}),
                  }).toString()
                }
              >
                Full screen ↗
              </a>
            </div>
          </div>
          <Chart
            s={s}
            t={b.cutoff}
            price={r?.price}
            atr={r?.atr}
            lines={lines}
            scale={scale}
          />
          <div className="cmdStats">
            {[
              ["M11 · " + n + " bars", side(v?.M11)],
              ["Peak ATR", num(a?.peak)],
              [
                "Net win",
                a?.win == null ? "—" : (100 * a.win).toFixed(1) + "%",
              ],
              ["Net ATR", num(a?.net)],
              ["Cost ATR", num(r?.cost)],
            ].map(([label, value]) => (
              <div key={label}>
                <small>{label}</small>
                <b>{value}</b>
              </div>
            ))}
          </div>
          <div className="cmdDetail">
            <b>
              {r?.reconstructed
                ? "Reconstructed · research only"
                : opportunity
                  ? "Rank " + (rank(s) + 1) + " · " + opportunity.reason
                  : !ok
                    ? "Rank unavailable"
                    : has(r)
                      ? "Watch only"
                      : "No active setup"}
            </b>
            {r && (
              <p>
                {v?.M11 || v?.["M13 selected"]
                  ? "Immediate model entry at next close " +
                    stamp(data.dates[0]) +
                    ". "
                  : ""}
                {v?.["Exhaustion + 3"]
                  ? "Reversal watch requires two improving closes and a 0.5 ATR recovery by " +
                    stamp(data.dates[2]) +
                    ". Enter at the following close or skip if unconfirmed. "
                  : ""}
                {has(r) ? "Checkpoint " + stamp(data.dates[n - 1]) + ". " : ""}
                ATR {px(r.atr)}. Chart bands show volatility around the signal
                close, not executable targets.
              </p>
            )}
            <small>
              {steps
                .map(
                  (k) => k + " bars " + side(rows.get(s + k)?.directions.M11),
                )
                .join("  ·  ")}{" "}
              · M11
            </small>
          </div>
        </section>
      </div>
      <PairHistory
        key={s + n + ":" + b.cutoff}
        symbol={s}
        n={n}
        cutoff={b.cutoff}
      />
      <div className="commandBar">
        <span>
          {data.settled} settled · {data.pending} pending · {data.gaps}{" "}
          unresolved · Estimates use modeled costs. No live orders.
        </span>
        <a
          href={`?view=lab&model=unified&n=${n}`}
          onClick={(e) => {
            if (isPlainLeftClick(e)) {
              e.preventDefault();
              navigateUrl({ view: "lab", model: "unified", n });
            }
          }}
        >
          Inspect rankings and evidence →
        </a>
      </div>
    </div>
  );
}

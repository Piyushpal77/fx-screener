import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  createChart,
  CandlestickSeries,
  ColorType,
  CrosshairMode,
} from "lightweight-charts";
import "./style.css";
import EngineView, { type Engines } from "./Engines";
import Trades from "./Trades";
type Signal = {
  Momentum: number;
  momentum: number;
  atr: number;
  close: number;
  ma: number;
  groups?: string[];
  rank?: number;
  previous: number | null;
  [k: string]: any;
};
type Row = {
  data: Signal | null;
  source: string;
  error: string;
  first: number;
  last: number;
  count: number;
};
type Frame = {
  engines: Engines;
  rows: Record<string, Row>;
  cutoff: number;
  issued: number;
  kind: string;
  strength: Record<string, number>;
};
type Terminal = {
  frames: Record<string, Frame>;
  worker: { last: number };
  version: string;
  sources: {
    series: string;
    checked: number;
    error: string;
    received: number;
  }[];
  steps: Record<string, number[]>;
  names: string[];
  study: { until: string; rows: any[] };
  cycles: any[];
  forward: any[];
};
const tabs = [
  "Command centre",
  "Benchmarks",
  "Forward record",
  "Data health",
  "Prediction lab",
  "Entry & exit",
];
const labels = [
  "All instruments",
  "Top 3",
  "Top 5",
  "Top 10",
  "Threshold",
  "Hybrid",
  "Changed",
];
const stamp = (x: number) =>
  x ? new Date(x * 1000).toISOString().slice(0, 16).replace("T", " ") : "—";
const pair = (s: string) =>
  s.length === 6 && s === s.toUpperCase()
    ? s.slice(0, 3) + "/" + s.slice(3)
    : s;
const fmt = (n: number) => n.toFixed(n > 10 ? 3 : 5);
const tone = (n: number) => (n > 0 ? "pos" : n < 0 ? "neg" : "");
function Dir({ n }: { n?: number | null }) {
  return n == null ? (
    <span className="dim">—</span>
  ) : (
    <span className={tone(n)}>
      {n > 0 ? "↗ Bullish" : n < 0 ? "↘ Bearish" : "Flat"}
    </span>
  );
}
function Plot({ s, f, version }: { s: string; f: string; version: number }) {
  const el = useRef<HTMLDivElement>(null);
  const [msg, set] = useState("Loading candles…");
  useEffect(() => {
    let live = true;
    const chart = createChart(el.current!, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#111b29" },
        textColor: "#8d9fb7",
        fontSize: 11,
      },
      timeScale: { timeVisible: f === "H4", borderVisible: false },
      rightPriceScale: { borderVisible: false },
      grid: {
        vertLines: { color: "#192536" },
        horzLines: { color: "#202d3d" },
      },
      crosshair: { mode: CrosshairMode.Normal },
    });
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: "#41d8b2",
      downColor: "#ff7988",
      borderVisible: false,
      wickUpColor: "#41d8b2",
      wickDownColor: "#ff7988",
      priceFormat: { type: "price", precision: 5, minMove: 0.00001 },
    });
    set("Loading candles…");
    fetch("/api/chart/" + s + "/" + f)
      .then((r) => r.json())
      .then((d) => {
        if (live) {
          if (!Array.isArray(d) || !d.length) {
            set("No verified spot candles");
            return;
          }
          candles.setData(d);
          chart
            .timeScale()
            .setVisibleLogicalRange({ from: d.length - 74, to: d.length + 3 });
          set("");
        }
      })
      .catch(() => {
        if (live) set("Chart unavailable");
      });
    return () => {
      live = false;
      chart.remove();
    };
  }, [s, f, version]);
  return (
    <div className="chart">
      <div style={{ height: "100%", width: "100%" }} ref={el} />
      {msg && <div className="overlay">{msg}</div>}
    </div>
  );
}
function App() {
  const [data, load] = useState<Terminal>(),
    [error, fail] = useState(""),
    [f, frame] = useState("H4"),
    [s, pick] = useState("EURUSD"),
    [tab, go] = useState(
      () =>
        (({ lab: 4, trades: 5 }) as Record<string, number>)[
          new URLSearchParams(location.search).get("view") || ""
        ] ?? 0,
    ),
    [group, choose] = useState(labels[0]),
    [method, setMethod] = useState("Momentum"),
    [subset, setSubset] = useState(labels[0]),
    [search, query] = useState(""),
    [step, checkpoint] = useState(1);
  useEffect(() => {
    let active = true;
    const refresh = () =>
      fetch("/api/terminal?" + new URLSearchParams({ method, group: subset }))
        .then((r) => {
          if (!r.ok) throw Error();
          return r.json();
        })
        .then((d) => {
          if (active) {
            load(d);
            fail("");
          }
        })
        .catch(() => {
          if (active)
            fail(
              "Waiting for the local forecast store · retrying automatically",
            );
        });
    refresh();
    const id = setInterval(refresh, 30000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [method, subset]);
  if (!data) return <main>{error || "Opening FX Research…"}</main>;
  const cur = data.frames[f],
    rows = cur.rows,
    r = rows[s].data,
    keys = Object.keys(rows),
    ready = keys.filter((k) => rows[k].data);
  const changed = (x: Signal | null) =>
    x && x.previous != null && x.previous !== x.Momentum;
  const filtered = keys
    .filter(
      (k) =>
        k.toUpperCase().includes(search.toUpperCase().replace("/", "")) &&
        (group === labels[0] ||
          (group === "Changed"
            ? changed(rows[k].data)
            : rows[k].data?.groups?.includes(group))),
    )
    .sort((a, b) => (rows[a].data?.rank ?? 999) - (rows[b].data?.rank ?? 999));
  const fresh = Date.now() / 1000 - data.worker.last < 100;
  const study =
    data.study.rows?.filter((a) => a.frame === f && a.step === step) ?? [];
  const bar = (n: number) => (
    <span className={tone(n)}>
      {n > 0 ? "+" : ""}
      {n.toFixed(2)}
    </span>
  );
  return (
    <>
      <header>
        <b className="brand">
          <svg width="30" height="28" viewBox="0 0 30 28" fill="none">
            <path
              d="M1 24L12 5H20L9 24ZM15 24L26 5"
              stroke="#45dcbb"
              strokeWidth="3"
            />
          </svg>
          FX <span>Research</span>
        </b>
        <nav>
          {tabs.map((t, i) => (
            <button
              key={t}
              className={i === tab ? "active" : ""}
              onClick={() => go(i)}
            >
              {t}
            </button>
          ))}
        </nav>
        <small className={fresh ? "pos" : "warn"}>
          ● {fresh ? "Worker online" : "Worker idle"}
        </small>
      </header>
      <main>
        {error && <p className="warn">{error}</p>}
        <div className="line">
          <div>
            <small>
              LOCAL RESEARCH /{" "}
              {(tab === 5
                ? "Execution research"
                : tab === 4
                  ? cur.engines?.versions?.join(" + ") || "Experimental"
                  : data.version
              ).toUpperCase()}
            </small>
            <h1>{tabs[tab]}</h1>
          </div>
          <div className="switch">
            {["H4", "D1"].map((k) => (
              <button
                key={k}
                className={k === f ? "on" : ""}
                onClick={() => {
                  frame(k);
                  checkpoint(1);
                }}
              >
                {k} · {k === "H4" ? "Short swing" : "Medium swing"}
              </button>
            ))}
          </div>
        </div>
        {tab !== 5 && (
          <div className="status">
            <span>
              <strong>
                {ready.length} / {keys.length}
              </strong>{" "}
              baseline eligible
            </span>
            <span>
              Cutoff <strong>{stamp(cur.cutoff)} UTC</strong>
            </span>
            <span>
              Run{" "}
              <strong>
                {(tab === 4
                  ? Object.values(cur.engines?.core || {})[0]?.origin
                  : cur.kind) || "Pending"}
              </strong>
            </span>
            <span>Gross research · before costs</span>
          </div>
        )}
        {tab === 5 && <Trades key={f} frame={f} keys={keys} />}
        {tab === 0 && (
          <>
            <section className="ribbon">
              <small>
                G8 STRENGTH
                <br />6 bars / ATR
              </small>
              {["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"].map(
                (c) => {
                  const n = cur.strength[c];
                  return (
                    <div key={c}>
                      <b>{c}</b> {n == null ? "—" : bar(n)}
                      <div className="track">
                        <i
                          style={{
                            width: Math.min(Math.abs(n || 0) * 18, 50) + "%",
                            background: n > 0 ? "#42dcb2" : "#ff7988",
                            left: n > 0 ? "50%" : "auto",
                            right: n <= 0 ? "50%" : "auto",
                          }}
                        />
                      </div>
                    </div>
                  );
                },
              )}
            </section>
            <div className="grid">
              <section>
                <div className="line pad">
                  <h2>Momentum watchlist</h2>
                  <input
                    aria-label="Find instrument"
                    placeholder="Find pair…"
                    value={search}
                    onChange={(e) => query(e.target.value)}
                  />
                </div>
                <div className="filters">
                  {labels.map((l) => (
                    <button
                      key={l}
                      onClick={() => choose(l)}
                      className={l === group ? "on" : ""}
                    >
                      {l}
                    </button>
                  ))}
                </div>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Instrument",
                          "H4",
                          "Daily",
                          "Alignment",
                          "Move / ATR",
                        ].map((l) => (
                          <th key={l}>{l}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {filtered.map((k) => {
                        const a = data.frames.H4.rows[k].data?.Momentum,
                          b = data.frames.D1.rows[k].data?.Momentum,
                          x = rows[k].data;
                        return (
                          <tr
                            key={k}
                            className={k === s ? "selected" : ""}
                            onClick={() => pick(k)}
                          >
                            <td>
                              <button onClick={() => pick(k)}>
                                {pair(k)} {changed(x) && "◆"}
                              </button>
                            </td>
                            <td>
                              <Dir n={a} />
                            </td>
                            <td>
                              <Dir n={b} />
                            </td>
                            <td>
                              {a == null || b == null
                                ? "—"
                                : !a || !b
                                  ? "Partial"
                                  : a === b
                                    ? "Aligned"
                                    : "Conflict"}
                            </td>
                            <td>{x ? bar(x.momentum) : "—"}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  {!filtered.length && <p>No matching forecasts this cycle.</p>}
                </div>
                <p>
                  ◆ Direction changed · Ranked by absolute six-bar move / ATR.
                  Alignment has no weight.
                </p>
              </section>
              <section>
                <div className="line pad">
                  <h2>
                    {pair(s)}{" "}
                    <small>
                      {f} · {rows[s].source || "Spot"}
                    </small>
                  </h2>
                  <b>{r ? fmt(r.close) : "—"}</b>
                </div>
                <Plot s={s} f={f} version={rows[s].last} />
                {r ? (
                  <>
                    <div className="stats">
                      <div>
                        ATR · 14<b>{fmt(r.atr)}</b>
                      </div>
                      <div>
                        Mean · 20<b>{fmt(r.ma)}</b>
                      </div>
                      <div>
                        Momentum
                        <b>
                          <Dir n={r.Momentum} />
                        </b>
                      </div>
                    </div>
                    <p>
                      Selection · {r.groups?.join(" / ") || "None"}{" "}
                      {r.previous != null && (
                        <>
                          {" "}
                          · Previous <Dir n={r.previous} />
                        </>
                      )}
                    </p>
                    <div className="signals">
                      {data.names.map((n) => (
                        <div key={n}>
                          {n}
                          <Dir n={r[n]} />
                        </div>
                      ))}
                    </div>
                  </>
                ) : (
                  <p className="warn">{rows[s].error}</p>
                )}
              </section>
            </div>
            <section className="line pad bottom">
              <h2>Development study</h2>
              <span>
                Momentum · next bar ·{" "}
                {study.length
                  ? data.study.rows.find(
                      (a) =>
                        a.frame === f && a.step === 1 && a.name === "Momentum",
                    )?.hit + "% direction accuracy"
                  : "Pending"}
              </span>
              <button onClick={() => go(1)}>Compare benchmarks →</button>
            </section>
          </>
        )}
        {tab === 1 && (
          <section className="pad">
            <h2>
              Historical development · before {data.study.until || "pending"}
            </h2>
            <p>
              Gross signed price change by completed bar count. Only directional
              calls are scored. Samples overlap and coverage varies. The final
              column compares each method to momentum on matching calls only.
            </p>
            <div className="filters">
              {data.steps[f].map((n) => (
                <button
                  className={step === n ? "on" : ""}
                  key={n}
                  onClick={() => checkpoint(n)}
                >
                  {n} bars
                </button>
              ))}
            </div>
            <Results items={study} />
          </section>
        )}
        {tab === 2 && (
          <section className="pad">
            <h2>Forward outcomes · {f}</h2>
            <p>
              <select
                aria-label="Benchmark"
                value={method}
                onChange={(e) => setMethod(e.target.value)}
              >
                {data.names.map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>{" "}
              <select
                aria-label="Momentum selection"
                value={subset}
                onChange={(e) => setSubset(e.target.value)}
              >
                {labels.slice(0, -1).map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>{" "}
              · Selection based on momentum
            </p>
            <Results items={data.forward.filter((a) => a.frame === f)} />
            <h2>Macro capture · prospective only</h2>
            <p>
              {data.sources?.map((x) => (
                <span key={x.series}>
                  {x.series} · {x.error || stamp(x.received)} UTC　
                </span>
              ))}
            </p>
            <h2>Capture log · UTC</h2>
            <table>
              <thead>
                <tr>
                  <th>Scheduled</th>
                  <th>Recorded</th>
                  <th>Origin</th>
                  <th>Forecasts</th>
                </tr>
              </thead>
              <tbody>
                {data.cycles
                  .filter((a) => a.frame === f)
                  .map((a) => (
                    <tr key={a.cutoff}>
                      <td>{stamp(a.cutoff)}</td>
                      <td>{stamp(a.issued)}</td>
                      <td>{a.kind}</td>
                      <td>{a.n}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
            <p>
              Startup snapshots and reconstructions never count as prospective
              results.
            </p>
          </section>
        )}
        {tab === 3 && (
          <section className="pad scroll health">
            <table>
              <thead>
                <tr>
                  {[
                    "Instrument",
                    "Yahoo symbol",
                    "Bars",
                    "First UTC",
                    "Last UTC",
                    "Status",
                  ].map((t) => (
                    <th key={t}>{t}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {keys.map((k) => {
                  const x = rows[k];
                  return (
                    <tr
                      key={k}
                      onClick={() => {
                        pick(k);
                        go(0);
                      }}
                    >
                      <td>{pair(k)}</td>
                      <td>{x.source || "—"}</td>
                      <td>{x.count}</td>
                      <td>{stamp(x.first)}</td>
                      <td>{stamp(x.last)}</td>
                      <td className={x.error ? "warn" : "pos"}>
                        {x.error || "Available"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </section>
        )}
        {tab === 4 && (
          <EngineView
            sources={data.sources}
            engines={cur.engines}
            keys={keys}
            s={s}
            pick={pick}
            subset={subset}
            change={setSubset}
            labels={labels}
          />
        )}
        <footer>
          Yahoo Finance · Completed candles only · Research baseline ·{" "}
          <a
            href="https://www.tradingview.com/"
            target="_blank"
            rel="noreferrer"
          >
            TradingView Lightweight Charts™ · Copyright (c) 2026 TradingView,
            Inc.
          </a>
        </footer>
      </main>
    </>
  );
}
function Results({ items }: { items: any[] }) {
  return items.length ? (
    <table>
      <thead>
        <tr>
          <th>Method / origin</th>
          <th>Bars</th>
          <th>Observations</th>
          <th>Direction accuracy</th>
          <th>Mean gross</th>
          {items[0].paired != null && <th>vs momentum · pp</th>}
        </tr>
      </thead>
      <tbody>
        {items.map((a) => (
          <tr key={(a.name || a.kind) + a.step}>
            <td>{a.name || a.kind}</td>
            <td>{a.step}</td>
            <td>{a.n || a.observations}</td>
            <td>{a.hit}%</td>
            <td className={tone(a.gross)}>{a.gross}%</td>
            {a.paired != null && (
              <td
                title={a.paired + " matched calls"}
                className={tone(a.excess)}
              >
                {a.excess ?? "—"}
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  ) : (
    <p>No scored observations yet.</p>
  );
}
createRoot(document.getElementById("root")!).render(<App />);

import { lazy, Suspense, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Plot from "./Plot";
import Validation from "./Validation";
import Integrity from "./Integrity";
import "./style.css";
import EngineView, { type Engines } from "./Engines";
import Horizons from "./Horizons";
import Trades from "./Trades";
import Evidence, { delta, models, ModelPicker, type Model } from "./Evidence";
import { isPlainLeftClick, navigateUrl, readParams } from "./nav";
const Command = lazy(() => import("./Command"));
const FullChart = lazy(() => import("./FullChart"));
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
  previous: Record<
    string,
    Partial<
      Record<
        Model,
        { direction: number; groups: string[]; rank: number | null }
      >
    >
  >;
  prior: number | null;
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
  "Baseline",
  "Benchmarks",
  "Forward record",
  "Data health",
  "Prediction lab",
  "Entry & exit",
  "Evidence",
  "Validation",
  "Diagnostics",
  "Command centre",
];
const views = [
  "centre",
  "benchmarks",
  "forward",
  "health",
  "lab",
  "trades",
  "evidence",
  "validation",
  "diagnostics",
  "command",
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
function App() {
  const [model, setModel] = useState<Model>("baseline"),
    [before, until] = useState<number>(),
    [healthOnly, issues] = useState(false);
  const [data, load] = useState<Terminal>(),
    [error, fail] = useState(""),
    [f, frame] = useState("H4"),
    [rawSymbol, pick] = useState(
      () => readParams().get("pair")?.toUpperCase() || "EURUSD",
    ),
    [tab, navigate] = useState(() =>
      Math.max(0, views.indexOf(readParams().get("view") || "command")),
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
  useEffect(() => {
    const onPop = () => {
      const p = readParams();
      navigate(Math.max(0, views.indexOf(p.get("view") || "command")));
      const sym = p.get("pair")?.toUpperCase();
      if (sym && (!data || data.frames[f]?.rows[sym])) pick(sym);
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, [data, f]);
  if (!data) return <main>{error || "Opening FX Research…"}</main>;
  const cur = data.frames[f],
    rows = cur.rows,
    s = rows[rawSymbol] ? rawSymbol : "EURUSD",
    r = rows[s].data,
    keys = Object.keys(rows),
    ready = keys.filter((k) => rows[k].data);
  function go(i: number, t?: number) {
    navigate(i);
    until(t);
    history.replaceState(null, "", "?view=" + views[i]);
    if (i === 0) {
      choose(labels[0]);
      query("");
    }
    if (i === 4) setSubset(labels[0]);
    window.scrollTo(0, 0);
  }
  function call(k: string, h = f) {
    const view = data!.frames[h],
      base = view.rows[k].data;
    if (!base) return null;
    if (model !== "baseline") return view.engines?.[model]?.[k]?.data ?? null;
    return {
      direction: base.Momentum,
      rank: base.rank ?? null,
      groups: base.groups || [],
      score: base.momentum,
    };
  }
  const changes = (k: string) => delta(call(k), cur.previous?.[k]?.[model]);
  const active = keys.filter((k) => call(k));
  const up = active.filter((k) => call(k)!.direction > 0).length,
    down = active.filter((k) => call(k)!.direction < 0).length;
  const conflict = keys.filter(
    (k) =>
      (call(k, "H4")?.direction || 0) * (call(k, "D1")?.direction || 0) < 0,
  );
  const changeCount = active.filter((k) => changes(k).length).length;
  const rank = (k: string) => call(k)?.rank ?? 999;
  const filtered = keys
    .filter(
      (k) =>
        k.toUpperCase().includes(search.toUpperCase().replace("/", "")) &&
        (group === labels[0] ||
          (group === "Changed"
            ? changes(k).length
            : group === "Conflict"
              ? conflict.includes(k)
              : call(k)?.groups.includes(group))),
    )
    .sort((a, b) => rank(a) - rank(b));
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
          {[9, 0, 1, 2, 3, 4, 5, 6, 7, 8].map((i) => (
            <button
              key={i}
              className={i === tab ? "active" : ""}
              onClick={() => go(i)}
            >
              {tabs[i]}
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
              {(tab === 9
                ? "H4 · G8 FX"
                : tab === 8
                  ? "Data integrity · research only"
                  : tab === 7
                    ? "Frozen core · gross only"
                    : tab === 5
                      ? "Execution research"
                      : tab === 4 ||
                          (model !== "baseline" && (tab === 0 || tab === 6))
                        ? cur.engines?.versions?.join(" + ") || "Experimental"
                        : data.version
              ).toUpperCase()}
            </small>
            <h1>{tabs[tab]}</h1>
          </div>
          {tab === 9 ? (
            <a
              href="?view=lab&model=unified"
              onClick={(e) => {
                if (isPlainLeftClick(e)) {
                  e.preventDefault();
                  navigateUrl({ view: "lab", model: "unified" });
                }
              }}
            >
              Performance monitor →
            </a>
          ) : (
            <div className="switch">
              {["H4", "D1"].map((k) => (
                <button
                  key={k}
                  className={k === f ? "on" : ""}
                  onClick={() => {
                    frame(k);
                    until(undefined);
                    checkpoint(1);
                  }}
                >
                  {k} · {k === "H4" ? "Short swing" : "Medium swing"}
                </button>
              ))}
            </div>
          )}
        </div>
        {tab === 9 && (
          <Suspense fallback={<p>Opening forecasts…</p>}>
            <Command />
          </Suspense>
        )}
        {tab < 8 && (f === "D1" || tab === 0) && (
          <div className="d1note">
            <span>
              D1 close timing is under review. Treat daily results and alignment
              as provisional.
            </span>
            <button onClick={() => go(8)}>Inspect D1 data →</button>
          </div>
        )}
        {tab === 8 && <Integrity symbol={s} pick={pick} frame={f} />}
        {tab === 7 && <Validation frame={f} key={f} />}
        {tab < 5 || tab === 6 ? (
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
                {(tab === 4 ||
                (model !== "baseline" && (tab === 0 || tab === 6))
                  ? Object.values(cur.engines?.core || {})[0]?.origin
                  : cur.kind) || "Pending"}
              </strong>
            </span>
            <span>Gross research · before costs</span>
          </div>
        ) : null}
        {tab === 6 && (
          <Evidence
            key={f}
            symbol={s}
            pick={pick}
            keys={keys}
            frame={f}
            steps={data.steps[f]}
            model={model}
            setModel={setModel}
            before={before}
            reset={() => until(undefined)}
            refresh={cur.issued}
            open={go}
          />
        )}
        {tab === 5 && (
          <Trades key={f} symbol={s} pair={pick} frame={f} keys={keys} />
        )}
        {tab === 0 && (
          <>
            <section className="overview">
              <ModelPicker value={model} set={setModel} />
              <div>
                <small>
                  {f} breadth · {active.length} eligible
                </small>
                <b>
                  <span className="pos">↗ {up}</span> ·{" "}
                  <span className="neg">↘ {down}</span> ·{" "}
                  {active.length - up - down} flat
                </b>
                <div className="breadth">
                  <i
                    style={{ width: (100 * up) / (active.length || 1) + "%" }}
                  />
                  <i
                    style={{ width: (100 * down) / (active.length || 1) + "%" }}
                  />
                </div>
              </div>
              <button
                onClick={() => {
                  query("");
                  choose("Changed");
                }}
              >
                <small>Direction or selection</small>
                <b>
                  {cur.prior && active.some((k) => cur.previous?.[k]?.[model])
                    ? changeCount
                    : "—"}{" "}
                  changed →
                </b>
              </button>
              <button
                onClick={() => {
                  query("");
                  choose("Conflict");
                }}
              >
                <small>H4 vs daily</small>
                <b>
                  {active.some((k) => call(k, "H4") && call(k, "D1"))
                    ? conflict.length
                    : "—"}{" "}
                  conflicts →
                </b>
              </button>
              <button onClick={() => go(6)}>
                <small>Stored decisions</small>
                <b>{pair(s)} evidence →</b>
              </button>
            </section>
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
                  <h2>{models[model]} watchlist</h2>
                  <input
                    aria-label="Find instrument"
                    placeholder="Find pair…"
                    value={search}
                    onChange={(e) => query(e.target.value)}
                  />
                </div>
                <div className="filters">
                  {[...labels, "Conflict"].map((l) => (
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
                          model === "baseline" ? "Move / ATR" : "Score",
                        ].map((l) => (
                          <th key={l}>{l}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {filtered.map((k) => {
                        const a = call(k, "H4")?.direction,
                          b = call(k, "D1")?.direction,
                          x = call(k);
                        return (
                          <tr
                            key={k}
                            className={k === s ? "selected" : ""}
                            onClick={() => pick(k)}
                          >
                            <td>
                              <button onClick={() => pick(k)}>
                                {pair(k)}{" "}
                                {changes(k).length > 0 && (
                                  <span
                                    className="warn"
                                    title={changes(k).join(" · ")}
                                  >
                                    ◆
                                  </span>
                                )}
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
                            <td>{x ? bar(x.score) : "—"}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  {!filtered.length && <p>No matching forecasts this cycle.</p>}
                </div>
                <p>
                  ◆ Direction or membership changed since{" "}
                  {stamp(cur.prior || 0)} UTC. Ranked by{" "}
                  {model === "baseline"
                    ? "absolute six-bar move / ATR"
                    : "strength"}
                  . Alignment has no weight.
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
                <div className="filters">
                  <button onClick={() => go(4)}>Prediction lab →</button>
                  <button onClick={() => go(5)}>Entry & exit →</button>
                  <button onClick={() => go(6)}>Decision history →</button>
                </div>
                <Plot s={s} f={f} version={rows[s].last} />
                <div className="dual">
                  {["H4", "D1"].map((h) => {
                    const x = call(s, h),
                      e =
                        model === "baseline"
                          ? null
                          : data.frames[h].engines?.[model]?.[s];
                    return (
                      <div key={h}>
                        <small>
                          {h} · {stamp(data.frames[h].cutoff)} UTC
                        </small>
                        <b>
                          <Dir n={x?.direction} />{" "}
                          {x?.rank ? " · #" + x.rank : ""}
                        </b>
                        <small>
                          {x
                            ? x.groups.join(" / ") || "No selection"
                            : data.frames[h].rows[s].error ||
                              e?.reason ||
                              "No forecast"}
                        </small>
                        {e?.data && (
                          <small>
                            Move{" "}
                            {e.data.magnitude == null
                              ? "—"
                              : fmt(e.data.magnitude)}{" "}
                            · 0.5 ATR onset {e.data.path?.onset ?? "—"} bars
                          </small>
                        )}
                      </div>
                    );
                  })}
                </div>
                {changes(s).length > 0 && (
                  <p className="warn">Changed · {changes(s).join(" · ")}</p>
                )}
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
                    <p>Baseline benchmarks · {f}</p>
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
                      <td>
                        <button
                          onClick={() => {
                            setModel("baseline");
                            go(6, a.cutoff);
                          }}
                        >
                          {stamp(a.cutoff)} ↗
                        </button>
                      </td>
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
          <>
            <section className="line pad bottom">
              <h2>
                {keys.length - ready.length} unavailable · {f}
              </h2>
              <small>Heartbeat {stamp(data.worker.last)} UTC</small>
              <button
                className={healthOnly ? "on" : ""}
                onClick={() => issues(!healthOnly)}
              >
                {healthOnly ? "Show all" : "Issues only"}
              </button>
            </section>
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
                      "Core",
                      "USD macro",
                    ].map((t) => (
                      <th key={t}>{t}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {keys
                    .filter((k) => !healthOnly || rows[k].error)
                    .map((k) => {
                      const x = rows[k];
                      return (
                        <tr
                          key={k}
                          onClick={() => {
                            pick(k);
                            go(0);
                          }}
                        >
                          <td>
                            <button>{pair(k)} ↗</button>
                          </td>
                          <td>{x.source || "—"}</td>
                          <td>{x.count}</td>
                          <td>{stamp(x.first)}</td>
                          <td>{stamp(x.last)}</td>
                          <td className={x.error ? "warn" : "pos"}>
                            {x.error || "Available"}
                          </td>
                          {(["core", "macro"] as const).map((m) => {
                            const item = cur.engines?.[m]?.[k];
                            return (
                              <td key={m}>
                                {item?.data ? "Recorded" : item?.reason || "—"}
                              </td>
                            );
                          })}
                        </tr>
                      );
                    })}
                </tbody>
              </table>
            </section>
          </>
        )}
        {tab === 4 && f === "H4" && <Horizons />}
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
createRoot(document.getElementById("root")!).render(
  readParams().get("view") === "chart" ? (
    <Suspense fallback={<div className="fullChartPage" />}>
      <FullChart />
    </Suspense>
  ) : (
    <App />
  ),
);

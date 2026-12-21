import { useState, useEffect } from "react";
type Lane = {
  variant: number;
  style: string;
  signals: number;
  fills: number;
  closed: number;
  active: number;
  expired: number;
  waiting: number;
  blocked: number;
  missing: number;
  ineligible: number;
  uncertain: number;
  wins: number;
  targets: number;
  stops: number;
  expectancy: number | null;
  open_r: number | null;
  mae: number | null;
  mfe: number | null;
  delay: number | null;
  matched: number;
  edge: number | null;
  best_case: number | null;
  worst_case: number | null;
};
type Trade = {
  forecast: number;
  issued: number;
  side: number;
  entry_time: number | null;
  entry: number | null;
  end_time: number | null;
  state: string;
  gross: number | null;
  mark: number | null;
  minutes: number;
  risk: number;
  atr: number;
  mfe: number;
  mae: number;
};
type Study = {
  files: { symbol: string; frame: string; phase: string; count: number }[];
  key: string;
  complete: boolean;
  windows: Record<string, number[]>;
  variants: string[];
};
type Detail = {
  summary: Lane[];
  trades: Trade[];
  asof: number;
  shortlist: number[][];
};
const periods = [
  "Development",
  "Walk 1",
  "Walk 2",
  "Exit test",
  "Live core",
  "Live macro",
];
const date = (n: number | null) =>
  n ? new Date(n * 1000).toISOString().slice(0, 16).replace("T", " ") : "—";
const fmt = (x: number | null) => (x == null ? "—" : x.toFixed(2));
const value = (x: number | null) => (
  <span className={x == null || !x ? "dim" : x > 0 ? "pos" : "neg"}>
    {fmt(x)}
  </span>
);
const pct = (n: number, d: number) =>
  d ? ((n * 100) / d).toFixed(1) + "%" : "—";
function Header({ names }: { names: string[] }) {
  return (
    <thead>
      <tr>
        {names.map((k) => (
          <th key={k}>{k}</th>
        ))}
      </tr>
    </thead>
  );
}
export default function Trades({
  frame,
  keys,
  symbol,
  pair,
}: {
  symbol: string;
  pair: (x: string) => void;
  frame: string;
  keys: string[];
}) {
  const [phase, period] = useState("Exit test"),
    [target, ratio] = useState(2),
    [policy, mode] = useState("All");
  const [variant, select] = useState(0),
    [style, exit] = useState("ATR"),
    [filter, show] = useState("All states");
  const [data, update] = useState<Detail | null>(null),
    [index, store] = useState<Study>(),
    [error, fail] = useState("");
  const [page, go] = useState(0);
  const [tick, refresh] = useState(0);
  useEffect(() => {
    const id = setInterval(() => refresh((i) => i + 1), 60000);
    return () => clearInterval(id);
  }, []);
  useEffect(() => {
    const ctrl = new AbortController();
    fetch("/api/lab", { signal: ctrl.signal })
      .then((r) => r.json())
      .then(store)
      .catch(() => {
        if (!ctrl.signal.aborted) fail("Study index unavailable");
      });
    return () => ctrl.abort();
  }, [tick]);
  const available = index?.files.some(
    (x) => x.frame === frame && x.symbol === symbol && x.phase === phase,
  );
  useEffect(() => {
    const ctrl = new AbortController();
    update(null);
    fail("");
    go(0);
    show("All states");
    if (!available) return;
    const params = new URLSearchParams({
      phase,
      policy,
      style,
      target: String(target),
      variant: String(variant),
    });
    fetch("/api/lab/" + symbol + "/" + frame + "?" + params, {
      signal: ctrl.signal,
    })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((x) => {
        if (!ctrl.signal.aborted) update(x);
      })
      .catch(() => {
        if (!ctrl.signal.aborted)
          fail("Study unavailable. Retry after the next published checkpoint.");
      });
    return () => ctrl.abort();
  }, [
    frame,
    symbol,
    phase,
    target,
    policy,
    variant,
    style,
    available,
    index?.key,
    phase.startsWith("Live") ? tick : 0,
  ]);
  function choose(v: number) {
    select(v);
    exit("ATR");
  }
  const record = data?.summary.find(
    (a) => a.variant === variant && a.style === style,
  );
  const candidates = data?.summary.filter((a) => a.variant === variant) ?? [];
  const trades =
    data?.trades.filter((a) => filter === "All states" || a.state === filter) ??
    [];
  const live = phase.startsWith("Live");
  const current = index?.variants[variant];
  const noData = live
    ? "No eligible prospective forecasts with verified execution bars yet. Snapshots and reconstructions stay separate."
    : "No eligible study for this symbol and horizon. A verified hourly tape and complete core inputs are required.";
  return (
    <div className="trades">
      <section className="tradeBar">
        <label>
          Instrument
          <select
            aria-label="Instrument"
            value={symbol}
            onChange={(e) => {
              pair(e.target.value);
              choose(0);
            }}
          >
            {keys.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label>
          Research period
          <select
            value={phase}
            onChange={(e) => {
              period(e.target.value);
              choose(0);
            }}
          >
            {periods.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label>
          Overlap
          <select value={policy} onChange={(e) => mode(e.target.value)}>
            <option value="All">Unrestricted</option>
            <option value="Single">One active trade</option>
          </select>
        </label>
        <div>
          <small>Target · ATR</small>
          <div className="filters">
            {[1, 1.5, 2, 3].map((n) => (
              <button
                className={target === n ? "on" : ""}
                key={n}
                onClick={() => {
                  ratio(n);
                  exit("ATR");
                }}
              >
                {n}×
              </button>
            ))}
          </div>
        </div>
        <div>
          <small>
            {live ? phase : "Core · historical"} / {frame}
          </small>
          <br />
          {data
            ? "Through " + date(data.asof) + " UTC"
            : index?.complete
              ? "Study ready"
              : "Building study"}
        </div>
      </section>
      {!record || !data || !index ? (
        <section>
          <p>
            {error || (!index || available ? "Reading scenarios…" : noData)}
          </p>
        </section>
      ) : (
        <>
          <div className="tradeGrid">
            <section>
              <div className="line pad">
                <h2>Entry comparison</h2>
                <small>{record.signals} forecasts · 1 ATR stop</small>
              </div>
              <div className="scroll">
                <table>
                  <Header
                    names={[
                      "Entry rule",
                      "Fill %",
                      "Closed",
                      "Mean R",
                      "Δ vs now",
                    ]}
                  />
                  <tbody>
                    {data.summary
                      .filter((r) => r.style === "ATR")
                      .map((r) => (
                        <tr
                          key={r.variant}
                          className={r.variant === variant ? "selected" : ""}
                          onClick={() => choose(r.variant)}
                        >
                          <td>
                            <button onClick={() => choose(r.variant)}>
                              {index.variants[r.variant]}
                            </button>
                          </td>
                          <td>{pct(r.fills, r.signals)}</td>
                          <td>{r.closed}</td>
                          <td>{value(r.expectancy)}</td>
                          <td title={r.matched + " matched closed trades"}>
                            {value(r.edge)}
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
              <p>
                Early / Standard / Extended · {index.windows[frame].join(" / ")}{" "}
                trading hours. Δ uses the same forecasts where both entries
                closed.
              </p>
            </section>
            <section>
              <div className="line pad">
                <h2>{current}</h2>
                <small>{style}</small>
              </div>
              <div className="kpis">
                {[
                  ["Mean gross R", value(record.expectancy)],
                  ["Win rate", pct(record.wins, record.closed)],
                  ["Triggered", record.fills],
                  ["Still open", record.active],
                  ["Expired", record.expired],
                  ["Blocked", record.blocked],
                  ["Unresolved", record.uncertain],
                  ["Data gaps", record.missing],
                ].map(([k, v]) => (
                  <div key={String(k)}>
                    <small>{k}</small>
                    <b>{v}</b>
                  </div>
                ))}
              </div>
              <p>
                {record.targets} targets · {record.stops} stops ·{" "}
                {record.waiting} waiting · {record.ineligible} ineligible
                <br />
                Unresolved share {pct(record.uncertain, record.fills)} ·
                Stop-first / target-first mean R {fmt(record.worst_case)} /{" "}
                {fmt(record.best_case)}
                <br />
                Average open mark {fmt(record.open_r)} R · Average delay{" "}
                {fmt(record.delay)} elapsed hours
              </p>
              <div className="pad">
                <h2>Exit comparison</h2>
              </div>
              {phase === "Exit test" && data.shortlist.length > 0 ? (
                <div className="filters">
                  {data.shortlist.map(([v, t]) => (
                    <button
                      key={v + "-" + t}
                      className={v === variant && t === target ? "on" : ""}
                      onClick={() => {
                        ratio(t);
                        choose(v);
                      }}
                    >
                      {index.variants[v]} / {t}×
                    </button>
                  ))}
                </div>
              ) : (
                <p>
                  {phase === "Exit test"
                    ? "No entry passed all three earlier screens."
                    : "Alternative exits are reserved for shortlisted entries in the exit test."}
                </p>
              )}
              {candidates.length > 1 && (
                <div className="scroll">
                  <table>
                    <Header
                      names={[
                        "Exit rule",
                        "Closed",
                        "Open",
                        "Mean R",
                        "Win rate",
                      ]}
                    />
                    <tbody>
                      {candidates.map((a) => (
                        <tr
                          className={a.style === style ? "selected" : ""}
                          key={a.style}
                          onClick={() => exit(a.style)}
                        >
                          <td>
                            <button onClick={() => exit(a.style)}>
                              {a.style}
                            </button>
                          </td>
                          <td>{a.closed}</td>
                          <td>{a.active}</td>
                          <td>{value(a.expectancy)}</td>
                          <td>{pct(a.wins, a.closed)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {data.shortlist.length > 0 && candidates.length === 1 && (
                <p>Select a shortlisted entry above to compare seven exits.</p>
              )}
            </section>
          </div>
          <section>
            <div className="line pad">
              <h2>Scenario ledger · {trades.length}</h2>
              <select
                aria-label="Filter state"
                value={filter}
                onChange={(e) => {
                  show(e.target.value);
                  go(0);
                }}
              >
                {[
                  "All states",
                  ...new Set(data.trades.map((t) => t.state)),
                ].map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            </div>
            <div className="scroll">
              <table>
                <Header
                  names={[
                    "Issued UTC",
                    "Side",
                    "Entry bar UTC",
                    "Price",
                    "State",
                    "Exit bar end",
                    "Age h",
                    "Gross R",
                    "Open R",
                    "MFE / MAE · ATR",
                    "Bar",
                  ]}
                />
                <tbody>
                  {trades.slice(page * 40, page * 40 + 40).map((t) => (
                    <tr key={t.forecast}>
                      <td>{date(t.issued)}</td>
                      <td>{t.side > 0 ? "Long" : "Short"}</td>
                      <td>{date(t.entry_time)}</td>
                      <td>{t.entry?.toFixed(5) ?? "—"}</td>
                      <td>{t.state}</td>
                      <td>{date(t.end_time)}</td>
                      <td>
                        {t.entry_time
                          ? fmt(
                              ((t.end_time || data.asof) - t.entry_time) / 3600,
                            )
                          : "—"}
                      </td>
                      <td>{value(t.gross)}</td>
                      <td>{value(t.mark)}</td>
                      <td>
                        {t.entry_time ? fmt(t.mfe) + " / " + fmt(t.mae) : "—"}
                      </td>
                      <td>{t.entry_time ? t.minutes + "m" : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="line pad">
              <button disabled={!page} onClick={() => go(page - 1)}>
                ← Newer
              </button>
              <small>
                Page {page + 1} / {Math.ceil(trades.length / 40)}
              </small>
              <button
                disabled={(page + 1) * 40 >= trades.length}
                onClick={() => go(page + 1)}
              >
                Older →
              </button>
            </div>
          </section>
        </>
      )}
      <p>
        Gross research · R is the initial stop distance. Open and unresolved
        positions are excluded from closed returns. Each historical period
        starts flat. Baseline trades stay open until a target or stop is
        observed. The holdout starts 1 July 2026.
      </p>
    </div>
  );
}

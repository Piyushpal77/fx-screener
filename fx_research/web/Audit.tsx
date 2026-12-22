import { useState, useEffect } from "react";
type Table = Record<
  number,
  Record<string, Record<string, Record<string, Record<string, number>>>>
>;
type Study = {
  batch: {
    origin: string;
    cutoff: number;
    rows: {
      symbol: string;
      n: number;
      regime: string;
      audit: Record<
        string,
        { edge: number; se: number; p: number; reason: string }
      >;
      cost: number;
      votes: Record<string, number>;
    }[];
  };
  test: Table;
  periods: Table[];
  forward: Table;
  stale: boolean;
};
const fmt = (v: number) => (v == null ? "—" : v.toFixed(3));
const pct = (v: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
export default function Audit() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(12),
    [engine, setEngine] = useState("M11"),
    [group, choose] = useState("All"),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/edge-audit");
        const d = await r.json();
        if (active) set(d);
      } catch {
        if (active) set(undefined);
      }
    }
    refresh();
    const timer = setInterval(refresh, 30000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);
  if (!data?.batch)
    return <section className="pad">Audit study unavailable</section>;
  const b = data.batch,
    table = (
      sample === "test"
        ? data.test
        : sample === "forward"
          ? data.forward
          : data.periods[Number(sample)]
    )[n][engine][group],
    rows = b.rows.filter(
      (r) =>
        r.n === n && r.audit[engine] && (group === "All" || r.regime === group),
    );
  return (
    <section className="horizons edgeAudit">
      <div className="pad">
        <h2>Forecast reliability and failure analysis</h2>
        <p>
          {data.stale ? "Stale · " : ""}
          {b.origin} · {new Date(b.cutoff * 1000).toISOString()} · Research only
        </p>
      </div>
      <div className="filters">
        {[6, 12, 30].map((k) => (
          <button
            key={k}
            className={n === k ? "on" : ""}
            onClick={() => {
              if (k === 6) setEngine("M11");
              step(k);
            }}
          >
            {k} bars
          </button>
        ))}
        <select
          aria-label="Forecast engine"
          value={engine}
          onChange={(e) => setEngine(e.target.value)}
        >
          {Object.keys(data.test[n]).map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <select
          aria-label="Market regime"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          {Object.keys(data.test[n][engine]).map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <select
          aria-label="Audit sample"
          value={sample}
          onChange={(e) => select(e.target.value)}
        >
          <option value="test">Walk-forward</option>
          {data.periods.map((_, i) => (
            <option key={i} value={i}>
              Period {i + 1}
            </option>
          ))}

          <option value="forward">Prospective</option>
        </select>
      </div>
      <div className="pad">
        {table.Original.count} opportunities · Net ATR per opportunity includes
        skips as zero. Buffered requires expected net above one estimated
        standard error and at least 12 training timestamps. Avoided shows the
        trades it rejected.
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Rule",
                "Trades",
                "Dates",
                "Net ATR",
                "2× cost",
                "ATR / trade",
                "Expected / trade",
                "Win forecast",
                "Actual",
                "Brier",
                "Prior Brier",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(table).map(([k, r]) => (
              <tr key={k}>
                <td>{k}</td>
                <td>{r.calls}</td>
                <td>{r.dates}</td>
                <td>{fmt(r.net)}</td>
                <td>{fmt(r.stress)}</td>
                <td>{fmt(r.per)}</td>
                <td>{fmt(r.expected)}</td>
                <td>{pct(r.prob)}</td>
                <td>{pct(r.wins)}</td>
                <td>{fmt(r.brier)}</td>
                <td>{fmt(r.prior)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Lower Brier scores indicate more accurate probabilities. The prior
          uses each engine’s earlier net win rate. Costs use M26 assumptions.
        </p>
        <h3>What happened after the forecast?</h3>
        <p>
          Direction includes flat or adverse moves from the signal that also
          failed after entry. Delay means a favourable signal move disappeared
          by the next-close entry. Cost means a positive gross return failed to
          cover estimated costs.
        </p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Rule</th>
              <th>Direction</th>
              <th>Delay</th>
              <th>Cost</th>
              <th>Net wins</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(table).map(([k, r]) => (
              <tr key={k}>
                <td>{k}</td>
                <td>{r.Direction}</td>
                <td>{r.Delay}</td>
                <td>{r.Cost}</td>
                <td>{r.Win}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <h3>Latest H4 research calls</h3>
        {!rows.length && "No matching calls in this batch."}
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Pair</th>
              <th>Side</th>
              <th>Regime</th>
              <th>Win forecast</th>
              <th>Net estimate</th>
              <th>Std. error</th>
              <th>Buffered rule</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const a = r.audit[engine];
              return (
                <tr key={r.symbol}>
                  <td>{r.symbol}</td>
                  <td>{r.votes[engine] > 0 ? "Long" : "Short"}</td>
                  <td>{r.regime}</td>
                  <td>{pct(a.p)}</td>
                  <td>{fmt(a.edge)}</td>
                  <td>{fmt(a.se)}</td>
                  <td>{a.reason}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

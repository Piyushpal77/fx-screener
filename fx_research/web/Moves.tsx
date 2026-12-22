import { useState, useEffect } from "react";
type Table = Record<
  number,
  Record<string, Record<string, Record<string, number>>>
>;
type Study = {
  batch: {
    origin: string;
    cutoff: number;
    rows: {
      symbol: string;
      n: number;
      calls: Record<
        string,
        { d: number; peak: number; net: number; win: number; keep: boolean }
      >;
    }[];
  };
  test: Table;
  periods: Table[];
  forward: Table;
  stale: boolean;
};
const fmt = (v: number) => (v == null ? "—" : v.toFixed(3));
const pct = (v: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
export default function Moves() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(6),
    [group, choose] = useState("Exhaustion"),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/move-lab");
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
    return <section className="pad">Movement study unavailable</section>;
  const b = data.batch,
    table = (
      sample === "test"
        ? data.test
        : sample === "forward"
          ? data.forward
          : data.periods[Number(sample)]
    )[n][group],
    rows = b.rows.filter((r) => r.n === n && r.calls[group]);
  return (
    <section className="horizons moveStudy">
      <div className="pad">
        <h2>Delayed entry and attainable movement</h2>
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
            onClick={() => step(k)}
          >
            {k} bars
          </button>
        ))}
        <select
          aria-label="Signal family"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          {Object.keys(data.test[n]).map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <select
          aria-label="Movement sample"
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
        {table.Immediate.signals} signals across {table.Immediate.count}{" "}
        opportunities · Net ATR per opportunity includes zero for unfilled
        signals. Net per entry uses fills only. Costs follow the M26 scenario.
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Entry rule",
                "Fills",
                "Mean entry bar",
                "Direction",
                "Net wins",
                "Peak ATR",
                "Net / entry",
                "Net / opportunity",
                "2× cost",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(table).map(([name, r]) => (
              <tr key={name}>
                <td>{name}</td>
                <td>{r.fills}</td>
                <td>{fmt(r.entry)}</td>
                <td>{pct(r.accuracy)}</td>
                <td>{pct(r.wins)}</td>
                <td>{fmt(r.peak)}</td>
                <td>{fmt(r.per)}</td>
                <td>{r.fills ? fmt(r.net) : "—"}</td>
                <td>{r.fills ? fmt(r.stress) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Confirm 3 and 6 wait up to three or six bars for two improving closes
          and a 0.5 ATR recovery from the worst close since detection. Entry
          follows one close later, leaving at least one bar before exit.
        </p>
        <p>
          Net screen requires predicted immediate gross above twice estimated
          costs and a net win estimate of at least 50%. The combined rule
          applies this screen before waiting up to six bars.
        </p>
        <h3>Immediate entry forecasts · {table.Immediate.scored} scored</h3>
        <p>
          Predicted peak {fmt(table.Immediate.predicted)} ATR · Mean absolute
          error {fmt(table.Immediate.mae)} vs historical mean error{" "}
          {fmt(table.Immediate.reference)} · Predicted net wins{" "}
          {pct(table.Immediate.win)}
        </p>
        <p>
          Peak is the best favourable close after entry through the original
          checkpoint. It is only measurable in hindsight.
        </p>
        <h3>Latest H4 signals</h3>
        {!rows.length && "No matching calls in the latest batch."}
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Pair</th>
              <th>Side</th>
              <th>Peak ATR</th>
              <th>Expected net ATR</th>
              <th>Net win estimate</th>
              <th>Screen</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const a = r.calls[group];
              return (
                <tr key={r.symbol}>
                  <td>{r.symbol}</td>
                  <td>{a.d > 0 ? "Long" : "Short"}</td>
                  <td>{fmt(a.peak)}</td>
                  <td>{fmt(a.net)}</td>
                  <td>{pct(a.win)}</td>
                  <td>
                    {a.peak == null
                      ? "Insufficient history"
                      : a.keep
                        ? "Keep"
                        : "Skip"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

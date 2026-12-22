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
      bars: number;
      d: number;
      selected: boolean;
      extended: number;
      brief: number;
      route: string;
      keep: boolean;
    }[];
  };
  test: Table;
  periods: Table[];
  forward: Table;
  stale: boolean;
};
const fmt = (v: number) => (v == null ? "—" : v.toFixed(3));
const pct = (v: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
export default function Duration() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(6),
    [group, choose] = useState("Selected"),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/duration");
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
    return <section className="pad">Duration study unavailable</section>;
  const b = data.batch,
    table = (
      sample === "test"
        ? data.test
        : sample === "forward"
          ? data.forward
          : data.periods[Number(sample)]
    )[n][group],
    rows = b.rows.filter(
      (r) => r.bars === n && (group === "All" || r.selected),
    );
  return (
    <section className="horizons duration">
      <div className="pad">
        <h2>Trend persistence and exit selection</h2>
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
          aria-label="Duration cohort"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="Selected">M21 selected</option>
          <option value="All">All breakouts</option>
        </select>
        <select
          aria-label="Duration sample"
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
        <p>
          Extended moves reach +0.75 ATR by halfway and retain at least half
          their peak at both final closes. Brief moves reach the same threshold
          but fail retention. Other paths include late moves.
        </p>
        <p>
          Three-class Brier score {fmt(table.Timed.error)} · Prior frequencies{" "}
          {fmt(table.Timed.reference)} · Lower is better
        </p>
        <p>
          Extended forecast / observed {pct(table.Timed.extended)} /{" "}
          {pct(table.Timed.held)} · Brief {pct(table.Timed.brief)} /{" "}
          {pct(table.Timed.faded)}
        </p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Exit policy",
                "Entries / calls",
                "ATR per call",
                "ATR per entry",
                "Win rate",
                "Extended",
                "Brief",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(table).map(([name, r]) => (
              <tr key={name}>
                <td>{name}</td>
                <td>
                  {r.fills} / {r.count}
                </td>
                <td>{fmt(r.gross)}</td>
                <td>{fmt(r.avg)}</td>
                <td>{pct(r.wins)}</td>
                <td>{pct(r.held)}</td>
                <td>{pct(r.faded)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        {n === 6 && (
          <p>
            The screen requires the M23 profit filter and at least the
            historical extended probability. Skipped control shows what excluded
            trades would have earned with conditional exits. Unfilled calls
            contribute zero.
          </p>
        )}
        <h3>Conditional exits before screening</h3>
        <p>
          Below-average early momentum probability uses the timed exit.
          Otherwise, below-average retention probability uses the fixed +1 ATR
          trigger. Higher retention uses M24 profit protection. Changes are
          relative to timed exits on the same entries.
        </p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Assigned exit</th>
              <th>Calls</th>
              <th>Extended</th>
              <th>Brief</th>
              <th>Δ ATR per entry</th>
            </tr>
          </thead>
          <tbody>
            {["Timed", "Fixed", "Protect"].map((k) => (
              <tr key={k}>
                <td>{k}</td>
                <td>{table[k].routed}</td>
                <td>{pct(table[k].persist)}</td>
                <td>{pct(table[k].short)}</td>
                <td>{fmt(table[k].delta)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <h3>Latest H4 research forecasts</h3>
        {rows.length
          ? rows.map((r) => (
              <p key={r.symbol}>
                {r.symbol} · {r.d > 0 ? "Long" : "Short"} · Extended{" "}
                {pct(r.extended)} · Brief {pct(r.brief)} ·{" "}
                {r.keep ? r.route : "Screened out"}
              </p>
            ))
          : "No matching breakouts in the latest batch."}
      </div>
    </section>
  );
}

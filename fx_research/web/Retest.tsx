import { useState, useEffect } from "react";
type Table = Record<
  number,
  Record<string, Record<string, Record<string, number>>>
>;
type Study = {
  batch: { origin: string; cutoff: number };
  active: {
    symbol: string;
    start: number;
    age: number;
    bars: number;
    extended: boolean;
    selected: boolean;
    status: Record<string, string>;
    level: number;
    d: number;
  }[];
  test: Table;
  periods: Table[];
  forward: Table;
  stale: boolean;
};
const fmt = (v: number) => (v == null ? "—" : v.toFixed(3));
const pct = (v: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
export default function Retest() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(12),
    [group, choose] = useState("Selected"),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/retest");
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
    return <section className="pad">Entry study unavailable</section>;
  const b = data.batch,
    table = (
      sample === "test"
        ? data.test
        : sample === "forward"
          ? data.forward
          : data.periods[Number(sample)]
    )[n][group],
    rows = data.active.filter(
      (r) =>
        r.bars === n &&
        (group === "All" ||
          (group === "Selected"
            ? r.selected
            : group === "Stretched"
              ? r.extended
              : !r.extended)),
    );
  return (
    <section className="horizons retests">
      <div className="pad">
        <h2>Breakout entry study</h2>
        <p>
          {data.stale ? "Stale · " : ""}
          {b.origin} · {new Date(b.cutoff * 1000).toISOString().slice(0, 16)}{" "}
          UTC · {rows.length} open observation windows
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
          aria-label="Breakout cohort"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="Selected">M21 selected</option>
          <option value="All">All breakouts</option>
          <option value="Stretched">Overextended</option>
          <option value="Regular">Within limits</option>
        </select>
      </div>
      {rows.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Pair</th>
                <th>Direction</th>
                <th>Age</th>
                <th>Boundary</th>
                <th>Extended</th>
                <th>Retest</th>
                <th>Hybrid</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.start + r.symbol}>
                  <td>{r.symbol}</td>
                  <td>{r.d > 0 ? "Up" : "Down"}</td>
                  <td>{r.age}</td>
                  <td>{r.level.toFixed(5)}</td>
                  <td>{r.extended ? "Yes" : "No"}</td>
                  <td>{r.status.Retest}</td>
                  <td>{r.status.Hybrid}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="pad">
        <p>
          Immediate enters at the next close. Hybrid waits for a retest only
          when the breakout exceeds 0.75 ATR beyond the boundary or 2.5 ATR
          beyond the moving average.
        </p>
        <p>
          Retest requires a close within 0.25 ATR of the boundary, then a
          rebound beyond 0.25 and up to 0.75 ATR. Entry uses the following
          close. A breach over 0.25 ATR back inside cancels the setup.
        </p>
      </div>
      <div className="filters">
        <select
          aria-label="Entry evaluation"
          value={sample}
          onChange={(e) => select(e.target.value)}
        >
          <option value="test">Four evaluation periods</option>
          {data.periods.map((_, i) => (
            <option key={i} value={i}>
              Period {i + 1}
            </option>
          ))}
          <option value="forward">Forward only</option>
        </select>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Method",
                "Fills / calls",
                "Entry bar",
                "Sustained",
                "Profitable",
                "ATR / fill",
                "ATR / call",
                "Cost stress",
                "Timing effect",
                "Skip effect",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(table).map(([k, x]) => (
              <tr key={k}>
                <td>{k}</td>
                <td>
                  {x.fills} / {x.count}
                </td>
                <td>{x.entry?.toFixed(1) ?? "—"}</td>
                <td>{pct(x.held)}</td>
                <td>{pct(x.wins)}</td>
                <td>{fmt(x.perFill)}</td>
                <td>{fmt(x.gross)}</td>
                <td>{fmt(x.stress)}</td>
                <td>{fmt(x.timing)}</td>
                <td>{fmt(x.avoid)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Sustained and profitable shares use filled trades. Every method exits
          at bar {n}. Misses earn zero. Stress deducts an illustrative 0.05 ATR
          per fill.
        </p>
        <p>
          Timing and skip effects add up to the difference from immediate entry
          in gross ATR per call. Negative skip effects mean missed trades were
          profitable on average.
        </p>
        <h2>Gross ATR per call by period</h2>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Period</th>
              {Object.keys(table).map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.periods.map((p, i) => (
              <tr key={i}>
                <td>{i + 1}</td>
                {Object.keys(table).map((k) => (
                  <td key={k}>{fmt(p[n][group][k].gross)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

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
      choice: string | null;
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
export default function Cross() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(12),
    [group, choose] = useState("All"),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/cross");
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
    return <section className="pad">Cross study unavailable</section>;
  const b = data.batch,
    table = (
      sample === "test"
        ? data.test
        : sample === "forward"
          ? data.forward
          : data.periods[Number(sample)]
    )[n][group],
    rows = b.rows.filter(
      (r) =>
        r.n === n &&
        (group === "All" ||
          r.symbol.startsWith(group) ||
          r.symbol.endsWith(group)),
    );
  return (
    <section className="horizons crossStudy">
      <div className="pad">
        <h2>Cross-engine comparison</h2>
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
          aria-label="Currency leg"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          {Object.keys(data.test[n]).map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <select
          aria-label="Cross sample"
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
        Sorted by modeled net ATR per opportunity, including zero for skipped
        trades. Each currency includes both base and quote appearances. Net wins
        use filled trades only.
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Engine",
                "Trades / possible",
                "Dates",
                "Net wins",
                "Gross",
                "Cost",
                "Net",
                "Double cost",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(table)
              .sort((a, b) => b[1].net - a[1].net)
              .map(([name, r]) => (
                <tr key={name}>
                  <td>{name}</td>
                  <td>
                    {r.calls} / {r.count}
                  </td>
                  <td>{r.dates}</td>
                  <td>{pct(r.hit)}</td>
                  <td>{fmt(r.gross)}</td>
                  <td>{fmt(r.cost)}</td>
                  <td>{fmt(r.net)}</td>
                  <td>{fmt(r.stress)}</td>
                </tr>
              ))}
            {!Object.keys(table).length && (
              <tr>
                <td colSpan={8}>No settled observations</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Scenario estimates only. Round trip includes a 1 pip USD spread, 2.5
          pips for other GBP or NZD crosses and 1.8 elsewhere, plus 0.4 pip
          slippage and 3% annual adverse carry over elapsed time.
        </p>
        <p>
          Currency choice uses earlier net performance across both legs.
          Consensus requires at least three active votes and two-thirds
          agreement. Agreement skips unless both methods point the same way.
        </p>
        <h3>Latest H4 research decisions</h3>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Pair</th>
              <th>Chosen engine</th>
              <th>Choice</th>
              <th>Consensus</th>
              <th>Agreement</th>
              <th>Cost ATR</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.symbol}>
                <td>{r.symbol}</td>
                <td>{r.choice ?? "None"}</td>
                {["Currency choice", "Consensus", "Agreement"].map((k) => (
                  <td key={k}>
                    {r.votes[k] > 0
                      ? "Long"
                      : r.votes[k] < 0
                        ? "Short"
                        : "Skip"}
                  </td>
                ))}
                <td>{fmt(r.cost)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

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
      regime: string;
      breadth: number;
      prior: number;
      score: number;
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
export default function Legs() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(30),
    [group, choose] = useState("All"),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/legs");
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
    return <section className="pad">Direction study unavailable</section>;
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
          r.symbol.endsWith(group) ||
          r.regime === group),
    );
  return (
    <section className="horizons legStudy">
      <div className="pad">
        <h2>Currency direction and reversals</h2>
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
          aria-label="Direction cohort"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          {Object.keys(data.test[n]).map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <select
          aria-label="Direction sample"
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
        {table.M11 ? (
          <p>
            {table.M11.count} opportunities · Other-pair data available for{" "}
            {table.M11.available}. Direction measures the move from next close
            to checkpoint. Net results use M26 cost estimates and include skips
            as zero. A dash means no trades.
          </p>
        ) : (
          <p>No settled observations for this sample.</p>
        )}
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Model",
                "Calls",
                "Dates",
                "Direction",
                "Net wins",
                "Gross ATR",
                "Net ATR",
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
                <td>{r.calls}</td>
                <td>{r.dates}</td>
                <td>{pct(r.accuracy)}</td>
                <td>{pct(r.hit)}</td>
                {["gross", "net", "stress"].map((k) => (
                  <td key={k}>{r.calls ? fmt(r[k]) : "—"}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Cross breadth compares each currency’s three-bar moves against other
          currencies, excluding this pair. Confirmation requires matching
          direction and breadth of at least 0.25 in magnitude. Rotation requires
          a switch from neutral or opposite breadth.
        </p>
        <p>
          Exhaustion reversal forecasts a move toward the 20-bar average in the
          exhaustion regime. The currency model learns separate momentum and
          reversal effects for each currency.
        </p>
        <h3>Latest H4 research calls</h3>
        {!rows.length && "No matching observations."}
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Pair</th>
              <th>Regime</th>
              <th>Prior breadth</th>
              <th>Breadth</th>
              <th>Score</th>
              <th>Currency</th>
              <th>Confirmed</th>
              <th>Reversal</th>
              <th>M11</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.symbol}>
                <td>{r.symbol}</td>
                <td>{r.regime}</td>
                <td>{fmt(r.prior)}</td>
                <td>{fmt(r.breadth)}</td>
                <td>{fmt(r.score)}</td>
                {[
                  "Currency model",
                  "Confirmed currency",
                  "Exhaustion reversal",
                  "M11",
                ].map((k) => (
                  <td key={k}>
                    {r.votes[k] > 0
                      ? "Long"
                      : r.votes[k] < 0
                        ? "Short"
                        : "Skip"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

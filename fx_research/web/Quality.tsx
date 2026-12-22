import { useEffect, useState } from "react";
type Table = Record<number, Record<string, Record<string, number>>>;
type Study = {
  batch: {
    origin: string;
    cutoff: number;
    rows: {
      symbol: string;
      kind: number;
      bars: number;
      score: number;
      upper: number;
      ranked: boolean;
      selected: boolean;
      level: number;
      d: number;
      x: number[];
    }[];
  };
  test: Table;
  forward: Table;
  periods: Table[];
  stale: boolean;
};
const pct = (x: number) => (x == null ? "—" : (x * 100).toFixed(1) + "%");
const num = (x: number) => (x == null ? "—" : x.toFixed(3));
const names = ["Resumption", "Pressure", "Breakout"];
export default function Quality() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(12),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/quality");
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
    return <section className="pad">Quality study unavailable</section>;
  const b = data.batch,
    rows = b.rows.filter((r) => r.bars === n).sort((a, b) => b.score - a.score),
    table = (
      sample === "test"
        ? data.test
        : sample === "forward"
          ? data.forward
          : data.periods[Number(sample)]
    )[n],
    p = table.Resumption,
    q = table.Breakout;
  return (
    <section className="horizons quality">
      <div className="pad">
        <h2>Pullback and breakout quality</h2>
        <p>
          {data.stale ? "Stale · " : ""}
          {b.origin} · {new Date(b.cutoff * 1000).toISOString().slice(0, 16)}{" "}
          UTC · {rows.length} new signals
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
      </div>
      {rows.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Pair",
                  "Setup",
                  "Direction",
                  "Boundary",
                  "Score",
                  "60% screen",
                  "Prior top fifth",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.symbol}>
                  <td>{r.symbol}</td>
                  <td>{names[r.kind - 1]}</td>
                  <td>{r.d > 0 ? "Up" : "Down"}</td>
                  <td>{r.level.toFixed(5)}</td>
                  <td>{pct(r.score)}</td>
                  <td>{r.selected ? "Retain" : "Skip"}</td>
                  <td>{r.ranked ? "Yes" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="pad">
        Resumption scores estimate directional success. Pressure and breakout
        scores estimate whether the final three closes all finish beyond the
        original boundary. Scores are experimental.
      </div>
      <div className="filters">
        <select
          aria-label="Quality sample"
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
                "Setup",
                "Calls",
                "Success",
                "Retained",
                "Retained success",
                "Direction on retained",
                "All ATR",
                "Filtered ATR",
                "Brier",
                "Prior Brier",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {names.map((k) => {
              const x = table[k];
              return (
                <tr key={k}>
                  <td>{k}</td>
                  <td>{x.count}</td>
                  <td>{pct(x.success)}</td>
                  <td>{x.kept}</td>
                  <td>{pct(x.selected)}</td>
                  <td>{pct(x.kept_hit)}</td>
                  <td>{num(x.gross)}</td>
                  <td>{num(x.policy)}</td>
                  <td>{num(x.error)}</td>
                  <td>{num(x.reference)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <h2>Pullback ranking</h2>
        <p>
          {p.top} signals reached the prior training sample’s 80th percentile ·{" "}
          {pct(p.top_hit)} directional accuracy · {num(p.top_gross)} ATR per
          ranked call
        </p>
        <h2>Breakout paths</h2>
        <p>
          Held {pct(q.Held)} · Recovered {pct(q.Recovered)} · Failed{" "}
          {pct(q.Failed)} · Unconfirmed {pct(q.Unconfirmed)}
        </p>
        <p>Failure among retained breakouts · {pct(q.selected_fail)}</p>
        <small>
          Recovered paths first returned inside the range. Failed paths ended
          inside. Unconfirmed paths ended outside without three consecutive
          closes. Gross ATR uses next-close entry. Filtered ATR counts skipped
          calls as zero. Lower Brier scores are better.
        </small>
      </div>
    </section>
  );
}

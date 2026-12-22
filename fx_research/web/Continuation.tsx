import { useEffect, useState } from "react";
type Table = Record<number, Record<string, Record<string, number>>>;
type Data = {
  batch: {
    origin: string;
    cutoff: number;
    rows: {
      symbol: string;
      bars: number;
      kind: number;
      d: number;
      level: number;
      price: number;
      atr: number;
      share: number;
      estimate: number;
      breakShare: number;
      samples: number;
    }[];
  };
  stale: boolean;
  test: Table;
  forward: Table;
  periods: Table[];
};
const pct = (x: number) => (x == null ? "—" : (100 * x).toFixed(1) + "%");
const num = (x: number) => (x == null ? "—" : x.toFixed(3));
const names = ["Resumption", "Pressure", "Breakout"];
export default function Continuation() {
  const [data, set] = useState<Data>(),
    [n, step] = useState(12),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/continuation");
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
    return <section className="pad">Continuation study unavailable</section>;
  const b = data.batch,
    rows = b.rows.filter((r) => r.bars === n),
    table = (
      sample === "test"
        ? data.test
        : sample === "forward"
          ? data.forward
          : data.periods[Number(sample)]
    )[n];
  return (
    <section className="horizons continuation">
      <div className="pad">
        <h2>Trend continuation and breakouts</h2>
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
                  "Directional score",
                  "Median close",
                  "Cross share",
                  "Examples",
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
                  <td>{pct(r.share)}</td>
                  <td>
                    {r.estimate == null
                      ? "—"
                      : (r.price + r.d * r.atr * r.estimate).toFixed(5)}
                  </td>
                  <td>
                    {r.kind === 3 ? "Already crossed" : pct(r.breakShare)}
                  </td>
                  <td>{r.samples}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="pad">
        <p>
          Resumption follows a pullback. Pressure is within 0.25 ATR of a prior
          20-bar extreme. Breakout requires a close beyond that boundary. Scores
          use historical outcomes and are experimental.
        </p>
        <h2>What followed each signal</h2>
      </div>
      <div className="filters">
        <select
          aria-label="Breakout sample"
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
                "Direction",
                "Momentum",
                "Crossed",
                "Ended beyond",
                "Re-entry",
                "Reached 0.5 ATR",
                "Gross ATR",
                "Brier",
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
                  <td>{x.calls}</td>
                  <td>{pct(x.hit)}</td>
                  <td>{pct(x.momentum)}</td>
                  <td>{pct(x.cross)}</td>
                  <td>{pct(x.held)}</td>
                  <td>{pct(x.reentry)}</td>
                  <td>{pct(x.half)}</td>
                  <td>{num(x.gross)}</td>
                  <td>{num(x.brier)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="pad">
        Re-entry counts a later close back across the original boundary, even if
        price recovers. It excludes first crossings on the final bar. Gross ATR
        uses next-close entry and excludes costs. Overlapping signals share
        market exposure.
      </div>
    </section>
  );
}

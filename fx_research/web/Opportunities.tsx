import { useEffect, useState } from "react";
type Item = {
  symbol: string;
  bars: number;
  direction: number;
  baseline: number;
  selected: boolean;
  estimate: number | null;
  loss: number | null;
  adverse: number | null;
  edge: number | null;
  flags: string[];
  samples: number;
  weights?: number[];
  signal?: number;
  windows?: number;
};
type Scores = Record<number, Record<string, number>>;
type Data = {
  batch: { cutoff: number; rows?: Item[]; origin: string };
  stale: boolean;
  replay: { scores?: Scores; earlier?: Scores };
  forward: Scores;
};
const pct = (v?: number | null) =>
  v == null ? "—" : (100 * v).toFixed(1) + "%";
const num = (v?: number | null) => (v == null ? "—" : v.toFixed(3));
const side = (v: number) => (v > 0 ? "Up" : v < 0 ? "Down" : "Neutral");
export default function Opportunities() {
  const [data, set] = useState<Data>(),
    [n, step] = useState(30),
    [sym, pick] = useState(""),
    [failed, fail] = useState(false);
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("/api/opportunities");
        if (!r.ok) throw Error();
        const d = await r.json();
        if (live) {
          set(d);
          fail(false);
        }
      } catch {
        if (live) fail(true);
      }
    }
    refresh();
    const timer = setInterval(refresh, 30000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, []);
  if (failed || !data?.batch.rows)
    return (
      <section className="pad">
        {failed ? "Study unavailable" : "Waiting for H4 forecasts"}
      </section>
    );
  const rows = data.batch.rows
    .filter((r) => r.bars === n)
    .sort(
      (a, b) =>
        (b.estimate ?? -Infinity) - (a.estimate ?? -Infinity) ||
        a.symbol.localeCompare(b.symbol),
    );
  const r = rows.find((v) => v.symbol === sym) || rows[0];
  const samples: [string, Scores | undefined][] = [
    ["Forward", data.forward],
    ["Recent replay", data.replay.scores],
    ["Earlier replay", data.replay.earlier],
  ];
  return (
    <section className="horizons opportunities">
      <div className="line pad tools">
        <h2>Pre-entry selection</h2>
        <span className="warn">
          {data.stale ? "Stale · " : ""}
          {data.batch.origin} ·{" "}
          {new Date(data.batch.cutoff * 1000).toISOString().slice(0, 16)} UTC
        </span>
      </div>
      <div className="filters">
        {[12, 30].map((k) => (
          <button
            key={k}
            className={n === k ? "on" : ""}
            onClick={() => {
              step(k);
              pick("");
            }}
          >
            {k} bars
          </button>
        ))}
        <small>
          {rows.filter((x) => x.selected).length} retained ·{" "}
          {rows.filter((x) => x.direction && !x.selected).length} screened out ·{" "}
          {rows.length} / 28 pairs covered
        </small>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Pair",
                "Study",
                "Direction",
                "M11",
                "Estimate · ATR",
                "Nonpositive paths",
                "Adverse ≥ 1 ATR",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((x) => (
              <tr
                key={x.symbol}
                className={x === r ? "selected" : ""}
                onClick={() => pick(x.symbol)}
              >
                <td>
                  <button>{x.symbol}</button>
                </td>
                <td className={x.selected ? "pos" : x.direction ? "warn" : ""}>
                  {x.selected ? "Retain" : x.direction ? "Exclude" : "No call"}
                </td>
                <td>{side(x.direction)}</td>
                <td>{side(x.baseline)}</td>
                <td>{num(x.estimate)}</td>
                <td>{pct(x.loss)}</td>
                <td>{pct(x.adverse)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {r && (
        <div className="pad">
          <strong>
            {r.symbol} ·{" "}
            {r.direction
              ? r.estimate == null
                ? "Insufficient history"
                : r.selected
                  ? "Positive estimated payoff"
                  : "Nonpositive estimated payoff"
              : "No directional call"}
          </strong>
          {r.weights && (
            <p>
              Direction score {num(r.signal)} over {r.windows} prior windows ·
              Trend {pct(r.weights[0])} · Currency basket {pct(r.weights[1])} ·
              Reversal {pct(r.weights[2])}
            </p>
          )}
          {r.direction !== 0 && (
            <p>
              Separate check on {r.samples} similar paths ·{" "}
              {r.flags.join(" · ") || "No path warnings"}
            </p>
          )}
          <small>
            Ranked by estimated gross movement from the next close to bar {n}.
            Path warnings are diagnostic and do not change selection.
          </small>
        </div>
      )}
      <div className="pad">
        <h2>Direction and selection results</h2>
        <p>
          Gross ATR per original directional call. Excluded calls count as zero.
          Momentum uses the same calls as M13.
        </p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Sample",
                "Calls",
                "Retained",
                "Direction",
                "Momentum",
                "Shared calls",
                "M13 shared",
                "M11 shared",
                "All · ATR",
                "Selected · ATR",
                "Path filter · ATR",
                "Excluded mean",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {samples.map(([label, stats]) => {
              const x = stats?.[n];
              return (
                <tr key={label}>
                  <td>{label}</td>
                  {x?.count ? (
                    <>
                      <td>{x.calls}</td>
                      <td>{Math.round(x.retain * x.count)}</td>
                      <td>{pct(x.hit)}</td>
                      <td>{pct(x.momentum_hit)}</td>
                      <td>{x.shared}</td>
                      <td>{pct(x.shared_new)}</td>
                      <td>{pct(x.shared_old)}</td>
                      <td>{num(x.gross)}</td>
                      <td>{num(x.policy)}</td>
                      <td>{num(x.path_policy)}</td>
                      <td>{num(x.rejected_gross)}</td>
                    </>
                  ) : (
                    <td colSpan={11}>Awaiting completed observations</td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="pad">
        Experimental only · Two development windows of 360 bars each · Forward
        outcomes are tracked separately.
      </p>
    </section>
  );
}

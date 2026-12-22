import { useEffect, useState } from "react";
type Score = {
  calls: number;
  closes: number;
  accuracy: number;
  momentum: number;
  gross: number;
  kept: number;
  selected: number;
  matched: number;
  score: number;
  policy: number;
  brier: number;
};
type Table = Record<string, Record<string, Score>>;
type Data = {
  batch: {
    origin: string;
    cutoff: number;
    rows: {
      symbol: string;
      setup: string;
      d: number;
      confidence: number;
      support: number;
      keep: boolean;
      reason: string;
    }[];
  };
  periods: { start: number; end: number; test: boolean; table: Table }[];
  test: Table;
  forward: Table;
  stale: boolean;
  pending: number;
  threshold: number;
  minCloses: number;
};
const pct = (v?: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
const num = (v?: number) => (v == null ? "—" : v.toFixed(3));
const date = (v: number) => new Date(v * 1000).toISOString().slice(0, 10);
function Summary({
  rows,
  label,
}: {
  rows: [string, Score, boolean][];
  label: string;
}) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {[
              label,
              "Calls",
              "Closes",
              "Accuracy",
              "Momentum",
              "Retained",
              "Retained accuracy",
              "Matched momentum",
              "All · ATR",
              "Filtered · ATR",
              "Brier",
            ].map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([key, x, test]) => (
            <tr key={key}>
              <td>{key}</td>
              <td>{x.calls}</td>
              <td>{x.closes}</td>
              <td>{pct(x.accuracy)}</td>
              <td>{pct(x.momentum)}</td>
              <td>{test ? x.kept : "Training"}</td>
              <td>{pct(x.selected)}</td>
              <td>{pct(x.matched)}</td>
              <td>{num(x.gross)}</td>
              <td>{num(x.policy)}</td>
              <td>{num(x.brier)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export default function Confidence() {
  const [data, set] = useState<Data>(),
    [error, fail] = useState(false),
    [setup, select] = useState("Compression"),
    [sample, change] = useState("test"),
    [ccy, currency] = useState("All");
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("/api/confidence");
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
  if (error || !data?.batch || !data.test)
    return (
      <section className="pad">
        {error ? "Study unavailable" : "Awaiting registration"}
      </section>
    );
  const tables =
    sample === "test"
      ? data.test
      : sample === "forward"
        ? data.forward
        : data.periods[Number(sample)].table;
  const scores = tables[setup];
  const trained =
    sample === "test" ||
    sample === "forward" ||
    data.periods[Number(sample)].test;
  const latest = data.batch.rows
    .filter(
      (r) => r.setup === setup && (ccy === "All" || r.symbol.includes(ccy)),
    )
    .sort((a, b) => b.confidence - a.confidence);
  return (
    <section className="horizons confidence">
      <div className="line pad tools">
        <h2>Forecast confidence</h2>
        <span className="warn">
          {data.stale ? "Stale · " : ""}
          {data.batch.origin} ·{" "}
          {new Date(data.batch.cutoff * 1000).toISOString().slice(0, 16)} UTC
        </span>
      </div>
      <div className="filters">
        {Object.keys(data.test).map((k) => (
          <button
            key={k}
            className={setup === k ? "on" : ""}
            onClick={() => select(k)}
          >
            {k === "Moving average"
              ? "30 bars · Moving average"
              : "6 bars · " + k}
          </button>
        ))}
      </div>
      <div className="pad">
        <strong>
          {setup === "Moving average"
            ? "Moving average across all regimes"
            : "Mean reversion · " + setup}
        </strong>
        <p>
          Scores use earlier hit rates grouped by H4 close. A call needs a score
          of at least {pct(data.threshold)} and {data.minCloses} prior closes
          for each currency. These scores are experimental.
        </p>
        <small>
          Filtered gross ATR counts skipped calls as zero. Brier scores below
          0.250 beat a constant 50% forecast. Lower is better.
        </small>
      </div>
      <div className="filters">
        <select
          aria-label="Confidence sample"
          value={sample}
          onChange={(e) => change(e.target.value)}
        >
          <option value="test">Four walk-forward periods</option>
          <option value="forward">Prospective results</option>
          {data.periods.map((p, i) => (
            <option key={i} value={i}>
              {date(p.start)} – {date(p.end)}
            </option>
          ))}
        </select>
        <small>{data.pending} pending across all setups</small>
      </div>
      <Summary
        label="Currency"
        rows={Object.entries(scores).map(([k, v]) => [k, v, trained])}
      />
      <div className="pad">
        <p>
          Pairs count toward both currencies and once in All. The first two
          periods establish initial scores. Each subsequent period uses only
          previous periods.
        </p>
      </div>
      <div className="filters">
        <select
          aria-label="Currency history"
          value={ccy}
          onChange={(e) => currency(e.target.value)}
        >
          {Object.keys(scores).map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <small>Period history and latest calls</small>
      </div>
      <Summary
        label="Period · UTC"
        rows={data.periods.map((p) => [
          date(p.start) + " – " + date(p.end),
          p.table[setup][ccy],
          p.test,
        ])}
      />
      <div className="pad">
        <h2>Latest calls · {ccy}</h2>
        <p>
          {latest.length
            ? latest.filter((r) => r.keep).length +
              " of " +
              latest.length +
              " retained"
            : "No calls for this selection at the latest close."}
        </p>
      </div>
      {latest.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Pair</th>
                <th>Direction</th>
                <th>Score</th>
                <th>Minimum closes</th>
                <th>Decision</th>
              </tr>
            </thead>
            <tbody>
              {latest.map((r) => (
                <tr key={r.symbol}>
                  <td>{r.symbol}</td>
                  <td>{r.d > 0 ? "Up" : "Down"}</td>
                  <td>{pct(r.confidence)}</td>
                  <td>{r.support}</td>
                  <td className={r.keep ? "pos" : ""}>{r.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

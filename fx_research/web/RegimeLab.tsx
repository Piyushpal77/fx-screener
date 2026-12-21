import { useEffect, useState } from "react";
type Metric = {
  calls: number;
  dates: number;
  accuracy: number | null;
  matched: number | null;
  score: number;
  gross: number;
  eligible: boolean;
};
type Group = {
  count: number;
  leader: string | null;
  metrics: Record<string, Metric>;
};
type Samples = Record<number, Record<string, Group>>;
type Data = {
  batch: {
    cutoff: number;
    origin: string;
    rows: {
      n: number;
      symbol: string;
      regime: string;
      engine: string | null;
      votes: Record<string, number>;
    }[];
  };
  earlier: Samples;
  recent: Samples;
  forward: Samples;
  pending: number;
  stale: boolean;
};
const pct = (v?: number | null) =>
  v == null ? "—" : (100 * v).toFixed(1) + "%";
const utc = (v: number) =>
  new Date(v * 1000).toISOString().slice(0, 16).replace("T", " ") + " UTC";
export default function RegimeLab() {
  const [data, set] = useState<Data>(),
    [error, fail] = useState(false),
    [n, step] = useState(6),
    [group, choose] = useState("All"),
    [sample, view] = useState<"earlier" | "recent" | "forward">("recent");
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("/api/regime-lab");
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
  if (error || !data?.batch)
    return (
      <section className="pad">
        {error
          ? "Regime study unavailable"
          : "Waiting for the registered comparison"}
      </section>
    );
  const prior = data.earlier[n],
    later = data.recent[n],
    s = data[sample][n][group];
  const rows = data.batch.rows.filter(
    (r) => r.n === n && (group === "All" || group === r.regime),
  );
  const leaders = Object.keys(prior).filter((k) => k !== "All");
  const consistent = leaders.filter(
    (k) => prior[k].leader && prior[k].leader === later[k].leader,
  );
  return (
    <section className="horizons regimeLab">
      <div className="line pad tools">
        <h2>Engine performance by regime</h2>
        <span className="warn">
          {data.stale ? "Stale · " : ""}
          {data.batch.origin} · {utc(data.batch.cutoff)}
        </span>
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
        <small>{consistent.length} of 6 regimes kept the same leader</small>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Regime",
                "Earlier leader",
                "Later leader",
                "Later accuracy",
                "Calls",
                "Earlier choice in later window",
                "Forward leader",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {leaders.map((k) => {
              const winner = later[k].leader;
              const m = winner ? later[k].metrics[winner] : null;
              return (
                <tr
                  key={k}
                  className={group === k ? "selected" : ""}
                  onClick={() => choose(k)}
                >
                  <td>
                    <button>{k}</button>
                  </td>
                  <td>{prior[k].leader || "No leader"}</td>
                  <td className={consistent.includes(k) ? "pos" : ""}>
                    {winner || "No leader"}
                  </td>
                  <td>{pct(m?.accuracy)}</td>
                  <td>{m?.calls ?? "—"}</td>
                  <td>{pct(later[k].metrics["Regime choice"]?.accuracy)}</td>
                  <td>{data.forward[n][k].leader || "Pending"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Each earlier leader was fixed before scoring the later window. No
          leader or no directional call means abstain. Green indicates a repeat
          leader.
        </p>
        <small>
          Score = (correct − incorrect) / opportunities. Leaders need a unique
          positive score, 20 calls and six distinct closes. These are
          exploratory thresholds.
        </small>
      </div>
      <div className="filters">
        <select
          aria-label="Market condition"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          {["All", ...leaders].map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <select
          aria-label="Comparison period"
          value={sample}
          onChange={(e) => view(e.target.value as typeof sample)}
        >
          <option value="earlier">Earlier replay</option>
          <option value="recent">Later replay</option>
          <option value="forward">Forward only</option>
        </select>
        <small>
          {s.count} common opportunities · {data.pending} pending across
          horizons
        </small>
      </div>
      {s.count ? (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Engine",
                  "Calls",
                  "Closes",
                  "Coverage",
                  "Accuracy",
                  "Matched momentum",
                  "Score",
                  "Gross ATR / opportunity",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(s.metrics)
                .sort((a, b) => b[1].score - a[1].score)
                .map(([name, m]) => (
                  <tr key={name}>
                    <td className={name === s.leader ? "pos" : ""}>{name}</td>
                    <td>{m.calls}</td>
                    <td>{m.dates}</td>
                    <td>{pct(m.calls / s.count)}</td>
                    <td>{pct(m.accuracy)}</td>
                    <td>{pct(m.matched)}</td>
                    <td>{m.score.toFixed(3)}</td>
                    <td>{m.gross.toFixed(3)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="pad">No completed observations for this selection.</p>
      )}
      <div className="pad">
        <h2>Latest research forecasts · {rows.length} pairs</h2>
        <p>
          Earlier choices only. The later replay and forward outcomes do not
          change the forecast.
        </p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Pair</th>
              <th>Regime</th>
              <th>Frozen choice</th>
              <th>Direction</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.symbol}>
                <td>{r.symbol}</td>
                <td>{r.regime}</td>
                <td>{r.engine || "No leader"}</td>
                <td>
                  {["Down", "Abstain", "Up"][r.votes["Regime choice"] + 1]}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

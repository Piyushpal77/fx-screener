import { useState, useEffect } from "react";
type Stats = Record<string, Record<string, number>>;
type Plan = { target: number; stop: number; timer: number; fills: number };
type Study = {
  levels: Plan;
  periods: { plan: Plan; stats: Stats }[];
  test: Stats;
  forward: Stats;
  pending: number;
  batch: { live: boolean; t: number };
  stale: boolean;
};
const num = (v: number) => (v == null ? "—" : v.toFixed(3));
export default function Exits() {
  const [d, set] = useState<Study>(),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function update() {
      try {
        const r = await fetch("/api/exits");
        const x = await r.json();
        if (active) set(x);
      } catch {
        if (active) set(undefined);
      }
    }
    update();
    const handle = setInterval(update, 30000);
    return () => {
      active = false;
      clearInterval(handle);
    };
  }, []);
  if (!d?.levels)
    return <section className="pad">Exit study unavailable</section>;
  const plan = d.levels,
    rows =
      sample === "test"
        ? d.test
        : sample === "forward"
          ? d.forward
          : d.periods[Number(sample)].stats;
  return (
    <section className="horizons exitStudy">
      <div className="pad">
        <h2>Adaptive exit study</h2>
        <p>
          {d.stale ? "Stale · " : ""}
          {d.batch.live ? "Prospective" : "Snapshot"} ·{" "}
          {new Date(d.batch.t * 1000).toISOString().slice(0, 16)} UTC ·{" "}
          {d.pending} pending
        </p>
        <strong>
          Forward rules · {num(plan.target)} ATR target · {num(plan.stop)} ATR
          stop · {plan.timer} H4 bars after entry
        </strong>
        <p>
          Based on {plan.fills} confirmation fills. Each replay period uses only
          earlier paths. The M17 baseline holds to bar six from the signal.
          Bracket combines target and stop. Combined adds the time limit.
        </p>
      </div>
      <div className="filters">
        <select
          aria-label="Exit sample"
          value={sample}
          onChange={(e) => select(e.target.value)}
        >
          <option value="test">All evaluation periods</option>
          <option value="forward">Forward only</option>
          {d.periods.map((_, i) => (
            <option key={i} value={i}>
              Evaluation {i + 1}
            </option>
          ))}
        </select>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Rule",
                "Fills / calls",
                "Target",
                "Stop",
                "Time",
                "Unresolved",
                "Gross ATR",
                "Vs M17",
                "Cost stress",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(rows).map(([k, v]) => (
              <tr key={k}>
                <td>{k}</td>
                <td>
                  {v.fills} / {v.calls}
                </td>
                <td>{v.target}</td>
                <td>{v.stop}</td>
                <td>{v.time}</td>
                <td>{v.ambiguous}</td>
                <td>{num(v.gross)}</td>
                <td>{num(v.lift)}</td>
                <td>{num(v.stress)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Gross ATR per resolved call, including missed entries at zero. Stress
          deducts 0.05 ATR per fill. If both barriers are touched, matching
          hourly data must establish their order.
        </p>
        <h2>Earlier distributions and combined exits</h2>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Period",
                "Prior fills",
                "Target",
                "Stop",
                "Bars",
                "Combined vs M17",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {d.periods.map(({ plan: p, stats }, i) => (
              <tr key={i}>
                <td>{i + 1}</td>
                <td>{p.fills}</td>
                <td>{num(p.target)}</td>
                <td>{num(p.stop)}</td>
                <td>{p.timer}</td>
                <td>{num(stats.Combined.lift)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

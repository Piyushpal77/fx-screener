import { useEffect, useState } from "react";
type Stats = Record<string, Record<string, number>>;
type Data = {
  batch: {
    origin: string;
    cutoff: number;
    rows: {
      symbol: string;
      d: number;
      stretch: number;
      fading: boolean;
      forecast: string;
      scores: number[];
      selected: boolean;
    }[];
  };
  active: { symbol: string; check: string }[];
  test: Stats;
  forward: Stats;
  stale: boolean;
  pending: number;
};
const pct = (x: number) => (x == null ? "—" : (x * 100).toFixed(1) + "%");
export default function Persistence() {
  const [data, set] = useState<Data>(),
    [sample, choose] = useState<"test" | "forward">("test");
  useEffect(() => {
    let active = true;
    async function update() {
      try {
        const r = await fetch("/api/persistence");
        const d = await r.json();
        if (active) set(d);
      } catch {
        if (active) set(undefined);
      }
    }
    update();
    const timer = setInterval(update, 30000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);
  if (!data?.batch) return <section className="pad">Study unavailable</section>;
  const b = data.batch,
    stats = data[sample],
    a = stats.All;
  return (
    <section className="horizons persistence">
      <div className="pad">
        <h2>Reversal persistence</h2>
        <p>
          {data.stale ? "Stale · " : ""}
          {b.origin} · {new Date(b.cutoff * 1000).toISOString().slice(0, 16)}{" "}
          UTC · {data.pending} pending
        </p>
        {b.rows.length === 0 && (
          <p>No qualifying exhaustion calls at this close.</p>
        )}
        {b.rows.map((r) => (
          <p key={r.symbol}>
            {r.symbol} · {r.d > 0 ? "Up" : "Down"} · {r.stretch.toFixed(2)} ATR
            extension · {r.fading ? "Fading" : "Other"} · {r.forecast} ·
            Sustained score {pct(r.scores[0])} ·{" "}
            {r.selected ? "Selected" : "Abstain"}
          </p>
        ))}
        {data.active.map((r, i) => (
          <p key={i}>
            {r.symbol} · Bar three assessment · {r.check}
          </p>
        ))}
        <small>
          At bar 12 a sustained reversal closes at least 1 ATR against the prior
          trend and holds that distance at two or more of the final three
          closes. A pullback reaches 0.5 ATR but gives back the entire move.
        </small>
      </div>
      <div className="filters">
        <select
          aria-label="Persistence sample"
          value={sample}
          onChange={(e) => choose(e.target.value as typeof sample)}
        >
          <option value="test">Historical evaluation</option>
          <option value="forward">Prospective outcomes</option>
        </select>
      </div>
      <div className="pad">
        <strong>
          {a.count} signals · {a.kept} selected · {a.checked} third-bar checks
        </strong>
        <p>
          Of {a.holds} signals up at least 0.5 ATR in the reversal direction at
          bar three, {pct(a.held)} met the sustained definition.
        </p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Group",
                "Calls",
                "Sustained",
                "Pullback",
                "Continuation",
                "Mixed",
                "Currency accuracy",
                "Pooled",
                "Bar three",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(stats).map(([k, x]) => (
              <tr key={k}>
                <td>{k}</td>
                <td>{x.count}</td>
                <td>{x.Sustained}</td>
                <td>{x.Pullback}</td>
                <td>{x.Continuation}</td>
                <td>{x.Mixed}</td>
                <td>{pct(x.hit)}</td>
                <td>{pct(x.base_hit)}</td>
                <td>{pct(x.later)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        Accuracy measures the four outcome classes. Bar three has additional
        information. Fading requires slowing trend momentum and a close at least
        0.25 ATR away from the trend-side extreme. Each pair contributes to two
        currency groups.
      </div>
    </section>
  );
}

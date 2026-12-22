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
      bars: number;
      d: number;
      selected: boolean;
      goal: number;
    }[];
  };
  test: Table;
  periods: Table[];
  forward: Table;
  stale: boolean;
};
const fmt = (v: number) => (v == null ? "—" : v.toFixed(3));
const pct = (v: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
export default function Capture() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(12),
    [group, choose] = useState("Selected"),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/capture");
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
    return <section className="pad">Capture study unavailable</section>;
  const b = data.batch,
    table = (
      sample === "test"
        ? data.test
        : sample === "forward"
          ? data.forward
          : data.periods[Number(sample)]
    )[n][group],
    rows = b.rows.filter(
      (r) => r.bars === n && (group === "All" || r.selected),
    );
  return (
    <section className="horizons capture">
      <div className="pad">
        <h2>Breakout profit capture</h2>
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
          aria-label="Capture cohort"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="Selected">M21 selected</option>
          <option value="All">All breakouts</option>
        </select>
        <select
          aria-label="Capture sample"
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
        {table.Timed.count} matched entries · Mean adaptive trigger{" "}
        {fmt(table.Timed.goal)} ATR · Gross results before costs. Signals at
        completed closes exit one close later or at the checkpoint, whichever
        comes first.
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Exit",
                "ATR / entry",
                "Δ vs timed",
                "Win rate",
                "Early exits",
                "Bars held",
                "Giveback",
                "Missed peak",
                "+1 to ≤0",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(table).map(([name, r]) => (
              <tr key={name}>
                <td>{name}</td>
                <td>{fmt(r.gross)}</td>
                <td>{fmt(r.lift)}</td>
                <td>{pct(r.wins)}</td>
                <td>{pct(r.early)}</td>
                <td>{fmt(r.duration)}</td>
                <td>{fmt(r.giveback)}</td>
                <td>{fmt(r.missed)}</td>
                <td>{pct(r.loss)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Giveback measures the drop from the best close while held. Missed peak
          measures further upside beyond that high after exit. Both use ATR. The
          last column counts trades that reached +1 ATR while held and closed
          flat or worse as a share of all entries.
        </p>
        <h3>Exit rules</h3>
        <p>
          Fixed triggers at +1 ATR. Adaptive uses 75% of predicted peak, bounded
          to 0.5–2 ATR. Trail activates at +0.75 and triggers on a 0.5 decline
          from peak. Fade requires two consecutive adverse closes after reaching
          +0.5. Protect triggers at +0.25 or lower after reaching +1. Combined
          takes the first adaptive, trail, fade or protection trigger.
        </p>
        <h3>Latest H4 adaptive triggers</h3>
        {rows.length
          ? rows.map((r) => (
              <p key={r.symbol}>
                {r.symbol} · {r.d > 0 ? "Long" : "Short"} · +{fmt(r.goal)} ATR
                from next close
              </p>
            ))
          : "No matching breakouts in the latest batch."}
      </div>
    </section>
  );
}

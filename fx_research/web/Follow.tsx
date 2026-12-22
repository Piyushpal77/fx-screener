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
      win: number;
      reach: number;
      remaining: number;
      expected: number;
      cap: number;
      x: number[];
      regular: boolean;
      edge: boolean;
    }[];
  };
  test: Table;
  periods: Table[];
  forward: Table;
  stale: boolean;
};
const fmt = (v: number) => (v == null ? "—" : v.toFixed(3));
const pct = (v: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
export default function Follow() {
  const [data, set] = useState<Study>(),
    [n, step] = useState(12),
    [group, choose] = useState("Selected"),
    [sample, select] = useState("test");
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const r = await fetch("/api/followthrough");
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
    return <section className="pad">Follow-through study unavailable</section>;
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
    <section className="horizons followthrough">
      <div className="pad">
        <h2>Breakout profitability and follow-through</h2>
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
          aria-label="Follow-through cohort"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="Selected">M21 selected</option>
          <option value="All">All breakouts</option>
        </select>
        <select
          aria-label="Follow-through sample"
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
        Gross ATR per opportunity counts skipped entries as zero. Other measures
        use fills. Each pair shows forecast / observed.
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Rule",
                "Fills / calls",
                "ATR per opportunity",
                "Held",
                "Profitable",
                "Reached +1 ATR",
                "Return ATR",
                "Peak ATR",
                "Peak MAE",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(table).map(([name, r]) => (
              <tr key={name}>
                <td>{name}</td>
                <td>
                  {r.fills} / {r.count}
                </td>
                <td>{fmt(r.gross)}</td>
                <td>{pct(r.held)}</td>
                <td>
                  {pct(r.win)} / {pct(r.wins)}
                </td>
                <td>
                  {pct(r.reach)} / {pct(r.follow)}
                </td>
                <td>
                  {fmt(r.expected)} / {fmt(r.avg)}
                </td>
                <td>
                  {fmt(r.remaining)} / {fmt(r.peak)}
                </td>
                <td>{fmt(r.error)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <h3>Latest H4 forecasts</h3>
        <p>
          Entry at next close. Peak measures the best subsequent close through
          the checkpoint. The profit filter requires over 50% win probability
          and expected return above 0.05 ATR. Currency limits average the long
          and short legs’ historical 80th percentiles.
        </p>
        {!rows.length && "No matching breakouts in the latest batch."}
      </div>
      {rows.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Pair",
                  "Direction",
                  "Profit chance",
                  "+1 ATR chance",
                  "Return ATR",
                  "Peak ATR",
                  "Extension / limit",
                  "Profit filter",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.symbol}>
                  <td>{r.symbol}</td>
                  <td>{r.d > 0 ? "Long" : "Short"}</td>
                  <td>{pct(r.win)}</td>
                  <td>{pct(r.reach)}</td>
                  <td>{fmt(r.expected)}</td>
                  <td>{fmt(r.remaining)}</td>
                  <td>
                    {fmt(r.x[2])} / {fmt(r.cap)} {r.regular ? "" : "· Above"}
                  </td>
                  <td>{r.edge ? "Pass" : "Skip"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

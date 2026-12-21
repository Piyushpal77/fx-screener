import { useEffect, useState } from "react";
type Pair = {
  symbol: string;
  regime: string;
  previous: string;
  phase: string;
  spread: number;
  rotation: number;
  participation: number;
  legs: number;
  direction: number;
  extension: number;
  efficiency: number;
  vol: number;
};
type Leader = {
  currency: string;
  rank: number;
  change: number;
  strength: number;
  prior: number;
  breadth: number;
  legs: number;
};
type Stats = Record<string, number>;
type Data = {
  batch: { cutoff: number; origin: string; leaders: Leader[]; rows: Pair[] };
  stale: boolean;
  replay: { recent?: Record<number, Stats>; earlier?: Record<number, Stats> };
  forward: Record<number, Stats>;
};
const pct = (x?: number) => (x == null ? "—" : (100 * x).toFixed(1) + "%");
const fmt = (x?: number) => (x == null ? "—" : x.toFixed(2));
const signed = (v: number) => (v > 0 ? "+" : "") + fmt(v);
export default function Rotation() {
  const [data, set] = useState<Data>(),
    [error, fail] = useState(false),
    [n, step] = useState(6),
    [symbol, pick] = useState(""),
    [filter, choose] = useState("All"),
    [sample, view] = useState("recent");
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("/api/rotation");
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
  if (error || !data?.batch.rows)
    return (
      <section className="pad">
        {error ? "Rotation update unavailable" : "Waiting for an H4 cycle"}
      </section>
    );
  const { rows, leaders, origin, cutoff } = data.batch;
  const shown = rows.filter(
    (x) =>
      filter === "All" ||
      (filter === "New moves" ? x.direction !== 0 : filter === x.regime),
  );
  const pair = shown.find((x) => x.symbol === symbol) || shown[0];
  const s = (
    sample === "forward"
      ? data.forward
      : sample === "recent"
        ? data.replay.recent
        : data.replay.earlier
  )?.[n];
  return (
    <section className="horizons rotation">
      <div className="line pad tools">
        <h2>Currency leadership</h2>
        <span className="warn">
          {data.stale ? "Stale · " : ""}
          {origin} · {new Date(cutoff * 1000).toISOString().slice(0, 16)} UTC
        </span>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Rank",
                "Currency",
                "Rank change",
                "Strength · ATR",
                "3 bars ago",
                "Change",
                "Net breadth",
                "Peers",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {leaders.map((l) => (
              <tr key={l.currency}>
                <td>{l.rank}</td>
                <td>{l.currency}</td>
                <td
                  className={l.change > 0 ? "pos" : l.change < 0 ? "neg" : ""}
                >
                  {l.change > 0
                    ? "↑ " + l.change
                    : l.change < 0
                      ? "↓ " + -l.change
                      : "—"}
                </td>
                <td>{signed(l.strength)}</td>
                <td>{signed(l.prior)}</td>
                <td>{signed(l.strength - l.prior)}</td>
                <td>{pct(l.breadth)}</td>
                <td>{l.legs}/7</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <h2>Regimes and emerging moves</h2>
        <p>
          {rows.filter((x) => x.direction).length} new directional signals ·{" "}
          {rows.length} / 28 pairs · {leaders.length} / 8 currencies
        </p>
        <small>
          Strength averages signed three-bar moves in ATR units. Each pair
          excludes itself from both currency baskets.
        </small>
      </div>
      <div className="filters">
        <select
          aria-label="Regime filter"
          value={filter}
          onChange={(e) => choose(e.target.value)}
        >
          {[
            "All",
            "New moves",
            "Breakout",
            "Exhaustion risk",
            "Trend",
            "Compression",
            "Range",
            "Transition",
          ].map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Pair",
                "Previous",
                "Current",
                "Signal",
                "Phase",
                "Spread",
                "Rotation",
                "Participation",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((x) => (
              <tr
                key={x.symbol}
                className={x === pair ? "selected" : ""}
                onClick={() => pick(x.symbol)}
              >
                <td>
                  <button>{x.symbol}</button>
                </td>
                <td>{x.previous}</td>
                <td>{x.regime}</td>
                <td
                  className={
                    x.direction > 0 ? "pos" : x.direction < 0 ? "neg" : ""
                  }
                >
                  {x.direction > 0 ? "Up" : x.direction < 0 ? "Down" : "—"}
                </td>
                <td>{x.phase}</td>
                <td>{signed(x.spread)}</td>
                <td>{signed(x.rotation)}</td>
                <td>{pct(x.participation)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        {pair ? (
          <p>
            {pair.symbol} · {pair.legs}/12 peer legs · Trend efficiency{" "}
            {pct(pair.efficiency)} · Extension {fmt(pair.extension)} ATR ·
            Relative volatility {fmt(pair.vol)}×
          </p>
        ) : (
          "No matching pairs at this close."
        )}
        <p>
          A new signal requires a widening strength gap, broad participation and
          a confirming close before a breakout. Reversals cross zero.
          Acceleration strengthens an existing lead.
        </p>
        <h2>Early signal outcomes</h2>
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
          aria-label="Rotation sample"
          value={sample}
          onChange={(e) => view(e.target.value)}
        >
          <option value="recent">Recent replay</option>
          <option value="earlier">Earlier replay</option>
          <option value="forward">Forward only</option>
        </select>
      </div>
      {s?.calls ? (
        <>
          <div className="pad">
            <strong>
              {s.calls} signals · {pct(s.hit)} directional accuracy ·{" "}
              {pct(s.momentum_hit)} matched momentum
            </strong>
            <p>
              Favorable first {pct(s.success)} · Adverse first{" "}
              {pct(s.false_start)} · Neither {pct(s.unresolved)} · Mean onset{" "}
              {fmt(s.onset)} bars on favorable moves
            </p>
            <p>
              Breakout by bar {n} · {pct(s.breakout)} · Gross {fmt(s.gross)} ATR
              from next close
            </p>
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Signal group</th>
                  <th>Calls</th>
                  <th>Direction</th>
                  <th>Gross ATR</th>
                </tr>
              </thead>
              <tbody>
                {[
                  "Reversal",
                  "Acceleration",
                  "Range",
                  "Transition",
                  "Compression",
                ].map((k) => (
                  <tr key={k}>
                    <td>{k}</td>
                    <td>{Math.round(s.calls * s[k + "_share"])}</td>
                    <td>{pct(s[k + "_hit"])}</td>
                    <td>{fmt(s[k + "_gross"])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p className="pad">No completed signals in this sample.</p>
      )}
      <p className="pad">
        First move uses the first close 0.5 ATR in either direction. Phase and
        regime groups overlap. Research only.
      </p>
    </section>
  );
}

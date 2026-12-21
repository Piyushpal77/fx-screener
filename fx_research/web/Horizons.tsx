import { useEffect, useState } from "react";
type Row = {
  symbol: string;
  bars: number;
  direction: number;
  price: number;
  atr: number;
  size: number;
  up: number;
  median: number;
  lower: number;
  upper: number;
  entry: string;
  hits: number;
  samples: number;
  timing: number | null;
  methods: { mode: string; fills: number; mean: number }[];
};
type Stats = Record<number, Record<string, number>>;
type Report = {
  batch: { rows?: Row[]; origin: string; cutoff: number };
  stale: boolean;
  forward: Stats;
  replay: { scores?: Stats; cutoff: number };
};
const pct = (v?: number) => (v == null ? "—" : (v * 100).toFixed(1) + "%");
const fmt = (v?: number) => (v == null ? "—" : v.toFixed(2));
const utc = (ts: number) =>
  new Date(ts * 1000).toISOString().slice(0, 16).replace("T", " ") + " UTC";
export default function Horizons() {
  const [report, set] = useState<Report>(),
    [n, step] = useState(6),
    [symbol, select] = useState(""),
    [forward, mode] = useState(false),
    [failed, fail] = useState(false);
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("/api/horizons");
        if (!r.ok) throw Error();
        const data = await r.json();
        if (live) {
          set(data);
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
  if (failed || !report?.batch.rows)
    return (
      <section className="pad">
        H4 forecast comparison ·{" "}
        {failed ? "Update unavailable" : "Awaiting forecast cycle"}
      </section>
    );
  const { batch, replay, stale } = report;
  const rows = (batch.rows || [])
    .filter((x) => x.bars === n)
    .sort(
      (a, b) =>
        Math.abs(b.up - 0.5) - Math.abs(a.up - 0.5) ||
        a.symbol.localeCompare(b.symbol),
    );
  const current = rows.find((x) => x.symbol === symbol) || rows[0];
  const score = (forward ? report.forward : replay.scores)?.[n];
  const price = (r: Row, a: number) =>
    (r.price + a * r.atr).toFixed(r.symbol.endsWith("JPY") ? 3 : 5);
  return (
    <section className="horizons">
      <div className="line pad tools">
        <h2>H4 forecast paths</h2>
        <span className="warn">
          {stale ? "Stale · " : ""}
          {batch.origin} · {utc(batch.cutoff)}
        </span>
      </div>
      <div className="filters">
        {[6, 12, 30].map((k) => (
          <button
            className={n === k ? "on" : ""}
            key={k}
            onClick={() => step(k)}
          >
            {k} bars
          </button>
        ))}
        <small>{rows.length} / 28 pairs · experimental</small>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Pair",
                "Direction",
                "Up share",
                "Median close",
                "Middle 50%",
                "Size · ATR",
                "0.5 ATR hits",
                "Median onset",
                "Entry study",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr
                key={r.symbol}
                className={r === current ? "selected" : ""}
                onClick={() => select(r.symbol)}
              >
                <td>
                  <button>{r.symbol}</button>
                </td>
                <td
                  className={
                    r.direction > 0 ? "pos" : r.direction < 0 ? "neg" : ""
                  }
                >
                  {r.direction > 0
                    ? "Up"
                    : r.direction < 0
                      ? "Down"
                      : "Neutral"}
                </td>
                <td>{pct(r.up)}</td>
                <td>{price(r, r.median)}</td>
                <td>
                  {price(r, r.lower)} – {price(r, r.upper)}
                </td>
                <td>{fmt(r.size)}</td>
                <td>{r.direction ? r.hits + " / " + r.samples : "—"}</td>
                <td>{r.timing ? r.timing + " bars" : "—"}</td>
                <td>{r.entry}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {current && (
        <div className="pad">
          <strong>
            {current.symbol} · {current.samples} similar historical paths
          </strong>
          <p>
            Up share is the fraction that finished higher. Size measures
            absolute movement. Onset counts only paths reaching 0.5 ATR in the
            forecast direction at a close.
          </p>
          {current.methods.map((m) => (
            <p key={m.mode}>
              {m.mode} · {m.fills} triggers · {fmt(m.mean)} ATR per setup
            </p>
          ))}
          <small>
            Immediate uses the next close. Pullback and breakout wait up to
            three bars for a 0.25 ATR move against or with the forecast, then
            use the following close. Misses count as zero. Gross research only.
          </small>
        </div>
      )}
      <div className="filters">
        <button className={!forward ? "on" : ""} onClick={() => mode(false)}>
          Historical replay
        </button>
        <button className={forward ? "on" : ""} onClick={() => mode(true)}>
          Forward results
        </button>
      </div>
      <div className="pad">
        {score?.count ? (
          <>
            <strong>
              {score.calls} directional calls / {score.count} estimates ·{" "}
              {score.cycles} closes{" "}
              {forward
                ? ""
                : "· development data through " + utc(replay.cutoff)}
            </strong>
            <p>
              Direction {pct(score.hit)} · Momentum {pct(score.momentum)} on the
              same calls
            </p>
            <p>
              Matched direction {pct(score.paired)} · Core {pct(score.core)}{" "}
              across {score.pairs} shared calls
            </p>
            <p>
              Size error {fmt(score.matched_error)} · Recent median error{" "}
              {fmt(score.recent_error)} ATR
            </p>
            <p>
              Closing price error {fmt(score.error)} · Unchanged price error{" "}
              {fmt(score.flat)} ATR
            </p>
            <p>
              Entry study {fmt(score.chosen)} · Immediate {fmt(score.immediate)}{" "}
              ATR per call · Filled {pct(score.filled)}
            </p>
            <p>
              0.5 ATR reached {pct(score.reached)} · Onset error{" "}
              {fmt(score.timing_error)} bars on hits
            </p>
          </>
        ) : (
          "Awaiting eligible completed outcomes."
        )}
      </div>
    </section>
  );
}

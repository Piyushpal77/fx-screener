import { useEffect, useState } from "react";
import "./unified.css";
import Monitor, { type Operations } from "./Monitor";
import { isPlainLeftClick, navigateUrl, readParams } from "./nav";
type Forecast = {
  symbol: string;
  n: number;
  regime: string;
  cost: number;
  directions: Record<string, number>;
  calls: Record<
    string,
    { peak: number | null; win: number | null; net: number | null }
  >;
};
type Results = Record<number, Record<string, Record<string, number>>>;
type Dashboard = {
  operations: Operations;
  batch: { origin: string; cutoff: number; rows: Forecast[] };
  pairs: string[];
  cycles: number;
  pending: number;
  settled: number;
  gaps: number;
  registered: number;
  asof: number;
  test: Results;
  forward: Results;
  periods: Results[];
  stale: boolean;
};
const time = (v: number) =>
  new Date(v * 1000).toISOString().slice(0, 16).replace("T", " ") + " UTC";
const num = (v?: number | null) => (v == null ? "—" : v.toFixed(4));
const rate = (v?: number | null) =>
  v == null ? "—" : (v * 100).toFixed(1) + "%";
const side = (v?: number) =>
  v == null ? "—" : v === 0 ? "Skip" : v > 0 ? "Long" : "Short";
const horizons = [6, 12, 30];
export default function Unified() {
  const [data, set] = useState<Dashboard>(),
    [n, setHorizon] = useState(() => {
      const h = Number(readParams().get("n"));
      return horizons.includes(h) ? h : 12;
    }),
    [sample, select] = useState("forward"),
    [active, filter] = useState(false);
  useEffect(() => {
    const sync = () => {
      const h = Number(readParams().get("n"));
      if (horizons.includes(h)) setHorizon(h);
    };
    window.addEventListener("popstate", sync);
    return () => window.removeEventListener("popstate", sync);
  }, []);
  const horizon = (next: number) => {
    setHorizon(next);
    navigateUrl({ view: "lab", model: "unified", n: next }, true);
  };
  const openInCommand = (symbol?: string, h = n) => {
    navigateUrl({ view: "command", pair: symbol, n: h });
  };
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("/api/consolidation", { cache: "no-store" });
        if (!r.ok) throw Error();
        const body = await r.json();
        if (live) set(body);
      } catch {
        if (live) set(undefined);
      }
    }
    refresh();
    const id = setInterval(refresh, 30000);
    return () => {
      live = false;
      clearInterval(id);
    };
  }, []);
  if (!data?.batch)
    return <section className="pad">Forecast dashboard unavailable</section>;
  const b = data.batch,
    rows = new Map(b.rows.map((r) => [r.symbol + r.n, r])),
    table = (
      sample === "forward"
        ? data.forward
        : sample === "test"
          ? data.test
          : data.periods[Number(sample)]
    )[n];
  const pairRows = data.pairs
    .map((symbol) => {
      const directions = horizons.map(
        (k) => rows.get(symbol + k)?.directions.M11,
      );
      const calls = directions.filter(Boolean);
      const current = rows.get(symbol + n);
      const alignment =
        calls.length < 2
          ? "—"
          : new Set(calls).size === 1
            ? "Aligned"
            : "Mixed";
      return {
        symbol,
        directions,
        alignment,
        current,
        active: !!(
          calls.length ||
          current?.directions["M13 selected"] ||
          current?.directions["Exhaustion + 3"]
        ),
      };
    })
    .filter((r) => !active || r.active)
    .sort(
      (a, b) =>
        Number(b.active) - Number(a.active) || a.symbol.localeCompare(b.symbol),
    );
  return (
    <section className="horizons unified">
      <div className="pad">
        <h2>FX forecast dashboard</h2>
        <p>
          {data.stale ? "STALE · " : ""}
          {b.origin.toUpperCase()} · {time(b.cutoff)} · {b.rows.length} /{" "}
          {data.pairs.length * 3} H4 observations · Research only
        </p>
      </div>
      <div className="filters unifiedNav">
        <select
          aria-label="Forecast horizon"
          value={n}
          onChange={(e) => horizon(Number(e.target.value))}
        >
          {horizons.map((k) => (
            <option key={k} value={k}>
              {k} H4 bars
            </option>
          ))}
        </select>
        <div className="unifiedLinks">
          <a href="/api/command/export?scope=forecasts&format=csv" download>
            Export forecasts CSV
          </a>
          <a href="/api/command/export?scope=prospective&format=csv" download>
            Export prospective CSV
          </a>
          <a
            href={`?view=command&n=${n}`}
            onClick={(e) => {
              if (isPlainLeftClick(e)) {
                e.preventDefault();
                openInCommand(undefined, n);
              }
            }}
          >
            Open Command centre →
          </a>
        </div>
      </div>
      <Monitor ops={data.operations} n={n} inspect={openInCommand} />
      <div className="evidenceStrip">
        {[
          ["Prospective cycles", data.cycles],
          ["Awaiting checkpoint", data.pending],
          ["Data gaps", data.gaps],
          ["Settled observations", data.settled],
        ].map(([label, value]) => (
          <div key={label}>
            <small>{label}</small>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="pad">
        Forward registration {time(data.registered)} ·{" "}
        {data.settled
          ? "Forward results are provisional."
          : "No settled prospective evidence. Snapshots are excluded."}
      </div>
      <div className="filters">
        <select
          aria-label="Evidence sample"
          value={sample}
          onChange={(e) => select(e.target.value)}
        >
          <option value="test">Historical · four periods</option>
          {data.periods.map((_, i) => (
            <option key={i} value={i}>
              Historical period {i + 1}
            </option>
          ))}
          <option value="forward">Prospective only</option>
        </select>
      </div>
      <div className="pad">
        <h3>
          {sample === "forward"
            ? "Prospective evidence"
            : "Historical replay · " + time(data.asof)}
        </h3>
        <p>
          Gross, net and double-cost returns in ATR per opportunity. Skips count
          as zero. Accuracy and net wins use fills only. Dates count distinct
          entry signal times.
        </p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Engine",
                "Fills / possible",
                "Dates",
                "Direction",
                "Net wins",
                "Gross",
                "Net",
                "2× cost",
                "Positive periods",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody className="evidenceBody">
            {Object.entries(table).map(([k, r]) => (
              <tr key={k}>
                <td>{k}</td>
                <td>
                  {r.fills} / {r.count}
                </td>
                <td>{r.dates}</td>
                <td>{rate(r.accuracy)}</td>
                <td>{rate(r.wins)}</td>
                <td>{num(r.gross)}</td>
                <td>{num(r.net)}</td>
                <td>{num(r.stress)}</td>
                <td>
                  {sample === "test"
                    ? data.periods.filter((p) => p[n][k]?.net > 0).length +
                      " / 4"
                    : "—"}
                </td>
              </tr>
            ))}
            {!Object.keys(table).length && (
              <tr>
                <td colSpan={9}>No settled observations for this horizon</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <h3>Latest forecasts · {n} bars</h3>
        <p>
          M11 is the reference. M13 is available at 12 and 30 bars. Exhaustion +
          3 indicates a watch direction pending two improving closes and a 0.5
          ATR recovery by bar three. Immediate entry uses the next close.
          Delayed entry uses the close after confirmation.
        </p>
        <p>
          Peak, net win estimate and expected net ATR use the M29 immediate M11
          model. Estimates are experimental. Alignment requires at least two M11
          calls and does not affect selection. A dash means unavailable.
        </p>
        <label>
          <input
            type="checkbox"
            checked={active}
            onChange={(e) => filter(e.target.checked)}
          />{" "}
          Show signals only
        </label>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Pair",
                "M11 · 6",
                "M11 · 12",
                "M11 · 30",
                "Alignment",
                "M13",
                "Exhaustion + 3",
                "Peak ATR",
                "Net win",
                "Net ATR",
                "Cost ATR",
                "Regime",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {pairRows.map(({ symbol, directions, alignment, current: r }) => (
              <tr key={symbol}>
                <td>
                  <button
                    className="pairLink"
                    aria-label={`Open ${symbol} in Command centre`}
                    onClick={() => openInCommand(symbol, n)}
                  >
                    {symbol}
                  </button>
                </td>
                {directions.map((d, i) => (
                  <td
                    key={i}
                    className={horizons[i] === n ? "focusHorizon" : ""}
                  >
                    {side(d)}
                  </td>
                ))}
                <td>{alignment}</td>
                <td>{side(r?.directions["M13 selected"])}</td>
                <td>{side(r?.directions["Exhaustion + 3"])}</td>
                <td>{num(r?.calls.M11?.peak)}</td>
                <td>{rate(r?.calls.M11?.win)}</td>
                <td>{num(r?.calls.M11?.net)}</td>
                <td>{num(r?.cost)}</td>
                <td>{r?.regime ?? "—"}</td>
              </tr>
            ))}
            {!pairRows.length && (
              <tr>
                <td colSpan={12}>No matching signals</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <p className="pad">
        Costs use M26 spread, slippage and financing assumptions. Historical
        entries are spaced by horizon. Prospective observations can overlap.
      </p>
    </section>
  );
}

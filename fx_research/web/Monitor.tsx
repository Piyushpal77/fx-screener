import { useState } from "react";
type Candidate = {
  symbol: string;
  net: number;
  stress: number;
  cost: number;
  win: number | null;
  peak: number | null;
  side: number;
  reason: string;
};
type Stats = {
  cycles: number;
  fills: number;
  dates: number;
  net: number | null;
  stress: number | null;
  wins: number | null;
};
type Result = { recent: Stats; prior: Stats; flag: string; total: number };
export type Operations = {
  alerts: string[];
  current: boolean;
  healthy: boolean;
  heartbeat?: number;
  monitor: null | {
    registered: number;
    checked: number;
    next: number;
    recorded: boolean;
    window: number;
    rankings: Record<number, Candidate[]>;
    results: Record<number, Record<string, Result>>;
  };
};
const stamp = (v?: number) =>
  v
    ? new Date(v * 1000).toISOString().slice(0, 19).replace("T", " ") + " UTC"
    : "Unavailable";
const fmt = (v: number | null) => (v == null ? "—" : v.toFixed(4));
const pct = (v: number | null) =>
  v == null ? "—" : (100 * v).toFixed(1) + "%";
export default function Monitor({
  ops,
  n,
  inspect,
}: {
  ops: Operations;
  n: number;
  inspect?: (symbol: string, h: number) => void;
}) {
  const [qualified, only] = useState(false);
  const m = ops.monitor,
    list = m?.rankings[n] ?? [],
    positive = list.filter((r) => r.stress > 0);
  const rows = qualified ? positive : list;
  const signals = Object.entries(m?.results[n] ?? {}).filter(([, r]) =>
    ["Net loss", "Slowing", "Cost sensitive"].includes(r.flag),
  );
  return (
    <>
      <div className="opsBar" role="status">
        <strong className={ops.current ? "positiveState" : "watchState"}>
          {!ops.healthy
            ? "Checks required"
            : ops.current
              ? "Prospective tracking"
              : "Research preview"}
        </strong>
        {ops.alerts.map((a) => (
          <span key={a}>{a}</span>
        ))}
      </div>
      <div className="pad">
        <small>
          Worker {stamp(ops.heartbeat)} · Monitor {stamp(m?.checked)} · Next H4
          close {ops.healthy ? stamp(m?.next) : "Check feed"}
        </small>
        {signals.length > 0 && (
          <p className="watchState">
            Performance review ·{" "}
            {signals.map(([k, r]) => k + " — " + r.flag).join(" · ")}
          </p>
        )}
      </div>
      {ops.healthy && m ? (
        <>
          <div className="rankHead">
            <div>
              <h3>Ranked M11 opportunities · {n} bars</h3>
              <p>
                {positive.length} of {list.length} clear double costs ·{" "}
                {ops.current ? "Recorded" : "Preview only"}
              </p>
            </div>
            <label>
              <input
                type="checkbox"
                checked={qualified}
                onChange={(e) => only(e.target.checked)}
              />{" "}
              Qualifying only
            </label>
          </div>
          <div className="scroll">
            <table className="rankTable">
              <thead>
                <tr>
                  {[
                    "Rank",
                    "Pair",
                    "Side",
                    "Peak ATR",
                    "Net win",
                    "Cost ATR",
                    "Net ATR",
                    "2× cost ATR",
                    "Assessment",
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={r.symbol}>
                    <td>{i + 1}</td>
                    <td>
                      {inspect ? (
                        <button
                          className="pairLink"
                          aria-label={`Open ranked ${r.symbol} in Command centre`}
                          onClick={() => inspect(r.symbol, n)}
                        >
                          {r.symbol}
                        </button>
                      ) : (
                        r.symbol
                      )}
                    </td>
                    <td>{r.side > 0 ? "Long" : "Short"}</td>
                    <td>{fmt(r.peak)}</td>
                    <td>{pct(r.win)}</td>
                    <td>{fmt(r.cost)}</td>
                    <td>{fmt(r.net)}</td>
                    <td>{fmt(r.stress)}</td>
                    <td
                      className={r.stress > 0 ? "positiveState" : "watchState"}
                    >
                      {r.reason}
                    </td>
                  </tr>
                ))}
                {!rows.length && (
                  <tr>
                    <td colSpan={9}>
                      {qualified
                        ? "No call clears double costs"
                        : "No scored M11 calls"}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <p className="pad">
            Ordered by estimated net ATR less one additional round-trip cost.
            Only the highest positive result enters the ranking study. Entry at
            the next close, exit at bar {n}. This experimental screen has no
            live execution authority.
          </p>
        </>
      ) : (
        <div className="pad watchState">
          Rankings paused until the worker, market data and monitor checks pass.
        </div>
      )}
      {m && (
        <details className="rolling" open>
          <summary>
            Prospective monitor · {n} bars ·{" "}
            {m.recorded
              ? "Ranking recorded"
              : "No ranking recorded for this batch"}
          </summary>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Engine",
                    "Cycles",
                    "Filled dates",
                    "Fills",
                    "Wins",
                    "Prior net",
                    "Recent net",
                    "2× cost",
                    "Status",
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(m.results[n]).map(([name, r]) => (
                  <tr key={name}>
                    <td>{name}</td>
                    <td>
                      {r.recent.cycles} / {m.window}
                    </td>
                    <td>{r.recent.dates}</td>
                    <td>{r.recent.fills}</td>
                    <td>{pct(r.recent.wins)}</td>
                    <td>{fmt(r.prior.net)}</td>
                    <td>{fmt(r.recent.net)}</td>
                    <td>{fmt(r.recent.stress)}</td>
                    <td
                      className={
                        r.flag === "Positive"
                          ? "positiveState"
                          : r.flag === "Collecting"
                            ? ""
                            : "watchState"
                      }
                    >
                      {r.flag}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Recent and preceding {m.window} fully settled signal times, in ATR
            per opportunity. Status requires a full recent window with fills at
            four or more times. Rank 1 and matched M11 use only recorded ranking
            cycles, including skips. Windows may overlap in market exposure.
            Alerts are descriptive.
          </p>
          <small>Ranking registration {stamp(m.registered)}</small>
        </details>
      )}
    </>
  );
}

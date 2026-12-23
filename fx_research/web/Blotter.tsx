import { useState } from "react";
import type { Operations } from "./Monitor";
import { isPlainLeftClick, navigateUrl } from "./nav";

export type ActiveWindow = {
  t: number;
  symbol: string;
  n: number;
  regime?: string;
  expiry: number;
  elapsed: number;
  engines: Record<
    string,
    {
      state: string;
      entry: number | null;
      direction: number;
      net: number | null;
    }
  >;
};

const utc = (t?: number | null) =>
  t
    ? new Date(t * 1000).toISOString().slice(5, 16).replace("T", " ") + " UTC"
    : "—";
const fmt = (v?: number | null) => (v == null ? "—" : v.toFixed(4));
const pct = (v?: number | null) =>
  v == null ? "—" : (100 * v).toFixed(1) + "%";
const pair = (s: string) => s.slice(0, 3) + "/" + s.slice(3);

export default function Blotter({
  ops,
  ok,
  n,
  active,
  inspect,
}: {
  ops: Operations;
  ok: boolean;
  n: number;
  active: ActiveWindow[] | null;
  inspect: (symbol: string, h: number) => void;
}) {
  const [tab, setTab] = useState<"ranked" | "lifecycle">("ranked");
  const [qualified, setQualified] = useState(false);
  const [horizonFilter, setHorizonFilter] = useState("all");
  const [engineFilter, setEngineFilter] = useState("M11");

  const monitor = ok ? ops.monitor : null;
  const ranked = monitor?.rankings[n] ?? [];
  const passing = ranked.filter((r) => r.stress > 0);
  const visibleRanked = qualified ? passing : ranked;
  const rankStatus = monitor?.results[n]?.["Rank 1"]?.flag;

  const activeItems = (active ?? []).flatMap((w) =>
    Object.entries(w.engines)
      .filter(
        ([eng]) =>
          (horizonFilter === "all" || w.n === Number(horizonFilter)) &&
          (engineFilter === "all" || eng === engineFilter),
      )
      .map(([engine, info]) => ({ ...w, engine, info })),
  );

  const totalOpenM11 = (active ?? []).filter(
    (w) =>
      w.engines.M11 &&
      ["Open", "Awaiting entry", "Confirming"].includes(w.engines.M11.state),
  ).length;

  return (
    <details className="captureAudit commandBlotter">
      <summary>
        <b>Ranked blotter &amp; active lifecycle</b> · M11 · {n} bars ·{" "}
        {monitor
          ? `${passing.length} of ${ranked.length} clear 2× costs (${ops.current ? "Recorded" : "Preview"})`
          : "Rankings paused"}{" "}
        ·{" "}
        {active == null
          ? "Lifecycle unavailable"
          : `${totalOpenM11} active M11 windows`}
      </summary>
      <div className="blotterBar">
        <div className="cmdTabs">
          <button
            className={tab === "ranked" ? "on" : ""}
            aria-pressed={tab === "ranked"}
            onClick={() => setTab("ranked")}
          >
            Ranked M11 ({ranked.length})
          </button>
          <button
            className={tab === "lifecycle" ? "on" : ""}
            aria-pressed={tab === "lifecycle"}
            onClick={() => setTab("lifecycle")}
          >
            Active lifecycle ({active?.length ?? 0})
          </button>
        </div>
        <div className="blotterActions">
          <a href={`/api/command/export?scope=forecasts&format=csv`} download>
            Export forecasts CSV
          </a>
          <a href={`/api/command/export?scope=prospective&format=csv`} download>
            Export prospective CSV
          </a>
          <a
            href={`?view=lab&model=unified&n=${n}`}
            onClick={(e) => {
              if (isPlainLeftClick(e)) {
                e.preventDefault();
                navigateUrl({ view: "lab", model: "unified", n });
              }
            }}
          >
            Open unified monitor →
          </a>
        </div>
      </div>

      {tab === "ranked" ? (
        !monitor ? (
          <p className="warn">
            Rankings paused until worker, market data and monitor checks pass.
          </p>
        ) : (
          <>
            <div className="blotterSub">
              <span>
                Ordered by M29 predicted net ATR minus one extra round-trip
                cost.
                {rankStatus ? ` Rolling Rank 1 status: ${rankStatus}.` : ""}
              </span>
              <label>
                <input
                  type="checkbox"
                  checked={qualified}
                  onChange={(e) => setQualified(e.target.checked)}
                />{" "}
                Clear double costs only
              </label>
            </div>
            {visibleRanked.length ? (
              <div className="scroll">
                <table>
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
                      ].map((h) => (
                        <th key={h}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {visibleRanked.map((r) => {
                      const idx = ranked.findIndex(
                        (item) => item.symbol === r.symbol,
                      );
                      return (
                        <tr key={r.symbol}>
                          <td>{idx + 1}</td>
                          <td>
                            <button
                              aria-label={`Open ${r.symbol} ${n} bars`}
                              onClick={() => inspect(r.symbol, n)}
                            >
                              {pair(r.symbol)}
                            </button>
                          </td>
                          <td className={r.side > 0 ? "pos" : "neg"}>
                            {r.side > 0 ? "Long" : "Short"}
                          </td>
                          <td>{fmt(r.peak)}</td>
                          <td>{pct(r.win)}</td>
                          <td>{fmt(r.cost)}</td>
                          <td>{fmt(r.net)}</td>
                          <td>{fmt(r.stress)}</td>
                          <td className={r.stress > 0 ? "pos" : "warn"}>
                            {r.reason}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>
                {qualified
                  ? "No ranked M11 call clears double costs at this horizon."
                  : "No scored M11 calls at this horizon."}
              </p>
            )}
            <p>
              Select a pair to inspect its chart and history. Calendar
              reconstructions are excluded from rankings. Research estimates
              only; no orders are placed.
            </p>
          </>
        )
      ) : active == null ? (
        <p className="warn">Prospective lifecycle ledger unavailable.</p>
      ) : (
        <>
          <div className="blotterSub">
            <div className="blotterSelects">
              <select
                aria-label="Lifecycle horizon"
                value={horizonFilter}
                onChange={(e) => setHorizonFilter(e.target.value)}
              >
                <option value="all">All horizons</option>
                <option value="6">6 H4 bars</option>
                <option value="12">12 H4 bars</option>
                <option value="30">30 H4 bars</option>
              </select>
              <select
                aria-label="Lifecycle engine"
                value={engineFilter}
                onChange={(e) => setEngineFilter(e.target.value)}
              >
                <option value="M11">M11</option>
                <option value="M13 selected">M13 selected</option>
                <option value="Exhaustion + 3">Exhaustion + 3</option>
                <option value="Momentum">Momentum</option>
                <option value="all">All engines</option>
              </select>
            </div>
            <span>
              Post-registration prospective windows not yet settled · UTC
            </span>
          </div>
          {activeItems.length ? (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    {[
                      "Signal",
                      "Pair",
                      "Horizon",
                      "Engine",
                      "Side",
                      "Status",
                      "H4 bars",
                      "Entry",
                      "Expiry",
                    ].map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {activeItems.map((item) => (
                    <tr
                      key={`${item.t}-${item.symbol}-${item.n}-${item.engine}`}
                    >
                      <td>{utc(item.t)}</td>
                      <td>
                        <button
                          aria-label={`Inspect active ${item.symbol} ${item.n} bars`}
                          onClick={() => inspect(item.symbol, item.n)}
                        >
                          {pair(item.symbol)}
                        </button>
                      </td>
                      <td>{item.n}</td>
                      <td>{item.engine}</td>
                      <td className={item.info.direction > 0 ? "pos" : "neg"}>
                        {item.info.direction > 0 ? "Long" : "Short"}
                      </td>
                      <td
                        className={
                          item.info.state === "Open"
                            ? "pos"
                            : ["Price gap", "Unresolved"].includes(
                                  item.info.state,
                                )
                              ? "warn"
                              : ""
                        }
                      >
                        {item.info.state}
                      </td>
                      <td>
                        {item.elapsed} / {item.n}
                      </td>
                      <td>{utc(item.info.entry)}</td>
                      <td>{utc(item.expiry)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p>
              {active.length
                ? "No active prospective windows match the selected horizon and engine."
                : "Waiting for eligible post-registration prospective H4 windows. Previews and reconstructions are excluded."}
            </p>
          )}
          <p>
            Open and awaiting-entry states are provisional observations from
            archived H4 closes. Only the prospective audit ledger supplies
            settled returns.
          </p>
        </>
      )}
    </details>
  );
}

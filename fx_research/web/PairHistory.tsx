import { useEffect, useState } from "react";

type Stats = {
  fills: number;
  accuracy: number | null;
  wins: number | null;
  net: number;
  stress: number;
};
type Sample = {
  lifecycle?: {
    t: number;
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
  }[];
  settled: number;
  pending: number;
  gaps: number;
  stats: Record<string, Stats>;
  recent: {
    t: number;
    state: string;
    directions: Record<string, number>;
    result: Record<
      string,
      { net: number; stress: number; entry: number } | null
    > | null;
  }[];
};
type Archive = {
  cutoff: number;
  asof: number;
  forward: Sample;
  history: Sample | null;
};
const date = (t: number) =>
  new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ");
const pct = (v?: number | null) =>
  v == null ? "—" : (v * 100).toFixed(1) + "%";
const atr = (v?: number) => (v == null ? "—" : v.toFixed(4));

export default function PairHistory({
  symbol,
  n,
  cutoff,
}: {
  symbol: string;
  n: number;
  cutoff: number;
}) {
  const [data, set] = useState<Archive>();
  const [failed, fail] = useState(false);
  const [history, replay] = useState(false);
  const [engine, choose] = useState("M11");
  useEffect(() => {
    let active = true;
    let timer: number;
    async function load() {
      try {
        const response = await fetch("/api/command/" + symbol + "/" + n, {
          cache: "no-store",
          signal: AbortSignal.timeout(12000),
        });
        if (!response.ok) throw Error();
        const archive: Archive = await response.json();
        if (archive.cutoff !== cutoff) throw Error();
        if (active) {
          set(archive);
          fail(false);
        }
      } catch {
        if (active) fail(true);
      } finally {
        if (active) timer = window.setTimeout(load, 30000);
      }
    }
    load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [symbol, n, cutoff]);
  const sample = history ? data?.history : data?.forward;
  const stats = sample?.stats[engine];
  return (
    <section className="pairHistory" aria-label="Pair history">
      <div className="cmdLine">
        <div>
          <small>Forecast history · {n} H4 bars</small>
          <h2>
            {symbol.slice(0, 3)}/{symbol.slice(3)} · {engine}
          </h2>
        </div>
        <div className="cmdTabs">
          <select
            aria-label="History engine"
            value={engine}
            onChange={(e) => choose(e.target.value)}
          >
            {[
              "M11",
              ...(n === 6 ? [] : ["M13 selected"]),
              "Exhaustion + 3",
              "Momentum",
            ].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          {[false, true].map((v) => (
            <button
              key={String(v)}
              aria-pressed={v === history}
              className={v === history ? "on" : ""}
              onClick={() => replay(v)}
            >
              {v ? "Historical replay" : "Prospective"}
            </button>
          ))}
        </div>
      </div>
      {failed ? (
        <p role="alert">Pair history unavailable. Retrying automatically.</p>
      ) : !data ? (
        <p>Loading pair history…</p>
      ) : !sample ? (
        <p>Verified replay unavailable.</p>
      ) : (
        <>
          <p className={history ? "warn" : "dim"}>
            {history
              ? "Historical test periods through " +
                date(data.asof) +
                " UTC · excluded from forward results"
              : "Prospective ledger through " +
                date(cutoff) +
                " UTC · " +
                sample.pending +
                " pending · " +
                sample.gaps +
                " unresolved"}
          </p>
          {!history && (
            <div
              className="lifePanel"
              aria-label="Forecast lifecycle"
              role="region"
            >
              <p>
                <b>Forecast lifecycle</b> · {engine} · UTC
              </p>
              {sample.lifecycle?.length ? (
                <>
                  <div className="scroll">
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Signal",
                            "Side",
                            "Status",
                            "H4 bars",
                            "Entry",
                            "Expiry",
                            "Final net ATR",
                          ].map((label) => (
                            <th key={label}>{label}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {sample.lifecycle.map((row) => {
                          const item = row.engines[engine];
                          return (
                            <tr key={row.t}>
                              <td>{date(row.t)}</td>
                              <td>
                                {item.direction > 0
                                  ? "Long"
                                  : item.direction < 0
                                    ? "Short"
                                    : "Skip"}
                              </td>
                              <td
                                className={
                                  item.state === "Open"
                                    ? "pos"
                                    : ["Price gap", "Unresolved"].includes(
                                          item.state,
                                        )
                                      ? "warn"
                                      : ""
                                }
                              >
                                {item.state}
                              </td>
                              <td>
                                {row.elapsed} / {n}
                              </td>
                              <td>{item.entry ? date(item.entry) : "—"}</td>
                              <td>{date(row.expiry)}</td>
                              <td>{atr(item.net ?? undefined)}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <p>
                    All unexpired windows and the latest 12 opportunities. Entry
                    times are scheduled model closes. Open states are
                    provisional. Only settled fills show a final return.
                  </p>
                </>
              ) : (
                <p>
                  Waiting for the first prospective forecast for this pair and
                  horizon.
                </p>
              )}
            </div>
          )}
          {stats ? (
            <>
              <div className="cmdStats">
                {[
                  ["Settled", sample.settled],
                  ["Fills", stats.fills],
                  ["Direction correct", pct(stats.accuracy)],
                  ["Net wins", pct(stats.wins)],
                  ["Net ATR", atr(stats.net)],
                  ["Double-cost ATR", atr(stats.stress)],
                ].map(([label, value]) => (
                  <div key={label}>
                    <small>{label}</small>
                    <b>{value}</b>
                  </div>
                ))}
              </div>
              <p>
                Percentages use fills. Average returns include every settled
                opportunity, with zero for skips. Overlapping forecasts can
                share price moves.
              </p>
            </>
          ) : (
            <p>No settled forecasts for this pair and horizon.</p>
          )}
          {sample.recent.length > 0 && (
            <div className="scroll">
              <table>
                <caption>
                  Latest {sample.recent.length} opportunities · newest first
                </caption>
                <thead>
                  <tr>
                    {[
                      "Signal UTC",
                      "Direction",
                      "Outcome",
                      "Entry bar",
                      "Net ATR",
                      "Double-cost ATR",
                    ].map((k) => (
                      <th key={k}>{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {sample.recent.map((r) => {
                    const d = r.directions[engine],
                      fill = r.result?.[engine];
                    return (
                      <tr key={r.t}>
                        <td>{date(r.t)}</td>
                        <td>{d > 0 ? "Long" : d < 0 ? "Short" : "Skip"}</td>
                        <td>
                          {!r.result
                            ? r.state
                            : fill
                              ? "Filled"
                              : d
                                ? "Unconfirmed"
                                : "Skipped"}
                        </td>
                        <td>{fill?.entry ?? "—"}</td>
                        <td>{atr(fill?.net)}</td>
                        <td>{atr(fill?.stress)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

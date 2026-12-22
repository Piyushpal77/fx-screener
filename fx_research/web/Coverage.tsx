import { useState } from "react";
import { steps } from "./horizonComparison";

export type CoverageRow = {
  symbol: string;
  states: string[];
  archive: boolean;
  missing: number[];
  extra: number[];
  duplicates: number[];
};

function issues(row: CoverageRow) {
  if (!row.archive) return "Archive unavailable";
  return (
    (
      [
        ["Missing", row.missing],
        ["Extra", row.extra],
        ["Duplicate", row.duplicates],
      ] as const
    )
      .filter(([, dates]) => dates.length)
      .map(
        ([name, dates]) =>
          name +
          " " +
          dates
            .map((t) =>
              new Date(t * 1000).toISOString().slice(0, 16).replace("T", " "),
            )
            .join(", "),
      )
      .join(" · ") || "21 scheduled timestamps match"
  );
}

export default function Coverage({
  rows,
  original,
  recovered,
  total,
  inspect,
}: {
  rows: CoverageRow[] | null;
  original: number;
  recovered: number;
  total: number;
  inspect: (symbol: string, n: number) => void;
}) {
  const [all, show] = useState(false);
  const visible = rows?.filter(
    (r) =>
      all ||
      r.states.some((s) => s !== "Original") ||
      !r.archive ||
      r.extra.length ||
      r.missing.length ||
      r.duplicates.length,
  );
  return (
    <details className="captureAudit forecastCoverage">
      <summary>
        <b>Forecast coverage</b> · {original} of {total} original · {recovered}{" "}
        recovered · {total - original - recovered} unavailable
      </summary>
      {!visible ? (
        <p>Calendar details unavailable for this batch.</p>
      ) : (
        <>
          <p>
            Last 21 scheduled H4 closes · UTC. Recovered forecasts are excluded
            from rankings and prospective results. Select a window to inspect
            it.
          </p>
          <label>
            <input
              type="checkbox"
              checked={all}
              onChange={(e) => show(e.target.checked)}
            />{" "}
            Show all pairs
          </label>
          {visible.length ? (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Pair</th>
                    {steps.map((n) => (
                      <th key={n}>{n} bars</th>
                    ))}
                    <th>Archived timestamps · UTC</th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((r) => (
                    <tr key={r.symbol}>
                      <td>
                        {r.symbol.slice(0, 3)}/{r.symbol.slice(3)}
                      </td>
                      {r.states.map((state, i) => (
                        <td key={steps[i]}>
                          <button
                            aria-label={
                              r.symbol + " " + steps[i] + " bars " + state
                            }
                            className={
                              state === "Original"
                                ? "pos"
                                : state === "Recovered"
                                  ? "warn"
                                  : "dim"
                            }
                            onClick={() => inspect(r.symbol, steps[i])}
                          >
                            {state}
                          </button>
                        </td>
                      ))}
                      <td>{issues(r)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p>All original windows are present and the timestamps match.</p>
          )}
        </>
      )}
    </details>
  );
}

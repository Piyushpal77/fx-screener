import { useState } from "react";
import { splitCalls, type Call } from "./currency";

export default function CurrencyBreakdown({
  calls,
  n,
  current,
  inspect,
}: {
  calls: Call[] | null;
  n: number;
  current: boolean;
  inspect: (symbol: string) => void;
}) {
  const [qualified, filter] = useState(false);
  const rows = splitCalls(calls ?? [], qualified);
  const count = calls?.filter((c) => c.stress > 0).length ?? 0;
  const links = (items: Call[]) =>
    items.length
      ? items.map(({ symbol, side }) => (
          <button key={symbol} onClick={() => inspect(symbol)}>
            {side > 0 ? "Long" : "Short"} {symbol.slice(0, 3)}/{symbol.slice(3)}
          </button>
        ))
      : "—";
  return (
    <details className="captureAudit currencyBreakdown">
      <summary>
        <b>Currency breakdown</b> · M11 · {n} bars ·{" "}
        {calls
          ? (current ? "Recorded" : "Preview") +
            " · " +
            count +
            " of " +
            calls.length +
            " ranked pairs clear double costs"
          : "Rankings unavailable"}
      </summary>
      {calls && (
        <>
          <div className="cmdTabs">
            {[false, true].map((v) => (
              <button
                key={String(v)}
                className={v === qualified ? "on" : ""}
                aria-pressed={v === qualified}
                onClick={() => filter(v)}
              >
                {v ? "Clear double costs" : "All ranked"}
              </button>
            ))}
          </div>
          {rows.length ? (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Currency</th>
                    <th>Long currency</th>
                    <th>Short currency</th>
                    <th>Net count</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.code}>
                      <td>
                        <b>{r.code}</b>
                        {r.repeated && (
                          <span className="warn"> · Repeated</span>
                        )}
                      </td>
                      <td>{links(r.long)}</td>
                      <td>{links(r.short)}</td>
                      <td
                        className={
                          r.balance > 0 ? "pos" : r.balance < 0 ? "neg" : "dim"
                        }
                      >
                        {r.balance > 0 ? "+" : ""}
                        {r.balance}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p>
              {qualified
                ? "No ranked pairs clear double costs."
                : "No ranked calls at this horizon."}
            </p>
          )}
          <p>
            Each pair counts once on each side. Repeated means two or more calls
            share a currency direction. Counts ignore position size and
            correlation. Select a pair to open its chart and reset watchlist
            filters.
          </p>
        </>
      )}
    </details>
  );
}

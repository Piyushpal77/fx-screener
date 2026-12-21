import { useState } from "react";
type Path = {
  samples: number;
  bars: number;
  median_atr: number;
  excursion: number;
  hits: number;
  onset: number | null;
  milestones: Record<string, { onset: number | null; hits: number }>;
  brackets: Record<
    string,
    { target: number; stop: number; ambiguous: number; open: number }
  >;
};
type Call = {
  direction: number;
  strength: number;
  readiness: number;
  exhaustion: number;
  score: number;
  regime: string;
  rank: number | null;
  groups: string[];
  atr: number;
  close: number;
  magnitude: number | null;
  path: Path | null;
  factors: Record<string, number>;
  inputs?: Record<string, { value: number; period: string; received: number }>;
  macro_terms?: Record<string, number>;
};
type Entry = {
  data: Call | null;
  reason: string;
  origin: string;
  issued: number;
};
type Metric = {
  name: string;
  step: number;
  n: number;
  active: number;
  gross: number;
  hit: number | null;
};
export type Engines = {
  core?: Record<string, Entry>;
  macro?: Record<string, Entry>;
  metrics?: Metric[];
  versions?: string[];
};
const stamp = (t: number) =>
  new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ");
const fmt = (s: string) =>
  s.length === 6 && s === s.toUpperCase()
    ? s.slice(0, 3) + "/" + s.slice(3)
    : s;
const signal = (x?: Call | null) =>
  x ? (
    <span className={x.direction > 0 ? "pos" : x.direction < 0 ? "neg" : "dim"}>
      {x.direction > 0 ? "↗ Bullish" : x.direction < 0 ? "↘ Bearish" : "Flat"}
    </span>
  ) : (
    <span className="dim">—</span>
  );
export function Detail({ entry, title }: { entry?: Entry; title: string }) {
  const x = entry?.data;
  const p = x?.path;
  return (
    <section className="engineDetail">
      <div className="line pad">
        <h2>{title}</h2>
        {signal(x)}
      </div>
      {!x ? (
        <p>{entry?.reason || "No eligible forecast"}</p>
      ) : (
        <>
          <div className="signals">
            <div>
              Strength<b>{x.strength.toFixed(2)}</b>
            </div>
            <div>
              Readiness<b>{x.readiness.toFixed(2)}</b>
            </div>
            <div>
              Exhaustion<b>{x.exhaustion.toFixed(2)}</b>
            </div>
            <div>
              Confidence<b>Uncalibrated</b>
            </div>
          </div>
          <p>
            {x.groups.join(" · ") || "No selection"} · {entry?.origin} ·{" "}
            {stamp(entry!.issued)} UTC
          </p>
          <div className="factorGrid">
            {Object.entries(x.factors).map(([k, v]) => (
              <div key={k}>
                <small>{k}</small>
                <div className="track">
                  <i
                    style={{
                      width: Math.abs(v) * 50 + "%",
                      left: (v > 0 ? 50 : 50 + 50 * v) + "%",
                      background: v >= 0 ? "#41d8b2" : "#ff7988",
                    }}
                  />
                </div>
                <span>{v.toFixed(2)}</span>
              </div>
            ))}
          </div>
          {x.inputs && (
            <>
              <p>
                USD overlay ·{" "}
                {Object.entries(x.macro_terms || {})
                  .map(([k, v]) => k + " " + v.toFixed(2))
                  .join(" / ")}
              </p>

              <table>
                <thead>
                  <tr>
                    <th>FRED</th>
                    <th>Value</th>
                    <th>Period</th>
                    <th>Received UTC</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(x.inputs).map(([k, v]) => (
                    <tr key={k}>
                      <td>{k}</td>
                      <td>{v.value}</td>
                      <td>{v.period}</td>
                      <td>{stamp(v.received)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
          {p ? (
            <>
              <p>
                <strong>
                  {p.samples} comparable price paths · {p.bars} bars
                </strong>
              </p>
              <div className="signals">
                <div>
                  Median favourable move<b>{p.excursion.toFixed(2)} ATR</b>
                </div>
                <div>
                  Price distance<b>{x.magnitude?.toFixed(5)}</b>
                </div>
                <div>
                  Median signed finish<b>{p.median_atr.toFixed(2)} ATR</b>
                </div>
                <div>
                  0.5 ATR reached
                  <b>
                    {p.hits} / {p.samples}
                  </b>
                </div>
              </div>
              <p>
                {p.onset != null
                  ? "Median time to 0.5 ATR among hits · " + p.onset + " bars"
                  : "No hits at 0.5 ATR"}
              </p>
              <details>
                <summary>Move timing · all milestones</summary>
                <table>
                  <thead>
                    <tr>
                      <th>Move</th>
                      <th>Hits</th>
                      <th>Median bars to hit</th>
                    </tr>
                  </thead>
                  <tbody>
                    {["0.25", "0.5", "1", "1.5", "2", "structure"].map((k) => {
                      const item = p.milestones?.[k];
                      return item ? (
                        <tr key={k}>
                          <td>
                            {k === "structure"
                              ? "20-bar level distance"
                              : k + " ATR"}
                          </td>
                          <td>{item.hits}</td>
                          <td>{item.onset ?? "—"}</td>
                        </tr>
                      ) : null;
                    })}
                  </tbody>
                </table>
              </details>
              <table>
                <thead>
                  <tr>
                    <th>ATR target</th>
                    <th>First</th>
                    <th>Stop first</th>
                    <th>Unknown</th>
                    <th>Open</th>
                  </tr>
                </thead>
                <tbody>
                  {["1", "1.5", "2", "3"].map((a) => {
                    const y = p.brackets[a];
                    return (
                      <tr key={a}>
                        <td>{a}×</td>
                        <td>{y.target}</td>
                        <td>{y.stop}</td>
                        <td>{y.ambiguous}</td>
                        <td>{y.open}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </>
          ) : (
            <p>Flat direction or fewer than 12 non-overlapping windows.</p>
          )}
        </>
      )}
    </section>
  );
}
export default function EngineView({
  sources,
  engines,
  keys,
  s,
  pick,
  subset,
  change,
  labels,
}: {
  engines: Engines;
  sources: {
    series: string;
    checked: number;
    error: string;
    received: number;
  }[];
  keys: string[];
  s: string;
  pick: (s: string) => void;
  subset: string;
  change: (s: string) => void;
  labels: string[];
}) {
  const [sort, order] = useState<"core" | "macro">("core");
  const c = engines?.core || {},
    m = engines?.macro || {};
  const sorted = keys
    .filter(
      (k) =>
        subset === labels[0] ||
        engines?.[sort]?.[k]?.data?.groups.includes(subset),
    )
    .sort(
      (a, b) =>
        (engines?.[sort]?.[a]?.data?.rank ?? 999) -
        (engines?.[sort]?.[b]?.data?.rank ?? 999),
    );
  const active = sorted.includes(s) ? s : sorted[0];
  return (
    <div className="experiment">
      <section>
        <div className="line pad">
          <h2>Independent forecasts</h2>
          <small>
            {Object.values(c).filter((x) => x.data).length} core ·{" "}
            {Object.values(m).filter((x) => x.data).length} USD experiments
          </small>
        </div>
        <div className="filters">
          <select
            aria-label="Rank by engine"
            value={sort}
            onChange={(e) => order(e.target.value as "core" | "macro")}
          >
            <option value="core">Core rank</option>
            <option value="macro">Macro rank</option>
          </select>
          {labels.slice(0, -1).map((l) => (
            <button
              key={l}
              onClick={() => change(l)}
              className={l === subset ? "on" : ""}
            >
              {l}
            </button>
          ))}
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Pair",
                  "Regime",
                  "Core",
                  "Score",
                  "Rank",
                  "Macro",
                  "Score",
                  "Rank",
                  "Coverage",
                ].map((k, i) => (
                  <th key={i}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((k) => {
                const a = c[k]?.data,
                  b = m[k]?.data;
                return (
                  <tr
                    key={k}
                    className={k === active ? "selected" : ""}
                    onClick={() => pick(k)}
                  >
                    <td>
                      <button onClick={() => pick(k)}>{fmt(k)}</button>
                    </td>
                    <td>{a?.regime || "—"}</td>
                    <td>{signal(a)}</td>
                    <td>{a?.score.toFixed(2) ?? "—"}</td>
                    <td>{a?.rank ?? "—"}</td>
                    <td>{signal(b)}</td>
                    <td>{b?.score.toFixed(2) ?? "—"}</td>
                    <td>{b?.rank ?? "—"}</td>
                    <td>
                      {b
                        ? "Matched"
                        : c[k]?.reason || m[k]?.reason || "No eligible candle"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {!sorted.length && <p>No qualifying opportunities.</p>}
        </div>
        <p>
          Scores range from −1 to +1. Each engine ranks its eligible calls by
          absolute score. Small scores below 0.10 in either direction are flat.
        </p>
      </section>
      {active && (
        <div className="grid">
          <Detail title={fmt(active) + " · Core"} entry={c[active]} />
          <div>
            <Detail
              title={fmt(active) + " · USD experiment"}
              entry={m[active]}
            />
            {!m[active]?.data && (
              <section className="sourceInfo">
                <h2>Macro feed status</h2>
                <p>
                  Latest collector activity, separate from forecast inputs. Only
                  releases received by a live cutoff can affect a new USD
                  forecast.
                </p>
                <table>
                  <thead>
                    <tr>
                      <th>FRED</th>
                      <th>Last change · UTC</th>
                      <th>Last check · UTC</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sources.map((x) => (
                      <tr key={x.series}>
                        <td>{x.series}</td>
                        <td>{x.received ? stamp(x.received) : "—"}</td>
                        <td className={x.error ? "warn" : ""}>
                          {x.error || stamp(x.checked)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            )}
          </div>
        </div>
      )}
      <p>
        Price paths are historical analogues with a 1 ATR stop from the
        reference close. They illustrate possible timing and range. Macro
        history is excluded. Counts are uncalibrated and ties within a candle
        stay unknown.
      </p>
      <section className="pad">
        <h2>Prospective results · {subset}</h2>
        <p>
          Matched rows share the same instrument, horizon and cutoff. For
          selection filters, both engines must qualify. Flat calls contribute
          zero movement and are excluded from direction accuracy.
        </p>
        {engines?.metrics?.length ? (
          <table>
            <thead>
              <tr>
                {[
                  "Sample",
                  "Bars",
                  "Total",
                  "Directional",
                  "Accuracy",
                  "Gross",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {engines.metrics.map((v) => (
                <tr key={v.name + v.step}>
                  <td>{v.name}</td>
                  <td>{v.step}</td>
                  <td>{v.n}</td>
                  <td>{v.active}</td>
                  <td>{v.hit == null ? "—" : v.hit + "%"}</td>
                  <td>{v.gross}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>
            Waiting for prospective outcomes. Startup and reconstructed cycles
            are excluded.
          </p>
        )}
      </section>
    </div>
  );
}

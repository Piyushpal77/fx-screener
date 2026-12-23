import { useState, useEffect } from "react";
import { Detail } from "./Engines";
import Plot from "./Plot";
export const models = {
  baseline: "Momentum",
  core: "Core",
  macro: "USD macro",
};
export type Model = keyof typeof models;
export function ModelPicker({
  value,
  set,
}: {
  value: Model;
  set: (x: Model) => void;
}) {
  return (
    <select
      aria-label="Forecast engine"
      value={value}
      onChange={(e) => set(e.target.value as Model)}
    >
      {Object.entries(models).map(([k, v]) => (
        <option key={k} value={k}>
          {v}
        </option>
      ))}
    </select>
  );
}
type Decision = { direction: number; groups?: string[]; rank: number | null };
export function delta(a?: Decision | null, b?: Decision | null) {
  if (!a || !b) return [];
  const ga = a.groups || [],
    gb = b.groups || [];
  return [
    ...(a.direction !== b.direction ? ["Direction"] : []),
    ...ga.filter((g) => !gb.includes(g)).map((g) => "+" + g),
    ...gb.filter((g) => !ga.includes(g)).map((g) => "−" + g),
  ];
}
const utc = (t: number) =>
  t ? new Date(t * 1000).toISOString().slice(0, 19).replace("T", " ") : "—";
const pct = (v: number | null, d = 3) => (v == null ? "—" : v.toFixed(d) + "%");
const dir = (v: number) =>
  v == null ? "—" : v > 0 ? "Bullish" : v < 0 ? "Bearish" : "Flat";
type Metric = {
  name: string;
  issued: number;
  directional: number;
  scored: number;
  hit: number | null;
  gross: number | null;
};
type Result = {
  step: number;
  observed: number;
  change: number;
  mfe: number;
  mae: number;
};
type RecordRow = {
  cutoff: number;
  issued: number;
  id: number | null;
  kind: string;
  input: string | null;
  alignment: string;
  baseline: any;
  core: any;
  macro: any;
  outcomes: Result[];
};
type Report = {
  records: RecordRow[];
  metrics: Metric[];
  older: number | null;
  version: string;
  coreVersion: string;
  macroVersion: string;
};
function decision(x: RecordRow | undefined, m: Model) {
  return m === "baseline"
    ? x?.baseline && {
        ...x.baseline,
        direction: x.baseline.Momentum,
        groups: x.baseline.groups || [],
      }
    : x?.[m]?.data && {
        ...x[m].data,
        groups: x[m].data.groups || [],
      };
}
export default function Evidence({
  symbol,
  pick,
  keys,
  frame,
  steps,
  model,
  setModel,
  before,
  reset,
  refresh,
  open,
}: {
  symbol: string;
  pick: (k: string) => void;
  keys: string[];
  frame: string;
  steps: number[];
  model: Model;
  setModel: (m: Model) => void;
  before: number | undefined;
  reset: () => void;
  refresh: number;
  open: (n: number) => void;
}) {
  const [step, change] = useState(1),
    [local, scope] = useState(false),
    [pages, page] = useState<number[]>(before ? [before] : []),
    [selected, select] = useState<number>(),
    [data, load] = useState<Report>(),
    [error, fail] = useState(false);
  const end = pages.at(-1);
  const url =
    "/api/evidence/" +
    symbol +
    "/" +
    frame +
    "?" +
    new URLSearchParams({
      engine: model,
      step: String(step),
      local: String(local),
      ...(end ? { before: String(end) } : {}),
    });
  useEffect(() => {
    const controller = new AbortController();
    load(undefined);
    fail(false);
    fetch(url, { signal: controller.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((d) => {
        if (!controller.signal.aborted) load(d);
      })
      .catch(() => {
        if (!controller.signal.aborted) fail(true);
      });
    return () => controller.abort();
  }, [url, refresh]);
  const records = data?.records || [],
    r = records.find((x) => x.cutoff === selected) || records[0],
    call = decision(r, model),
    prev = decision(records[records.indexOf(r) + 1], model);
  const changes = delta(call, prev);
  const lane = model === "baseline" ? null : r?.[model];
  return (
    <div className="evidence">
      <section className="line pad">
        <div className="tools">
          <ModelPicker value={model} set={setModel} />
          <select
            aria-label="Inspect instrument"
            value={symbol}
            onChange={(e) => pick(e.target.value)}
          >
            {keys.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <button onClick={() => open(0)}>Chart ↗</button>
          <button onClick={() => open(5)}>Entry & exit ↗</button>
        </div>
        <div className="tools">
          <select
            aria-label="Evidence universe"
            value={local ? "pair" : "all"}
            onChange={(e) => scope(e.target.value === "pair")}
          >
            <option value="all">All instruments</option>
            <option value="pair">{symbol} only</option>
          </select>
          <select
            aria-label="Outcome checkpoint"
            value={step}
            onChange={(e) => change(+e.target.value)}
          >
            {steps.map((n) => (
              <option value={n} key={n}>
                {n} {frame} {n === 1 ? "bar" : "bars"}
              </option>
            ))}
          </select>
        </div>
      </section>
      {!data ? (
        <p>
          {error
            ? "Evidence unavailable. Check the ledger and worker."
            : "Reading stored forecasts…"}
        </p>
      ) : (
        <>
          <div className="grid">
            <section>
              <div className="line pad">
                <h2>Prospective evidence</h2>
                <small>
                  {local ? symbol : "Universe"} · {models[model]}
                </small>
              </div>
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Cohort",
                        "Issued",
                        "Directional",
                        "Scored",
                        "Accuracy",
                        "Gross",
                      ].map((h) => (
                        <th key={h}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.metrics.map((x) => (
                      <tr
                        key={x.name}
                        className={x.name === "Aligned" ? "divider" : ""}
                      >
                        <td>
                          <b>{x.name}</b>
                          <div className="coverage">
                            <i
                              style={{
                                width:
                                  (100 * x.issued) /
                                    (data.metrics[0].issued || 1) +
                                  "%",
                              }}
                            />
                          </div>
                        </td>
                        <td>{x.issued}</td>
                        <td>{x.directional}</td>
                        <td>{x.scored}</td>
                        <td>{pct(x.hit, 1)}</td>
                        <td>{pct(x.gross)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p>
                Bars show share of all issued calls. Groups overlap. Accuracy
                and mean gross return use completed directional calls only.{" "}
                {model === "baseline"
                  ? "Alignment uses the frozen peer at issue."
                  : "Alignment was not captured for this engine."}
              </p>
            </section>
            <section>
              <div className="line pad">
                <h2>{symbol} · decision history</h2>
                <small>All origins · UTC</small>
              </div>
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Cutoff</th>
                      <th>Origin</th>
                      <th>Direction</th>
                      <th>Rank</th>
                    </tr>
                  </thead>
                  <tbody>
                    {records.map((x) => {
                      const a = decision(x, model);
                      return (
                        <tr
                          className={x === r ? "selected" : ""}
                          key={x.cutoff}
                          onClick={() => select(x.cutoff)}
                        >
                          <td>
                            <button onClick={() => select(x.cutoff)}>
                              {utc(x.cutoff).slice(0, 16)}
                            </button>
                          </td>
                          <td>
                            {model === "baseline"
                              ? x.kind
                              : x[model]?.origin || "—"}
                          </td>
                          <td
                            className={
                              a?.direction > 0
                                ? "pos"
                                : a?.direction < 0
                                  ? "neg"
                                  : "dim"
                            }
                          >
                            {dir(a?.direction)}
                          </td>
                          <td>{a?.rank ?? "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="line pad">
                <button
                  disabled={!pages.length}
                  onClick={() => {
                    reset();
                    page([]);
                    select(undefined);
                  }}
                >
                  Latest
                </button>
                <button
                  disabled={!pages.length}
                  onClick={() => {
                    page(pages.slice(0, -1));
                    select(undefined);
                  }}
                >
                  ← Newer
                </button>
                <button
                  disabled={!data.older}
                  onClick={() => {
                    page([...pages, data.older!]);
                    select(undefined);
                  }}
                >
                  Older →
                </button>
              </div>
              {!r && <p>No recorded cycles in this period.</p>}
              {r && (
                <div className="receipt">
                  <h2>
                    Forecast {r.id ? "#" + r.id : "unavailable"} ·{" "}
                    {model === "baseline"
                      ? data.version
                      : model === "core"
                        ? data.coreVersion
                        : data.macroVersion}
                  </h2>
                  <p>
                    Issued {utc(model === "baseline" ? r.issued : lane?.issued)}{" "}
                    UTC · {lane?.origin || r.kind}
                  </p>
                  {call ? (
                    <>
                      <p>
                        Selection · {call.groups.join(" / ") || "None"}
                        <br />
                        Against previous cycle ·{" "}
                        {prev
                          ? changes.join(" · ") || "Unchanged"
                          : "No comparison"}
                      </p>
                      {model === "baseline" && (
                        <p>
                          At issue · {r.alignment}{" "}
                          {call.other_cutoff &&
                            " · " +
                              utc(call.other_cutoff) +
                              " UTC · " +
                              dir(call.other_direction)}
                        </p>
                      )}
                    </>
                  ) : (
                    <p className="warn">
                      {lane?.reason ||
                        "No stored forecast for this instrument and cycle."}
                    </p>
                  )}
                  {r.input && (
                    <p>
                      Input snapshot
                      <br />
                      <code>{r.input}</code>
                    </p>
                  )}
                  {r.input && (
                    <>
                      <small>
                        ARCHIVED PRICES · THROUGH {utc(r.cutoff)} UTC
                      </small>
                      <Plot s={symbol} f={frame} version={r.cutoff} archived />
                    </>
                  )}
                </div>
              )}
            </section>
          </div>
          {r && call && (
            <>
              <section className="pad">
                <div className="line">
                  <h2>{symbol} · checkpoint outcomes</h2>
                  <small>
                    Close {call.close.toFixed(5)} · ATR {call.atr.toFixed(5)}
                  </small>
                </div>
                {(lane?.origin || r.kind) === "snapshot" ? (
                  <p>Snapshot only. No scored outcomes.</p>
                ) : (
                  <div className="scroll">
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Bars",
                            "Observed UTC",
                            "Price change",
                            "Gross signed",
                            "Favourable",
                            "Adverse",
                          ].map((h) => (
                            <th key={h}>{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {steps.map((n) => {
                          const o = r.outcomes.find((x) => x.step === n),
                            d = call.direction;
                          return (
                            <tr
                              className={step === n ? "selected" : ""}
                              key={n}
                            >
                              <td>
                                <button onClick={() => change(n)}>{n}</button>
                              </td>
                              <td>{o ? utc(o.observed) : "Pending"}</td>
                              <td>{o ? pct(o.change * 100) : "—"}</td>
                              <td>{o && d ? pct(100 * d * o.change) : "—"}</td>
                              <td>
                                {o && d
                                  ? pct(100 * (d > 0 ? o.mfe : -o.mae))
                                  : "—"}
                              </td>
                              <td>
                                {o && d
                                  ? pct(100 * (d > 0 ? o.mae : -o.mfe))
                                  : "—"}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
                <p>
                  Measured from the forecast reference close. History includes
                  snapshots and reconstructions. Only prospective calls enter
                  the cohort table.
                </p>
              </section>
              {lane && (
                <Detail
                  entry={lane}
                  title={symbol + " · archived " + models[model]}
                />
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}

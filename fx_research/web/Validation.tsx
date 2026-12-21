import { useEffect, useState } from "react";
type Match = {
  name: string;
  matched: number;
  candidate: number | null;
  reference: number | null;
  edge: number | null;
  low: number | null;
  high: number | null;
  effective: number;
  weeks: number;
};
type Stage = {
  calls: number;
  closed: number;
  mean: number | null;
  states: Record<string, number>;
  primary: Match;
  comparison: Match[];
  regimes: Record<string, { n: number; mean: number | null }>;
  sensitivity: (number | null)[];
};
type Row = {
  frame: string;
  basket: string;
  strategy: string;
  primary: string;
  required: number | null;
  status: string;
  accepted: boolean;
  rules: Record<string, [string, number]>;
  checks: Record<string, string>;
  stages: Record<string, Stage>;
};
type Study = {
  key: string;
  updated: number;
  frozen: number;
  eligible: number;
  missing: string[];
  rows: Row[];
  family: number;
  edge: number;
  start: string;
  end: string;
  state: string;
};
const periods = [
  "Development",
  "Walk 1",
  "Walk 2",
  "Exit test",
  "Holdout",
  "Prospective",
];
const val = (x: number | null | undefined) =>
  x == null ? "—" : (x > 0 ? "+" : "") + x.toFixed(3);
const tone = (x: number | null | undefined) =>
  x == null || !x ? "" : x > 0 ? "pos" : "neg";
const interval = (m: Match) =>
  m.low == null ? "—" : val(m.low) + " to " + val(m.high);
const stamp = (t: number) =>
  new Date(t * 1000).toISOString().slice(0, 19).replace("T", " ");
function Header({ cols }: { cols: string[] }) {
  return (
    <thead>
      <tr>
        {cols.map((c) => (
          <th key={c}>{c}</th>
        ))}
      </tr>
    </thead>
  );
}
export default function Validation({ frame }: { frame: string }) {
  const [data, load] = useState<Study>(),
    [failed, fail] = useState(false),
    [id, pick] = useState(0),
    [period, set] = useState("Holdout");
  useEffect(() => {
    const ctrl = new AbortController();
    const read = () =>
      fetch("/api/validation", { signal: ctrl.signal })
        .then((r) => {
          if (!r.ok) throw Error();
          return r.json();
        })
        .then((x) => {
          if (!ctrl.signal.aborted) {
            load(x);
            fail(false);
          }
        })
        .catch(() => {
          if (!ctrl.signal.aborted) fail(true);
        });
    read();
    const timer = setInterval(read, 60000);
    return () => {
      clearInterval(timer);
      ctrl.abort();
    };
  }, []);
  if (failed)
    return (
      <p className="warn">
        Unable to verify published results. Check the registration and worker
        log.
      </p>
    );
  if (!data?.rows)
    return (
      <p>
        {data?.state || "Reading registration…"} · Waiting for a frozen study
        and completed replay.
      </p>
    );
  const rows = data.rows.filter((r) => r.frame === frame),
    row = rows[id] || rows[0];
  if (!row) return <p>No registered candidates for this horizon.</p>;
  const stage = row.stages[period];
  return (
    <div className="validation">
      <section className="overview">
        <div>
          <small>Core · {frame} · gross only</small>
          <b className="warn">
            {rows.filter((x) => x.accepted).length} / {rows.length} accepted
          </b>
        </div>
        <div>
          <small>Holdout · end excluded</small>
          <b>
            {data.start} → {data.end}
          </b>
        </div>
        <div>
          <small>Post-freeze calls · both horizons</small>
          <b>{data.eligible} eligible</b>
        </div>
        <div>
          <small>Updated UTC</small>
          <b>{stamp(data.updated)}</b>
        </div>
      </section>
      {data.missing.length > 0 && (
        <p className="warn">Missing hourly data · {data.missing.join(", ")}</p>
      )}
      <section>
        <div className="line pad">
          <h2>Independent holdout</h2>
          <small>All returns in initial risk units (R)</small>
        </div>
        <div className="scroll">
          <table>
            <Header
              cols={[
                "Group / entry",
                "Primary benchmark",
                "Closed",
                "Gross R",
                "Matched",
                "Edge R",
                "Adjusted interval",
                "Effective / required",
                "Decision",
              ]}
            />
            <tbody>
              {rows.map((x, i) => {
                const h = x.stages.Holdout,
                  m = h.primary;
                return (
                  <tr
                    key={i}
                    className={x === row ? "selected" : ""}
                    onClick={() => pick(i)}
                  >
                    <td>
                      <button onClick={() => pick(i)}>
                        {x.basket} · {x.strategy}
                      </button>
                    </td>
                    <td>{x.primary}</td>
                    <td>{h.closed}</td>
                    <td className={tone(h.mean)}>{val(h.mean)}</td>
                    <td>{m.matched}</td>
                    <td className={tone(m.edge)}>{val(m.edge)}</td>
                    <td>{interval(m)}</td>
                    <td>
                      {m.effective} / {x.required ?? "—"}
                    </td>
                    <td className="warn">{x.status}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p>
          Gross R covers all closed simulations. Edge compares only forecasts
          where both strategies closed. Shortlisted instruments are a subset and
          share forecasts with immediate entry. Select a row to inspect the
          evidence.
        </p>
      </section>
      <div className="grid">
        <section>
          <div className="line pad">
            <h2>
              {row.basket} · {row.strategy}
            </h2>
            <small>{Object.keys(row.rules).length} pairs</small>
          </div>
          <div className="scroll">
            <table>
              <Header
                cols={[
                  "Period",
                  "Calls",
                  "Closed",
                  "Gross R",
                  "Matched",
                  "Edge R",
                ]}
              />
              <tbody>
                {periods.map((p) => {
                  const s = row.stages[p];
                  return (
                    <tr
                      key={p}
                      className={period === p ? "selected" : ""}
                      onClick={() => set(p)}
                    >
                      <td>
                        <button onClick={() => set(p)}>{p}</button>
                      </td>
                      <td>{s?.calls ?? "—"}</td>
                      <td>{s?.closed ?? "—"}</td>
                      <td className={tone(s?.mean)}>{val(s?.mean)}</td>
                      <td>{s?.primary.matched ?? "—"}</td>
                      <td className={tone(s?.primary.edge)}>
                        {val(s?.primary.edge)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p>
            The first three periods were used for selection. Exit test is the
            pre-holdout check. Prospective monitoring includes only newly issued
            core calls after registration.
          </p>
        </section>
        <section>
          <div className="line pad">
            <h2>Acceptance checks</h2>
            <small>Gross research</small>
          </div>
          <div className="signals">
            {Object.entries(row.checks).map(([name, state]) => (
              <div key={name}>
                {name}
                <b className={state === "Pass" ? "pos" : "warn"}>{state}</b>
              </div>
            ))}
          </div>
          <p>
            Required improvement exceeds {data.edge.toFixed(2)}R at the lower
            interval endpoint. Each independent period needs at least 20
            represented weeks and sufficient effective observations. Costs are
            excluded. No strategy can qualify for execution.
          </p>
        </section>
      </div>
      {stage ? (
        <>
          <section>
            <div className="line pad">
              <h2>{period} · matched comparisons</h2>
              <small>{stage.primary.weeks} weeks matched to primary</small>
            </div>
            <div className="scroll">
              <table>
                <Header
                  cols={[
                    "Benchmark",
                    "Matched",
                    "Candidate R",
                    "Benchmark R",
                    "Edge R",
                    "Adjusted interval",
                    "Effective",
                  ]}
                />
                <tbody>
                  {stage.comparison.map((m) => (
                    <tr key={m.name}>
                      <td>
                        {m.name}
                        {m.name === row.primary && (
                          <span className="pos"> · primary</span>
                        )}
                      </td>
                      <td>{m.matched}</td>
                      <td>{val(m.candidate)}</td>
                      <td>{val(m.reference)}</td>
                      <td className={tone(m.edge)}>{val(m.edge)}</td>
                      <td>{interval(m)}</td>
                      <td>{m.effective}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>
              Approximate simultaneous 95% intervals across{" "}
              {data.family.toLocaleString()} planned comparisons. Weekly
              clusters combine instruments and account for serial dependence
              through four lags. Sparse matches limit interpretation.
            </p>
          </section>
          <div className="grid">
            <section>
              <div className="line pad">
                <h2>Market regimes · {period}</h2>
              </div>
              <table>
                <Header cols={["Regime", "Closed", "Gross R"]} />
                <tbody>
                  {Object.entries(stage.regimes).map(([k, r]) => (
                    <tr key={k}>
                      <td>{k}</td>
                      <td>{r.n}</td>
                      <td>{val(r.mean)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <section className="pad">
              <h2>Coverage and sensitivity</h2>
              <div className="signals">
                {Object.entries(stage.states).map(([k, v]) => (
                  <div key={k}>
                    {k}
                    <b>{v}</b>
                  </div>
                ))}
              </div>
              <p>
                Mean gross R with alternative targets ·{" "}
                {stage.sensitivity.map(val).join(" / ")}. Each uses its own
                closed sample. Open, ambiguous and missing outcomes are excluded
                from gross returns.
              </p>
            </section>
          </div>
        </>
      ) : (
        <section>
          <p>
            Waiting for eligible post-freeze calls with hourly price coverage.
            Earlier forecasts remain in Evidence.
          </p>
        </section>
      )}
      <section className="pad">
        <details>
          <summary>
            Frozen rules · {data.key.slice(0, 12)} · {stamp(data.frozen)} UTC
          </summary>
          <p>
            Core direction · unrestricted · 1 ATR stop · no time exit. The first
            registered shortlist rule per eligible pair is fixed. The holdout is
            consumed for this registration.
          </p>
          <div className="scroll">
            <table>
              <Header cols={["Instrument", "Entry", "Target / ATR"]} />
              <tbody>
                {Object.entries(row.rules).map(([s, [name, t]]) => (
                  <tr key={s}>
                    <td>{s}</td>
                    <td>{name}</td>
                    <td>{t}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </section>
    </div>
  );
}

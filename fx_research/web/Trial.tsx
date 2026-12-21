import { useEffect, useState } from "react";
type Score = {
  calls: number;
  kept: number;
  baseline: number;
  accuracy: number;
  momentum: number;
  filled: number;
  selected: number;
  immediate: number;
  delta: number;
  timing: number;
  skipped: number;
  pending: number;
  overdue: number;
  cycles: number;
};
type Results = Record<string, Score>;
type Data = {
  stale: boolean;
  report: {
    start: number;
    asof: number;
    batches: number;
    eligible_cycles: number;
    scores: Results;
    methods: Results;
    interval: number[] | null;
  };
  development: { windows?: Record<string, Results> };
};
const num = (v: number) => (v == null ? "—" : v.toFixed(3));
const pct = (v: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
const utc = (v: number) =>
  new Date(v * 1000).toISOString().slice(0, 16).replace("T", " ") + " UTC";
export default function Trial() {
  const [data, set] = useState<Data>(),
    [error, fail] = useState(false);
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const res = await fetch("/api/trial12");
        if (!res.ok) throw Error();
        const d = await res.json();
        if (live) {
          set(d);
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
  if (error || !data?.report.start)
    return (
      <section className="pad">
        {error ? "Study unavailable" : "Awaiting registration"}
      </section>
    );
  const r = data.report,
    a = r.scores["12"];
  const windows: [string, Results][] = [
    ["Forward", r.scores],
    ...Object.entries(data.development.windows || {}),
  ];
  return (
    <section className="horizons trial">
      <div className="pad">
        <h2>12-bar prospective entry study</h2>
        <p>
          Registered {utc(r.start)} · {r.batches} / {r.eligible_cycles}{" "}
          prospective cycles captured
        </p>
        <p className={data.stale ? "warn" : ""}>
          {data.stale ? "Stale · " : ""}Latest source close {utc(r.asof)}
        </p>
        <strong>
          {a.calls
            ? num(a.delta) + " ATR per call vs immediate entry"
            : "Awaiting completed 12-bar calls"}
        </strong>
        <p>
          {a.calls} scored · {a.pending} pending · {a.overdue} cycles with
          unresolved data · {a.cycles} scored cycles
        </p>
        <small>
          {r.interval
            ? "Descriptive weekly 95% interval · " +
              r.interval.map(num).join(" to ") +
              " ATR"
            : "Weekly uncertainty estimate pending 12 complete weeks with settled calls"}
        </small>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "12 H4 bars",
                "Calls",
                "Filled",
                "Selected",
                "Immediate",
                "Difference",
                "Filled difference",
                "Skipped difference",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {[
              ...Object.entries(r.methods).map(
                ([k, v]) => ["Forward · " + k, v] as const,
              ),
              ...windows.map(
                ([k, v]) =>
                  [
                    k === "Forward" ? "Forward · All" : "Replay · " + k,
                    v["12"],
                  ] as const,
              ),
            ].map(([k, v]) => (
              <tr key={k}>
                <td>{k}</td>
                <td>{v.calls}</td>
                <td>{pct(v.filled)}</td>
                <td>{num(v.selected)}</td>
                <td>{num(v.immediate)}</td>
                <td>{num(v.delta)}</td>
                <td>{num(v.timing)}</td>
                <td>{num(v.skipped)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pad">
        <p>
          Gross ATR per directional call. Skipped entries earn zero. Filled and
          skipped differences are separate group averages against immediate
          entry.
        </p>
        <h2>Medium-term direction</h2>
        <p>
          Keep the M11 direction when at least two of Core, M10 and six-bar
          momentum agree. This filter has no effect on the entry study.
        </p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Sample",
                "Bars",
                "M11 calls",
                "Retained",
                "M11 accuracy",
                "Retained accuracy",
                "Momentum on retained",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {windows.flatMap(([k, v]) =>
              Object.entries(v).map(([n, x]) => (
                <tr key={k + n}>
                  <td>{k === "Forward" ? k : "Replay · " + k}</td>
                  <td>{n}</td>
                  <td>{x.calls}</td>
                  <td>{x.kept}</td>
                  <td>{pct(x.baseline)}</td>
                  <td>{pct(x.accuracy)}</td>
                  <td>{pct(x.momentum)}</td>
                </tr>
              )),
            )}
          </tbody>
        </table>
      </div>
      <p className="pad">
        Replays cover two earlier 360-bar windows. They are excluded from the
        registered forward sample.
      </p>
    </section>
  );
}

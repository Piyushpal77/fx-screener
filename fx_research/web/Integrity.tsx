import { useEffect, useState } from "react";
type Ref = {
  total: number;
  paired: number;
  closer: number;
  same: number | null;
  prior: number | null;
};
type Summary = {
  expected: number;
  complete: number;
  matched: number;
  errors: Record<string, number | null>;
  atOpen: number | null;
  gaps: string[];
};
type Pair = {
  reference: Ref;
  sessions: Record<string, Summary>;
  ecb?: { matched: number; inside: number; p95: number | null };
};
type Slice = {
  name: string;
  calls: number;
  closed: number;
  gross: number | null;
  without?: number | null;
};
type Study = Slice & {
  basket: string;
  frame: string;
  method: string;
  states: Record<string, number>;
  expired?: Record<string, number>;
  paired?: { n: number; now: number | null; wait: number | null };
} & Record<Dimension, Slice[]>;
type Live = {
  through: number;
  error?: string;
  sessions: Record<
    string,
    {
      latest: number;
      close: number | null;
      hours: number;
      expected: number;
      count: number;
    }
  >;
};
type Report = {
  folder: string;
  rows: Record<string, Pair>;
  reference: Ref;
  h4: number;
  exact: number;
  diagnostics: Study[];
  shadow?: { files?: Record<string, Live> };
};
type Day = {
  trading_day: string;
  begins: number;
  ends: number;
  assigned: number;
  hours: number;
  expected: number;
  complete: boolean;
  atr: number | null;
  Close: number | null;
  providerClose: number | null;
} & Record<string, any>;
const dimensions = [
  "Instrument",
  "Currency",
  "Month",
  "Rolling",
  "Regime",
] as const;
type Dimension = (typeof dimensions)[number];
const fields = ["Open", "High", "Low", "Close"];
const fmt = (x: number | null | undefined, d = 3) =>
  x == null ? "—" : x.toFixed(d);
const stamp = (t: number) =>
  t ? new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ") : "—";
const pct = (a: number, b: number) =>
  b ? ((a * 100) / b).toFixed(1) + "%" : "—";
const tone = (x?: number | null) => (!x ? "" : x > 0 ? "pos" : "neg");
function Header({ names }: { names: string[] }) {
  return (
    <thead>
      <tr>
        {names.map((n) => (
          <th key={n}>{n}</th>
        ))}
      </tr>
    </thead>
  );
}
function useReport<T>(url: string, watch = false) {
  const [data, set] = useState<T>(),
    [failed, error] = useState(false);
  useEffect(() => {
    const ctrl = new AbortController();
    set(undefined);
    error(false);
    const read = () =>
      fetch(url, { signal: ctrl.signal })
        .then((r) => {
          if (!r.ok) throw Error();
          return r.json();
        })
        .then((d) => {
          if (!ctrl.signal.aborted) {
            set(d);
            error(false);
          }
        })
        .catch(() => {
          if (!ctrl.signal.aborted) error(true);
        });
    read();
    const timer = watch ? setInterval(read, 60000) : undefined;
    return () => {
      clearInterval(timer);
      ctrl.abort();
    };
  }, [url, watch]);
  return { data, failed };
}
function Results({ rows }: { rows: Study[] }) {
  const [id, choose] = useState(0),
    [dim, group] = useState<Dimension>("Instrument");
  const row = rows[id] || rows[0];
  if (!row) return <p>Unavailable for the selected horizon.</p>;
  const slices = [...row[dim]];
  if (dim === "Instrument" || dim === "Currency")
    slices.sort((a, b) => (b.gross ?? -Infinity) - (a.gross ?? -Infinity));
  const scale = Math.max(0.01, ...slices.map((s) => Math.abs(s.gross ?? 0)));
  return (
    <>
      <section className="overview">
        <select
          aria-label="Diagnostic sample"
          value={id}
          onChange={(e) => choose(+e.target.value)}
        >
          {rows.map((r, i) => (
            <option key={i} value={i}>
              {r.basket} · {r.method}
            </option>
          ))}
        </select>
        <div>
          <small>Eligible calls</small>
          <b>{row.calls}</b>
        </div>
        <div>
          <small>Closed</small>
          <b>
            {row.closed} · {pct(row.closed, row.calls)}
          </b>
        </div>
        <div>
          <small>Mean gross R</small>
          <b>{fmt(row.gross)}</b>
        </div>
        <div>
          <small>Expired</small>
          <b>{row.states.Expired || 0}</b>
        </div>
        <div>
          <small>Unresolved</small>
          <b>{row.states.Unresolved || 0}</b>
        </div>
      </section>
      <div className="grid">
        <section>
          <div className="line pad">
            <h2>Return contribution</h2>
            <small>Gross R · before costs</small>
          </div>
          <div className="filters">
            {dimensions.map((k) => (
              <button
                key={k}
                className={dim === k ? "on" : ""}
                onClick={() => group(k)}
              >
                {k}
              </button>
            ))}
          </div>
          <div className="scroll">
            <table>
              <Header
                names={[
                  dim,
                  "Calls",
                  "Closed",
                  "Mean R",
                  ...(dim === "Rolling" ? [] : ["Without group"]),
                ]}
              />
              <tbody>
                {slices.map((s) => (
                  <tr key={s.name}>
                    <td>{s.name}</td>
                    <td>{s.calls}</td>
                    <td>{s.closed}</td>
                    <td className={tone(s.gross)}>
                      {fmt(s.gross)}
                      <div className="track">
                        <i
                          style={{
                            width: (Math.abs(s.gross ?? 0) * 50) / scale + "%",
                            background: "currentColor",
                            ...((s.gross ?? 0) > 0
                              ? { left: "50%" }
                              : { right: "50%" }),
                          }}
                        />
                      </div>
                    </td>
                    {dim !== "Rolling" && (
                      <td className={tone(s.without)}>{fmt(s.without)}</td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            {dim === "Rolling"
              ? "Each row covers the three months ending in the displayed month."
              : "“Without group” recalculates the mean after removing that row’s calls."}{" "}
            {dim === "Currency" &&
              "Each pair contributes to two currencies. Removing USD removes the entire USD group."}
          </p>
        </section>
        <section>
          <div className="line pad">
            <h2>Entry outcomes</h2>
          </div>
          <div className="signals">
            {Object.entries(row.states).map(([k, v]) => (
              <div key={k}>
                {k}
                <b>{v}</b>
              </div>
            ))}
          </div>
          {row.expired ? (
            <>
              <div className="line pad">
                <h2>What if we entered immediately?</h2>
              </div>
              <p>
                For the {row.states.Expired || 0} expired shortlist calls, the
                immediate control with the same direction, target distance and 1
                ATR stop produced these outcomes.
              </p>
              <div className="signals">
                {Object.entries(row.expired).map(([k, v]) => (
                  <div key={k}>
                    {k === "Stop"
                      ? "Stops avoided"
                      : k === "Target"
                        ? "Targets missed"
                        : k}
                    <b>{v}</b>
                  </div>
                ))}
              </div>
              <p>
                Across {row.paired?.n} comparable opportunities, waiting
                averaged {fmt(row.paired?.wait)}R and immediate entry averaged{" "}
                {fmt(row.paired?.now)}R. Confirmed expiries count as zero for
                waiting. Both sides otherwise require resolved outcomes.
                Overlapping calls are counted separately.
              </p>
            </>
          ) : (
            <p>
              Choose a shortlist sample to inspect missed targets and avoided
              stops.
            </p>
          )}
        </section>
      </div>
    </>
  );
}
function Ledger({
  symbol,
  session,
  version,
}: {
  symbol: string;
  session: string;
  version: string;
}) {
  const { data, failed } = useReport<Day[]>(
    "/api/integrity/" +
      symbol +
      "?" +
      new URLSearchParams({ session, v: version }),
  );
  const [filter, set] = useState("All sessions"),
    [day, choose] = useState("");
  const records = (data || []).filter(
    (d) =>
      filter === "All sessions" ||
      (filter === "Withheld"
        ? !d.complete
        : filter === "No provider bar"
          ? d.providerClose == null
          : d.Close != null &&
            d.providerClose != null &&
            d.atr &&
            Math.abs(d.Close - d.providerClose) > 0.5 * d.atr),
  );
  const d =
    records.find((r) => r.trading_day === day) ||
    records.find((r) => r.complete && r.providerClose != null) ||
    records[0];
  return (
    <div className="grid">
      <section>
        <div className="line pad">
          <h2>{symbol} · session ledger</h2>
          <select
            aria-label="Session filter"
            value={filter}
            onChange={(e) => set(e.target.value)}
          >
            {[
              "All sessions",
              "Withheld",
              "No provider bar",
              "Gap > 0.5 ATR",
            ].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
        {d ? (
          <div className="scroll">
            <table>
              <Header
                names={[
                  "Trading day",
                  "Hours",
                  "Provider close",
                  "Rebuilt close",
                  "Gap / ATR",
                ]}
              />
              <tbody>
                {records.map((r) => (
                  <tr
                    key={r.trading_day}
                    className={d === r ? "selected" : ""}
                    onClick={() => choose(r.trading_day)}
                  >
                    <td>
                      <button onClick={() => choose(r.trading_day)}>
                        {r.trading_day}
                      </button>
                    </td>
                    <td>
                      {r.hours}/{r.expected}
                    </td>
                    <td>{fmt(r.providerClose, 5)}</td>
                    <td className={r.complete ? "" : "warn"}>
                      {r.complete ? fmt(r.Close, 5) : "Withheld"}
                    </td>
                    <td>
                      {r.atr && r.Close != null && r.providerClose != null
                        ? fmt(Math.abs(r.Close - r.providerClose) / r.atr)
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p>
            {failed
              ? "Session data unavailable"
              : data
                ? "No matching dates."
                : "Reading sessions…"}
          </p>
        )}
      </section>
      {d && (
        <section>
          <div className="line pad">
            <h2>
              {d.trading_day} · {session}
            </h2>
            <small>{d.complete ? "Complete" : "Withheld"}</small>
          </div>
          <p>
            Session {stamp(d.begins)} → {stamp(d.ends)} UTC
            <br />
            Original D1 cutoff {stamp(d.assigned)} UTC
          </p>
          <table>
            <Header names={["Price", "Provider", "Rebuilt", "Gap / ATR"]} />
            <tbody>
              {fields.map((k) => {
                const price = d[k],
                  original = d["provider" + k];
                return (
                  <tr key={k}>
                    <td>{k}</td>
                    <td>{fmt(original, 5)}</td>
                    <td>{fmt(price, 5)}</td>
                    <td>
                      {original != null && price != null && d.atr
                        ? fmt(Math.abs(original - price) / d.atr)
                        : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p>
            Only complete hourly windows qualify. Missing prices, short sessions
            and invalid hours stay blank. The date refers to the local trading
            day.
          </p>
        </section>
      )}
    </div>
  );
}
function Audit({
  report,
  symbol,
  pick,
}: {
  report: Report;
  symbol: string;
  pick: (s: string) => void;
}) {
  const [session, set] = useState("UTC");
  const ref = report.reference,
    items = Object.keys(report.rows),
    s = report.rows[symbol] ? symbol : "EURUSD",
    row = report.rows[s],
    a = row.sessions[session],
    live = report.shadow?.files?.[s],
    last = live?.sessions?.[session];
  const universe = Object.values(report.rows).map((r) => r.sessions[session]);
  const gaps = universe.flatMap((x) => x.gaps);
  const missing = ["Mon", "Tue", "Wed", "Thu", "Fri"].map(
    (day, i) =>
      day +
      " " +
      gaps.filter((t) => new Date(t + "T00:00:00Z").getUTCDay() === i + 1)
        .length,
  );
  return (
    <>
      <section className="overview">
        <div>
          <small>D1 forecasts</small>
          <b>
            {ref.total} · {ref.paired} comparable
          </b>
        </div>
        <div>
          <small>Closer to 24h earlier</small>
          <b className="warn">
            {ref.closer} · {pct(ref.closer, ref.paired)}
          </b>
        </div>
        <div>
          <small>At cutoff / 24h earlier</small>
          <b>
            {fmt(ref.same)} / {fmt(ref.prior)} ATR
          </b>
        </div>
        <div>
          <small>H4 exact matches</small>
          <b>
            {report.exact} / {report.h4}
          </b>
        </div>
      </section>
      <section className="line pad">
        <div className="tools">
          <select
            value={s}
            aria-label="Audit instrument"
            onChange={(e) => pick(e.target.value)}
          >
            {items.sort().map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <select
            value={session}
            aria-label="Session boundary"
            onChange={(e) => set(e.target.value)}
          >
            {Object.keys(row.sessions).map((k) => (
              <option key={k} value={k}>
                {k} {k === "New York" ? "17:00" : "00:00"}
              </option>
            ))}
          </select>
        </div>
        <small>
          Original D1 kept unchanged · H1 reconstruction for research only
        </small>
      </section>
      {!report.rows[symbol] && (
        <p className="warn">
          {symbol} lacks verified session inputs. Showing EURUSD.
        </p>
      )}
      <div className="grid">
        <section>
          <div className="line pad">
            <h2>Median absolute difference</h2>
            <small>{s} · 14-day ATR</small>
          </div>
          <div className="scroll">
            <table>
              <Header
                names={["Session", "Matched", ...fields, "Close vs open"]}
              />
              <tbody>
                {Object.entries(row.sessions).map(([k, v]) => (
                  <tr
                    key={k}
                    className={k === session ? "selected" : ""}
                    onClick={() => set(k)}
                  >
                    <td>
                      <button onClick={() => set(k)}>{k}</button>
                    </td>
                    <td>{v.matched}</td>
                    {fields.map((field) => (
                      <td
                        key={field}
                        className={field === "Close" ? "warn" : ""}
                      >
                        {fmt(v.errors[field])}
                      </td>
                    ))}
                    <td>{fmt(v.atOpen)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Each field compares the provider value with its hourly
            reconstruction. The last column compares the provider close with the
            rebuilt open. Different sessions can have different coverage.
          </p>
          <p>
            {session} · {a.complete} complete of {a.expected} weekdays ·{" "}
            {a.gaps.length} withheld.
            <br />
            Across all pairs, {gaps.length} of{" "}
            {universe.reduce((n, x) => n + x.expected, 0)} weekday sessions were
            incomplete. Withheld by day · {missing.join(" / ")}.
          </p>
        </section>
        <section>
          <div className="line pad">
            <h2>Independent price check</h2>
            <small>ECB · {s}</small>
          </div>
          {row.ecb ? (
            <p>
              {row.ecb.inside} of {row.ecb.matched} indicative rates fell inside
              the 14:00–15:00 Frankfurt hourly range. The 95th percentile
              distance outside the range was {fmt(row.ecb.p95, 2)} basis points.
              This checks intraday prices only.
            </p>
          ) : (
            <p>ECB reference sample unavailable.</p>
          )}
          <div className="line pad">
            <h2>Latest research session</h2>
            <small>{session}</small>
          </div>
          {last ? (
            <p>
              Source through {stamp(live!.through)} UTC · {last.count} complete
              sessions of {last.expected}
              <br />
              {stamp(last.latest)} UTC · {last.hours} hours ·{" "}
              {last.close == null ? "Close withheld" : fmt(last.close, 5)}
            </p>
          ) : (
            <p>{live?.error || "No current hourly coverage"}</p>
          )}
        </section>
      </div>
      <Ledger
        symbol={s}
        session={session}
        version={report.folder}
        key={session + s}
      />
    </>
  );
}
import Plot from "./Plot";
type SourcePair = {
  accepted: number;
  complete: number;
  scheduled: number;
  median: number;
  p95: number;
  ecb: number;
  hours: number;
  last: string;
  fallback: boolean;
};
type DataSet = {
  refresh?: { state: string; attempt: string };
  version: string;
  folder: string;
  accepted: number;
  covered: number;
  through: string;
  last: string;
  scheduled: number;
  common: number;
  plain: number;
  hours: number;
  ecb: number;
  median: number;
  rows: Record<string, SourcePair>;
};
type Audited = {
  session_date: string;
  status: string;
  time: number;
  hours: number;
  overlap: number;
  close: number | null;
  close_bp: number | null;
  median_bp: number | null;
  max_bp: number | null;
  ohlc_bp: number | null;
  triangle_bp: number | null;
  ecb_bp: number | null;
};
function Verified({
  symbol,
  pick,
}: {
  symbol: string;
  pick: (k: string) => void;
}) {
  const { data, failed } = useReport<DataSet>("/api/independent", true);
  if (failed || !data?.rows)
    return (
      <p>{failed ? "Source unavailable" : "Awaiting independent dataset…"}</p>
    );
  const s = data.rows[symbol] ? symbol : "EURUSD";
  const row = data.rows[s];
  return (
    <>
      <section className="overview">
        <div>
          <small>Dukascopy bid · H1 rows</small>
          <b>{data.hours.toLocaleString()}</b>
          {data.refresh?.state === "Update failed" && (
            <small className="warn">
              Update failed {data.refresh.attempt} · showing previous data
            </small>
          )}
        </div>
        <div>
          <small>Verified D1 · {Object.keys(data.rows).length} pairs</small>
          <b>
            {data.accepted.toLocaleString()} /{" "}
            {(data.scheduled * Object.keys(data.rows).length).toLocaleString()}
          </b>
        </div>
        <div>
          <small>All pairs verified</small>
          <b>
            {data.common} of {data.scheduled} weekdays
          </b>
        </div>
        <div>
          <small>Latest accepted session</small>
          <b>{data.last}</b>
        </div>
        <a href={"/api/independent/export?version=" + data.folder}>
          Download verified CSV ↓
        </a>
      </section>
      <div className="grid">
        <section>
          <div className="line pad">
            <h2>Independent D1 coverage</h2>
            <small>17:00 New York</small>
          </div>
          <div className="scroll">
            <table>
              <Header
                names={[
                  "Pair",
                  "Complete",
                  "Verified",
                  "Excluded",
                  "Close gap · bp",
                  "Last verified",
                ]}
              />
              <tbody>
                {Object.entries(data.rows)
                  .sort(([a], [b]) => a.localeCompare(b))
                  .map(([key, r]) => (
                    <tr
                      key={key}
                      className={s === key ? "selected" : ""}
                      onClick={() => pick(key)}
                    >
                      <td>
                        <button onClick={() => pick(key)}>{key}</button>
                      </td>
                      <td>{r.complete}</td>
                      <td>{r.accepted}</td>
                      <td
                        className={r.accepted / r.scheduled < 0.9 ? "warn" : ""}
                      >
                        {r.scheduled - r.accepted}
                      </td>
                      <td>{fmt(r.median, 2)}</td>
                      <td>{r.last}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          <p>
            Close gap is the median absolute difference from Yahoo at the same
            hourly boundary. {data.ecb.toLocaleString()} accepted candles also
            have an ECB intraday reference. Missing dates stay blank.
          </p>
        </section>
        <section>
          <div className="line pad">
            <h2>{s} · daily bid</h2>
            <small>{pct(row.accepted, row.scheduled)} verified</small>
          </div>
          <Plot
            s={s}
            f="D1"
            version={data.accepted}
            dataset={"/api/independent/" + s + "?version=" + data.folder}
          />
          <p>
            {row.hours.toLocaleString()} source hours · {row.ecb} ECB checks ·
            95th percentile close gap {fmt(row.p95, 2)} bp.{" "}
            {row.fallback &&
              "Using archived Yahoo observations after a feed error."}
          </p>
          <p>
            Research only. No changes to the original D1 forecasts or scoring
            inputs.
          </p>
        </section>
      </div>
      <DailyLedger key={s + data.folder} symbol={s} folder={data.folder} />
      <section className="pad">
        <details>
          <summary>Price checks and source limits · {data.version}</summary>
          <p>
            Each weekday ends at 17:00 America/New_York. It needs 24 reported
            hours and at least 20 matching Yahoo hours, including the closing
            hour. Median, maximum and final close gaps cannot exceed 5, 20 and
            10 basis points respectively. The maximum matched OHLC gap is 35 bp.
          </p>
          <p>
            At least three implied cross rates must be available. The close must
            be within 12 bp of their median. An available ECB reference must be
            within 10 bp of the 14:00–15:00 Frankfurt range. Only the first
            failed check is listed.
          </p>
          <p>
            {data.plain} source archives were downloaded over HTTP. Local
            checksums detect later changes but cannot authenticate those
            downloads. Verification refers to price consistency and session
            coverage. Bid prices exclude trading costs.
          </p>
        </details>
      </section>
    </>
  );
}
function DailyLedger({ symbol, folder }: { symbol: string; folder: string }) {
  const { data, failed } = useReport<Audited[]>(
    "/api/independent/" + symbol + "?version=" + folder,
  );
  const [filter, choose] = useState("All dates");
  if (failed || !data)
    return (
      <p>
        {failed
          ? "Audit check failed. Reload the published dataset."
          : "Reading session checks…"}
      </p>
    );
  const rows = data
    .filter(
      (x) =>
        filter === "All dates" ||
        (filter === "Verified"
          ? x.status === "Verified"
          : x.status !== "Verified"),
    )
    .reverse();
  return (
    <section className="verifiedLedger">
      <div className="line pad">
        <h2>
          {symbol} · {rows.length} sessions
        </h2>
        <select
          aria-label="Verification status"
          value={filter}
          onChange={(e) => choose(e.target.value)}
        >
          {["All dates", "Verified", "Excluded"].map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </div>
      <div className="scroll">
        <table>
          <Header
            names={[
              "Trading day",
              "UTC end",
              "Status",
              "Hours",
              "Matched",
              "Bid close",
              "Close gap",
              "Median",
              "Max close",
              "Max OHLC",
              "Cross rate",
              "ECB outside",
            ]}
          />
          <tbody>
            {rows.map((a) => (
              <tr key={a.time}>
                <td>{a.session_date}</td>
                <td>{stamp(a.time).slice(-5)}</td>
                <td className={a.status === "Verified" ? "pos" : "warn"}>
                  {a.status}
                </td>
                <td>{a.hours}</td>
                <td>{a.overlap}</td>
                <td>{fmt(a.close, 5)}</td>
                {[
                  a.close_bp,
                  a.median_bp,
                  a.max_bp,
                  a.ohlc_bp,
                  a.triangle_bp,
                  a.ecb_bp,
                ].map((v, i) => (
                  <td key={i}>{fmt(v, 2)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        All differences in basis points. The ECB column shows distance outside
        the hourly price range. A dash means unavailable.
      </p>
    </section>
  );
}
export default function Integrity({
  frame,
  symbol,
  pick,
}: {
  frame: string;
  symbol: string;
  pick: (s: string) => void;
}) {
  const { data, failed } = useReport<Report>("/api/integrity", true);
  const [results, show] = useState(false);
  const [verified, view] = useState(
    () => new URLSearchParams(location.search).get("daily") === "1",
  );
  if (failed || !data?.rows)
    return (
      <p>
        {failed
          ? "Unable to verify the integrity study."
          : data
            ? "Awaiting integrity audit."
            : "Loading diagnostics…"}
      </p>
    );
  return (
    <div className="validation audit">
      <div className="line">
        <div className="switch">
          <button
            className={!results && !verified ? "on" : ""}
            onClick={() => {
              view(false);
              show(false);
            }}
          >
            D1 reconciliation
          </button>
          <button className={verified ? "on" : ""} onClick={() => view(true)}>
            Verified D1
          </button>
          <button
            className={results && !verified ? "on" : ""}
            onClick={() => {
              view(false);
              show(true);
            }}
          >
            Research diagnostics
          </button>
        </div>
        <small>
          {verified
            ? "Independent archive · research only"
            : "July–November 2026 · exploratory · " +
              (results ? frame : "28 pairs")}
        </small>
      </div>
      {verified ? (
        <Verified symbol={symbol} pick={pick} />
      ) : results ? (
        <Results
          key={frame}
          rows={data.diagnostics.filter((x) => x.frame === frame)}
        />
      ) : (
        <Audit report={data} symbol={symbol} pick={pick} />
      )}
      {!verified && results && frame === "D1" && (
        <p className="warn">
          Original D1 timing is under review. These results are provisional.
        </p>
      )}
    </div>
  );
}

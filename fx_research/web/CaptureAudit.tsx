export type Capture = {
  registered: number;
  upcoming: number;
  deadline: number;
  activeDeadline: number | null;
  recorded: number;
  missed: number;
  rows: {
    close: number;
    capture: number | null;
    forecast: number | null;
    ranking: number | null;
    windows: number;
    state: string;
    open: boolean;
  }[];
};

const utc = (t: number) =>
  new Date(t * 1000).toISOString().slice(5, 19).replace("T", " ") + " UTC";
const local = (t: number) =>
  new Date(t * 1000).toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZoneName: "short",
  });
const delay = (start: number, t: number | null) =>
  t == null ? "—" : t - start + "s";

export default function CaptureAudit({
  capture: c,
  armed = false,
}: {
  capture: Capture | null;
  armed?: boolean;
}) {
  if (!c)
    return (
      <p role="status" className="warn">
        Capture audit unavailable
      </p>
    );
  const offlineOnly =
    c.missed > 0 &&
    c.rows
      .filter((r) => r.state !== "Recorded" && !r.open)
      .every((r) => r.state === "H4 capture · reconstructed");
  return (
    <details className="captureAudit">
      <summary>
        <b>H4 capture audit</b> ·{" "}
        <span className={c.missed && !offlineOnly ? "warn" : "dim"}>
          {c.rows.length
            ? c.recorded +
              " recorded · " +
              c.missed +
              (offlineOnly ? " missed (worker was offline)" : " missed") +
              (c.activeDeadline ? " · 1 pending" : "")
            : "Waiting for first eligible close"}
        </span>{" "}
        ·{" "}
        <span className={armed ? "pos" : "warn"}>
          {armed ? "Worker armed" : "Worker offline"}
        </span>{" "}
        ·{" "}
        {c.activeDeadline
          ? "Window closes " + local(c.activeDeadline)
          : "Next close " + local(c.upcoming)}
      </summary>
      <p>
        Joint tracking began {utc(c.registered)}. Earlier closes are excluded.
        Next scheduled close {utc(c.upcoming)} · deadline {utc(c.deadline)}.
      </p>
      {offlineOnly && armed && (
        <p className="pos">
          Earlier missed closes were reconstructed after the worker was stopped
          and are never backfilled as prospective. Live worker is now online and
          armed for {local(c.upcoming)}.
        </p>
      )}
      {c.activeDeadline && (
        <p className="warn">
          {c.rows[0].state} · deadline {utc(c.activeDeadline)}
        </p>
      )}
      {c.rows.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "H4 close",
                  "Capture",
                  "Forecast",
                  "Ranking",
                  "Windows",
                  "Status",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {c.rows.map((r) => (
                <tr key={r.close}>
                  <td>{utc(r.close)}</td>
                  <td>{delay(r.close, r.capture)}</td>
                  <td>{delay(r.close, r.forecast)}</td>
                  <td>{delay(r.close, r.ranking)}</td>
                  <td>{r.windows}</td>
                  <td className={r.state === "Recorded" ? "pos" : "warn"}>
                    {r.state}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p>
        Latest 12 eligible closes at most. Times show seconds after close.
        Recording requires a prospective capture, a nonempty forecast and a
        ranking within 15 minutes. Outcomes settle separately.
      </p>
    </details>
  );
}

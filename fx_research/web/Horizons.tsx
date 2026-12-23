import { lazy, Suspense, useEffect, useState } from "react";
import Trial from "./Trial";
import Opportunities from "./Opportunities";
import Rotation from "./Rotation";
import RegimeLab from "./RegimeLab";
import Confidence from "./Confidence";
import Reversal from "./Reversal";
import Exits from "./Exits";
import Persistence from "./Persistence";
import Continuation from "./Continuation";
import Quality from "./Quality";
import Retest from "./Retest";
import Follow from "./Follow";
import Capture from "./Capture";
import Duration from "./Duration";
import Cross from "./Cross";
import Audit from "./Audit";
import Legs from "./Legs";
import Moves from "./Moves";
import { navigateUrl, readParams } from "./nav";
const Unified = lazy(() => import("./Unified"));
type Row = {
  symbol: string;
  bars: number;
  direction: number;
  price: number;
  atr: number;
  size: number;
  up: number;
  median: number;
  lower: number;
  upper: number;
  entry: string;
  hits: number;
  samples: number;
  timing: number | null;
  methods: { mode: string; fills: number; mean: number }[];
};
type Stats = Record<number, Record<string, number>>;
type Report = {
  batch: { rows?: Row[]; origin: string; cutoff: number };
  stale: boolean;
  forward: Stats;
  replay: { scores?: Stats; earlier?: Stats; cutoff: number };
};
const pct = (v?: number) => (v == null ? "—" : (v * 100).toFixed(1) + "%");
const fmt = (v?: number) => (v == null ? "—" : v.toFixed(2));
const utc = (ts: number) =>
  new Date(ts * 1000).toISOString().slice(0, 16).replace("T", " ") + " UTC";
export default function Horizons() {
  const [model, setModelState] = useState(() => readParams().get("model"));
  useEffect(() => {
    const sync = () => setModelState(readParams().get("model"));
    window.addEventListener("popstate", sync);
    return () => window.removeEventListener("popstate", sync);
  }, []);
  const choose = (next: string | null) => {
    setModelState(next);
    const p = readParams();
    navigateUrl(
      {
        view: p.get("view") || "lab",
        model: next,
        n: next === "unified" ? p.get("n") : null,
      },
      true,
    );
  };
  const adaptive = model === "adaptive";
  return (
    <>
      <div className="filters">
        <button
          className={model === "unified" ? "on" : ""}
          onClick={() => choose("unified")}
        >
          M31 · Forecast dashboard
        </button>
        <button
          className={
            !adaptive &&
            model !== "trial" &&
            model !== "opportunities" &&
            model !== "rotation" &&
            model !== "regimes" &&
            model !== "confidence" &&
            model !== "reversal" &&
            model !== "exits" &&
            model !== "persistence" &&
            model !== "continuation" &&
            model !== "quality" &&
            model !== "retest" &&
            model !== "followthrough" &&
            model !== "capture" &&
            model !== "duration" &&
            model !== "cross" &&
            model !== "audit" &&
            model !== "legs" &&
            model !== "moves" &&
            model !== "unified"
              ? "on"
              : ""
          }
          onClick={() => choose(null)}
        >
          M10 · Historical paths
        </button>
        <button
          className={adaptive ? "on" : ""}
          onClick={() => choose("adaptive")}
        >
          M11 · Adaptive forecasts
        </button>
        <button
          className={model === "trial" ? "on" : ""}
          onClick={() => choose("trial")}
        >
          M12 · Forward study
        </button>
        <button
          className={model === "opportunities" ? "on" : ""}
          onClick={() => choose("opportunities")}
        >
          M13 · Opportunities
        </button>
        <button
          className={model === "rotation" ? "on" : ""}
          onClick={() => choose("rotation")}
        >
          M14 · Rotation
        </button>
        <button
          className={model === "regimes" ? "on" : ""}
          onClick={() => choose("regimes")}
        >
          M15 · Regime lab
        </button>
        <button
          className={model === "confidence" ? "on" : ""}
          onClick={() => choose("confidence")}
        >
          M16 · Confidence
        </button>
        <button
          className={model === "reversal" ? "on" : ""}
          onClick={() => choose("reversal")}
        >
          M17 · Reversals
        </button>
        <button
          className={model === "exits" ? "on" : ""}
          onClick={() => choose("exits")}
        >
          M18 · Exits
        </button>
        <button
          className={model === "persistence" ? "on" : ""}
          onClick={() => choose("persistence")}
        >
          M19 · Persistence
        </button>
        <button
          className={model === "continuation" ? "on" : ""}
          onClick={() => choose("continuation")}
        >
          M20 · Breakouts
        </button>
        <button
          className={model === "quality" ? "on" : ""}
          onClick={() => choose("quality")}
        >
          M21 · Setup quality
        </button>
        <button
          className={model === "retest" ? "on" : ""}
          onClick={() => choose("retest")}
        >
          M22 · Retests
        </button>
        <button
          className={model === "followthrough" ? "on" : ""}
          onClick={() => choose("followthrough")}
        >
          M23 · Follow-through
        </button>
        <button
          className={model === "capture" ? "on" : ""}
          onClick={() => choose("capture")}
        >
          M24 · Profit capture
        </button>
        <button
          className={model === "duration" ? "on" : ""}
          onClick={() => choose("duration")}
        >
          M25 · Trend duration
        </button>
        <button
          className={model === "cross" ? "on" : ""}
          onClick={() => choose("cross")}
        >
          M26 · Cross-engine
        </button>
        <button
          className={model === "audit" ? "on" : ""}
          onClick={() => choose("audit")}
        >
          M27 · Reliability
        </button>
        <button
          className={model === "legs" ? "on" : ""}
          onClick={() => choose("legs")}
        >
          M28 · Currency direction
        </button>
        <button
          className={model === "moves" ? "on" : ""}
          onClick={() => choose("moves")}
        >
          M29 · Delayed entry
        </button>
      </div>
      {model === "unified" ? (
        <Suspense fallback={<p>Loading forecasts…</p>}>
          <Unified />
        </Suspense>
      ) : model === "moves" ? (
        <Moves />
      ) : model === "legs" ? (
        <Legs />
      ) : model === "audit" ? (
        <Audit />
      ) : model === "cross" ? (
        <Cross />
      ) : model === "duration" ? (
        <Duration />
      ) : model === "capture" ? (
        <Capture />
      ) : model === "followthrough" ? (
        <Follow />
      ) : model === "retest" ? (
        <Retest />
      ) : model === "quality" ? (
        <Quality />
      ) : model === "continuation" ? (
        <Continuation />
      ) : model === "persistence" ? (
        <Persistence />
      ) : model === "exits" ? (
        <Exits />
      ) : model === "reversal" ? (
        <Reversal />
      ) : model === "confidence" ? (
        <Confidence />
      ) : model === "regimes" ? (
        <RegimeLab />
      ) : model === "rotation" ? (
        <Rotation />
      ) : model === "opportunities" ? (
        <Opportunities />
      ) : model === "trial" ? (
        <Trial />
      ) : (
        <Paths key={String(adaptive)} adaptive={adaptive} />
      )}
    </>
  );
}
function Paths({ adaptive }: { adaptive: boolean }) {
  const [report, set] = useState<Report>(),
    [n, step] = useState(6),
    [symbol, select] = useState(""),
    [forward, mode] = useState(false),
    [early, prior] = useState(false),
    [failed, fail] = useState(false);
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("/api/horizons?adaptive=" + adaptive);
        if (!r.ok) throw Error();
        const data = await r.json();
        if (live) {
          set(data);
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
  }, [adaptive]);
  if (failed || !report?.batch.rows)
    return (
      <section className="pad">
        H4 forecast comparison ·{" "}
        {failed ? "Update unavailable" : "Awaiting forecast cycle"}
      </section>
    );
  const { batch, replay, stale } = report;
  const rows = (batch.rows || [])
    .filter((x) => x.bars === n)
    .sort(
      (a, b) =>
        Math.abs(b.up - 0.5) - Math.abs(a.up - 0.5) ||
        a.symbol.localeCompare(b.symbol),
    );
  const current = rows.find((x) => x.symbol === symbol) || rows[0];
  const score = (
    forward ? report.forward : early ? replay.earlier : replay.scores
  )?.[n];
  const price = (r: Row, a: number) =>
    (r.price + a * r.atr).toFixed(r.symbol.endsWith("JPY") ? 3 : 5);
  return (
    <section className="horizons">
      <div className="line pad tools">
        <h2>{adaptive ? "Adaptive H4 forecasts" : "H4 forecast paths"}</h2>
        <span className="warn">
          {stale ? "Stale · " : ""}
          {batch.origin} · {utc(batch.cutoff)}
        </span>
      </div>
      <div className="filters">
        {[6, 12, 30].map((k) => (
          <button
            className={n === k ? "on" : ""}
            key={k}
            onClick={() => step(k)}
          >
            {k} bars
          </button>
        ))}
        <small>{rows.length} / 28 pairs · experimental</small>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Pair",
                "Direction",
                adaptive ? "Up score" : "Up share",
                adaptive ? "Estimated close" : "Median close",
                "Middle 50%",
                "Size · ATR",
                "0.5 ATR hits",
                "Median onset",
                "Entry study",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr
                key={r.symbol}
                className={r === current ? "selected" : ""}
                onClick={() => select(r.symbol)}
              >
                <td>
                  <button>{r.symbol}</button>
                </td>
                <td
                  className={
                    r.direction > 0 ? "pos" : r.direction < 0 ? "neg" : ""
                  }
                >
                  {r.direction > 0
                    ? "Up"
                    : r.direction < 0
                      ? "Down"
                      : "Neutral"}
                </td>
                <td>{pct(r.up)}</td>
                <td>{price(r, r.median)}</td>
                <td>
                  {price(r, r.lower)} – {price(r, r.upper)}
                </td>
                <td>{fmt(r.size)}</td>
                <td>{r.direction ? r.hits + " / " + r.samples : "—"}</td>
                <td>{r.timing ? r.timing + " bars" : "—"}</td>
                <td>{r.entry}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {current && (
        <div className="pad">
          <strong>
            {current.symbol} · {current.samples} similar historical paths
          </strong>
          <p>
            {adaptive
              ? "The up score blends a trend model with historical outcomes. It is uncalibrated."
              : "Up share is the fraction that finished higher."}{" "}
            Size measures absolute movement. Onset counts only paths reaching
            0.5 ATR in the forecast direction at a close.
          </p>
          {current.methods.map((m) => (
            <p key={m.mode}>
              {m.mode} · {m.fills} triggers · {fmt(m.mean)} ATR per setup
            </p>
          ))}
          <small>
            {adaptive ? (
              "Reclaim waits for a 0.25 ATR dip against the call and recovery. Continuation requires a second advance after 0.25 ATR. Both use the following close. Unfilled calls count as zero. Gross research only."
            ) : (
              <>
                Immediate uses the next close. Pullback and breakout wait up to
                three bars for a 0.25 ATR move against or with the forecast,
                then use the following close. Misses count as zero. Gross
                research only.
              </>
            )}
          </small>
        </div>
      )}
      <div className="filters">
        <button
          className={!forward && !early ? "on" : ""}
          onClick={() => {
            mode(false);
            prior(false);
          }}
        >
          Historical replay
        </button>
        {adaptive && (
          <button
            className={!forward && early ? "on" : ""}
            onClick={() => {
              mode(false);
              prior(true);
            }}
          >
            Earlier replay
          </button>
        )}
        <button className={forward ? "on" : ""} onClick={() => mode(true)}>
          Forward results
        </button>
      </div>
      <div className="pad">
        {score?.count ? (
          <>
            <strong>
              {score.calls} directional calls / {score.count} estimates ·{" "}
              {score.cycles} closes{" "}
              {forward
                ? ""
                : early
                  ? "· prior 360 bars"
                  : "· development data through " + utc(replay.cutoff)}
            </strong>
            <p>
              Direction {pct(score.hit)} · Momentum {pct(score.momentum)} on the
              same calls
            </p>
            {adaptive && (
              <>
                <p>
                  Shared calls ({score.shared}) · M11 {pct(score.shared_new)} ·
                  M10 {pct(score.shared_old)}
                </p>
                <p>
                  Gross ATR per estimate including abstentions · M11{" "}
                  {fmt(score.new_per_estimate)} · M10{" "}
                  {fmt(score.old_per_estimate)}
                </p>
              </>
            )}
            <p>
              Matched direction {pct(score.paired)} · Core {pct(score.core)}{" "}
              across {score.pairs} shared calls
            </p>
            <p>
              Size error {fmt(score.matched_error)} · Recent median error{" "}
              {fmt(score.recent_error)} ATR
            </p>
            <p>
              Closing price error {fmt(score.error)} · Unchanged price error{" "}
              {fmt(score.flat)} ATR
            </p>
            <p>
              Entry study {fmt(score.chosen)} · Immediate {fmt(score.immediate)}{" "}
              ATR per call · Filled {pct(score.filled)}
            </p>
            <p>
              0.5 ATR reached {pct(score.reached)} · Onset error{" "}
              {fmt(score.timing_error)} bars on hits
            </p>
          </>
        ) : (
          "Awaiting eligible completed outcomes."
        )}
      </div>
    </section>
  );
}

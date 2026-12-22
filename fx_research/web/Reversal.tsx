import { useEffect, useState } from "react";
type Stats = Record<string, Record<string, number>>;
type Data = {
  batch: {
    calls: { symbol: string; price: number; atr: number; d: number }[];
    t: number;
    live: boolean;
  };
  stale: boolean;
  test: Stats;
  train: Stats;
  forward: Stats;
  forecast: Stats;
  pending: number;
  periods: Stats[];
};
const fmt = (v?: number) => (v == null ? "—" : v.toFixed(3));
export default function Reversal() {
  const [data, set] = useState<Data>(),
    [sample, choose] = useState<"test" | "train" | "forward">("test");
  useEffect(() => {
    let live = true;
    async function refresh() {
      try {
        const r = await fetch("/api/reversal");
        const d = await r.json();
        if (live) set(d);
      } catch {
        if (live) set(undefined);
      }
    }
    refresh();
    const id = setInterval(refresh, 30000);
    return () => {
      live = false;
      clearInterval(id);
    };
  }, []);
  if (!data?.batch)
    return <section className="pad">Reversal study unavailable</section>;
  const b = data.batch,
    stats = data[sample];
  return (
    <section className="horizons reversal">
      <div className="pad">
        <h2>Exhaustion reversals</h2>
        <p>
          {data.stale ? "Stale · " : ""}
          {b.live ? "Prospective" : "Snapshot"} ·{" "}
          {new Date(b.t * 1000).toISOString().slice(0, 16)} UTC · {data.pending}{" "}
          pending
        </p>
        {!b.calls.length && <p>No exhaustion signals at this close.</p>}
        {b.calls.map((r) => (
          <p key={r.symbol}>
            {r.symbol} · {r.d > 0 ? "Up" : "Down"} from {r.price.toFixed(5)} ·
            Confirmation threshold {(r.price + r.d * r.atr * 0.25).toFixed(5)} ·
            Typical favorable move after confirmation{" "}
            {(r.atr * data.forecast.Confirmation.mfe).toFixed(5)}
          </p>
        ))}
        <small>
          Typical move uses the frozen median favorable excursion across all six
          historical periods, conditional on a fill. It is not a guaranteed exit
          price.
        </small>
      </div>
      <div className="filters">
        <select
          aria-label="Reversal sample"
          value={sample}
          onChange={(e) => choose(e.target.value as typeof sample)}
        >
          <option value="test">Four evaluation periods</option>
          <option value="train">Two initial periods</option>
          <option value="forward">Forward only</option>
        </select>
      </div>
      {Object.keys(stats).length ? (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Method",
                  "Fills / calls",
                  "Gross ATR",
                  "Cost stress",
                  "Favorable",
                  "Adverse",
                  "Peak · bars",
                  "Reached 0.5 ATR",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(stats).map(([k, x]) => (
                <tr key={k}>
                  <td>{k}</td>
                  <td>
                    {x.fills} / {x.count}
                  </td>
                  <td>{fmt(x.gross)}</td>
                  <td>{fmt(x.stress)}</td>
                  <td>{fmt(x.mfe)}</td>
                  <td>{fmt(x.mae)}</td>
                  <td>{x.peak ?? "—"}</td>
                  <td>{x.fills ? (100 * x.half).toFixed(1) + "%" : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="pad">Awaiting completed forward outcomes.</p>
      )}
      <div className="pad">
        <p>
          Confirmation waits for a 0.25 ATR move with the reversal, pullback
          against it. Both allow three bars and enter on the following close.
          Early exit enters at the next close and exits one close after a 0.5
          ATR gain. All positions close by bar six.
        </p>
        <p>
          Simulated ATR per call with misses at zero. Cost stress deducts 0.05
          ATR per fill. Excursions and time to peak are medians of filled paths
          measured at closes.
        </p>
        <h2>Historical gross ATR by period</h2>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Period</th>
              {Object.keys(data.test).map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.periods.map((p, i) => (
              <tr key={i}>
                <td>
                  {i < 2 ? "Initial" : "Evaluation"} {i < 2 ? i + 1 : i - 1}
                </td>
                {Object.keys(data.test).map((k) => (
                  <td key={k}>{fmt(p[k]?.gross)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

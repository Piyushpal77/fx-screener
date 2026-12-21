import { useRef, useEffect, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  ColorType,
  CrosshairMode,
} from "lightweight-charts";
export default function Plot({
  s,
  f,
  version,
  archived = false,
  dataset,
}: {
  s: string;
  f: string;
  version: number;
  archived?: boolean;
  dataset?: string;
}) {
  const el = useRef<HTMLDivElement>(null);
  const [msg, set] = useState("Loading candles…");
  useEffect(() => {
    let live = true;
    const chart = createChart(el.current!, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#111b29" },
        textColor: "#8d9fb7",
        fontSize: 11,
      },
      timeScale: { timeVisible: f === "H4", borderVisible: false },
      rightPriceScale: { borderVisible: false },
      grid: {
        vertLines: { color: "#192536" },
        horzLines: { color: "#202d3d" },
      },
      crosshair: { mode: CrosshairMode.Normal },
    });
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: "#41d8b2",
      downColor: "#ff7988",
      borderVisible: false,
      wickUpColor: "#41d8b2",
      wickDownColor: "#ff7988",
      priceFormat: { type: "price", precision: 5, minMove: 0.00001 },
    });
    set("Loading candles…");
    fetch(
      dataset ||
        "/api/chart/" + s + "/" + f + (archived ? "?cutoff=" + version : ""),
    )
      .then((r) => r.json())
      .then((d) => {
        if (live) {
          if (!Array.isArray(d) || !d.length) {
            set(
              archived
                ? "Archived candles unavailable"
                : "No verified spot candles",
            );
            return;
          }
          candles.setData(
            dataset
              ? d.map((v: { status: string; time: number }) =>
                  v.status === "Verified" ? v : { time: v.time },
                )
              : d,
          );
          chart
            .timeScale()
            .setVisibleLogicalRange({ from: d.length - 74, to: d.length + 3 });
          set("");
        }
      })
      .catch(() => {
        if (live) set("Chart unavailable");
      });
    return () => {
      live = false;
      chart.remove();
    };
  }, [s, f, version, archived, dataset]);
  return (
    <div className="chart">
      <div style={{ height: "100%", width: "100%" }} ref={el} />
      {msg && <div className="overlay">{msg}</div>}
    </div>
  );
}

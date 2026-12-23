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
        background: { type: ColorType.Solid, color: "#000000" },
        textColor: "#9fb4ca",
        fontSize: 11,
      },
      timeScale: {
        timeVisible: f === "H4",
        borderVisible: false,
        rightOffset: 10,
      },
      rightPriceScale: { borderVisible: false },
      grid: {
        vertLines: { visible: false },
        horzLines: { visible: false },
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
            .setVisibleLogicalRange({ from: d.length - 74, to: d.length + 10 });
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
  const expandUrl = dataset
    ? undefined
    : "?" +
      new URLSearchParams({
        view: "chart",
        pair: s,
        frame: f,
        ...(archived ? { cutoff: String(version) } : {}),
      }).toString();
  return (
    <div className="chart">
      <div style={{ height: "100%", width: "100%" }} ref={el} />
      {expandUrl && (
        <a
          className="chartFloatExpand"
          href={expandUrl}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={`Open ${s} full screen chart`}
        >
          ↗ Full screen
        </a>
      )}
      {msg && <div className="overlay">{msg}</div>}
    </div>
  );
}

import { useEffect, useRef, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  LineStyle,
  type CandlestickData,
} from "lightweight-charts";
import { readParams } from "./nav";

const stamp = (t?: number) =>
  t
    ? new Date(t * 1000).toISOString().slice(5, 16).replace("T", " ") + " UTC"
    : "—";
const fmtPair = (s: string) =>
  s.length === 6 && s === s.toUpperCase()
    ? s.slice(0, 3) + "/" + s.slice(3)
    : s;

export default function FullChart() {
  const params = readParams();
  const s = (params.get("pair") || "EURUSD").toUpperCase();
  const frame = params.get("frame") === "D1" ? "D1" : "H4";
  const cutoffParam = Number(params.get("cutoff"));
  const cutoff =
    Number.isFinite(cutoffParam) && cutoffParam > 0 ? cutoffParam : undefined;
  const priceParam = Number(params.get("price"));
  const price = Number.isFinite(priceParam) ? priceParam : undefined;
  const atrParam = Number(params.get("atrValue"));
  const atr = Number.isFinite(atrParam) && atrParam > 0 ? atrParam : undefined;
  const initialScale = Number(params.get("scale"));
  const [scale, zoom] = useState(
    [36, 72, 180].includes(initialScale) ? initialScale : 72,
  );
  const [lines, toggle] = useState(params.get("atr") !== "0");
  const [msg, setMsg] = useState("Loading candles…");
  const [bar, inspect] = useState<CandlestickData>();
  const ref = useRef<HTMLDivElement>(null);
  const digits = s.endsWith("JPY") ? 3 : 5;

  useEffect(() => {
    document.title = `${fmtPair(s)} · ${frame} Full Chart`;
  }, [s, frame]);

  useEffect(() => {
    let live = true;
    const chart = createChart(ref.current!, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#000000" },
        textColor: "#9fb4ca",
        fontSize: 12,
      },
      grid: {
        vertLines: { visible: false },
        horzLines: { visible: false },
      },
      rightPriceScale: { borderVisible: false },
      timeScale: {
        timeVisible: frame === "H4",
        secondsVisible: false,
        borderVisible: false,
        rightOffset: 10,
      },
      crosshair: { mode: CrosshairMode.Normal },
    });
    const series = chart.addSeries(CandlestickSeries, {
      upColor: "#41d8b2",
      downColor: "#ff7988",
      wickUpColor: "#41d8b2",
      wickDownColor: "#ff7988",
      borderVisible: false,
      priceFormat: {
        type: "price",
        precision: digits,
        minMove: 10 ** -digits,
      },
    });
    setMsg("Loading candles…");
    inspect(undefined);
    const url =
      "/api/chart/" + s + "/" + frame + (cutoff ? "?cutoff=" + cutoff : "");
    fetch(url)
      .then((r) => r.json())
      .then((rows: CandlestickData[]) => {
        if (!live) return;
        const last = rows.at(-1);
        if (!Array.isArray(rows) || !last) {
          setMsg("Chart unavailable");
          return;
        }
        if (cutoff && Number(last.time) !== cutoff) {
          setMsg("No matching archived chart");
          return;
        }
        series.setData(rows);
        if (lines && price && atr) {
          for (const d of [-1, 1]) {
            series.createPriceLine({
              price: price + d * atr,
              color: "#8b9fce",
              lineWidth: 1,
              lineStyle: LineStyle.Dashed,
              title: d > 0 ? "+1 ATR" : "−1 ATR",
            });
          }
        }
        chart.timeScale().setVisibleLogicalRange({
          from: Math.max(0, rows.length - scale),
          to: rows.length + 10,
        });
        chart.subscribeCrosshairMove((e) => {
          if (live)
            inspect(
              (e.seriesData.get(series) as CandlestickData | undefined) ?? last,
            );
        });
        inspect(last);
        setMsg("");
      })
      .catch(() => {
        if (live) setMsg("Chart unavailable");
      });
    return () => {
      live = false;
      chart.remove();
    };
  }, [s, frame, cutoff, price, atr, scale, lines, digits]);

  return (
    <div className="fullChartPage">
      <div className="fullChartBar">
        <div className="fullChartTitle">
          <strong>{fmtPair(s)}</strong>
          <span>{frame}</span>
          {bar && (
            <span className="fullChartOhlc">
              {stamp(Number(bar.time))} · O {bar.open.toFixed(digits)} · H{" "}
              {bar.high.toFixed(digits)} · L {bar.low.toFixed(digits)} · C{" "}
              {bar.close.toFixed(digits)}
            </span>
          )}
        </div>
        <div className="fullChartControls">
          {[36, 72, 180].map((k) => (
            <button
              key={k}
              className={scale === k ? "on" : ""}
              onClick={() => zoom(k)}
            >
              {k}
              {frame}
            </button>
          ))}
          {price != null && atr != null && (
            <button
              aria-pressed={lines}
              className={lines ? "on" : ""}
              onClick={() => toggle(!lines)}
            >
              ± ATR
            </button>
          )}
          <a href={`/?view=command&pair=${s}`}>Command centre</a>
        </div>
      </div>
      <div className="fullChartCanvas">
        <div ref={ref} style={{ width: "100%", height: "100%" }} />
        {msg && <div className="overlay">{msg}</div>}
      </div>
    </div>
  );
}

"use client";

import { useEffect, useRef, useState } from "react";
import {
  ColorType, createChart, type IChartApi, type ISeriesApi, type SeriesMarker, type Time, type UTCTimestamp,
} from "lightweight-charts";

import type { ImpactCandle, NewsEvent } from "@/lib/api/newsReactions";
import { candleLabel, labelPriority, visibleLabels } from "@/lib/chart/newsCandleMap";
import { useI18nStore } from "@/lib/i18n/store";

import { PENDING_COLOR, VERDICT_COLOR } from "./newsImpactStyle";

const DEFAULT_SPACING = 6;
const RIGHT_ROOM = 0.2; // son mumun etiketi eksende kesilmesin
const SELECTED_COLOR = "#ffffff";

const dateLocale = () => (useI18nStore.getState().locale === "tr" ? "tr-TR" : "en-GB");
const clock = (s: number) => new Date(s * 1000).toLocaleString(dateLocale(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

interface Props {
  candles: ImpactCandle[];
  groups: Map<number, NewsEvent[]>;
  selected: number | null;
  /** Değişince görünüm son mumlara döner (sembol + zaman dilimi). */
  viewKey: string;
  visibleBars: number;
  onSelect: (candleTime: number) => void;
}

export default function NewsImpactChart({ candles, groups, selected, viewKey, visibleBars, onSelect }: Props) {
  const tr = useI18nStore((s) => s.locale) === "tr";
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<IChartApi | null>(null);
  const series = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const select = useRef(onSelect);
  select.current = onSelect;
  const fitted = useRef("");
  const [spacing, setSpacing] = useState(DEFAULT_SPACING);

  useEffect(() => {
    if (!box.current) return;
    const c = createChart(box.current, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: "#B8C2D4", fontSize: 12, fontFamily: "Figtree, sans-serif" },
      grid: { vertLines: { color: "rgba(170,200,255,0.05)" }, horzLines: { color: "rgba(170,200,255,0.05)" } },
      rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.18, bottom: 0.08 } },
      timeScale: {
        borderVisible: false, timeVisible: true,
        // Eksen cihazın yerel saatini gösterir; barlar UTC'dir
        tickMarkFormatter: (t: Time, type: number) => new Date((t as number) * 1000).toLocaleString(dateLocale(),
          type >= 3 ? { hour: "2-digit", minute: "2-digit" } : { day: "2-digit", month: "short" }),
      },
      localization: { timeFormatter: (t: Time) => clock(t as number) },
    });
    series.current = c.addCandlestickSeries({
      upColor: "#34D399", downColor: "#F87171", borderVisible: false, wickUpColor: "#34D399", wickDownColor: "#F87171",
    });
    c.subscribeClick((p) => { if (p.time) select.current(p.time as number); });
    c.timeScale().subscribeVisibleLogicalRangeChange(() => setSpacing(Math.round(c.timeScale().options().barSpacing * 2) / 2));
    chart.current = c;
    return () => { c.remove(); chart.current = null; series.current = null; fitted.current = ""; };
  }, []);

  useEffect(() => {
    if (!series.current || !chart.current) return;
    series.current.setData(candles.map((c) => ({ ...c, time: c.time as UTCTimestamp })));
    if (candles.length && fitted.current !== viewKey) {
      fitted.current = viewKey;
      chart.current.timeScale().setVisibleLogicalRange({ from: Math.max(0, candles.length - visibleBars), to: candles.length + Math.ceil(visibleBars * RIGHT_ROOM) });
    }
  }, [candles, viewKey, visibleBars]);

  useEffect(() => {
    if (!series.current) return;
    const index = new Map(candles.map((c, i) => [c.time, i]));
    const rows = Array.from(groups.entries()).sort((a, b) => a[0] - b[0]).map(([time, events]) => (
      { time, events, index: index.get(time) ?? 0, text: candleLabel(events, tr), priority: time === selected ? Infinity : labelPriority(events) }));
    const keep = visibleLabels(rows, spacing);
    const markers = rows.map(({ time, events, index: i, text }): SeriesMarker<Time> => {
      const verdict = events[0].reaction.verdict;
      return {
        time: time as UTCTimestamp, position: "aboveBar", shape: text ? "arrowDown" : "circle", size: text ? 1.2 : 0.6, text: keep.has(i) ? text : "",
        color: time === selected ? SELECTED_COLOR : verdict ? VERDICT_COLOR[verdict] : PENDING_COLOR,
      };
    });
    series.current.setMarkers(markers);
  }, [groups, selected, candles, spacing, tr]);

  // Listeden seçilen haberin mumu ekranda değilse oraya kaydır
  useEffect(() => {
    const scale = chart.current?.timeScale();
    const range = scale?.getVisibleLogicalRange();
    const i = selected === null ? -1 : candles.findIndex((c) => c.time === selected);
    if (!scale || !range || i < 0 || (i >= range.from && i <= range.to)) return;
    const half = (range.to - range.from) / 2;
    scale.setVisibleLogicalRange({ from: i - half, to: i + half });
  }, [selected, candles]);

  return <div ref={box} className="h-[340px] w-full sm:h-[460px]" role="img" aria-label={tr ? "Haberlerin işaretlendiği fiyat grafiği" : "Price chart with news markers"} />;
}

"use client";

import React, { useMemo, useRef } from "react";
import { Minus, Plus, RotateCcw } from "lucide-react";
import { formatTimestamp } from "./chartMath";
import { AETHER_I18N, type AetherLang } from "./i18n";
import type { AetherCandle, AetherTimeframe } from "./types";
import styles from "./studio.module.css";

interface View {
  start: number;
  end: number;
}

export function ChartNavigator({
  candles,
  view,
  change,
  lang,
  reset,
  zoom,
  rightPad = 7,
  timeframe,
}: {
  candles: AetherCandle[];
  view: View;
  change: (view: View) => void;
  lang: AetherLang;
  reset: () => void;
  zoom: (factor: number) => void;
  rightPad?: number;
  timeframe?: AetherTimeframe;
}) {
  const drag = useRef<{ x: number; view: View; part: string } | null>(null);
  const n = candles.length;
  const maxEnd = n + Math.max(7, rightPad);
  const path = useMemo(() => {
    if (!n) return "";
    let low = Infinity;
    let high = -Infinity;
    for (let i = 0; i < n; i++) {
      const v = candles[i].close;
      if (v < low) low = v;
      if (v > high) high = v;
    }
    const range = high - low || 1;
    const toY = (v: number) => +(28 - ((v - low) * 24) / range).toFixed(2);
    // Bucket min-max downsampling when > 320 bars loaded -> preserves exact silhouette at 60fps for 1,500+ bars
    if (n <= 320) {
      return candles.map((c, i) => (i ? "L" : "M") + i + " " + toY(c.close)).join(" ");
    }
    const buckets = 140;
    const step = n / buckets;
    const segs: string[] = [];
    for (let b = 0; b < buckets; b++) {
      const i0 = Math.floor(b * step);
      const i1 = Math.min(n - 1, Math.floor((b + 1) * step) - 1);
      let minI = i0;
      let maxI = i0;
      for (let i = i0 + 1; i <= i1; i++) {
        if (candles[i].close < candles[minI].close) minI = i;
        if (candles[i].close > candles[maxI].close) maxI = i;
      }
      const first = Math.min(minI, maxI);
      const second = Math.max(minI, maxI);
      segs.push((segs.length ? "L" : "M") + first + " " + toY(candles[first].close));
      if (second !== first) segs.push("L" + second + " " + toY(candles[second].close));
    }
    return segs.join(" ");
  }, [candles, n]);
  const start = n ? Math.min(n - 1, Math.max(0, view.start)) : 0;
  const end = n ? Math.min(view.end, n) : 0;
  const tr = lang === "tr";
  const move = (v: View, delta: number, part: string) => {
    if (!n) return;
    if (part === "left") return change({ ...v, start: Math.max(0, Math.min(v.end - 16, v.start + delta)) });
    if (part === "right") return change({ ...v, end: Math.min(maxEnd, Math.max(v.start + 16, v.end + delta)) });
    const offset = Math.max(-v.start, Math.min(delta, maxEnd - v.end));
    change({ start: v.start + offset, end: v.end + offset });
  };
  const startCandle = n ? candles[Math.floor(start)] : undefined;
  const endCandle = n ? candles[Math.max(0, Math.min(n - 1, Math.ceil(end) - 1))] : undefined;
  return (
    <div className={styles.navigator}>
      <div
        className={styles.track}
        role="slider"
        tabIndex={0}
        aria-label={tr ? "Grafik zaman aralığı" : "Chart time range"}
        aria-valuemin={0}
        aria-valuemax={n}
        aria-valuenow={Math.round(start)}
        aria-valuetext={
          startCandle && endCandle
            ? formatTimestamp(startCandle.timestamp, timeframe) +
              " – " +
              formatTimestamp(endCandle.timestamp, timeframe)
            : "—"
        }
        onKeyDown={(e) => {
          if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(e.key)) return;
          e.preventDefault();
          move(view, e.key === "Home" ? -n : e.key === "End" ? n : e.key === "ArrowRight" ? 3 : -3, "pan");
        }}
        onPointerDown={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const x = ((e.clientX - rect.left) / rect.width) * n;
          const part = (e.target as HTMLElement).dataset.part || "pan";
          if (part === "pan" && (x < start || x > end)) {
            move(view, x - (start + end) / 2, part);
            return;
          }
          e.currentTarget.setPointerCapture(e.pointerId);
          drag.current = { x: e.clientX, view, part };
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (d) move(d.view, ((e.clientX - d.x) / e.currentTarget.getBoundingClientRect().width) * n, d.part);
        }}
        onLostPointerCapture={() => {
          drag.current = null;
        }}
      >
        <svg viewBox={`0 0 ${n} 32`} preserveAspectRatio="none" aria-hidden>
          <path d={path + "V32H0Z"} fill="currentColor" opacity=".12" />
          <path
            d={path}
            stroke="currentColor"
            vectorEffect="non-scaling-stroke"
            strokeWidth="1.2"
            fill="none"
          />
        </svg>
        <div style={{ left: (start / Math.max(1, n)) * 100 + "%", width: (Math.max(0, end - start) / Math.max(1, n)) * 100 + "%" }}>
          <i data-part="left" />
          <i data-part="right" />
        </div>
      </div>
      <button onClick={() => zoom(1.25)} title={tr ? "Uzaklaştır" : "Zoom out"}>
        <Minus size={14} />
      </button>
      <button onClick={reset} title={AETHER_I18N[lang].reset} aria-label={AETHER_I18N[lang].reset}>
        <RotateCcw size={14} />
      </button>
      <button onClick={() => zoom(0.8)} title={tr ? "Yakınlaştır" : "Zoom in"}>
        <Plus size={14} />
      </button>
    </div>
  );
}

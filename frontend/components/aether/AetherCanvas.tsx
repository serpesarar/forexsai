"use client";

import React, { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";
import { hapticImpact, hapticSelection } from "@/lib/mobile/nativeBridge";
import { AETHER_I18N, type AetherLang } from "./i18n";
import { ComputedChartModel, TF_MINUTES, formatPrice, formatTimestamp } from "./chartMath";
import { formatPercent } from "@/lib/market/names";
import { getLiveMinutes, getLiveQuote, subscribeLivePrice } from "@/lib/livePrices";
import { ChartNavigator } from "./ChartNavigator";
import { buildLiveBars, paintCandle, paintLiveLayer, roundRect, toHeikin, type FormingBar, type LiveBars, type LiveGeometry } from "./liveLayer";
import styles from "./studio.module.css";
import type { AetherCandle, ChartType, LayerState, MarkerScreenCoord, NewsMarkerItem } from "./types";

const TOUCH_HINT_KEY = "forexsai_aether_touch_hint_v1";
const TOUCH_HINT_MS = 5000;

export interface AetherCanvasHandle {
  getCanvas: () => HTMLCanvasElement | null;
  /** Canlı mum dahil tek resim (paylaşma için) */
  snapshot: () => HTMLCanvasElement | null;
  focusCandleIndex: (idx: number) => void;
  fitChannel: () => void;
  resetView: () => void;
  zoomBy: (factor: number) => void;
}

interface AetherCanvasProps {
  model: ComputedChartModel;
  chartType: ChartType;
  layers: LayerState;
  lang: AetherLang;
  theme: "dark" | "light";
  alertMode: boolean;
  hoveredNewsId: string | null;
  selectedNewsId: string | null;
  syncedTimestamp?: number | null;
  /** Oluşmakta olan mumun sunucudaki başlangıcı. Verilirse grafik anlık fiyatla hareket eder. */
  liveSeed?: FormingBar[] | null;
  compact?: boolean;
  panorama?: boolean;
  channelExtendBars?: number;
  onChangeChannelSpan?: (spanBars: number | null) => void;
  onCrosshairTime?: (ts: number | null) => void;
  onHoverNews?: (id: string | null) => void;
  onSelectNewsCandle?: (news: NewsMarkerItem) => void;
  onPickAlertPrice?: (price: number, currentPrice: number) => void;
  onMarkersLayout?: (coords: MarkerScreenCoord[], wrapRect: DOMRect) => void;
  onInspectBar?: (bar: AetherCandle | null) => void;
}

/** Canlı mumun yeni fiyata yetişme süresi: gözle takip edilir ama geri kalmaz */
const LIVE_EASE_MS = 90;
/** Üstteki açılış-yüksek-düşük-kapanış yazısı saniyede bir tazelenir */
const LIVE_HUD_MS = 1000;

/** Canvas CSS değişkeni okuyamaz; sitenin yazı tipi kök öğeden alınır. */
let fontFamily = "";
function canvasFont(weight: number, size = 12.5) {
  fontFamily ||= getComputedStyle(document.documentElement).getPropertyValue("--font-body") || "system-ui";
  return `${weight} ${size}px ${fontFamily}, sans-serif`;
}

function paintLabel(
  c: CanvasRenderingContext2D,
  x: number,
  y: number,
  text: string,
  textColor: string,
  bgColor: string,
  borderColor: string
) {
  c.save();
  c.font = canvasFont(500);
  const w = c.measureText(text).width + 16;
  c.fillStyle = bgColor;
  roundRect(c, x, y, w, 20, 10);
  c.fill();
  c.strokeStyle = borderColor;
  c.lineWidth = 0.75;
  c.stroke();
  c.fillStyle = textColor;
  c.fillText(text, x + 8, y + 14.3);
  c.restore();
}

function drawTechNode(
  c: CanvasRenderingContext2D,
  x: number,
  y: number,
  color: string,
  rgb: string,
  primary = false,
  light = false
) {
  c.save();
  // Outer translucent halo ring
  c.beginPath();
  c.arc(x, y, primary ? 8.5 : 5.5, 0, Math.PI * 2);
  c.fillStyle = `rgba(${rgb}, ${light ? 0.12 : 0.16})`;
  c.fill();
  c.strokeStyle = `rgba(${rgb}, ${light ? 0.45 : 0.65})`;
  c.lineWidth = primary ? 1.15 : 0.85;
  c.stroke();

  // Inner luminous core
  if (!light) {
    c.shadowColor = `rgba(${rgb}, 0.65)`;
    c.shadowBlur = primary ? 6 : 4;
  }
  c.beginPath();
  c.arc(x, y, primary ? 3.2 : 2.2, 0, Math.PI * 2);
  c.fillStyle = color;
  c.fill();
  c.restore();
}

/** Ana sayfadaki gece göğü: iki soluk ışık ve yıldızlar. Yerleri sabittir, fiyatla karışmaz. */
function paintNightSky(ctx: CanvasRenderingContext2D, W: number, H: number) {
  for (const [x, y, rgb, alpha] of [[W * 0.86, H * 0.42, "34,211,238", 0.1], [W * 0.12, H, "168,85,247", 0.13]] as const) {
    const r = Math.max(W, H) * 0.5;
    const glow = ctx.createRadialGradient(x, y, 0, x, y, r);
    glow.addColorStop(0, `rgba(${rgb}, ${alpha})`);
    glow.addColorStop(1, `rgba(${rgb}, 0)`);
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);
  }
  ctx.fillStyle = "rgba(200,220,255,0.22)";
  for (let i = 1; i <= 60; i++) {
    const size = i % 9 === 0 ? 1.6 : 1;
    ctx.fillRect(((i * 0.61803) % 1) * W, ((i * 0.75488) % 1) * H, size, size);
  }
}

export const AetherCanvas = forwardRef<AetherCanvasHandle, AetherCanvasProps>(function AetherCanvas(
  {
    model,
    chartType,
    layers,
    lang,
    theme,
    alertMode,
    hoveredNewsId,
    selectedNewsId,
    syncedTimestamp,
    liveSeed = null,
    compact = false,
    panorama = false,
    channelExtendBars = 4,
    onChangeChannelSpan,
    onCrosshairTime,
    onHoverNews,
    onSelectNewsCandle,
    onPickAlertPrice,
    onMarkersLayout,
    onInspectBar,
  },
  ref
) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const hitboxesRef = useRef<MarkerScreenCoord[]>([]);
  const liveCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const geometryRef = useRef<LiveGeometry | null>(null);
  const liveRef = useRef<{ data: LiveBars; shown: AetherCandle; symbol: string; tf: string } | null>(null);
  const [liveHud, setLiveHud] = useState<AetherCandle | null>(null);
  const channelHandleRef = useRef<{ x: number; y: number; r: number } | null>(null);
  const channelJumpRef = useRef<{ x: number; y: number; w: number; h: number } | null>(null);
  const channelDragRef = useRef<{ active: boolean; lastSpan: number }>({ active: false, lastSpan: -1 });
  const [hoverChannelCtrl, setHoverChannelCtrl] = useState<"drag" | "jump" | null>(null);
  const rightPadMax = Math.max(12, channelExtendBars + 4);
  const priceBoundsRef = useRef<{ minP: number; maxP: number; padTop: number; plotH: number; padRight: number }>({
    minP: 0,
    maxP: 1,
    padTop: 52,
    plotH: 300,
    padRight: 80,
  });

  const totalBars = model.candles.length;
  const forecastSpace = panorama && layers.timemachine && !!model.timeMachine;
  const initialView = useCallback(() => {
    // Half a bar on the left protects the first wick. Reserve space for active forecast / forward ray.
    if (panorama) return { start: -0.5, end: totalBars + (forecastSpace ? 10 : 0) };
    const width = wrapRef.current?.getBoundingClientRect().width || 880;
    const count = Math.max(40, Math.min(130, Math.floor((width - 80) / 6.2)));
    return { start: Math.max(0, totalBars - count), end: totalBars + Math.max(10, channelExtendBars + 2) };
  }, [totalBars, panorama, forecastSpace, channelExtendBars]);
  const [view, setView] = useState(initialView);
  const viewRef = useRef(view);
  viewRef.current = view;

  const [mouse, setMouse] = useState<{ x: number; y: number } | null>(null);
  const [touchInspecting, setTouchInspecting] = useState(false);
  const dragRef = useRef<{ active: boolean; startX: number; vStart: number; vEnd: number }>({
    active: false,
    startX: 0,
    vStart: 0,
    vEnd: 0,
  });
  const touchRef = useRef<{
    mode: "none" | "pan" | "pinch" | "inspect" | "channelDrag";
    startX: number;
    startY: number;
    lastX: number;
    lastTime: number;
    velocity: number;
    vStart: number;
    vEnd: number;
    pinchDist: number;
    pinchAnchorRatio: number;
    longPressTimer: ReturnType<typeof setTimeout> | null;
    lastTapAt: number;
    lastSnapIdx: number;
    inertiaRaf: number | null;
    moved: boolean;
  }>({
    mode: "none",
    startX: 0,
    startY: 0,
    lastX: 0,
    lastTime: 0,
    velocity: 0,
    vStart: 0,
    vEnd: 0,
    pinchDist: 0,
    pinchAnchorRatio: 0.5,
    longPressTimer: null,
    lastTapAt: 0,
    lastSnapIdx: -1,
    inertiaRaf: null,
    moved: false,
  });
  const [hudCandle, setHudCandle] = useState(model.candles[totalBars - 1]);

  const stopInertia = useCallback(() => {
    if (touchRef.current.inertiaRaf !== null) {
      cancelAnimationFrame(touchRef.current.inertiaRaf);
      touchRef.current.inertiaRaf = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      stopInertia();
      if (touchRef.current.longPressTimer) clearTimeout(touchRef.current.longPressTimer);
    };
  }, [stopInertia]);

  const prevViewMeta = useRef<{ seriesKey: string; totalBars: number; forecastSpace: boolean }>({
    seriesKey: "",
    totalBars: 0,
    forecastSpace: false,
  });
  useEffect(() => {
    const seriesKey = [model.symbol, model.timeframe, compact, panorama].join("/");
    const prevMeta = prevViewMeta.current;
    const isStructuralChange = prevMeta.seriesKey !== seriesKey;
    const delta = totalBars - prevMeta.totalBars;
    prevViewMeta.current = { seriesKey, totalBars, forecastSpace };

    if (isStructuralChange) {
      setView(initialView());
      stopInertia();
      setMouse(null);
      setHudCandle(model.candles[totalBars - 1]);
      return;
    }

    // Same symbol/timeframe: preserve the trader's custom zoom & historical pan!
    if (panorama && forecastSpace !== prevMeta.forecastSpace) {
      setView((prev) => {
        const isFullView = prev.start <= 0 && prev.end >= prevMeta.totalBars - 1;
        return isFullView ? initialView() : prev;
      });
    } else if (delta > 0 && prevMeta.totalBars > 0) {
      setView((prev) => {
        const trackingLive = prev.end >= prevMeta.totalBars - 2;
        if (!trackingLive) return prev;
        return { start: prev.start + delta, end: prev.end + delta };
      });
    }
  }, [model.symbol, model.timeframe, compact, panorama, totalBars, forecastSpace, initialView, stopInertia]);

  // Keep HUD live OHLC readout synced on live polls when cursor is idle (without touching zoom/pan)
  useEffect(() => {
    if (mouse) return;
    const latest = (chartType === "heikin" ? model.haCandles : model.candles)[totalBars - 1];
    if (latest) setHudCandle(latest);
  }, [model.candles, model.haCandles, chartType, totalBars, mouse]);

  const zoomBy = useCallback(
    (factor: number, anchor = 0.5) => {
      stopInertia();
      setView((prev) => {
        const previousSpan = prev.end - prev.start;
        const span = Math.max(16, Math.min(totalBars + rightPadMax, previousSpan * factor));
        if (panorama && span >= totalBars) return initialView();
        const start = Math.max(-4, Math.min(totalBars + rightPadMax - span, prev.start + (previousSpan - span) * anchor));
        return { start, end: start + span };
      });
    },
    [totalBars, rightPadMax, panorama, initialView, stopInertia]
  );

  const fitChannel = useCallback(() => {
    const ch = model.channel;
    if (!ch) return;
    stopInertia();
    const start = Math.max(-0.5, ch.startIdx - 8);
    const end = totalBars + Math.max(7, channelExtendBars + 3);
    setView({ start, end });
  }, [model.channel, totalBars, channelExtendBars, stopInertia]);

  useEffect(() => {
    if (panorama || channelExtendBars <= 4) return;
    setView((prev) => {
      // Only widen right padding when user is near the live edge — never yank a historical view!
      if (prev.end < totalBars - 12) return prev;
      const targetEnd = totalBars + channelExtendBars + 2;
      if (prev.end >= targetEnd) return prev;
      return { start: prev.start, end: targetEnd };
    });
  }, [channelExtendBars, totalBars, panorama]);

  const focusCandleIndex = useCallback(
    (idx: number) => {
      setView((prev) => {
        const span = Math.max(36, prev.end - prev.start);
        let ns = Math.max(-2, idx - span * 0.55);
        let ne = ns + span;
        if (ne > totalBars + rightPadMax) {
          ne = totalBars + rightPadMax;
          ns = Math.max(-2, ne - span);
        }
        return { start: ns, end: ne };
      });
    },
    [totalBars, rightPadMax]
  );

  const resetView = useCallback(() => {
    stopInertia();
    setView(initialView());
    setMouse(null);
  }, [initialView, stopInertia]);

  useImperativeHandle(
    ref,
    () => ({
      getCanvas: () => canvasRef.current,
      snapshot: () => {
        const base = canvasRef.current;
        if (!base) return null;
        const out = document.createElement("canvas");
        out.width = base.width;
        out.height = base.height;
        const ctx = out.getContext("2d");
        ctx?.drawImage(base, 0, 0);
        if (liveCanvasRef.current?.width) ctx?.drawImage(liveCanvasRef.current, 0, 0, out.width, out.height);
        return out;
      },
      focusCandleIndex,
      fitChannel,
      resetView,
      zoomBy,
    }),
    [focusCandleIndex, fitChannel, resetView, zoomBy]
  );

  const paintLiveRef = useRef<() => void>(() => {});
  const draw = useCallback(() => {
    const wrap = wrapRef.current;
    const canvas = canvasRef.current;
    if (!wrap || !canvas || !model.candles.length) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const rect = wrap.getBoundingClientRect();
    const W = Math.max(180, rect.width);
    const H = Math.max(115, rect.height);
    const dpr = window.devicePixelRatio || 1;
    if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) {
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const light = theme === "light";
    // Calm Contrast: candles, prices and axis labels are bright; ground, grid and frames recede.
    const pal = {
      bg: light ? "#FFFFFF" : "#060913",
      grid: light ? "rgba(12,18,32,0.06)" : "rgba(170,200,255,0.05)",
      axisText: light ? "#4E5A74" : "#B8C2D4",
      axisBorder: light ? "rgba(12,18,32,0.1)" : "rgba(170,200,255,0.08)",
      bull: light ? "#1A7049" : "#22DDA0",
      bear: light ? "#B3372F" : "#FF5C6E",
      accent: light ? "#2D54B8" : "#7DAAFF",
      amber: light ? "#8C5404" : "#FBBF24",
      purple: light ? "#703CB4" : "#C084FC",
      teal: light ? "#086C84" : "#22D3EE",
      crosshair: light ? "rgba(12,18,32,0.4)" : "rgba(244,248,255,0.45)",
      pillBg: light ? "rgba(255,255,255,0.95)" : "rgba(4,6,12,0.92)",
      pillBorder: light ? "rgba(12,18,32,0.14)" : "rgba(170,200,255,0.14)",
      labelBg: light ? "#0C1220" : "#F4F8FF",
      labelText: light ? "#FFFFFF" : "#04060C",
      lineStroke: light ? "#0C1220" : "#F4F8FF",
    };

    const decimals = model.decimals;
    const activeSeries = chartType === "heikin" ? model.haCandles : model.candles;
    const isLineOrArea = chartType === "line" || chartType === "area" || chartType === "baseline";

    const isNarrow = W < 560;
    const padTop = W < 491 ? 14 : 38;
    const padBottom = 30;
    const padLeft = isNarrow ? 6 : 12;
    const samplePrice = activeSeries[activeSeries.length - 1]?.close ?? 100;
    const axisFont = isNarrow
      ? canvasFont(500)
      : canvasFont(500);
    const badgeFont = isNarrow
      ? canvasFont(600)
      : canvasFont(600);
    ctx.font = badgeFont;
    const sampleW = ctx.measureText(formatPrice(samplePrice, decimals)).width;
    const padRight = isNarrow
      ? Math.max(66, Math.ceil(sampleW + 16))
      : Math.max(84, Math.ceil(sampleW + 26));
    const plotW = W - padLeft - padRight;
    const plotH = H - padTop - padBottom;

    ctx.fillStyle = pal.bg;
    ctx.fillRect(0, 0, W, H);
    if (!light) paintNightSky(ctx, W, H);

    const maxSeriesIdx = Math.max(0, activeSeries.length - 1);
    const rawSpan = Math.max(12, view.end - view.start);
    const viewOutOfBounds = view.start > maxSeriesIdx || view.end < 0;
    const effStart = viewOutOfBounds ? Math.max(0, activeSeries.length - Math.min(82, Math.round(rawSpan))) : view.start;
    const effEnd = viewOutOfBounds ? activeSeries.length + 6 : view.end;
    const startIdx = Math.max(0, Math.min(maxSeriesIdx, Math.floor(effStart)));
    const endIdx = Math.max(startIdx, Math.min(maxSeriesIdx, Math.ceil(effEnd)));
    const visibleSpan = Math.max(12, effEnd - effStart);

    let minP = Infinity;
    let maxP = -Infinity;
    for (let i = startIdx; i <= endIdx; i++) {
      const bar = activeSeries[i];
      if (!bar) continue;
      if (Number.isFinite(bar.low)) minP = Math.min(minP, bar.low);
      if (Number.isFinite(bar.high)) maxP = Math.max(maxP, bar.high);
    }
    const liveNow = liveRef.current;
    const live = liveNow && liveNow.symbol === model.symbol && liveNow.tf === model.timeframe ? liveNow.data : null;
    if (live && effEnd > maxSeriesIdx) {
      for (const bar of live.bars) {
        minP = Math.min(minP, bar.low);
        maxP = Math.max(maxP, bar.high);
      }
    }
    if (!Number.isFinite(minP) || !Number.isFinite(maxP)) {
      const fallbackClose = activeSeries[maxSeriesIdx]?.close ?? 100;
      minP = fallbackClose * 0.99;
      maxP = fallbackClose * 1.01;
    }
    const candleSpan = Math.max(1e-6, maxP - minP);
    if (layers.timemachine && model.timeMachine && effEnd >= activeSeries.length - 2) {
      if (model.timeMachine.p05 > minP - candleSpan * 2.5) minP = Math.min(minP, model.timeMachine.p05);
      if (model.timeMachine.p95 < maxP + candleSpan * 2.5) maxP = Math.max(maxP, model.timeMachine.p95);
    }
    if (layers.profile_gex && model.gex) {
      // Only expand Y-axis for nearby GEX walls (prevents extreme distant walls from flattening candles)
      if (model.gex.putWall >= minP - candleSpan * 1.5 && model.gex.putWall <= maxP + candleSpan * 1.5) {
        minP = Math.min(minP, model.gex.putWall);
      }
      if (model.gex.callWall >= minP - candleSpan * 1.5 && model.gex.callWall <= maxP + candleSpan * 1.5) {
        maxP = Math.max(maxP, model.gex.callWall);
      }
    }
    if (layers.harmonic && model.harmonic?.status === "FORMING" && effEnd >= activeSeries.length - 4) {
      const projD = model.harmonic.points[4]?.p;
      if (typeof projD === "number" && Number.isFinite(projD)) {
        if (projD >= minP - candleSpan * 1.2 && projD <= maxP + candleSpan * 1.2) {
          minP = Math.min(minP, projD);
          maxP = Math.max(maxP, projD);
        }
      }
    }
    const pricePad = (maxP - minP) * 0.1 || Math.max(1e-6, Math.abs(maxP) * 0.001);
    minP -= pricePad * 2;
    maxP += pricePad;
    priceBoundsRef.current = { minP, maxP, padTop, plotH, padRight };

    const xOf = (idx: number) => padLeft + ((idx - effStart) / visibleSpan) * plotW;
    const yOf = (p: number) => padTop + (1 - (p - minP) / (maxP - minP)) * plotH;
    const barW = Math.max(1, Math.min(18, (plotW / visibleSpan) * 0.72));

    // Keep label anchors on the correct price. Suppress lower priority labels
    // if they would collide, including at narrower split-screen widths.
    const occupied: {left:number; right:number; y:number}[] = [];
    const drawMattePill = (c: CanvasRenderingContext2D, x: number, y: number, text: string,
      color: string, bg: string, border: string): boolean => {
      if (y < padTop || y+20 > padTop+plotH || x < padLeft-5 || x > padLeft+plotW) return false;
      c.save();
      c.font = canvasFont(500);
      const width = c.measureText(text).width+16;
      c.restore();
      if (width > plotW) return false;
      for (const dx of [0, 14, -14, 28, -28]) {
        const left = Math.max(padLeft, Math.min(padLeft+plotW-width, x+dx));
        const right = left+width;
        if (occupied.some(r => Math.abs(r.y-y)<23 && left<r.right+3 && right>r.left-3)) continue;
        let overlaps = false;
        const first = Math.max(startIdx, Math.floor(effStart + (left-padLeft-barW/2)*visibleSpan/plotW));
        for (let i=first; i<=endIdx && xOf(i)<=right+barW/2; i++) {
          if (xOf(i)<left-barW/2) continue;
          const bar = activeSeries[i];
          if (yOf(isLineOrArea ? bar.close : bar.high)<y+21 && yOf(isLineOrArea ? bar.close : bar.low)>y-1) {
            overlaps = true;
            break;
          }
        }
        if (overlaps) continue;
        occupied.push({left,right,y});
        paintLabel(c,left,y,text,color,bg,border);
        return true;
      }
      return false;
    };

    const anchorY = (idx: number, rawPrice: number, role: "exact" | "pivot" = "exact") => {
      const c = activeSeries[Math.min(activeSeries.length - 1, Math.max(0, Math.round(idx)))];
      if (!c) return yOf(rawPrice);
      if (isLineOrArea && role === "pivot") return yOf(c.close);
      if (chartType === "heikin" && role === "pivot") {
        return rawPrice > c.close ? yOf(c.high) : yOf(c.low);
      }
      return yOf(rawPrice);
    };

    ctx.save();
    ctx.beginPath();
    ctx.rect(padLeft, padTop, plotW, plotH);
    ctx.clip();

    // Subtle Hairline Grid
    ctx.strokeStyle = pal.grid;
    ctx.lineWidth = 1;
    const ySteps = Math.max(3, Math.min(10, Math.floor(plotH / 65)));
    for (let s = 0; s <= ySteps; s++) {
      const y = padTop + (plotH / ySteps) * s;
      ctx.beginPath();
      ctx.moveTo(padLeft, y);
      ctx.lineTo(padLeft + plotW, y);
      ctx.stroke();
    }
    const maxXLabels = isNarrow
      ? Math.max(3, Math.floor(plotW / 88))
      : Math.max(4, Math.floor(plotW / 112));
    const xStep = Math.max(5, Math.ceil(visibleSpan / maxXLabels));
    for (let i = Math.ceil(startIdx / xStep) * xStep; i <= endIdx; i += xStep) {
      const x = xOf(i);
      ctx.beginPath();
      ctx.moveTo(x, padTop);
      ctx.lineTo(x, padTop + plotH);
      ctx.stroke();
    }

    // ─── LAYER: CONFLUENCE HEATMAP ───
    if (layers.confluence && model.confluenceZones.length) {
      for (const cz of model.confluenceZones) {
        const yTop = yOf(cz.price_high);
        const yBot = yOf(cz.price_low);
        const h = Math.max(10, yBot - yTop);
        const rgb = cz.bias === "bull" ? "44, 168, 114" : cz.bias === "bear" ? "217, 75, 87" : "214, 154, 58";
        const g = ctx.createLinearGradient(padLeft, 0, padLeft + plotW, 0);
        g.addColorStop(0, `rgba(${rgb}, 0.02)`);
        g.addColorStop(0.65, `rgba(${rgb}, 0.075)`);
        g.addColorStop(1, `rgba(${rgb}, 0.13)`);
        ctx.fillStyle = g;
        ctx.fillRect(padLeft, yTop, plotW, h);
        ctx.strokeStyle = `rgba(${rgb}, 0.30)`;
        ctx.lineWidth = 0.8;
        ctx.setLineDash([2, 4]);
        ctx.strokeRect(padLeft, yTop, plotW, h);
        ctx.setLineDash([]);
        drawMattePill(
          ctx,
          padLeft + plotW - 196,
          yTop + 2,
          lang === "tr" ? `${cz.layer_count} gösterge burada kesişiyor` : `${cz.layer_count} indicators overlap here`,
          cz.bias === "bull" ? pal.bull : cz.bias === "bear" ? pal.bear : pal.amber,
          pal.pillBg,
          pal.pillBorder
        );
      }
    }

    // ─── LAYER: MARKET PROFILE & GEX ───
    if (layers.profile_gex && model.profile) {
      const prof = model.profile;
      const maxBarW = Math.min(62, plotW * 0.1);
      for (let b = 0; b < prof.bins.length; b++) {
        const pLo = prof.minP + b * prof.binSize;
        const pHi = pLo + prof.binSize;
        const y1 = yOf(pHi);
        const y2 = yOf(pLo);
        const w = (prof.bins[b] / prof.maxVol) * maxBarW;
        const pMid = (pLo + pHi) * 0.5;
        const inVA = pMid >= prof.val && pMid <= prof.vah;
        ctx.fillStyle = inVA
          ? light
            ? "rgba(0, 113, 227, 0.14)"
            : "rgba(116, 155, 255, 0.24)"
          : light
          ? "rgba(0, 0, 0, 0.05)"
          : "rgba(116, 155, 255, 0.09)";
        roundRect(ctx, padLeft + plotW - w, y1 + 1, w, Math.max(1.5, y2 - y1 - 2), 2);
        ctx.fill();
      }
      const drawProfRail = (price: number, label: string, color: string, dash: number[] = [3, 4]) => {
        const y = yOf(price);
        ctx.save();
        ctx.strokeStyle = color;
        ctx.lineWidth = price === prof.poc ? 1.15 : 0.85;
        ctx.setLineDash(dash);
        ctx.beginPath();
        ctx.moveTo(padLeft + plotW * 0.58, y);
        ctx.lineTo(padLeft + plotW, y);
        ctx.stroke();
        ctx.setLineDash([]);
        drawMattePill(ctx, padLeft + plotW - 108, y - 10, label, color, pal.pillBg, pal.pillBorder);
        ctx.restore();
      };
      drawProfRail(prof.poc, lang === "tr" ? "En çok işlem" : "Most traded", pal.accent, []);
      drawProfRail(prof.vah, "VAH", pal.axisText);
      drawProfRail(prof.val, "VAL", pal.axisText);
      if (model.gex) {
        drawProfRail(model.gex.callWall, "GEX C", pal.bull, [5, 4]);
        drawProfRail(model.gex.gammaFlip, "γ FLIP", pal.amber, [2, 3]);
        drawProfRail(model.gex.putWall, "GEX P", pal.bear, [5, 4]);
      }
    }

    // ─── LAYER: TREND CHANNEL (MATTE-NEON TECHNOLOGICAL CORRIDOR) ───
    channelHandleRef.current = null;
    channelJumpRef.current = null;
    if (layers.channel && model.channel) {
      const ch = model.channel;
      const x1 = xOf(ch.startIdx);
      const x2 = xOf(ch.endIdx);
      const m1 = ch.intercept;
      const m2 = ch.intercept + ch.slope * (ch.endIdx - ch.startIdx);
      const yU1 = yOf(m1 + ch.dev);
      const yU2 = yOf(m2 + ch.dev);
      const yM1 = yOf(m1);
      const yM2 = yOf(m2);
      const yL1 = yOf(m1 - ch.dev);
      const yL2 = yOf(m2 - ch.dev);

      const chColor = light ? "#2563EB" : "#5AC8FA";
      const chRgb = light ? "37, 99, 235" : "90, 200, 250";

      ctx.save();
      // 1) Energy corridor gradient fill (stronger at rails, translucent center)
      const gTop = Math.min(yU1, yU2);
      const gBot = Math.max(yL1, yL2);
      if (Number.isFinite(gTop) && Number.isFinite(gBot) && Number.isFinite(x1) && Number.isFinite(x2)) {
        const grad = ctx.createLinearGradient(0, gTop, 0, Math.max(gTop + 1, gBot));
        grad.addColorStop(0, `rgba(${chRgb}, ${light ? 0.09 : 0.12})`);
        grad.addColorStop(0.5, `rgba(${chRgb}, ${light ? 0.02 : 0.025})`);
        grad.addColorStop(1, `rgba(${chRgb}, ${light ? 0.09 : 0.12})`);
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.moveTo(x1, yU1);
        ctx.lineTo(x2, yU2);
        ctx.lineTo(x2, yL2);
        ctx.lineTo(x1, yL1);
        ctx.closePath();
        ctx.fill();
      }

      // 2) Inner ±0.5σ micro-rails
      ctx.strokeStyle = `rgba(${chRgb}, ${light ? 0.16 : 0.18})`;
      ctx.lineWidth = 0.75;
      ctx.setLineDash([2, 5]);
      ctx.beginPath();
      ctx.moveTo(x1, (yU1 + yM1) / 2);
      ctx.lineTo(x2, (yU2 + yM2) / 2);
      ctx.moveTo(x1, (yL1 + yM1) / 2);
      ctx.lineTo(x2, (yL2 + yM2) / 2);
      ctx.stroke();

      // 3) Luminous median regression spine
      ctx.strokeStyle = `rgba(${chRgb}, ${light ? 0.48 : 0.56})`;
      ctx.lineWidth = 1.05;
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(x1, yM1);
      ctx.lineTo(x2, yM2);
      ctx.stroke();
      ctx.setLineDash([]);

      // 4) Crisp outer neon-matte rails with subtle restrained glow
      if (!light) {
        ctx.shadowColor = `rgba(${chRgb}, 0.48)`;
        ctx.shadowBlur = 5;
      }
      ctx.strokeStyle = `rgba(${chRgb}, ${light ? 0.72 : 0.82})`;
      ctx.lineWidth = 1.35;
      ctx.beginPath();
      ctx.moveTo(x1, yU1);
      ctx.lineTo(x2, yU2);
      ctx.moveTo(x1, yL1);
      ctx.lineTo(x2, yL2);
      ctx.stroke();
      ctx.shadowBlur = 0;

      // 4b) Configurable forward rail projection past the last candle (+4B / +16B / +32B)
      const projBars = Math.max(4, channelExtendBars);
      const xP = xOf(ch.endIdx + projBars);
      const mP = m2 + ch.slope * projBars;
      const yUP = yOf(mP + ch.dev);
      const yMP = yOf(mP);
      const yLP = yOf(mP - ch.dev);
      ctx.strokeStyle = `rgba(${chRgb}, ${light ? 0.44 : 0.52})`;
      ctx.lineWidth = 1.1;
      ctx.setLineDash([3, 4]);
      ctx.beginPath();
      ctx.moveTo(x2, yU2);
      ctx.lineTo(xP, yUP);
      ctx.moveTo(x2, yL2);
      ctx.lineTo(xP, yLP);
      ctx.stroke();
      // Subtle forward median projection ray
      ctx.strokeStyle = `rgba(${chRgb}, ${light ? 0.24 : 0.30})`;
      ctx.lineWidth = 0.85;
      ctx.setLineDash([2, 5]);
      ctx.beginPath();
      ctx.moveTo(x2, yM2);
      ctx.lineTo(xP, yMP);
      ctx.stroke();
      ctx.setLineDash([]);
      if (projBars > 4 && xP <= padLeft + plotW + 4) {
        drawTechNode(ctx, xP, yUP, chColor, chRgb, false, light);
        drawTechNode(ctx, xP, yLP, chColor, chRgb, false, light);
      }

      // 5) Confirmed pivot touch nodes along both rails + terminal anchor nodes
      const uTouchList = ch.upperTouches ?? [];
      const lTouchList = ch.lowerTouches ?? [];
      if (uTouchList.length || lTouchList.length) {
        for (const ti of uTouchList) {
          const yRail = yOf(m1 + ch.dev + ch.slope * (ti - ch.startIdx));
          drawTechNode(ctx, xOf(ti), yRail, chColor, chRgb, ti === uTouchList[0], light);
        }
        for (const ti of lTouchList) {
          const yRail = yOf(m1 - ch.dev + ch.slope * (ti - ch.startIdx));
          drawTechNode(ctx, xOf(ti), yRail, chColor, chRgb, ti === lTouchList[0], light);
        }
      } else {
        drawTechNode(ctx, x1, yU1, chColor, chRgb, false, light);
        drawTechNode(ctx, x2, yU2, chColor, chRgb, false, light);
        drawTechNode(ctx, x1, yL1, chColor, chRgb, false, light);
        drawTechNode(ctx, x2, yL2, chColor, chRgb, false, light);
      }

      // 5b) Interactive left-origin cursor handle (drag horizontally to extend/shorten channel with full V2 math!)
      const spanBars = ch.span ?? ch.endIdx - ch.startIdx + 1;
      if (onChangeChannelSpan && !compact && !panorama) {
        const isDragHover = hoverChannelCtrl === "drag" || channelDragRef.current.active;
        if (x1 >= padLeft - 2 && x1 <= padLeft + plotW - 14) {
          const gripY = Math.max(padTop + 22, Math.min(padTop + plotH - 22, yM1));
          // Vertical origin bracket line spanning upper..lower rail
          ctx.save();
          ctx.strokeStyle = `rgba(${chRgb}, ${isDragHover || ch.isManual ? 0.65 : 0.30})`;
          ctx.lineWidth = isDragHover ? 1.4 : 1.0;
          ctx.setLineDash(isDragHover || ch.isManual ? [] : [3, 4]);
          ctx.beginPath();
          ctx.moveTo(x1, Math.max(padTop, yU1));
          ctx.lineTo(x1, Math.min(padTop + plotH, yL1));
          ctx.stroke();
          ctx.setLineDash([]);

          // Matte pill grip with horizontal resize arrows (⇔)
          const gw = 26;
          const gh = 18;
          ctx.fillStyle = isDragHover
            ? chColor
            : light
            ? "rgba(255,255,255,0.96)"
            : "rgba(17,26,42,0.96)";
          if (!light && isDragHover) {
            ctx.shadowColor = `rgba(${chRgb}, 0.6)`;
            ctx.shadowBlur = 8;
          }
          roundRect(ctx, x1 - gw / 2, gripY - gh / 2, gw, gh, 9);
          ctx.fill();
          ctx.shadowBlur = 0;
          ctx.strokeStyle = `rgba(${chRgb}, ${isDragHover || ch.isManual ? 0.95 : 0.62})`;
          ctx.lineWidth = isDragHover ? 1.35 : 1.0;
          ctx.stroke();

          ctx.fillStyle = isDragHover ? (light ? "#FFFFFF" : "#04060C") : chColor;
          ctx.font = canvasFont(700);
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          ctx.fillText("⇔", x1, gripY + 0.5);
          ctx.restore();

          channelHandleRef.current = { x: x1, y: gripY, r: 16 };
          if (isDragHover) {
            const dI18n = AETHER_I18N[lang];
            const tip = `${spanBars}B · ${ch.isManual ? dI18n.channelManual : dI18n.channelAuto}`;
            paintLabel(
              ctx,
              Math.max(padLeft + 6, Math.min(padLeft + plotW - 110, x1 - 36)),
              Math.max(padTop + 4, gripY - 30),
              tip,
              chColor,
              pal.pillBg,
              `rgba(${chRgb}, 0.55)`
            );
          }
        } else if (x1 < padLeft - 2) {
          // Channel starts further left off-screen -> dock clickable fit pill cleanly (top-left on mobile to clear touch hint, bottom-left on desktop)
          const pillY = W < 640 ? padTop + 8 : Math.max(padTop + 22, padTop + plotH - 25);
          const jumpTxt = `← ${spanBars}B`;
          ctx.save();
          ctx.font = canvasFont(600);
          const jw = ctx.measureText(jumpTxt).width + 14;
          const jx = padLeft + 8;
          const isJumpHover = hoverChannelCtrl === "jump";
          ctx.fillStyle = isJumpHover ? `rgba(${chRgb}, 0.22)` : pal.pillBg;
          roundRect(ctx, jx, pillY, jw, 19, 6);
          ctx.fill();
          ctx.strokeStyle = `rgba(${chRgb}, ${isJumpHover ? 0.85 : 0.42})`;
          ctx.lineWidth = isJumpHover ? 1.15 : 0.85;
          ctx.stroke();
          ctx.fillStyle = chColor;
          ctx.fillText(jumpTxt, jx + 7, pillY + 12.8);
          ctx.restore();
          channelJumpRef.current = { x: jx, y: pillY, w: jw, h: 19 };
          occupied.push({ left: jx, right: jx + jw, y: pillY });
        }
      }

      // 6) Compact channel slope + R² + span + touch + position telemetry pill
      const chDeltaPct = m1 ? ((m2 - m1) / Math.abs(m1)) * 100 : 0;
      const touchPart =
        uTouchList.length || lTouchList.length ? ` · ${uTouchList.length}↑/${lTouchList.length}↓` : "";
      const posPart = ch.positionPct != null ? ` · ${Math.round(ch.positionPct)}%` : "";
      const modePrefix = ch.isManual ? "MAN · " : "";
      const chTag = `${modePrefix}CH ${chDeltaPct >= 0 ? "+" : ""}${chDeltaPct.toFixed(2)}% · R² ${ch.r2.toFixed(2)} · ${spanBars}B${touchPart}${posPart}`;
      const pillPositions: [number, number][] = [
        [x1 + (x2 - x1) * 0.45, yU1 + (yU2 - yU1) * 0.45 - 24],
        [x1 + (x2 - x1) * 0.25, yU1 + (yU2 - yU1) * 0.25 - 24],
        [Math.max(padLeft + 8, Math.min(x2 - 220, padLeft + plotW - 240)), Math.max(padTop + 6, yU2 - 26)],
        [x1 + (x2 - x1) * 0.65, yU1 + (yU2 - yU1) * 0.65 - 26],
      ];
      for (const [px, py] of pillPositions) {
        const clampedX = Math.max(padLeft + 8, Math.min(padLeft + plotW - 210, px));
        const clampedY = Math.max(padTop + 4, Math.min(padTop + plotH - 22, py));
        if (drawMattePill(ctx, clampedX, clampedY, chTag, chColor, pal.pillBg, `rgba(${chRgb}, 0.35)`)) {
          break;
        }
      }
      ctx.restore();
    }

    // ─── LAYER: SMC ORDER BLOCKS & FVG (SATIN MATTE + LUMINOUS ORIGIN BAR) ───
    if (layers.smc_ob) {
      for (const fvg of model.fvgs) {
        const x1 = xOf(fvg.startIdx);
        const x2 = xOf(Math.min(activeSeries.length + 2, fvg.endIdx));
        if (x2 < padLeft || x1 > padLeft + plotW) continue;
        const y1 = yOf(Math.max(fvg.top, fvg.bottom));
        const y2 = yOf(Math.min(fvg.top, fvg.bottom));
        const h = Math.max(4, y2 - y1);
        const w = Math.max(12, x2 - x1);
        const rgb = fvg.type === "bull" ? "90, 200, 250" : "192, 132, 252";
        ctx.fillStyle = `rgba(${rgb}, ${isLineOrArea ? 0.05 : 0.08})`;
        ctx.fillRect(x1, y1, w, h);
        ctx.strokeStyle = `rgba(${rgb}, 0.30)`;
        ctx.lineWidth = 0.8;
        ctx.setLineDash([3, 3]);
        ctx.strokeRect(x1, y1, w, h);
        // 50% FVG equilibrium hairline
        if (h >= 8) {
          ctx.strokeStyle = `rgba(${rgb}, 0.22)`;
          ctx.setLineDash([2, 4]);
          ctx.beginPath();
          ctx.moveTo(x1, y1 + h / 2);
          ctx.lineTo(x1 + w, y1 + h / 2);
          ctx.stroke();
        }
        ctx.setLineDash([]);
      }
      for (const ob of model.orderBlocks) {
        const x1 = xOf(ob.startIdx);
        const x2 = xOf(activeSeries.length + 1);
        if (x2 < padLeft || x1 > padLeft + plotW) continue;
        const y1 = yOf(ob.top);
        const y2 = yOf(ob.bottom);
        const h = Math.max(8, y2 - y1);
        const rgb = ob.type === "bull" ? "214, 154, 58" : "217, 108, 92";
        if (isLineOrArea) {
          const g = ctx.createLinearGradient(x1, 0, x2, 0);
          g.addColorStop(0, `rgba(${rgb}, 0.16)`);
          g.addColorStop(1, `rgba(${rgb}, 0.02)`);
          ctx.fillStyle = g;
          ctx.fillRect(x1, y1, x2 - x1, Math.max(6, y2 - y1));
          ctx.strokeStyle = `rgba(${rgb}, 0.55)`;
          ctx.lineWidth = 1.1;
          ctx.beginPath();
          ctx.moveTo(x1, (y1 + y2) / 2);
          ctx.lineTo(x2, (y1 + y2) / 2);
          ctx.stroke();
        } else {
          const g = ctx.createLinearGradient(x1, 0, x2, 0);
          g.addColorStop(0, `rgba(${rgb}, ${chartType === "hollow" ? 0.13 : 0.16})`);
          g.addColorStop(1, `rgba(${rgb}, 0.03)`);
          ctx.fillStyle = g;
          roundRect(ctx, x1, y1, x2 - x1, h, 3);
          ctx.fill();
          ctx.strokeStyle = `rgba(${rgb}, 0.34)`;
          ctx.lineWidth = 0.85;
          ctx.stroke();
          ctx.save();
          if (!light) {
            ctx.shadowColor = `rgba(${rgb}, 0.55)`;
            ctx.shadowBlur = 4;
          }
          ctx.fillStyle = `rgba(${rgb}, 0.90)`;
          ctx.fillRect(x1, y1, 2.5, h);
          ctx.restore();
        }
        const obLabel =
          lang === "tr"
            ? `${ob.type === "bear" ? "Satıcı" : "Alıcı"} bölgesi`
            : `${ob.type === "bear" ? "Seller" : "Buyer"} zone`;
        // Keep OB label visible even after the origin candle pans off the left edge
        if (x2 > padLeft + 48) {
          const pillX = Math.max(padLeft + 8, x1 + 7);
          drawMattePill(ctx, pillX, y1 + 3, obLabel, pal.amber, pal.pillBg, `rgba(${rgb}, 0.32)`);
        }
      }
    }

    // ─── LAYER: S/R & FAKEOUT ───
    if (layers.sr_fakeout) {
      for (const z of model.srZones) {
        const yTop = yOf(z.price + z.band);
        const yBot = yOf(z.price - z.band);
        const yMid = yOf(z.price);
        const rgb =
          z.type === "resistance" ? "217, 75, 87" : z.type === "support" ? "44, 168, 114" : "142, 142, 147";
        ctx.fillStyle = `rgba(${rgb}, 0.045)`;
        ctx.fillRect(padLeft, yTop, plotW, Math.max(3, yBot - yTop));
        ctx.strokeStyle = `rgba(${rgb}, 0.36)`;
        ctx.lineWidth = 0.9;
        ctx.setLineDash([5, 5]);
        ctx.beginPath();
        ctx.moveTo(padLeft, yMid);
        ctx.lineTo(padLeft + plotW, yMid);
        ctx.stroke();
        ctx.setLineDash([]);
        const sideLetter = z.type === "support" ? (lang === "tr" ? "Destek" : "Support") : lang === "tr" ? "Direnç" : "Resistance";
        const tag = z.fakeoutTag
          ? `${sideLetter} · ${z.fakeoutTag}`
          : sideLetter;
        drawMattePill(
          ctx,
          padLeft + 10,
          yMid - 9,
          tag,
          z.type === "resistance" ? pal.bear : z.type === "support" ? pal.bull : pal.axisText,
          pal.pillBg,
          pal.pillBorder
        );
      }
    }

    // ─── LAYER: HISTORICAL MACRO S/R (UNTESTED LEVELS OUTSIDE RECENT 240B RANGE) ───
    if (layers.hist_sr && model.historicalSr.length) {
      const histRgb = light ? "164, 106, 10" : "229, 181, 103";
      const histCol = light ? "#A46A0A" : "#E5B567";
      for (const z of model.historicalSr) {
        const yTop = yOf(z.price + z.band);
        const yBot = yOf(z.price - z.band);
        const yMid = yOf(z.price);
        if (yMid < padTop - 24 || yMid > padTop + plotH + 24) continue;
        const origX = z.originIdx != null ? xOf(z.originIdx) : padLeft;
        // Causal guard: never draw a future macro pivot stub when panned before its origin bar
        if (origX > padLeft + plotW) continue;
        const lineStart = Math.max(padLeft, Math.min(padLeft + plotW - 30, origX));

        // Soft macro band fill
        ctx.fillStyle = `rgba(${histRgb}, ${light ? 0.055 : 0.06})`;
        ctx.fillRect(lineStart, yTop, padLeft + plotW - lineStart, Math.max(4, yBot - yTop));

        // Institutional long dash-dot macro rail
        ctx.strokeStyle = `rgba(${histRgb}, ${light ? 0.62 : 0.72})`;
        ctx.lineWidth = 1.15;
        ctx.setLineDash([8, 4, 2, 4]);
        ctx.beginPath();
        ctx.moveTo(lineStart, yMid);
        ctx.lineTo(padLeft + plotW, yMid);
        ctx.stroke();
        ctx.setLineDash([]);

        // Origin structural node if the historical swing bar is visible in viewport
        if (z.originIdx != null && origX >= padLeft && origX <= padLeft + plotW) {
          drawTechNode(ctx, origX, yMid, histCol, histRgb, false, light);
        }

        const tag = z.type === "resistance" ? (lang === "tr" ? "Eski direnç" : "Older resistance") : lang === "tr" ? "Eski destek" : "Older support";
        const pillPlaced = drawMattePill(
          ctx,
          padLeft + plotW - 110,
          yMid - 9,
          tag,
          histCol,
          pal.pillBg,
          `rgba(${histRgb}, 0.42)`
        );
        if (!pillPlaced) {
          drawMattePill(ctx, padLeft + 10, yMid - 9, tag, histCol, pal.pillBg, `rgba(${histRgb}, 0.42)`);
        }
      }
    }

    // ─── LAYER: FIBONACCI (GOLDEN POCKET + PRECISION RAILS) ───
    if (layers.fibo && model.fibo) {
      const rawFibX1 = xOf(model.fibo.startIdx);
      const rawFibX2 = xOf(activeSeries.length + 1);
      const x1 = Math.max(padLeft, rawFibX1);
      const x2 = Math.min(padLeft + plotW, rawFibX2);
      if (rawFibX1 < padLeft + plotW && rawFibX2 > padLeft && x2 > x1) {
        const fibRgb = light ? "37, 99, 235" : "90, 200, 250";
        const fibColor = light ? "#2563EB" : "#5AC8FA";

        // Golden pocket (0.500 - 0.618) soft luminous band
        const lv50 = model.fibo.levels.find((l) => Math.abs(l.ratio - 0.5) < 0.01);
        const lv618 = model.fibo.levels.find((l) => Math.abs(l.ratio - 0.618) < 0.01);
        if (lv50 && lv618) {
          const gpTop = Math.min(yOf(lv50.price), yOf(lv618.price));
          const gpH = Math.abs(yOf(lv50.price) - yOf(lv618.price));
          const gpGrad = ctx.createLinearGradient(x1, 0, x2, 0);
          gpGrad.addColorStop(0, `rgba(${fibRgb}, ${light ? 0.09 : 0.11})`);
          gpGrad.addColorStop(1, `rgba(${fibRgb}, 0.02)`);
          ctx.fillStyle = gpGrad;
          ctx.fillRect(x1, gpTop, Math.max(10, x2 - x1), Math.max(2, gpH));
        }

        const placedFibYs: number[] = [];
        for (const lv of model.fibo.levels) {
          const y = yOf(lv.price);
          if (y < padTop - 8 || y > padTop + plotH + 8) continue;
          const isGold = Math.abs(lv.ratio - 0.618) < 0.01 || Math.abs(lv.ratio - 0.5) < 0.01;
          ctx.save();
          if (isGold && !light) {
            ctx.shadowColor = `rgba(${fibRgb}, 0.45)`;
            ctx.shadowBlur = 4;
          }
          ctx.strokeStyle = isGold
            ? `rgba(${fibRgb}, ${light ? 0.68 : 0.78})`
            : light
            ? "rgba(0,0,0,0.14)"
            : "rgba(255,255,255,0.16)";
          ctx.lineWidth = isGold ? 1.2 : 0.8;
          ctx.setLineDash(isGold ? [] : [3, 4]);
          ctx.beginPath();
          ctx.moveTo(x1, y);
          ctx.lineTo(x2, y);
          ctx.stroke();
          ctx.setLineDash([]);
          ctx.restore();
          const collides = placedFibYs.some((py) => Math.abs(py - y) < (isGold ? 15 : 13));
          if (!collides || isGold) {
            placedFibYs.push(y);
            const lblX = Math.min(x1 + 6, padLeft + plotW - 140);
            if (isGold) {
              drawMattePill(
                ctx,
                lblX,
                y - 9,
                `Fib ${lv.ratio} · ${formatPrice(lv.price, decimals)}`,
                fibColor,
                pal.pillBg,
                `rgba(${fibRgb}, 0.32)`
              );
            } else {
              drawMattePill(ctx, lblX, y - 9, `Fib ${lv.ratio}  ${formatPrice(lv.price, decimals)}`, pal.axisText, pal.pillBg, pal.pillBorder);
            }
          }
        }
      }
    }

    // ─── LAYER: TIME MACHINE v3 DUAL-CONE (%5–%95 OUTER + %25–%75 CORE + MEDIAN) ───
    if (layers.timemachine && model.timeMachine && effEnd >= activeSeries.length - 1) {
      const lastI = activeSeries.length - 1;
      const x0 = xOf(lastI);
      const tm = model.timeMachine;
      const tmRgb = light ? "62,138,160" : "34,211,238";
      const tmFarRgb = light ? "112,60,180" : "168,85,247";
      // Always anchor fallback cone to real market close (even when rendering Heikin Ashi)
      const lastClose = model.candles[lastI]?.close ?? activeSeries[lastI]?.close ?? tm.p50;
      const steps: number[][] =
        tm.bands && tm.bands.length >= 2
          ? tm.bands
          : Array.from({ length: 7 }, (_, j) => {
              const frac = j / 6;
              const rootF = Math.sqrt(frac);
              const mid = lastClose + (tm.p50 - lastClose) * frac;
              return [
                mid + (tm.p05 - tm.p50) * rootF,
                mid + (tm.p25 - tm.p50) * rootF,
                mid,
                mid + (tm.p75 - tm.p50) * rootF,
                mid + (tm.p95 - tm.p50) * rootF,
              ];
            });
      const coneBars = Math.max(6, Math.min(12, Math.max(1, steps.length - 1)));
      const xEnd = xOf(lastI + coneBars);

      if (steps.length >= 2) {
        const nSteps = steps.length - 1;
        const xAt = (idx: number) => x0 + (idx / Math.max(1, nSteps)) * (xEnd - x0);

        // 1) Outer 90% wing (p5 -> p95)
        const gOuter = ctx.createLinearGradient(x0, 0, xEnd, 0);
        gOuter.addColorStop(0, `rgba(${tmRgb}, 0.2)`);
        gOuter.addColorStop(1, `rgba(${tmFarRgb}, 0.12)`);
        ctx.fillStyle = gOuter;
        ctx.beginPath();
        for (let j = 0; j <= nSteps; j++) {
          const px = xAt(j);
          const py = yOf(steps[j][4]);
          if (j === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        for (let j = nSteps; j >= 0; j--) {
          ctx.lineTo(xAt(j), yOf(steps[j][0]));
        }
        ctx.closePath();
        ctx.fill();

        // 2) Inner 50% core (p25 -> p75)
        const gInner = ctx.createLinearGradient(x0, 0, xEnd, 0);
        gInner.addColorStop(0, `rgba(${tmRgb}, 0.38)`);
        gInner.addColorStop(1, `rgba(${tmFarRgb}, 0.2)`);
        ctx.fillStyle = gInner;
        ctx.beginPath();
        for (let j = 0; j <= nSteps; j++) {
          const px = xAt(j);
          const py = yOf(steps[j][3]);
          if (j === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        for (let j = nSteps; j >= 0; j--) {
          ctx.lineTo(xAt(j), yOf(steps[j][1]));
        }
        ctx.closePath();
        ctx.fill();

        // 3) Outer boundary rails: üst sınır yeşil, alt sınır kırmızı (ana sayfadaki sahneyle aynı)
        ctx.lineWidth = 1.4;
        ctx.setLineDash([4, 4]);
        for (const [band, color] of [[4, pal.bull], [0, pal.bear]] as const) {
          ctx.strokeStyle = color;
          ctx.beginPath();
          for (let j = 0; j <= nSteps; j++) {
            if (j === 0) ctx.moveTo(xAt(j), yOf(steps[j][band]));
            else ctx.lineTo(xAt(j), yOf(steps[j][band]));
          }
          ctx.stroke();
        }

        // 4) Median curve (p50)
        ctx.strokeStyle = `rgba(${tmRgb}, 0.78)`;
        ctx.lineWidth = 1.1;
        ctx.setLineDash([2, 3]);
        ctx.beginPath();
        for (let j = 0; j <= nSteps; j++) {
          const px = xAt(j);
          const py = yOf(steps[j][2]);
          if (j === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.stroke();
        ctx.setLineDash([]);
      }

      const regText = lang === "tr" ? "Olası aralık" : "Possible range";
      drawMattePill(
        ctx,
        Math.min(x0 + 6, padLeft + plotW - 134),
        Math.max(padTop + 6, yOf(tm.p95) - 20),
        regText,
        pal.teal,
        pal.pillBg,
        pal.pillBorder
      );
    }

    // Minimalist Satin Volume Floor
    let maxVol = 1;
    for (let i = startIdx; i <= endIdx; i++) maxVol = Math.max(maxVol, activeSeries[i].volume || 1);
    const volH = plotH * 0.11;
    for (let i = startIdx; i <= endIdx; i++) {
      const c = activeSeries[i];
      const h = ((c.volume || 1) / maxVol) * volH;
      ctx.fillStyle = c.close >= c.open ? "rgba(34,221,160,0.28)" : "rgba(255,92,110,0.28)";
      roundRect(ctx, xOf(i) - barW * 0.38, padTop + plotH - h, barW * 0.76, h, 1.5);
      ctx.fill();
    }

    // EMA 20 / 50 / VWAP
    if (layers.signals_ema) {
      const drawLine = (arr: number[], color: string, lw: number, dash: number[] = []) => {
        ctx.save();
        ctx.strokeStyle = color;
        ctx.lineWidth = lw;
        ctx.setLineDash(dash);
        ctx.beginPath();
        for (let i = startIdx; i <= endIdx; i++) {
          const x = xOf(i);
          const y = yOf(arr[i]);
          if (i === startIdx) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
        ctx.restore();
      };
      drawLine(model.ema20, pal.accent, 1.35);
      drawLine(model.ema50, pal.amber, 1.25);
      drawLine(model.vwap, pal.axisText, 1, [4, 4]);
    }

    // ─── MAIN PRICE SERIES (7 ADAPTIVE CHART TYPES, APPLE SATIN FINISH) ───
    const candleCoords: Record<number, { x: number; y: number; topY: number; botY: number }> = {};

    if (chartType === "area" || chartType === "line") {
      if (chartType === "area") {
        const g = ctx.createLinearGradient(0, padTop, 0, padTop + plotH);
        g.addColorStop(0, light ? "rgba(0,113,227,0.18)" : "rgba(72,133,255,0.38)");
        g.addColorStop(0.75, light ? "rgba(0,113,227,0.02)" : "rgba(72,133,255,0.04)");
        g.addColorStop(1, "transparent");
        ctx.fillStyle = g;
        ctx.beginPath();
        for (let i = startIdx; i <= endIdx; i++) {
          const x = xOf(i);
          const y = yOf(activeSeries[i].close);
          if (i === startIdx) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.lineTo(xOf(endIdx), padTop + plotH);
        ctx.lineTo(xOf(startIdx), padTop + plotH);
        ctx.closePath();
        ctx.fill();
      }
      ctx.save();
      ctx.strokeStyle = pal.lineStroke;
      ctx.lineWidth = 1.9;
      ctx.lineJoin = "round";
      ctx.beginPath();
      for (let i = startIdx; i <= endIdx; i++) {
        const x = xOf(i);
        const y = yOf(activeSeries[i].close);
        candleCoords[i] = { x, y, topY: y, botY: y };
        if (i === startIdx) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.restore();
    } else if (chartType === "baseline") {
      const midIdx = Math.min(activeSeries.length - 1, Math.max(0, Math.round((startIdx + endIdx) / 2)));
      let visMin = Infinity;
      let visMax = -Infinity;
      for (let i = startIdx; i <= endIdx; i++) {
        const cl = activeSeries[i]?.close;
        if (Number.isFinite(cl)) {
          if (cl < visMin) visMin = cl;
          if (cl > visMax) visMax = cl;
        }
      }
      const rawVwap = model.vwap[midIdx];
      const vwapInRange = Number.isFinite(rawVwap) && rawVwap >= visMin && rawVwap <= visMax;
      const basePrice = vwapInRange ? rawVwap : activeSeries[startIdx]?.close ?? activeSeries[midIdx].close;
      const baseY = Math.max(padTop + 1, Math.min(padTop + plotH - 1, yOf(basePrice)));
      ctx.save();
      ctx.strokeStyle = pal.axisBorder;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(padLeft, baseY);
      ctx.lineTo(padLeft + plotW, baseY);
      ctx.stroke();
      ctx.restore();
      const baseLbl = vwapInRange ? "VWAP" : lang === "tr" ? "REF" : "BASE";
      drawMattePill(
        ctx,
        padLeft + plotW - 116,
        Math.max(padTop + 4, Math.min(padTop + plotH - 20, baseY - 9)),
        `${baseLbl} ${formatPrice(basePrice, decimals)}`,
        pal.axisText,
        pal.pillBg,
        pal.pillBorder
      );

      const drawHalf = (clipTop: number, clipH: number, col: string, fillRgba: string) => {
        ctx.save();
        ctx.beginPath();
        ctx.rect(padLeft, clipTop, plotW, clipH);
        ctx.clip();
        ctx.fillStyle = fillRgba;
        ctx.beginPath();
        ctx.moveTo(xOf(startIdx), baseY);
        for (let i = startIdx; i <= endIdx; i++) {
          const x = xOf(i);
          const y = yOf(activeSeries[i].close);
          candleCoords[i] = { x, y, topY: y, botY: y };
          ctx.lineTo(x, y);
        }
        ctx.lineTo(xOf(endIdx), baseY);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = col;
        ctx.lineWidth = 1.8;
        ctx.beginPath();
        for (let i = startIdx; i <= endIdx; i++) {
          const x = xOf(i);
          const y = yOf(activeSeries[i].close);
          if (i === startIdx) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
        ctx.restore();
      };
      drawHalf(padTop, Math.max(0, baseY - padTop), pal.bull, "rgba(44,168,114,0.13)");
      drawHalf(baseY, Math.max(0, padTop + plotH - baseY), pal.bear, "rgba(217,75,87,0.13)");
    } else {
      for (let i = startIdx; i <= endIdx; i++) {
        const c = activeSeries[i];
        const x = xOf(i);
        candleCoords[i] = { x, y: (yOf(c.open) + yOf(c.close)) / 2, topY: yOf(c.high), botY: yOf(c.low) };
        // Hâlâ açık olan son mumu canlı katman çizer
        if (live?.replacesLast && i === activeSeries.length - 1) continue;

        paintCandle(ctx, chartType, c, x, barW, yOf, pal, light, i === endIdx);
      }
    }

    // ─── LAYER: SMC STRUCTURE (BOS / CHoCH) ───
    if (layers.smc_struct) {
      for (const st of model.structures) {
        const x1 = xOf(st.fromIdx);
        const x2 = xOf(st.toIdx);
        if (x2 < padLeft || x1 > padLeft + plotW) continue;
        const y = yOf(st.price);
        ctx.save();
        ctx.strokeStyle = pal.amber;
        ctx.lineWidth = 1.15;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(x1, y);
        ctx.lineTo(x2, y);
        ctx.stroke();
        ctx.setLineDash([]);
        // Crisp terminal ticks at break endpoints
        ctx.beginPath();
        ctx.moveTo(x1, y - 3.5);
        ctx.lineTo(x1, y + 3.5);
        ctx.moveTo(x2, y - 3.5);
        ctx.lineTo(x2, y + 3.5);
        ctx.stroke();
        const visMidX = (Math.max(padLeft, x1) + Math.min(padLeft + plotW, x2)) / 2 - 20;
        drawMattePill(ctx, visMidX, y - 19, st.kind, pal.amber, pal.pillBg, pal.pillBorder);
        ctx.restore();
      }
    }

    // ─── LAYER: HARMONIC X-A-B-C-D (MATTE-NEON GEOMETRIC HOLOGRAM) ───
    if (layers.harmonic && model.harmonic?.points?.length >= 5) {
      const h = model.harmonic;
      const isForming = String(h.status ?? "").toUpperCase() === "FORMING" || Boolean(h.points[4]?.projected);
      const pts = h.points.map((pt, idx) => {
        const isProjectedPt = Boolean(pt.projected) || (idx === 4 && isForming);
        return {
          tag: pt.tag,
          x: xOf(pt.i),
          // Never snap projected future PRZ point D onto a historical close/HA candle!
          y: isProjectedPt ? yOf(pt.p) : anchorY(pt.i, pt.p, "pivot"),
          projected: isProjectedPt,
        };
      });
      const hColor = light ? "#6D4AFF" : "#C084FC";
      const hRgb = light ? "109, 74, 255" : "192, 132, 252";
      const dColor = light ? "#1E8E5A" : "#34D399";
      const dRgb = light ? "30, 142, 90" : "52, 211, 153";

      ctx.save();
      // 1) Dual-wing gradient fills (X-A-B realized + B-C-D realized or lighter projected)
      const drawWing = (
        p0: { x: number; y: number },
        p1: { x: number; y: number },
        p2: { x: number; y: number },
        rgb: string,
        alphaScale = 1
      ) => {
        const g = ctx.createLinearGradient(p1.x, p1.y, (p0.x + p2.x) / 2, (p0.y + p2.y) / 2);
        g.addColorStop(0, `rgba(${rgb}, ${(light ? 0.14 : 0.2) * alphaScale})`);
        g.addColorStop(1, `rgba(${rgb}, ${(light ? 0.025 : 0.035) * alphaScale})`);
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.moveTo(p0.x, p0.y);
        ctx.lineTo(p1.x, p1.y);
        ctx.lineTo(p2.x, p2.y);
        ctx.closePath();
        ctx.fill();
      };
      drawWing(pts[0], pts[1], pts[2], hRgb, 1);
      drawWing(pts[2], pts[3], pts[4], hRgb, isForming ? 0.6 : 1);

      // 2) ATR-proportional PRZ (Potential Reversal Zone) horizontal band extending from point D (clamped inside plot)
      const pD = pts[4];
      const pDPrice = h.points[4]?.p ?? 0;
      const atrBandPx =
        model.atr > 0 && pDPrice > 0
          ? Math.abs(yOf(pDPrice + model.atr * 0.35) - yOf(pDPrice - model.atr * 0.35))
          : plotH * 0.045;
      const przH = Math.max(10, Math.min(32, atrBandPx));
      const przStart = Math.max(padLeft, Math.min(padLeft + plotW, pD.x));
      const przW = Math.max(0, Math.min(96, padLeft + plotW - przStart));
      if (przW > 2) {
        const przGrad = ctx.createLinearGradient(przStart, 0, przStart + przW, 0);
        przGrad.addColorStop(0, `rgba(${dRgb}, ${light ? 0.16 : 0.20})`);
        przGrad.addColorStop(1, `rgba(${dRgb}, 0.01)`);
        ctx.fillStyle = przGrad;
        ctx.fillRect(przStart, pD.y - przH / 2, przW, przH);
        ctx.strokeStyle = `rgba(${dRgb}, 0.45)`;
        ctx.lineWidth = 0.85;
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo(przStart, pD.y);
        ctx.lineTo(przStart + przW, pD.y);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // 3) Luminous geometric spine: X -> A -> B -> C solid; C -> D dashed if FORMING (projected target)
      if (!light) {
        ctx.shadowColor = `rgba(${hRgb}, 0.55)`;
        ctx.shadowBlur = 6;
      }
      ctx.strokeStyle = hColor;
      ctx.lineWidth = 1.65;
      ctx.lineJoin = "round";
      ctx.beginPath();
      const solidEnd = isForming ? 3 : 4;
      for (let idx = 0; idx <= solidEnd; idx++) {
        if (idx === 0) ctx.moveTo(pts[idx].x, pts[idx].y);
        else ctx.lineTo(pts[idx].x, pts[idx].y);
      }
      ctx.stroke();
      if (isForming) {
        ctx.setLineDash([5, 4]);
        ctx.strokeStyle = dColor;
        ctx.beginPath();
        ctx.moveTo(pts[3].x, pts[3].y);
        ctx.lineTo(pts[4].x, pts[4].y);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      ctx.shadowBlur = 0;

      // 4) Dashed Fibonacci ratio chords with crisp matte micro-capsules
      ctx.setLineDash([3, 4]);
      ctx.strokeStyle = `rgba(${hRgb}, ${light ? 0.45 : 0.52})`;
      ctx.lineWidth = 0.95;
      for (const r of h.ratios ?? []) {
        const p1 = pts[r.a];
        const p2 = pts[r.b];
        if (!p1 || !p2) continue;
        ctx.beginPath();
        ctx.moveTo(p1.x, p1.y);
        ctx.lineTo(p2.x, p2.y);
        ctx.stroke();
      }
      ctx.setLineDash([]);
      for (const r of h.ratios ?? []) {
        const p1 = pts[r.a];
        const p2 = pts[r.b];
        if (!p1 || !p2) continue;
        const mx = (p1.x + p2.x) / 2;
        const my = (p1.y + p2.y) / 2;
        drawMattePill(
          ctx,
          mx - 18,
          my - 9,
          r.txt,
          hColor,
          pal.pillBg,
          `rgba(${hRgb}, 0.30)`
        );
      }

      // 5) Concentric technological HUD vertex nodes (X, A, B, C, D)
      pts.forEach((p, idx) => {
        const isD = idx === 4;
        drawTechNode(ctx, p.x, p.y, isD ? dColor : hColor, isD ? dRgb : hRgb, isD, light);
        if (!isD) {
          drawMattePill(
            ctx,
            p.x - 10,
            p.y + (idx % 2 === 1 ? -25 : 9),
            p.tag,
            hColor,
            pal.pillBg,
            `rgba(${hRgb}, 0.34)`
          );
          return;
        }
        // Always ensure point D PRZ target pill renders cleanly even near the right edge
        const fullTag = isForming
          ? lang === "tr"
            ? "Olası dönüş yeri"
            : "Possible turning point"
          : "D";
        const dCandidates: [number, number, string][] = [
          [p.x - 28, p.y + 9, fullTag],
          [p.x - 28, p.y - 25, fullTag],
          [p.x - 76, p.y + 9, fullTag],
          [p.x - 76, p.y - 25, fullTag],
          [p.x - 24, p.y + 9, "D"],
          [p.x - 24, p.y - 25, "D"],
        ];
        for (const [dx, dy, txt] of dCandidates) {
          const clampedDx = Math.max(padLeft + 4, Math.min(padLeft + plotW - 92, dx));
          if (drawMattePill(ctx, clampedDx, dy, txt, dColor, pal.pillBg, `rgba(${dRgb}, 0.42)`)) {
            break;
          }
        }
      });

      // 6) Localized pattern name + confidence badge anchored cleanly near B vertex
      const pB = pts[2];
      const hTitle = lang === "tr" ? h.name_tr || h.name : h.name;
      const hConf = lang === "tr" ? `%${h.confidence}` : `${h.confidence}%`;
      drawMattePill(
        ctx,
        Math.max(padLeft + 8, Math.min(pB.x - 42, padLeft + plotW - 140)),
        Math.max(padTop + 6, Math.min(pts[1].y, pts[3].y) - 24),
        `${hTitle} · ${hConf}`,
        hColor,
        pal.pillBg,
        `rgba(${hRgb}, 0.38)`
      );
      ctx.restore();
    }

    // ATR scenario levels are references, not logged trades.
    if (layers.signals_ema && model.signal && model.signal.entryIdx <= endIdx) {
      const sg = model.signal;
      const x1 = Math.max(padLeft + 4, Math.min(xOf(sg.entryIdx), padLeft + plotW - 122));
      const x2 = padLeft + plotW;
      const drawRail = (y: number, txt: string, col: string) => {
        if (y < padTop - 4 || y > padTop + plotH + 4) return;
        ctx.strokeStyle = col;
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        ctx.moveTo(x1, y);
        ctx.lineTo(x2, y);
        ctx.stroke();
        drawMattePill(
          ctx,
          Math.min(x1 + 6, padLeft + plotW - 122),
          y - 9,
          txt,
          col,
          pal.pillBg,
          pal.pillBorder
        );
      };
      drawRail(yOf(sg.tp2), `TP2 ${formatPrice(sg.tp2, decimals)}`, pal.bull);
      drawRail(yOf(sg.tp1), `TP1 ${formatPrice(sg.tp1, decimals)}`, pal.bull);
      drawRail(yOf(sg.entry), `${sg.model} · ${lang === "tr" ? "Örnek" : "Ref"}`, pal.accent);
      drawRail(yOf(sg.sl), `SL ${formatPrice(sg.sl, decimals)}`, pal.bear);
    }

    // ─── LAYER: NEWS-TO-CANDLE BEACONS (REFINED APPLE MATTE) ───
    const nextHitboxes: MarkerScreenCoord[] = [];
    if (layers.news_pins) {
      const focused = hoveredNewsId || selectedNewsId;
      const markers = focused
        ? [...model.matchedNews].sort((a,b) => Number(b.id===focused) - Number(a.id===focused))
        : model.matchedNews;
      for (const n of markers) {
        const cIdx = n.candle_index;
        if (cIdx === null || cIdx < startIdx - 1 || cIdx > endIdx + 1) continue;
        const coord = candleCoords[cIdx];
        if (!coord) continue;
        const isFocus = hoveredNewsId === n.id || selectedNewsId === n.id;
        const pinColor =
          n.status === "permanent"
            ? pal.amber
            : n.status === "pending"
            ? pal.accent
            : n.move_pct >= 0
            ? pal.bull
            : pal.bear;
        const dir = n.direction === "up" ? -1 : 1;
        const anchor = isLineOrArea ? coord.y : dir < 0 ? coord.topY : coord.botY;
        const pinY = [22,42,62,82].map(offset => anchor + dir*offset).find(y =>
          y > padTop+10 && y < padTop+plotH-10 &&
          !occupied.some(r => Math.abs(r.y+8-y)<21 && coord.x>r.left-12 && coord.x<r.right+12)
        ) ?? (isFocus ? Math.min(padTop+plotH-11,Math.max(padTop+11,anchor+dir*22)) : null);
        if (pinY === null) continue;
        occupied.push({left:coord.x-9,right:coord.x+9,y:pinY-8});

        if (isFocus) {
          ctx.fillStyle = light ? "rgba(0,113,227,0.06)" : "rgba(255,255,255,0.05)";
          ctx.fillRect(coord.x - Math.max(9, barW * 0.85), padTop, Math.max(18, barW * 1.7), plotH);
        }

        ctx.strokeStyle = isFocus ? pal.accent : pal.axisBorder;
        ctx.lineWidth = isFocus ? 1.4 : 1;
        ctx.beginPath();
        ctx.moveTo(coord.x, isLineOrArea ? coord.y : n.direction === "up" ? coord.topY - 3 : coord.botY + 3);
        ctx.lineTo(coord.x, pinY + (n.direction === "up" ? 9 : -9));
        ctx.stroke();

        ctx.save();
        ctx.fillStyle = pal.pillBg;
        ctx.strokeStyle = isFocus ? pal.accent : pinColor;
        ctx.lineWidth = isFocus ? 1.8 : 1.3;
        ctx.beginPath();
        ctx.arc(coord.x, pinY, isFocus ? 10.5 : 8.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = pinColor;
        ctx.translate(coord.x, pinY);
        ctx.beginPath();
        if (n.status === "permanent") {
          for (let j=0; j<10; j++) {
            const angle = Math.PI*j/5-Math.PI/2;
            const radius = j%2 ? 2.5 : 5.5;
            ctx.lineTo(Math.cos(angle)*radius, Math.sin(angle)*radius);
          }
        } else {
          ctx.moveTo(1.5,-5.5);
          ctx.lineTo(-4,1);
          ctx.lineTo(-.5,1);
          ctx.lineTo(-1.5,5.5);
          ctx.lineTo(4,-1);
          ctx.lineTo(.5,-1);
        }
        ctx.fill();
        ctx.restore();

        if (isFocus || !isNarrow) drawMattePill(
          ctx,
          coord.x + 13,
          pinY - 8.5,
          `${n.move_pct >= 0 ? "+" : "−"}${formatPercent(n.move_pct, lang === "tr")}`,
          pinColor,
          pal.pillBg,
          pal.pillBorder
        );
        nextHitboxes.push({ id: n.id, candleIdx: cIdx, x: coord.x, y: pinY, r: 15 });
      }
    }
    hitboxesRef.current = nextHitboxes;
    if (onMarkersLayout) onMarkersLayout(nextHitboxes, rect);

    // Last price hairline + live institutional price beacon
    const lastBar = model.candles[model.candles.length - 1];
    const tagPrice = live ? liveNow!.shown.close : lastBar.close;
    const lastY = Math.max(padTop, Math.min(padTop + plotH, yOf(tagPrice)));
    const closeY = yOf(lastBar.close);
    const lastX = xOf(activeSeries.length - 1);
    const rising = tagPrice >= lastBar.open;
    const lastCol = rising ? pal.bull : pal.bear;
    const lastRgb = rising ? "34,221,160" : "255,92,110";
    if (!live) {
      ctx.strokeStyle = lastCol;
      ctx.lineWidth = 0.85;
      ctx.setLineDash([2, 4]);
      ctx.beginPath();
      ctx.moveTo(padLeft, lastY);
      ctx.lineTo(padLeft + plotW, lastY);
      ctx.stroke();
      ctx.setLineDash([]);
    }

    if (!live && model.isLive && lastX >= padLeft && lastX <= padLeft + plotW) {
      ctx.save();
      ctx.beginPath();
      const halo = ctx.createRadialGradient(lastX, closeY, 0, lastX, closeY, 22);
      halo.addColorStop(0, `rgba(${lastRgb}, ${light ? 0.3 : 0.6})`);
      halo.addColorStop(1, `rgba(${lastRgb}, 0)`);
      ctx.arc(lastX, closeY, 22, 0, Math.PI * 2);
      ctx.fillStyle = halo;
      ctx.fill();
      ctx.beginPath();
      ctx.arc(lastX, closeY, 3, 0, Math.PI * 2);
      ctx.fillStyle = lastCol;
      ctx.fill();
      ctx.restore();
    }

    // Synced Split-Screen Crosshair (only draw when timestamp actually falls within visible series!)
    if (!mouse && syncedTimestamp) {
      let bestI = -1;
      let bestD = Infinity;
      for (let i = startIdx; i <= endIdx; i++) {
        const d = Math.abs(activeSeries[i].timestamp - syncedTimestamp);
        if (d < bestD) {
          bestD = d;
          bestI = i;
        }
      }
      const maxSyncDeltaMs = (TF_MINUTES[model.timeframe] ?? 60) * 60_000 * 1.5;
      if (bestI >= 0 && bestD <= maxSyncDeltaMs) {
        const sx = xOf(bestI);
        ctx.save();
        ctx.strokeStyle = pal.accent;
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(sx, padTop);
        ctx.lineTo(sx, padTop + plotH);
        ctx.stroke();
        ctx.restore();
      }
    }

    ctx.restore();

    // Axes
    ctx.strokeStyle = pal.axisBorder;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padLeft + plotW, padTop);
    ctx.lineTo(padLeft + plotW, padTop + plotH);
    ctx.moveTo(padLeft, padTop + plotH);
    ctx.lineTo(padLeft + plotW, padTop + plotH);
    ctx.stroke();

    ctx.fillStyle = pal.axisText;
    ctx.font = axisFont;
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    for (let s = 0; s <= ySteps; s++) {
      const y = padTop + (plotH / ySteps) * s;
      if (Math.abs(y-lastY) < 17 || (mouse && Math.abs(y-mouse.y) < 17)) continue;
      const p = maxP - ((maxP - minP) / ySteps) * s;
      ctx.fillText(formatPrice(p, decimals), padLeft + plotW + (isNarrow ? 6 : 8), y + 3.5);
    }
    ctx.save();
    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    let lastLabelRight = -Infinity;
    for (let i = Math.ceil(startIdx / xStep) * xStep; i <= endIdx; i += xStep) {
      if (!activeSeries[i]) continue;
      const lx = xOf(i);
      const label = formatTimestamp(activeSeries[i].timestamp, model.timeframe);
      const lw = ctx.measureText(label).width;
      const leftEdge = lx - lw / 2;
      const rightEdge = lx + lw / 2;
      if (leftEdge < padLeft + 2 || rightEdge > padLeft + plotW - 2) continue;
      if (leftEdge < lastLabelRight + 10) continue;
      ctx.fillText(label, lx, padTop + plotH + 18);
      lastLabelRight = rightEdge;
    }
    ctx.restore();

    // Live Price Capsule on Y-Axis (centered text so 5-digit prices never clip)
    const pillX = padLeft + plotW + 3;
    const pillW = padRight - 6;
    geometryRef.current = {
      W, H, dpr, padLeft, padTop, plotW, plotH, pillX, pillW, barW, count: activeSeries.length, decimals, font: badgeFont, light,
      xOf, yOf, pal, mouseY: mouse?.y ?? null,
      prevClose: activeSeries[activeSeries.length - (live?.replacesLast ? 2 : 1)]?.close ?? lastBar.close,
    };
    paintLiveRef.current();
    if (!live) {
      ctx.fillStyle = lastCol;
      roundRect(ctx, pillX, lastY - 12, pillW, 24, 12);
      ctx.fill();
      ctx.save();
      ctx.fillStyle = light ? "#FFFFFF" : "#04060C";
      ctx.font = badgeFont;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(formatPrice(tagPrice, decimals), pillX + pillW / 2, lastY + 0.5);
      ctx.restore();
    }

    // Crosshair
    if (
      mouse &&
      mouse.x >= padLeft &&
      mouse.x <= padLeft + plotW &&
      mouse.y >= padTop &&
      mouse.y <= padTop + plotH
    ) {
      const rawIdx = effStart + ((mouse.x - padLeft) / plotW) * visibleSpan;
      const snapIdx = Math.max(0, Math.min(activeSeries.length - 1, Math.round(rawIdx)));
      const snapX = xOf(snapIdx);
      const mousePrice = maxP - ((mouse.y - padTop) / plotH) * (maxP - minP);

      ctx.save();
      ctx.strokeStyle = alertMode ? pal.amber : pal.crosshair;
      ctx.lineWidth = alertMode ? 1.2 : 0.9;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(snapX, padTop);
      ctx.lineTo(snapX, padTop + plotH);
      ctx.moveTo(padLeft, mouse.y);
      ctx.lineTo(padLeft + plotW, mouse.y);
      ctx.stroke();
      ctx.restore();

      ctx.fillStyle = alertMode ? pal.amber : pal.labelBg;
      roundRect(ctx, pillX, mouse.y - 12, pillW, 24, 12);
      ctx.fill();
      ctx.save();
      ctx.fillStyle = alertMode ? (light ? "#FFFFFF" : "#04060C") : pal.labelText;
      ctx.font = badgeFont;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(formatPrice(mousePrice, decimals), pillX + pillW / 2, mouse.y + 0.5);
      const stamp = formatTimestamp(activeSeries[snapIdx].timestamp, model.timeframe);
      const width = ctx.measureText(stamp).width+18;
      const left = Math.max(padLeft, Math.min(padLeft+plotW-width, snapX-width/2));
      ctx.fillStyle = pal.labelBg;
      roundRect(ctx, left, H-27, width, 24, 12);
      ctx.fill();
      ctx.fillStyle = pal.labelText;
      ctx.fillText(stamp, left+width/2, H-15);
      ctx.restore();
    }
  }, [
    model,
    chartType,
    layers,
    lang,
    theme,
    view,
    mouse,
    alertMode,
    hoveredNewsId,
    selectedNewsId,
    syncedTimestamp,
    compact,
    panorama,
    channelExtendBars,
    onChangeChannelSpan,
    hoverChannelCtrl,
    onMarkersLayout,
  ]);

  useEffect(() => {
    draw();
  }, [draw]);

  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    canvasRef.current?.animate?.([{opacity: .78}, {opacity: 1}], {duration: 180, easing: "ease-out"});
  }, [layers, chartType, model.symbol, model.timeframe]);

  const lastTouchAtRef = useRef<number>(0);
  const latestDraw = useRef(draw);
  latestDraw.current = draw;

  paintLiveRef.current = () => {
    const canvas = liveCanvasRef.current;
    const g = geometryRef.current;
    if (!canvas || !g) return;
    const now = liveRef.current;
    if (!now || now.symbol !== model.symbol || now.tf !== model.timeframe) return paintLiveLayer(canvas, g, chartType, null, 0);
    const { data, shown } = now;
    let bars = [...data.bars.slice(0, -1), shown];
    if (chartType === "heikin") bars = toHeikin(bars, model.haCandles[totalBars - (data.replacesLast ? 2 : 1)]);
    paintLiveLayer(canvas, g, chartType, { ...data, bars }, shown.close);
  };

  // Canlı mum: fiyat gelince yalnız üst katman çizilir. Ana grafik ancak fiyat ekranın dışına taşarsa ya da
  // yeni mum açılırsa yeniden hesaplanır. Fiyat değişmiyorsa hiçbir şey çalışmaz.
  useEffect(() => {
    const { symbol, timeframe } = model;
    const last = model.candles[model.candles.length - 1];
    const tfMs = TF_MINUTES[timeframe] * 60_000;
    const instant = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    const settled = Math.pow(10, -model.decimals) / 2;
    let raf = 0;
    let before = 0;
    let fullDrawAt = 0;
    let hudTimer: ReturnType<typeof setTimeout> | null = null;

    const frame = (at: number) => {
      raf = 0;
      const now = liveRef.current;
      const g = geometryRef.current;
      if (!now || !g) return;
      const target = now.data.bars[now.data.bars.length - 1];
      const step = instant || !before ? (instant ? 1 : 0.15) : 1 - Math.exp(-(at - before) / LIVE_EASE_MS);
      before = at;
      let moving = false;
      for (const key of ["open", "high", "low", "close"] as const) {
        const gap = target[key] - now.shown[key];
        if (Math.abs(gap) <= settled) now.shown[key] = target[key];
        else {
          now.shown[key] += gap * step;
          moving = true;
        }
      }
      const outside = g.yOf(target.high) < g.padTop + 4 || g.yOf(target.low) > g.padTop + g.plotH - 4;
      const inView = g.xOf(totalBars) < g.padLeft + g.plotW + g.barW;
      if (outside && inView && at - fullDrawAt > 250) {
        fullDrawAt = at;
        latestDraw.current();
      } else paintLiveRef.current();
      if (moving) raf = requestAnimationFrame(frame);
      else before = 0;
    };

    const onPrice = () => {
      // İlk fiyat gelene dek sunucunun verdiği son dakika kullanılır; oluşan mum hemen görünür
      const tail = liveSeed?.[liveSeed.length - 1];
      const quote = getLiveQuote(symbol) ?? (tail?.through ? { price: tail.close, ts: tail.through } : null);
      const data = liveSeed && model.isLive && quote
        ? buildLiveBars(last, tfMs, liveSeed, getLiveMinutes(symbol), quote.price, quote.ts)
        : null;
      const prev = liveRef.current;
      if (!data) {
        liveRef.current = null;
        setLiveHud(null);
        if (prev) latestDraw.current();
        return;
      }
      const tip = data.bars[data.bars.length - 1];
      const same = prev && prev.symbol === symbol && prev.tf === timeframe;
      const sameBar = same && prev.shown.timestamp === tip.timestamp;
      const shown = sameBar ? prev.shown : { ...tip };
      const layoutChanged = !same || !sameBar || prev.data.replacesLast !== data.replacesLast || prev.data.bars.length !== data.bars.length;
      liveRef.current = { data, shown, symbol, tf: timeframe };
      if (layoutChanged) latestDraw.current();
      hudTimer ??= setTimeout(() => {
        hudTimer = null;
        const bars = liveRef.current?.data.bars;
        setLiveHud(bars ? { ...bars[bars.length - 1] } : null);
      }, LIVE_HUD_MS);
      if (!raf) raf = requestAnimationFrame(frame);
    };

    onPrice();
    const off = subscribeLivePrice(symbol, onPrice);
    return () => {
      off();
      if (raf) cancelAnimationFrame(raf);
      if (hudTimer) clearTimeout(hudTimer);
    };
  }, [model, liveSeed, totalBars]);

  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    let settleTimer: ReturnType<typeof setTimeout> | null = null;
    let rafId: number | null = null;
    const scheduleRedraw = (withSettle = false) => {
      if (rafId !== null) cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(() => {
        rafId = null;
        latestDraw.current();
      });
      if (withSettle) {
        if (settleTimer) clearTimeout(settleTimer);
        // iOS WKWebView completes safe-area & viewport relayout ~220-280ms after rotation
        settleTimer = setTimeout(() => {
          settleTimer = null;
          latestDraw.current();
        }, 280);
      }
    };
    const ro = new ResizeObserver(() => scheduleRedraw(false));
    ro.observe(wrap);
    const onResize = () => scheduleRedraw(true);
    window.addEventListener("resize", onResize);
    window.addEventListener("orientationchange", onResize);
    window.visualViewport?.addEventListener("resize", onResize);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", onResize);
      window.removeEventListener("orientationchange", onResize);
      window.visualViewport?.removeEventListener("resize", onResize);
      if (rafId !== null) cancelAnimationFrame(rafId);
      if (settleTimer) clearTimeout(settleTimer);
    };
  }, []);

  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    const onWheelNative = (e: WheelEvent) => {
      e.preventDefault();
      if (e.deltaY === 0) return;
      const rect = wrap.getBoundingClientRect();
      const left = rect.width < 560 ? 6 : 12;
      const width = Math.max(1, rect.width - left - priceBoundsRef.current.padRight);
      const anchor = Math.max(0, Math.min(1, (e.clientX - rect.left - left) / width));
      zoomBy(e.deltaY > 0 ? 1.12 : 0.89, anchor);
    };
    wrap.addEventListener("wheel", onWheelNative, { passive: false });
    return () => wrap.removeEventListener("wheel", onWheelNative);
  }, [zoomBy]);

  const handleMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
    const srcCap = (e.nativeEvent as MouseEvent & { sourceCapabilities?: { firesTouchEvents?: boolean } })
      .sourceCapabilities;
    if (srcCap?.firesTouchEvents || Date.now() - lastTouchAtRef.current < 350) return;
    const rect = wrapRef.current?.getBoundingClientRect();
    if (!rect) return;
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;

    if (alertMode && onPickAlertPrice) {
      const { minP, maxP, padTop, plotH, padRight } = priceBoundsRef.current;
      if (my < padTop || my > padTop+plotH || mx > rect.width-padRight) return;
      const picked = maxP - ((my - padTop) / Math.max(1, plotH)) * (maxP - minP);
      const curr = model.candles[model.candles.length - 1]?.close ?? picked;
      onPickAlertPrice(+picked.toFixed(model.decimals), curr);
      return;
    }

    // Check interactive Trend Channel origin grip (drag horizontally to adjust span without panning)
    const chHandle = channelHandleRef.current;
    if (chHandle && onChangeChannelSpan && Math.hypot(mx - chHandle.x, my - chHandle.y) <= chHandle.r) {
      channelDragRef.current = { active: true, lastSpan: model.channel?.span ?? -1 };
      setHoverChannelCtrl("drag");
      return;
    }

    // Check off-screen Trend Channel origin jump pill ("← 217B" -> fits full macro corridor)
    const chJump = channelJumpRef.current;
    if (
      chJump &&
      mx >= chJump.x &&
      mx <= chJump.x + chJump.w &&
      my >= chJump.y &&
      my <= chJump.y + chJump.h
    ) {
      fitChannel();
      return;
    }

    for (const hb of hitboxesRef.current) {
      if (Math.hypot(mx - hb.x, my - hb.y) <= hb.r) {
        const found = model.matchedNews.find((n) => n.id === hb.id);
        if (found && onSelectNewsCandle) onSelectNewsCandle(found);
        return;
      }
    }

    dragRef.current = { active: true, startX: e.clientX, vStart: view.start, vEnd: view.end };
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const srcCap = (e.nativeEvent as MouseEvent & { sourceCapabilities?: { firesTouchEvents?: boolean } })
      .sourceCapabilities;
    if (srcCap?.firesTouchEvents || Date.now() - lastTouchAtRef.current < 350) return;
    const rect = wrapRef.current?.getBoundingClientRect();
    if (!rect) return;
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    setMouse({ x: mx, y: my });

    const padLeft = rect.width < 560 ? 6 : 12;
    const plotW = Math.max(100, rect.width - priceBoundsRef.current.padRight - padLeft);

    if (channelDragRef.current.active && onChangeChannelSpan) {
      const curView = viewRef.current;
      const vSpan = Math.max(12, curView.end - curView.start);
      const rawIdx = curView.start + ((mx - padLeft) / plotW) * vSpan;
      const clampedStart = Math.max(0, Math.min(totalBars - 35, Math.round(rawIdx)));
      const newSpan = totalBars - clampedStart;
      if (newSpan !== channelDragRef.current.lastSpan) {
        channelDragRef.current.lastSpan = newSpan;
        onChangeChannelSpan(newSpan);
      }
      return;
    }

    if (dragRef.current.active) {
      const dx = e.clientX - dragRef.current.startX;
      const span = dragRef.current.vEnd - dragRef.current.vStart;
      const shift = -(dx / plotW) * span;
      let ns = dragRef.current.vStart + shift;
      let ne = dragRef.current.vEnd + shift;
      if (ns < -4) {
        ne -= ns + 4;
        ns = -4;
      }
      if (ne > totalBars + rightPadMax) {
        ns -= ne - (totalBars + rightPadMax);
        ne = totalBars + rightPadMax;
      }
      setView({ start: ns, end: ne });
      return;
    }

    // Hover state for interactive Trend Channel controls
    const chHandle = channelHandleRef.current;
    const chJump = channelJumpRef.current;
    let nextChHover: "drag" | "jump" | null = null;
    if (chHandle && onChangeChannelSpan && Math.hypot(mx - chHandle.x, my - chHandle.y) <= chHandle.r) {
      nextChHover = "drag";
    } else if (
      chJump &&
      mx >= chJump.x &&
      mx <= chJump.x + chJump.w &&
      my >= chJump.y &&
      my <= chJump.y + chJump.h
    ) {
      nextChHover = "jump";
    }
    if (nextChHover !== hoverChannelCtrl) setHoverChannelCtrl(nextChHover);

    const rawIdx = view.start + ((mx - padLeft) / plotW) * Math.max(12, view.end - view.start);
    const snapIdx = Math.max(0, Math.min(model.candles.length - 1, Math.round(rawIdx)));
    const c = (chartType === "heikin" ? model.haCandles : model.candles)[snapIdx];
    if (c) {
      setHudCandle(c);
      if (onInspectBar) onInspectBar(c);
      if (onCrosshairTime) onCrosshairTime(c.timestamp);
    }

    let over: string | null = null;
    for (const hb of hitboxesRef.current) {
      if (Math.hypot(mx - hb.x, my - hb.y) <= hb.r) {
        over = hb.id;
        break;
      }
    }
    if (onHoverNews && over !== hoveredNewsId) onHoverNews(over);
  };

  const handleDoubleClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const srcCap = (e.nativeEvent as MouseEvent & { sourceCapabilities?: { firesTouchEvents?: boolean } })
      .sourceCapabilities;
    if (srcCap?.firesTouchEvents || Date.now() - lastTouchAtRef.current < 350) return;
    const rect = wrapRef.current?.getBoundingClientRect();
    const chHandle = channelHandleRef.current;
    if (rect && chHandle && onChangeChannelSpan) {
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      if (Math.hypot(mx - chHandle.x, my - chHandle.y) <= chHandle.r) {
        onChangeChannelSpan(null);
        return;
      }
    }
    resetView();
  };

  /* =========================================================================
   * 60FPS MOBILE TOUCH ENGINE:
   * - 1-finger pan + iOS inertial momentum glide
   * - 2-finger focal-point pinch-to-zoom
   * - Long-press (240ms) tactile crosshair inspection with magnetic haptic ticks
   * - Double-tap instant view reset
   * ========================================================================= */
  const clampView = useCallback(
    (ns: number, ne: number): { start: number; end: number } => {
      const span = Math.max(16, Math.min(totalBars + rightPadMax, ne - ns));
      let s = ns;
      let e = ns + span;
      if (s < -4) {
        s = -4;
        e = s + span;
      }
      if (e > totalBars + rightPadMax) {
        e = totalBars + rightPadMax;
        s = Math.max(-4, e - span);
      }
      return { start: s, end: e };
    },
    [totalBars, rightPadMax]
  );

  const updateTouchCrosshair = useCallback(
    (mx: number, my: number, rect: DOMRect) => {
      setMouse({ x: mx, y: my });
      const padLeft = rect.width < 560 ? 6 : 12;
      const plotW = Math.max(80, rect.width - priceBoundsRef.current.padRight - padLeft);
      const curView = viewRef.current;
      const rawIdx = curView.start + ((mx - padLeft) / plotW) * Math.max(12, curView.end - curView.start);
      const snapIdx = Math.max(0, Math.min(model.candles.length - 1, Math.round(rawIdx)));
      const series = chartType === "heikin" ? model.haCandles : model.candles;
      const c = series[snapIdx];
      if (c) {
        setHudCandle(c);
        if (onInspectBar) onInspectBar(c);
        if (onCrosshairTime) onCrosshairTime(c.timestamp);
        if (snapIdx !== touchRef.current.lastSnapIdx) {
          touchRef.current.lastSnapIdx = snapIdx;
          hapticSelection().catch(() => {});
        }
      }
    },
    [chartType, model.candles, model.haCandles, onCrosshairTime, onInspectBar]
  );

  const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    const rect = wrapRef.current?.getBoundingClientRect();
    if (!rect) return;
    stopInertia();

    if (touchRef.current.longPressTimer) {
      clearTimeout(touchRef.current.longPressTimer);
      touchRef.current.longPressTimer = null;
    }

    if (e.touches.length === 2) {
      const t0 = e.touches[0];
      const t1 = e.touches[1];
      const dist = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
      const midX = (t0.clientX + t1.clientX) / 2 - rect.left;
      const padLeft = rect.width < 560 ? 6 : 12;
      const plotW = Math.max(80, rect.width - priceBoundsRef.current.padRight - padLeft);
      const ratio = Math.max(0.05, Math.min(0.95, (midX - padLeft) / plotW));

      touchRef.current.mode = "pinch";
      touchRef.current.pinchDist = Math.max(20, dist);
      touchRef.current.pinchAnchorRatio = ratio;
      touchRef.current.vStart = viewRef.current.start;
      touchRef.current.vEnd = viewRef.current.end;
      touchRef.current.moved = true;
      setTouchInspecting(false);
      setMouse(null);
      return;
    }

    if (e.touches.length === 1) {
      const t = e.touches[0];
      const mx = t.clientX - rect.left;
      const my = t.clientY - rect.top;

      // Alert price picker works with a single direct tap inside the plot area
      if (alertMode && onPickAlertPrice) {
        const { minP, maxP, padTop, plotH, padRight } = priceBoundsRef.current;
        if (my < padTop || my > padTop + plotH || mx > rect.width - padRight) return;
        const picked = maxP - ((my - padTop) / Math.max(1, plotH)) * (maxP - minP);
        const curr = model.candles[model.candles.length - 1]?.close ?? picked;
        lastTouchAtRef.current = Date.now();
        hapticImpact("medium").catch(() => {});
        onPickAlertPrice(+picked.toFixed(model.decimals), curr);
        return;
      }

      // Grab Trend Channel origin grip handle on touchscreens (drag to extend/shorten span; double-tap for Auto)
      const chHandle = channelHandleRef.current;
      if (chHandle && onChangeChannelSpan && Math.hypot(mx - chHandle.x, my - chHandle.y) <= Math.max(chHandle.r, 28)) {
        const now = Date.now();
        if (now - touchRef.current.lastTapAt < 320 && touchRef.current.lastSnapIdx === -999) {
          touchRef.current.lastTapAt = 0;
          touchRef.current.lastSnapIdx = -1;
          hapticImpact("medium").catch(() => {});
          onChangeChannelSpan(null);
          return;
        }
        touchRef.current.mode = "channelDrag";
        touchRef.current.startX = t.clientX;
        touchRef.current.moved = false;
        touchRef.current.lastTapAt = now;
        touchRef.current.lastSnapIdx = -999;
        channelDragRef.current = { active: true, lastSpan: model.channel?.span ?? -1 };
        setHoverChannelCtrl("drag");
        hapticImpact("light").catch(() => {});
        return;
      }

      // Tap off-screen Trend Channel jump pill on touch devices ("← 217B" -> fits full channel)
      const chJump = channelJumpRef.current;
      if (
        chJump &&
        mx >= chJump.x - 6 &&
        mx <= chJump.x + chJump.w + 6 &&
        my >= chJump.y - 6 &&
        my <= chJump.y + chJump.h + 6
      ) {
        lastTouchAtRef.current = Date.now();
        hapticImpact("light").catch(() => {});
        fitChannel();
        return;
      }

      // Generous 28px touch radius for news pins
      for (const hb of hitboxesRef.current) {
        if (Math.hypot(mx - hb.x, my - hb.y) <= Math.max(hb.r, 28)) {
          const found = model.matchedNews.find((n) => n.id === hb.id);
          if (found && onSelectNewsCandle) {
            lastTouchAtRef.current = Date.now();
            hapticImpact("light").catch(() => {});
            onSelectNewsCandle(found);
            return;
          }
        }
      }

      touchRef.current.mode = "pan";
      touchRef.current.startX = t.clientX;
      touchRef.current.startY = t.clientY;
      touchRef.current.lastX = t.clientX;
      touchRef.current.lastTime = performance.now();
      touchRef.current.velocity = 0;
      touchRef.current.vStart = viewRef.current.start;
      touchRef.current.vEnd = viewRef.current.end;
      touchRef.current.moved = false;
      touchRef.current.lastSnapIdx = -1;

      // Long-press (240ms) enters tactile crosshair inspection mode
      touchRef.current.longPressTimer = setTimeout(() => {
        if (!touchRef.current.moved && touchRef.current.mode === "pan") {
          touchRef.current.mode = "inspect";
          setTouchInspecting(true);
          hapticImpact("medium").catch(() => {});
          updateTouchCrosshair(mx, my, rect);
        }
      }, 240);
    }
  };

  const handleTouchMove = (e: React.TouchEvent<HTMLDivElement>) => {
    const rect = wrapRef.current?.getBoundingClientRect();
    if (!rect) return;

    if (e.touches.length === 2 && touchRef.current.mode === "pinch") {
      const t0 = e.touches[0];
      const t1 = e.touches[1];
      const dist = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
      const scale = touchRef.current.pinchDist / Math.max(20, dist);
      const baseSpan = touchRef.current.vEnd - touchRef.current.vStart;
      const newSpan = Math.max(16, Math.min(totalBars + rightPadMax, baseSpan * scale));
      const anchorBar = touchRef.current.vStart + baseSpan * touchRef.current.pinchAnchorRatio;
      const ns = anchorBar - newSpan * touchRef.current.pinchAnchorRatio;
      const ne = ns + newSpan;
      setView(clampView(ns, ne));
      return;
    }

    if (e.touches.length === 1) {
      const t = e.touches[0];
      const mx = t.clientX - rect.left;
      const my = t.clientY - rect.top;

      if (touchRef.current.mode === "channelDrag" && onChangeChannelSpan) {
        if (!touchRef.current.moved && Math.abs(t.clientX - touchRef.current.startX) > 4) {
          touchRef.current.moved = true;
        }
        const padLeft = rect.width < 560 ? 6 : 12;
        const plotW = Math.max(100, rect.width - priceBoundsRef.current.padRight - padLeft);
        const curView = viewRef.current;
        const vSpan = Math.max(12, curView.end - curView.start);
        const rawIdx = curView.start + ((mx - padLeft) / plotW) * vSpan;
        const clampedStart = Math.max(0, Math.min(totalBars - 35, Math.round(rawIdx)));
        const newSpan = totalBars - clampedStart;
        if (newSpan !== channelDragRef.current.lastSpan) {
          channelDragRef.current.lastSpan = newSpan;
          hapticSelection().catch(() => {});
          onChangeChannelSpan(newSpan);
        }
        return;
      }

      if (touchRef.current.mode === "inspect") {
        updateTouchCrosshair(mx, my, rect);
        return;
      }

      if (touchRef.current.mode === "pan") {
        const totalDx = t.clientX - touchRef.current.startX;
        const totalDy = t.clientY - touchRef.current.startY;
        if (!touchRef.current.moved && Math.hypot(totalDx, totalDy) > 7) {
          touchRef.current.moved = true;
          if (touchRef.current.longPressTimer) {
            clearTimeout(touchRef.current.longPressTimer);
            touchRef.current.longPressTimer = null;
          }
        }

        if (touchRef.current.moved) {
          const padLeft = rect.width < 560 ? 6 : 12;
          const plotW = Math.max(120, rect.width - priceBoundsRef.current.padRight - padLeft);
          const span = touchRef.current.vEnd - touchRef.current.vStart;
          const shift = -(totalDx / plotW) * span;

          const now = performance.now();
          const dt = Math.max(8, now - touchRef.current.lastTime);
          const stepDx = t.clientX - touchRef.current.lastX;
          const barsPerMs = (-(stepDx / plotW) * span) / dt;
          touchRef.current.velocity = touchRef.current.velocity * 0.4 + barsPerMs * 16 * 0.6;
          touchRef.current.lastX = t.clientX;
          touchRef.current.lastTime = now;

          setView(clampView(touchRef.current.vStart + shift, touchRef.current.vEnd + shift));
        }
      }
    }
  };

  const handleTouchEnd = (e: React.TouchEvent<HTMLDivElement>) => {
    if (touchRef.current.longPressTimer) {
      clearTimeout(touchRef.current.longPressTimer);
      touchRef.current.longPressTimer = null;
    }

    if (e.touches.length > 0) {
      // Transition cleanly from 2-finger pinch back to 1-finger pan without triggering accidental double-tap reset
      if (e.touches.length === 1 && touchRef.current.mode === "pinch") {
        touchRef.current.mode = "pan";
        touchRef.current.startX = e.touches[0].clientX;
        touchRef.current.startY = e.touches[0].clientY;
        touchRef.current.lastX = e.touches[0].clientX;
        touchRef.current.lastTime = performance.now();
        touchRef.current.vStart = viewRef.current.start;
        touchRef.current.vEnd = viewRef.current.end;
        touchRef.current.velocity = 0;
        touchRef.current.moved = true;
      }
      return;
    }

    const prevMode = touchRef.current.mode;
    touchRef.current.mode = "none";

    if (prevMode === "channelDrag") {
      channelDragRef.current.active = false;
      setHoverChannelCtrl(null);
      return;
    }

    if (prevMode === "inspect") {
      setTouchInspecting(false);
      setMouse(null);
      if (onInspectBar) onInspectBar(null);
      if (onCrosshairTime) onCrosshairTime(null);
      return;
    }

    // Double-tap resets view cleanly with haptic confirmation
    if (prevMode === "pan" && !touchRef.current.moved) {
      const now = Date.now();
      if (now - touchRef.current.lastTapAt < 300) {
        touchRef.current.lastTapAt = 0;
        hapticImpact("light").catch(() => {});
        resetView();
      } else {
        touchRef.current.lastTapAt = now;
      }
      return;
    }

    // iOS-style inertial momentum glide after horizontal flick
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    if (prevMode === "pan" && Math.abs(touchRef.current.velocity) > 0.15) {
      let vel = Math.max(-8, Math.min(8, touchRef.current.velocity));
      const step = () => {
        vel *= 0.915;
        if (Math.abs(vel) < 0.04) {
          touchRef.current.inertiaRaf = null;
          return;
        }
        setView((prev) => clampView(prev.start + vel, prev.end + vel));
        touchRef.current.inertiaRaf = requestAnimationFrame(step);
      };
      touchRef.current.inertiaRaf = requestAnimationFrame(step);
    }
  };

  const dict = AETHER_I18N[lang];
  const hudSeries = chartType === "heikin" ? model.haCandles : model.candles;
  const bar =
    (mouse && hudCandle && hudSeries.find((c) => c.timestamp === hudCandle.timestamp)) ||
    (chartType !== "heikin" && liveHud) ||
    hudSeries[totalBars - 1];

  // Gesture hint: shown once per device for a few seconds, never parked on top of the chart.
  const [showTouchHint, setShowTouchHint] = useState(false);
  useEffect(() => {
    if (compact || typeof window.matchMedia !== "function" || !window.matchMedia("(pointer: coarse)").matches) return;
    try {
      if (localStorage.getItem(TOUCH_HINT_KEY)) return;
      localStorage.setItem(TOUCH_HINT_KEY, "1");
    } catch {
      return;
    }
    setShowTouchHint(true);
  }, [compact]);
  useEffect(() => {
    if (!showTouchHint) return;
    const timer = setTimeout(() => setShowTouchHint(false), TOUCH_HINT_MS);
    return () => clearTimeout(timer);
  }, [showTouchHint]);

  return (
    <div className="flex h-full min-h-0 flex-col">
    <div
      ref={wrapRef}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onDoubleClick={handleDoubleClick}
      onMouseUp={() => {
        dragRef.current.active = false;
        channelDragRef.current.active = false;
      }}
      onMouseLeave={() => {
        dragRef.current.active = false;
        channelDragRef.current.active = false;
        setHoverChannelCtrl(null);
        onHoverNews?.(null);
        setMouse(null);
        if (onInspectBar) onInspectBar(null);
        if (onCrosshairTime) onCrosshairTime(null);
      }}
      onTouchStart={handleTouchStart}
      onTouchMove={handleTouchMove}
      onTouchEnd={handleTouchEnd}
      onTouchCancel={handleTouchEnd}
      className={`${styles.canvas} relative w-full min-h-0 flex-1 overflow-hidden select-none touch-none ${
        alertMode
          ? "cursor-cell"
          : hoverChannelCtrl === "drag" || channelDragRef.current.active
          ? "cursor-ew-resize"
          : hoverChannelCtrl === "jump"
          ? "cursor-pointer"
          : "cursor-crosshair"
      }`}
    >
      {bar && (
        <div className={styles.hud}>
          {!model.isLive && <span style={{ color: "var(--gold)" }}>{dict.demoFallback}</span>}
          {(compact || panorama) && <span>{model.label} · {model.timeframe}</span>}
          <span>{formatTimestamp(bar.timestamp, model.timeframe)}</span>
          {(lang === "tr"
            ? ([["Açılış", bar.open], ["En yüksek", bar.high], ["En düşük", bar.low], ["Kapanış", bar.close]] as const)
            : ([["Open", bar.open], ["High", bar.high], ["Low", bar.low], ["Close", bar.close]] as const)
          ).map(([label, value]) => (
            <span key={label}>{label} <b>{formatPrice(value, model.decimals)}</b></span>
          ))}
        </div>
      )}
      {/* Alert Mode Hint Pill */}
      {alertMode && (
        <div
          className="pointer-events-none absolute left-1/2 top-12 z-30 max-w-[90%] -translate-x-1/2 rounded-full bg-ink px-5 py-2.5 text-center text-[15px] font-semibold text-canvas"
        >
          {dict.alertModeHint}
        </div>
      )}

      {/* Subtle Touch Gesture Hint on Mobile Bottom-Left */}
      {!compact && showTouchHint && (
        <div
          className="pointer-events-none absolute bottom-10 left-1/2 z-10 w-max max-w-[90%] -translate-x-1/2 rounded-2xl bg-overlay px-4 py-2 text-center text-[13px]"
        >
          {dict.touchCrosshairHint}
        </div>
      )}

      <canvas aria-label={`${model.label} · ${model.timeframe} · ${dict.chartTypes[chartType].short}`} ref={canvasRef} className="block w-full h-full" />
      <canvas aria-hidden ref={liveCanvasRef} className="pointer-events-none absolute inset-0 h-full w-full" />
    </div>
    <ChartNavigator
      lang={lang}
      candles={model.candles}
      view={view}
      change={setView}
      rightPad={rightPadMax}
      timeframe={model.timeframe}
      reset={() => { hapticImpact("light").catch(() => {}); resetView(); }}
      zoom={factor => { hapticSelection().catch(() => {}); zoomBy(factor); }}
    />
    </div>
  );
});

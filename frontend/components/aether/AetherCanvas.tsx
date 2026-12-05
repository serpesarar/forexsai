"use client";

import React, { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";
import { AETHER_I18N, type AetherLang } from "./i18n";
import { ComputedChartModel, formatPrice, formatTimestamp } from "./chartMath";
import type { ChartType, LayerState, MarkerScreenCoord, NewsMarkerItem } from "./types";

export interface AetherCanvasHandle {
  getCanvas: () => HTMLCanvasElement | null;
  focusCandleIndex: (idx: number) => void;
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
  compact?: boolean;
  onCrosshairTime?: (ts: number | null) => void;
  onHoverNews?: (id: string | null) => void;
  onSelectNewsCandle?: (news: NewsMarkerItem) => void;
  onPickAlertPrice?: (price: number, currentPrice: number) => void;
  onMarkersLayout?: (coords: MarkerScreenCoord[], wrapRect: DOMRect) => void;
}

function roundRect(c: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  const rad = Math.min(r, w / 2, h / 2);
  c.beginPath();
  c.moveTo(x + rad, y);
  c.arcTo(x + w, y, x + w, y + h, rad);
  c.arcTo(x + w, y + h, x, y + h, rad);
  c.arcTo(x, y + h, x, y, rad);
  c.arcTo(x, y, x + w, y, rad);
  c.closePath();
}

function drawMattePill(
  c: CanvasRenderingContext2D,
  x: number,
  y: number,
  text: string,
  textColor: string,
  bgColor: string,
  borderColor: string
) {
  c.save();
  c.font = "500 10px -apple-system, BlinkMacSystemFont, Inter, sans-serif";
  const w = c.measureText(text).width + 12;
  c.fillStyle = bgColor;
  roundRect(c, x, y, w, 17, 6);
  c.fill();
  c.strokeStyle = borderColor;
  c.lineWidth = 0.75;
  c.stroke();
  c.fillStyle = textColor;
  c.fillText(text, x + 6, y + 11.8);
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
    compact = false,
    onCrosshairTime,
    onHoverNews,
    onSelectNewsCandle,
    onPickAlertPrice,
    onMarkersLayout,
  },
  ref
) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const hitboxesRef = useRef<MarkerScreenCoord[]>([]);
  const priceBoundsRef = useRef<{ minP: number; maxP: number; padTop: number; plotH: number }>({
    minP: 0,
    maxP: 1,
    padTop: 52,
    plotH: 300,
  });

  const totalBars = model.candles.length;
  const [view, setView] = useState<{ start: number; end: number }>({
    start: Math.max(0, totalBars - 82),
    end: totalBars + 6,
  });
  const [mouse, setMouse] = useState<{ x: number; y: number } | null>(null);
  const dragRef = useRef<{ active: boolean; startX: number; vStart: number; vEnd: number }>({
    active: false,
    startX: 0,
    vStart: 0,
    vEnd: 0,
  });
  const [hudCandle, setHudCandle] = useState(model.candles[totalBars - 1]);

  useEffect(() => {
    setView({
      start: Math.max(0, model.candles.length - 82),
      end: model.candles.length + 6,
    });
    setHudCandle(model.candles[model.candles.length - 1]);
  }, [model.symbol, model.timeframe, model.candles.length]);

  const zoomBy = useCallback(
    (factor: number) => {
      setView((prev) => {
        const center = (prev.start + prev.end) / 2;
        const span = Math.max(20, Math.min(totalBars + 12, (prev.end - prev.start) * factor));
        const ns = Math.max(-4, center - span / 2);
        const ne = Math.min(totalBars + 12, ns + span);
        return { start: ns, end: ne };
      });
    },
    [totalBars]
  );

  const focusCandleIndex = useCallback(
    (idx: number) => {
      setView((prev) => {
        const span = Math.max(36, prev.end - prev.start);
        let ns = Math.max(-2, idx - span * 0.55);
        let ne = ns + span;
        if (ne > totalBars + 10) {
          ne = totalBars + 10;
          ns = Math.max(-2, ne - span);
        }
        return { start: ns, end: ne };
      });
    },
    [totalBars]
  );

  const resetView = useCallback(() => {
    setView({ start: Math.max(0, totalBars - 82), end: totalBars + 6 });
  }, [totalBars]);

  useImperativeHandle(
    ref,
    () => ({
      getCanvas: () => canvasRef.current,
      focusCandleIndex,
      resetView,
      zoomBy,
    }),
    [focusCandleIndex, resetView, zoomBy]
  );

  const draw = useCallback(() => {
    const wrap = wrapRef.current;
    const canvas = canvasRef.current;
    if (!wrap || !canvas || !model.candles.length) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const rect = wrap.getBoundingClientRect();
    const W = Math.max(240, rect.width);
    const H = Math.max(180, rect.height);
    const dpr = window.devicePixelRatio || 1;
    if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) {
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const light = theme === "light";
    // Exact Space Black Matte & Paper Matte Palette
    const pal = {
      bg: light ? "#F5F5F7" : "#121215",
      grid: light ? "rgba(29,29,31,0.045)" : "rgba(255,255,255,0.035)",
      axisText: light ? "#6E6E73" : "#8E8E96",
      axisBorder: light ? "rgba(29,29,31,0.08)" : "rgba(255,255,255,0.065)",
      bull: light ? "#1E8E5A" : "#2CA872",
      bear: light ? "#C93844" : "#D94B57",
      accent: light ? "#3A6FF7" : "#648FFF",
      amber: light ? "#B87A14" : "#D69A3A",
      purple: light ? "#7356D8" : "#9E86F0",
      teal: light ? "#3E8AA0" : "#58A6B8",
      crosshair: light ? "rgba(29,29,31,0.22)" : "rgba(242,242,245,0.22)",
      pillBg: light ? "rgba(255,255,255,0.93)" : "rgba(26,26,30,0.92)",
      pillBorder: light ? "rgba(0,0,0,0.08)" : "rgba(255,255,255,0.085)",
      labelBg: light ? "#1D1D1F" : "#26262B",
      labelText: light ? "#F5F5F7" : "#F2F2F5",
      lineStroke: light ? "#1D1D1F" : "#E5E5EA",
    };

    const decimals = model.decimals;
    const activeSeries = chartType === "heikin" ? model.haCandles : model.candles;
    const isLineOrArea = chartType === "line" || chartType === "area" || chartType === "baseline";

    const padTop = compact ? 44 : 56;
    const padBottom = 30;
    const padLeft = 12;
    const padRight = 78;
    const plotW = W - padLeft - padRight;
    const plotH = H - padTop - padBottom;

    // Pure Matte Fill (Zero flashy glows)
    ctx.fillStyle = pal.bg;
    ctx.fillRect(0, 0, W, H);

    const startIdx = Math.max(0, Math.floor(view.start));
    const endIdx = Math.min(activeSeries.length - 1, Math.ceil(view.end));
    const visibleSpan = Math.max(12, view.end - view.start);

    let minP = Infinity;
    let maxP = -Infinity;
    for (let i = startIdx; i <= endIdx; i++) {
      minP = Math.min(minP, activeSeries[i].low);
      maxP = Math.max(maxP, activeSeries[i].high);
    }
    const candleSpan = Math.max(1e-6, maxP - minP);
    if (layers.timemachine && model.timeMachine && view.end >= activeSeries.length - 2) {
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
    const pricePad = (maxP - minP) * 0.1 || 1;
    minP -= pricePad;
    maxP += pricePad;
    priceBoundsRef.current = { minP, maxP, padTop, plotH };

    const xOf = (idx: number) => padLeft + ((idx - view.start) / visibleSpan) * plotW;
    const yOf = (p: number) => padTop + (1 - (p - minP) / (maxP - minP)) * plotH;
    const barW = Math.max(2.5, Math.min(16, (plotW / visibleSpan) * 0.64));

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
    const ySteps = 6;
    for (let s = 0; s <= ySteps; s++) {
      const y = padTop + (plotH / ySteps) * s;
      ctx.beginPath();
      ctx.moveTo(padLeft, y);
      ctx.lineTo(padLeft + plotW, y);
      ctx.stroke();
    }
    const xStep = Math.max(5, Math.round(visibleSpan / 7));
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
          `${cz.layer_count}× ${cz.layers.slice(0, 3).join(" · ")}`,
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
            : "rgba(142, 142, 147, 0.22)"
          : light
          ? "rgba(0, 0, 0, 0.05)"
          : "rgba(142, 142, 147, 0.08)";
        roundRect(ctx, padLeft + plotW - w, y1 + 1, w, Math.max(1.5, y2 - y1 - 2), 2);
        ctx.fill();
      }
      const drawProfRail = (price: number, label: string, color: string, dash: number[] = [3, 4]) => {
        const y = yOf(price);
        ctx.save();
        ctx.strokeStyle = color;
        ctx.lineWidth = label === "POC" ? 1.15 : 0.85;
        ctx.setLineDash(dash);
        ctx.beginPath();
        ctx.moveTo(padLeft + plotW * 0.58, y);
        ctx.lineTo(padLeft + plotW, y);
        ctx.stroke();
        ctx.setLineDash([]);
        drawMattePill(ctx, padLeft + plotW - 58, y - 9, label, color, pal.pillBg, pal.pillBorder);
        ctx.restore();
      };
      drawProfRail(prof.poc, "POC", pal.accent, []);
      drawProfRail(prof.vah, "VAH", pal.axisText);
      drawProfRail(prof.val, "VAL", pal.axisText);
      if (model.gex) {
        drawProfRail(model.gex.callWall, "GEX C", pal.bull, [5, 4]);
        drawProfRail(model.gex.gammaFlip, "γ FLIP", pal.amber, [2, 3]);
        drawProfRail(model.gex.putWall, "GEX P", pal.bear, [5, 4]);
      }
    }

    // ─── LAYER: TREND CHANNEL (MATTE-NEON TECHNOLOGICAL CORRIDOR) ───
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
      const grad = ctx.createLinearGradient(0, gTop, 0, gBot);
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

      // 5) Concentric terminal anchor nodes
      drawTechNode(ctx, x1, yU1, chColor, chRgb, false, light);
      drawTechNode(ctx, x2, yU2, chColor, chRgb, false, light);
      drawTechNode(ctx, x1, yL1, chColor, chRgb, false, light);
      drawTechNode(ctx, x2, yL2, chColor, chRgb, false, light);

      // 6) Compact channel slope + R² telemetry pill
      const chDeltaPct = m1 ? ((m2 - m1) / Math.abs(m1)) * 100 : 0;
      const chTag = `CH ${chDeltaPct >= 0 ? "↗ +" : "↘ "}${chDeltaPct.toFixed(2)}% · R² ${ch.r2.toFixed(2)}`;
      drawMattePill(
        ctx,
        Math.min(x2 - 122, padLeft + plotW - 142),
        Math.max(padTop + 6, yU2 - 22),
        chTag,
        chColor,
        pal.pillBg,
        `rgba(${chRgb}, 0.35)`
      );
      ctx.restore();
    }

    // ─── LAYER: SMC ORDER BLOCKS & FVG (SATIN MATTE + LUMINOUS ORIGIN BAR) ───
    if (layers.smc_ob) {
      for (const fvg of model.fvgs) {
        const x1 = xOf(fvg.startIdx);
        const x2 = xOf(Math.min(activeSeries.length + 2, fvg.endIdx));
        const y1 = yOf(Math.max(fvg.top, fvg.bottom));
        const y2 = yOf(Math.min(fvg.top, fvg.bottom));
        const h = Math.max(4, y2 - y1);
        const w = Math.max(12, x2 - x1);
        const rgb = fvg.type === "bull" ? "90, 200, 250" : "167, 139, 250";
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
        drawMattePill(ctx, x1 + 7, y1 + 3, ob.label, pal.amber, pal.pillBg, `rgba(${rgb}, 0.32)`);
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
        const tag = z.fakeoutTag
          ? `R · ${z.touches}× · ${z.fakeoutTag}`
          : z.type === "support"
          ? `S · ${z.touches}×`
          : `PIVOT · ${z.touches}×`;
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

    // ─── LAYER: FIBONACCI (GOLDEN POCKET + PRECISION RAILS) ───
    if (layers.fibo && model.fibo) {
      const x1 = xOf(model.fibo.startIdx);
      const x2 = xOf(activeSeries.length + 1);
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

      for (const lv of model.fibo.levels) {
        const y = yOf(lv.price);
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
        if (isGold) {
          drawMattePill(
            ctx,
            x1 + 6,
            y - 9,
            `Fib ${lv.ratio} · ${formatPrice(lv.price, decimals)}`,
            fibColor,
            pal.pillBg,
            `rgba(${fibRgb}, 0.32)`
          );
        } else {
          ctx.fillStyle = pal.axisText;
          ctx.font = "500 9.5px -apple-system, Inter, monospace";
          ctx.fillText(`Fib ${lv.ratio}  ${formatPrice(lv.price, decimals)}`, x1 + 6, y - 4);
        }
      }
    }

    // ─── LAYER: TIME MACHINE v3 DUAL-CONE (%5–%95 OUTER + %25–%75 CORE + MEDIAN) ───
    if (layers.timemachine && model.timeMachine) {
      const lastI = activeSeries.length - 1;
      const x0 = xOf(lastI);
      const xEnd = xOf(lastI + 6);
      const tm = model.timeMachine;
      const tmRgb = light ? "62,138,160" : "88,166,184";
      const lastClose = activeSeries[lastI]?.close ?? tm.p50;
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

      if (steps.length >= 2) {
        const nSteps = steps.length - 1;
        const xAt = (idx: number) => x0 + (idx / Math.max(1, nSteps)) * (xEnd - x0);

        // 1) Outer 90% wing (p5 -> p95)
        const gOuter = ctx.createLinearGradient(x0, 0, xEnd, 0);
        gOuter.addColorStop(0, `rgba(${tmRgb}, 0.14)`);
        gOuter.addColorStop(1, `rgba(${tmRgb}, 0.025)`);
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
        gInner.addColorStop(0, `rgba(${tmRgb}, 0.24)`);
        gInner.addColorStop(1, `rgba(${tmRgb}, 0.08)`);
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

        // 3) Outer boundary rails (p95 & p5)
        ctx.strokeStyle = `rgba(${tmRgb}, 0.45)`;
        ctx.lineWidth = 0.9;
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        for (let j = 0; j <= nSteps; j++) {
          const px = xAt(j);
          const py = yOf(steps[j][4]);
          if (j === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        for (let j = 0; j <= nSteps; j++) {
          const px = xAt(j);
          const py = yOf(steps[j][0]);
          if (j === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.stroke();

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

      const regText = tm.volRegime
        ? `TM v3 · ${tm.volRegime.multiplier.toFixed(2)}× ${lang === "en" ? tm.volRegime.labelEn : tm.volRegime.labelTr}`
        : "TM v3 · 50/90%";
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
      ctx.fillStyle = c.close >= c.open ? "rgba(44,168,114,0.10)" : "rgba(217,75,87,0.10)";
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
        g.addColorStop(0, light ? "rgba(0,113,227,0.18)" : "rgba(245,245,247,0.14)");
        g.addColorStop(0.75, light ? "rgba(0,113,227,0.02)" : "rgba(245,245,247,0.02)");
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
      const baseY = yOf(model.vwap[midIdx] ?? activeSeries[midIdx].close);
      ctx.save();
      ctx.strokeStyle = pal.axisBorder;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(padLeft, baseY);
      ctx.lineTo(padLeft + plotW, baseY);
      ctx.stroke();
      ctx.restore();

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
        const yO = yOf(c.open);
        const yH = yOf(c.high);
        const yL = yOf(c.low);
        const yC = yOf(c.close);
        const isUp = c.close >= c.open;
        const col = isUp ? pal.bull : pal.bear;
        candleCoords[i] = { x, y: (yO + yC) / 2, topY: yH, botY: yL };

        if (chartType === "bars") {
          ctx.strokeStyle = col;
          ctx.lineWidth = Math.max(1.3, barW * 0.17);
          ctx.beginPath();
          ctx.moveTo(x, yH);
          ctx.lineTo(x, yL);
          ctx.moveTo(x - barW * 0.45, yO);
          ctx.lineTo(x, yO);
          ctx.moveTo(x, yC);
          ctx.lineTo(x + barW * 0.45, yC);
          ctx.stroke();
        } else {
          ctx.strokeStyle = col;
          ctx.lineWidth = 1.15;
          ctx.beginPath();
          ctx.moveTo(x, yH);
          ctx.lineTo(x, yL);
          ctx.stroke();
          const top = Math.min(yO, yC);
          const bh = Math.max(1.8, Math.abs(yC - yO));
          if (chartType === "hollow" && isUp) {
            ctx.fillStyle = pal.bg;
            roundRect(ctx, x - barW / 2, top, barW, bh, 1.5);
            ctx.fill();
            ctx.strokeStyle = col;
            ctx.lineWidth = 1.3;
            ctx.stroke();
          } else {
            ctx.fillStyle = col;
            roundRect(ctx, x - barW / 2, top, barW, bh, 1.5);
            ctx.fill();
          }
        }
      }
    }

    // ─── LAYER: SMC STRUCTURE (BOS / CHoCH) ───
    if (layers.smc_struct) {
      for (const st of model.structures) {
        const x1 = xOf(st.fromIdx);
        const x2 = xOf(st.toIdx);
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
        drawMattePill(ctx, (x1 + x2) / 2 - 20, y - 19, st.kind, pal.amber, pal.pillBg, pal.pillBorder);
        ctx.restore();
      }
    }

    // ─── LAYER: HARMONIC X-A-B-C-D (MATTE-NEON GEOMETRIC HOLOGRAM) ───
    if (layers.harmonic && model.harmonic) {
      const h = model.harmonic;
      const pts = h.points.map((pt) => ({ tag: pt.tag, x: xOf(pt.i), y: anchorY(pt.i, pt.p, "pivot") }));
      const hColor = light ? "#6D4AFF" : "#A78BFA";
      const hRgb = light ? "109, 74, 255" : "167, 139, 250";
      const dColor = light ? "#1E8E5A" : "#34D399";
      const dRgb = light ? "30, 142, 90" : "52, 211, 153";

      ctx.save();
      // 1) Dual-wing gradient fills (X-A-B & B-C-D)
      const drawWing = (p0: { x: number; y: number }, p1: { x: number; y: number }, p2: { x: number; y: number }, rgb: string) => {
        const g = ctx.createLinearGradient(p1.x, p1.y, (p0.x + p2.x) / 2, (p0.y + p2.y) / 2);
        g.addColorStop(0, `rgba(${rgb}, ${light ? 0.14 : 0.20})`);
        g.addColorStop(1, `rgba(${rgb}, ${light ? 0.025 : 0.035})`);
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.moveTo(p0.x, p0.y);
        ctx.lineTo(p1.x, p1.y);
        ctx.lineTo(p2.x, p2.y);
        ctx.closePath();
        ctx.fill();
      };
      drawWing(pts[0], pts[1], pts[2], hRgb);
      drawWing(pts[2], pts[3], pts[4], hRgb);

      // 2) Subtle PRZ (Potential Reversal Zone) horizontal band extending from point D
      const pD = pts[4];
      const przH = Math.max(12, Math.min(24, plotH * 0.045));
      const przW = Math.min(96, Math.max(38, padLeft + plotW - pD.x));
      const przGrad = ctx.createLinearGradient(pD.x, 0, pD.x + przW, 0);
      przGrad.addColorStop(0, `rgba(${dRgb}, ${light ? 0.16 : 0.20})`);
      przGrad.addColorStop(1, `rgba(${dRgb}, 0.01)`);
      ctx.fillStyle = przGrad;
      ctx.fillRect(pD.x, pD.y - przH / 2, przW, przH);
      ctx.strokeStyle = `rgba(${dRgb}, 0.45)`;
      ctx.lineWidth = 0.85;
      ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(pD.x, pD.y);
      ctx.lineTo(pD.x + przW, pD.y);
      ctx.stroke();
      ctx.setLineDash([]);

      // 3) Luminous geometric spine (X -> A -> B -> C -> D) with restrained neon-matte micro-glow
      if (!light) {
        ctx.shadowColor = `rgba(${hRgb}, 0.55)`;
        ctx.shadowBlur = 6;
      }
      ctx.strokeStyle = hColor;
      ctx.lineWidth = 1.65;
      ctx.lineJoin = "round";
      ctx.beginPath();
      pts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
      ctx.stroke();
      ctx.shadowBlur = 0;

      // 4) Dashed Fibonacci ratio chords with crisp matte micro-capsules
      ctx.setLineDash([3, 4]);
      ctx.strokeStyle = `rgba(${hRgb}, ${light ? 0.45 : 0.52})`;
      ctx.lineWidth = 0.95;
      for (const r of h.ratios) {
        const p1 = pts[r.a];
        const p2 = pts[r.b];
        ctx.beginPath();
        ctx.moveTo(p1.x, p1.y);
        ctx.lineTo(p2.x, p2.y);
        ctx.stroke();
      }
      ctx.setLineDash([]);
      for (const r of h.ratios) {
        const p1 = pts[r.a];
        const p2 = pts[r.b];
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
        const tagText = isD ? `D · PRZ` : p.tag;
        drawMattePill(
          ctx,
          p.x - (isD ? 18 : 10),
          p.y + (idx % 2 === 1 ? -25 : 9),
          tagText,
          isD ? dColor : hColor,
          pal.pillBg,
          isD ? `rgba(${dRgb}, 0.42)` : `rgba(${hRgb}, 0.34)`
        );
      });

      // 6) Pattern name + confidence badge anchored cleanly near B vertex
      const pB = pts[2];
      drawMattePill(
        ctx,
        Math.max(padLeft + 8, Math.min(pB.x - 42, padLeft + plotW - 140)),
        Math.max(padTop + 6, Math.min(pts[1].y, pts[3].y) - 24),
        `${h.name} · %${h.confidence}`,
        hColor,
        pal.pillBg,
        `rgba(${hRgb}, 0.38)`
      );
      ctx.restore();
    }

    // ─── LAYER: LIVE SIGNAL TP/SL ───
    if (layers.signals_ema && model.signal) {
      const sg = model.signal;
      const x1 = xOf(sg.entryIdx);
      const x2 = xOf(activeSeries.length + 5);
      const drawRail = (y: number, txt: string, col: string) => {
        ctx.strokeStyle = col;
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        ctx.moveTo(x1, y);
        ctx.lineTo(x2, y);
        ctx.stroke();
        drawMattePill(
          ctx,
          Math.min(x1 + 6, padLeft + plotW - 118),
          y - 9,
          txt,
          col,
          pal.pillBg,
          pal.pillBorder
        );
      };
      drawRail(yOf(sg.tp2), `TP2 ${formatPrice(sg.tp2, decimals)}`, pal.bull);
      drawRail(yOf(sg.tp1), `TP1 ${formatPrice(sg.tp1, decimals)}`, pal.bull);
      drawRail(yOf(sg.entry), `${sg.dir} · ${sg.model}`, pal.accent);
      drawRail(yOf(sg.sl), `SL ${formatPrice(sg.sl, decimals)}`, pal.bear);
    }

    // ─── LAYER: NEWS-TO-CANDLE BEACONS (REFINED APPLE MATTE) ───
    const nextHitboxes: MarkerScreenCoord[] = [];
    if (layers.news_pins) {
      for (const n of model.matchedNews) {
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
        const pinY = isLineOrArea
          ? coord.y + (n.direction === "up" ? -24 : 24)
          : n.direction === "up"
          ? coord.topY - 22
          : coord.botY + 22;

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
        ctx.font = "600 9.5px -apple-system, Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(n.status === "permanent" ? "★" : "⚡", coord.x, pinY + 0.5);
        ctx.restore();

        drawMattePill(
          ctx,
          coord.x + 12,
          pinY - 8.5,
          `${n.move_pct >= 0 ? "+" : ""}${n.move_pct.toFixed(2)}%`,
          pinColor,
          pal.pillBg,
          pal.pillBorder
        );
        nextHitboxes.push({ id: n.id, candleIdx: cIdx, x: coord.x, y: pinY, r: 15 });
      }
    }
    hitboxesRef.current = nextHitboxes;
    if (onMarkersLayout) onMarkersLayout(nextHitboxes, rect);

    // Last price hairline
    const lastBar = activeSeries[activeSeries.length - 1];
    const lastY = yOf(lastBar.close);
    const lastCol = lastBar.close >= lastBar.open ? pal.bull : pal.bear;
    ctx.strokeStyle = lastCol;
    ctx.lineWidth = 0.85;
    ctx.setLineDash([2, 4]);
    ctx.beginPath();
    ctx.moveTo(padLeft, lastY);
    ctx.lineTo(padLeft + plotW, lastY);
    ctx.stroke();
    ctx.setLineDash([]);

    // Synced Split-Screen Crosshair
    if (!mouse && syncedTimestamp) {
      let bestI = 0;
      let bestD = Infinity;
      for (let i = startIdx; i <= endIdx; i++) {
        const d = Math.abs(activeSeries[i].timestamp - syncedTimestamp);
        if (d < bestD) {
          bestD = d;
          bestI = i;
        }
      }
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
    ctx.font = "500 10.5px -apple-system, Inter, monospace";
    for (let s = 0; s <= ySteps; s++) {
      const y = padTop + (plotH / ySteps) * s;
      const p = maxP - ((maxP - minP) / ySteps) * s;
      ctx.fillText(formatPrice(p, decimals), padLeft + plotW + 8, y + 3.5);
    }
    for (let i = Math.ceil(startIdx / xStep) * xStep; i <= endIdx; i += xStep) {
      if (!activeSeries[i]) continue;
      ctx.fillText(formatTimestamp(activeSeries[i].timestamp), xOf(i) - 28, padTop + plotH + 18);
    }

    // Live Price Capsule on Y-Axis
    ctx.fillStyle = lastCol;
    roundRect(ctx, padLeft + plotW + 4, lastY - 10, padRight - 8, 20, 6);
    ctx.fill();
    ctx.fillStyle = "#FFFFFF";
    ctx.font = "600 10.5px -apple-system, Inter, monospace";
    ctx.fillText(formatPrice(lastBar.close, decimals), padLeft + plotW + 9, lastY + 3.5);

    // Crosshair
    if (
      mouse &&
      mouse.x >= padLeft &&
      mouse.x <= padLeft + plotW &&
      mouse.y >= padTop &&
      mouse.y <= padTop + plotH
    ) {
      const rawIdx = view.start + ((mouse.x - padLeft) / plotW) * visibleSpan;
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
      roundRect(ctx, padLeft + plotW + 4, mouse.y - 10, padRight - 8, 20, 6);
      ctx.fill();
      ctx.fillStyle = alertMode ? "#0A0A0C" : pal.labelText;
      ctx.font = "600 10.5px -apple-system, Inter, monospace";
      ctx.fillText(formatPrice(mousePrice, decimals), padLeft + plotW + 9, mouse.y + 3.5);
    }
  }, [
    model,
    chartType,
    layers,
    theme,
    view,
    mouse,
    alertMode,
    hoveredNewsId,
    selectedNewsId,
    syncedTimestamp,
    compact,
    onMarkersLayout,
  ]);

  useEffect(() => {
    draw();
  }, [draw]);

  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    const ro = new ResizeObserver(() => draw());
    ro.observe(wrap);
    return () => ro.disconnect();
  }, [draw]);

  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    const onWheelNative = (e: WheelEvent) => {
      e.preventDefault();
      zoomBy(e.deltaY > 0 ? 1.12 : 0.89);
    };
    wrap.addEventListener("wheel", onWheelNative, { passive: false });
    return () => wrap.removeEventListener("wheel", onWheelNative);
  }, [zoomBy]);

  const handleMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = wrapRef.current?.getBoundingClientRect();
    if (!rect) return;
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;

    if (alertMode && onPickAlertPrice) {
      const { minP, maxP, padTop, plotH } = priceBoundsRef.current;
      const picked = maxP - ((my - padTop) / Math.max(1, plotH)) * (maxP - minP);
      const curr = model.candles[model.candles.length - 1]?.close ?? picked;
      onPickAlertPrice(+picked.toFixed(model.decimals), curr);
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
    const rect = wrapRef.current?.getBoundingClientRect();
    if (!rect) return;
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    setMouse({ x: mx, y: my });

    if (dragRef.current.active) {
      const dx = e.clientX - dragRef.current.startX;
      const span = dragRef.current.vEnd - dragRef.current.vStart;
      const shift = -(dx / Math.max(180, rect.width - 90)) * span;
      let ns = dragRef.current.vStart + shift;
      let ne = dragRef.current.vEnd + shift;
      if (ns < -4) {
        ne -= ns + 4;
        ns = -4;
      }
      if (ne > totalBars + 12) {
        ns -= ne - (totalBars + 12);
        ne = totalBars + 12;
      }
      setView({ start: ns, end: ne });
      return;
    }

    const plotW = Math.max(100, rect.width - 90);
    const rawIdx = view.start + ((mx - 12) / plotW) * Math.max(12, view.end - view.start);
    const snapIdx = Math.max(0, Math.min(model.candles.length - 1, Math.round(rawIdx)));
    const c = (chartType === "heikin" ? model.haCandles : model.candles)[snapIdx];
    if (c) {
      setHudCandle(c);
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

  const dict = AETHER_I18N[lang];
  const pct = hudCandle && hudCandle.open ? ((hudCandle.close - hudCandle.open) / hudCandle.open) * 100 : 0;
  const isLight = theme === "light";

  const hudGlass = isLight
    ? "bg-white/92 text-[#1D1D1F] border-black/[0.08] shadow-[0_2px_8px_rgba(0,0,0,0.04)]"
    : "bg-[#1A1A1E]/90 text-[#F2F2F5] border-white/[0.07] shadow-[0_4px_14px_rgba(0,0,0,0.3)]";

  return (
    <div
      ref={wrapRef}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onDoubleClick={resetView}
      onMouseUp={() => {
        dragRef.current.active = false;
      }}
      onMouseLeave={() => {
        dragRef.current.active = false;
        setMouse(null);
        if (onCrosshairTime) onCrosshairTime(null);
      }}
      className={`relative w-full h-full overflow-hidden select-none ${
        alertMode ? "cursor-cell" : "cursor-crosshair"
      }`}
    >
      {/* Floating Space Black Matte Telemetry Capsule */}
      <div
        onMouseDown={(e) => e.stopPropagation()}
        className="absolute top-3 left-3.5 right-24 z-20 flex flex-wrap items-center justify-between gap-2 pointer-events-none"
      >
        <div
          className={`rounded-[9px] px-3 py-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11.5px] backdrop-blur-md border pointer-events-auto ${hudGlass}`}
        >
          <span className="font-semibold tracking-tight">
            {model.symbol} · {model.timeframe.toUpperCase()}
          </span>
          <span
            className={`px-1.5 py-0.5 rounded-[5px] text-[10px] font-medium ${
              isLight ? "bg-black/[0.05] text-[#6E6E73]" : "bg-white/[0.06] text-[#9898A0]"
            }`}
          >
            {dict.chartTypes[chartType].short}
          </span>
          <span
            className={`px-1.5 py-0.5 rounded-[5px] text-[10px] font-semibold ${
              model.isLive
                ? isLight
                  ? "bg-[#1E8E5A]/12 text-[#1E8E5A]"
                  : "bg-[#2CA872]/14 text-[#2CA872]"
                : isLight
                ? "bg-[#B87A14]/12 text-[#B87A14]"
                : "bg-[#D69A3A]/14 text-[#D69A3A]"
            }`}
          >
            {model.isLive ? dict.liveFeed : dict.demoFallback}
          </span>
          {hudCandle && (
            <div className="flex items-center gap-2.5 font-mono tabular-nums text-[11px]">
              <span className="text-[#86868B]">
                O <b className={isLight ? "text-[#1D1D1F] font-medium" : "text-[#F2F2F5] font-medium"}>{formatPrice(hudCandle.open, model.decimals)}</b>
              </span>
              <span className="text-[#86868B]">
                H <b className={isLight ? "text-[#1E8E5A] font-medium" : "text-[#2CA872] font-medium"}>{formatPrice(hudCandle.high, model.decimals)}</b>
              </span>
              <span className="text-[#86868B]">
                L <b className={isLight ? "text-[#C93844] font-medium" : "text-[#D94B57] font-medium"}>{formatPrice(hudCandle.low, model.decimals)}</b>
              </span>
              <span className="text-[#86868B]">
                C <b className={isLight ? "text-[#1D1D1F] font-medium" : "text-[#F2F2F5] font-medium"}>{formatPrice(hudCandle.close, model.decimals)}</b>
              </span>
              <span
                className={`font-semibold ${
                  pct >= 0
                    ? isLight
                      ? "text-[#1E8E5A]"
                      : "text-[#2CA872]"
                    : isLight
                    ? "text-[#C93844]"
                    : "text-[#D94B57]"
                }`}
              >
                {pct >= 0 ? "+" : ""}
                {pct.toFixed(2)}%
              </span>
            </div>
          )}
        </div>

        {!compact && (
          <div
            className={`hidden xl:flex items-center gap-2.5 rounded-[9px] px-3 py-1.5 text-[11px] backdrop-blur-md border ${hudGlass}`}
          >
            <span className="text-[#9898A0]">{dict.fakeoutRadar}</span>
            <span className={`font-semibold ${isLight ? "text-[#B87A14]" : "text-[#D69A3A]"}`}>{model.fakeoutLabel}</span>
            {model.harmonic && (
              <>
                <span className="opacity-20">|</span>
                <span className="text-[#9898A0]">{dict.activePattern}</span>
                <span className={`font-semibold ${isLight ? "text-[#7356D8]" : "text-[#9E86F0]"}`}>
                  {model.harmonic.name} %{model.harmonic.confidence}
                </span>
              </>
            )}
          </div>
        )}
      </div>

      {/* Alert Mode Hint Pill */}
      {alertMode && (
        <div
          className={`absolute top-14 left-1/2 -translate-x-1/2 z-30 px-3.5 py-1.5 rounded-[8px] text-[11.5px] font-medium backdrop-blur-md border pointer-events-none ${
            isLight
              ? "bg-white/95 border-[#B87A14]/35 text-[#B87A14]"
              : "bg-[#1E1E24]/95 border-[#D69A3A]/35 text-[#D69A3A]"
          }`}
        >
          {dict.alertModeHint}
        </div>
      )}

      {/* macOS Matte Zoom Capsule */}
      <div
        onMouseDown={(e) => e.stopPropagation()}
        onDoubleClick={(e) => e.stopPropagation()}
        className={`absolute bottom-9 right-24 z-20 flex items-center gap-0.5 rounded-[8px] p-1 backdrop-blur-md border ${hudGlass}`}
      >
        <button
          onClick={() => zoomBy(1.25)}
          className={`w-6 h-6 rounded-[6px] text-sm font-medium flex items-center justify-center cursor-pointer transition ${
            isLight ? "hover:bg-black/[0.06]" : "hover:bg-white/[0.08]"
          }`}
        >
          −
        </button>
        <button
          onClick={resetView}
          className={`px-2.5 h-6 rounded-[6px] text-[10.5px] font-medium cursor-pointer transition ${
            isLight ? "hover:bg-black/[0.06]" : "hover:bg-white/[0.08]"
          }`}
        >
          {dict.reset}
        </button>
        <button
          onClick={() => zoomBy(0.8)}
          className={`w-6 h-6 rounded-[6px] text-sm font-medium flex items-center justify-center cursor-pointer transition ${
            isLight ? "hover:bg-black/[0.06]" : "hover:bg-white/[0.08]"
          }`}
        >
          +
        </button>
      </div>

      <canvas ref={canvasRef} className="block w-full h-full" />
    </div>
  );
});

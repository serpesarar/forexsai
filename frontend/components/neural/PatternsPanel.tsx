"use client";

/**
 * PatternsPanel — "Tespit Edilen Formasyonlar" list + detail modal.
 * Each detected pattern row opens a chart: pivot points (X-A-B-C-D)
 * are marked on the candles, legs draw themselves in, fib ratios label
 * the legs, and a comet repeatedly glides from C toward the PROJECTED
 * D completion zone (PRZ) which pulses with target rings + price tag.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useOverlayFeedback } from "@/lib/feedback";
import { DURATION, SPRING } from "@/lib/feedback/tokens";
import { X } from "lucide-react";
import { useDialogFocus } from "@/components/ui/useDialogFocus";
import { useNeuralLocale, type LFn } from "./i18n";
import type { LivePatternRaw, LiveCandle, PatternLifecycle } from "@/lib/api/neural";
import { formatNumber, wholePercent } from "@/lib/market/format";
import { timeframeLabel } from "@/lib/market/names";
import { DirIcon, NoData } from "./panels";
import ShadowAccuracyCard from "@/components/neural/ShadowAccuracyCard";

// ── Types ──────────────────────────────────────────────────────

interface PivotPt { i: number; p: number; tag: string }
export interface DetectedPattern {
  id: string;
  name: (L: LFn) => string;
  tf: string;
  dirUp: boolean;
  /** 0-100: pivotların ideal ölçülere yakınlığı. Başarı olasılığı DEĞİLDİR. */
  fit: number;
  state: PatternLifecycle;
  /** D ayağı henüz oluşmadı → tahmini bölge çizilir. */
  isProjection: boolean;
  status: (L: LFn) => string;
  priceLabel: (L: LFn) => string;
  targetPrice: string;
  targetNote: (L: LFn) => string;
  pivots: PivotPt[]; // indices into its candle series
  projected: { i: number; p: number }; // expected D completion
  przLow: number;
  przHigh: number;
  ratios: { legFrom: number; legTo: number; label: string }[]; // pivot idx refs
  /** t: bar açılış zamanı (epoch saniye) — hover crosshair tarih etiketi için */
  candles: { o: number; h: number; l: number; c: number; t?: number }[];
  /** kesin bozulma fiyatı — fiyat bu seviyeyi yön aleyhine geçerse formasyon geçersiz */
  invalidation?: number;
  /** fiyat bozulma sınırını zaten geçti mi */
  broken?: boolean;
  /** serinin son kapanışı (şimdiki fiyat çizgisi için) */
  lastPrice?: number;
  /** GERÇEK işlem hedefi (yalnız tamamlanmış formasyonlarda) — D bölgesi DEĞİL.
   *  Oluşan formasyonda hedef, D tamamlanmadan bilinmez; targetPrice o zaman
   *  D bölgesini gösterir ve kart etiketi "D BÖLGESİ (PRZ)" olur. */
  targetLevel?: number;
  /** klasik formasyonda boyun/kenar kırılım seviyesi */
  breakoutLevel?: number;
}

/** tf etiketi → dakika ("4H"→240). */
function tfMinutes(tf: string): number {
  const m = /^(\d+)\s*(m|h|d)$/i.exec(tf.trim());
  if (!m) return 60;
  const n = Number(m[1]);
  return m[2].toLowerCase() === "h" ? n * 60 : m[2].toLowerCase() === "d" ? n * 1440 : n;
}

const fmtT = (epochS: number) => {
  const d = new Date(epochS * 1000);
  return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
};

// ── Live pattern mapper (backend /api/patterns → DetectedPattern) ──────────

const fmtP = (p: number) =>
  p >= 1000 ? formatNumber(p, 0) : formatNumber(p, 2);

const MAX_LIVE = 5;
const MAX_FINISHED = 2;
const CONTEXT_BARS = 3;

const FINISHED: ReadonlySet<PatternLifecycle> = new Set<PatternLifecycle>(["target_hit", "stopped", "expired"]);

/** Eski sunucu sürümü `lifecycle` göndermez; durumdan en yakın karşılığı türetilir. */
const lifecycleOf = (p: LivePatternRaw): PatternLifecycle =>
  p.lifecycle ?? (p.invalidated ? "stopped" : p.status === "FORMING" ? "awaiting_d" : "active");

/** Geçerli formasyonlar (sunucu sırasıyla) + kısa bir sonuç geçmişi. */
function pickPatterns(raws: LivePatternRaw[]): LivePatternRaw[] {
  const live = raws.filter((p) => !FINISHED.has(lifecycleOf(p))).slice(0, MAX_LIVE);
  const finished = raws.filter((p) => FINISHED.has(lifecycleOf(p))).slice(0, MAX_FINISHED);
  return [...live, ...finished];
}

const STATUS_TEXT: Record<PatternLifecycle, [string, string]> = {
  active: ["Tamamlandı, geçerli", "Complete and valid"],
  awaiting_breakout: ["Kırılım bekliyor", "Waiting for a break"],
  awaiting_d: ["Son ayağı bekliyor", "Waiting for the last leg"],
  in_zone: ["Fiyat dönüş bölgesinde", "Price is in the turning zone"],
  target_hit: ["Hedefe ulaştı", "Reached its target"],
  stopped: ["Bozuldu", "Broken"],
  expired: ["Süresi doldu", "Expired"],
};

/** Karttaki ana fiyatın ne olduğu. */
const PRICE_LABEL = (state: PatternLifecycle): [string, string] =>
  state === "awaiting_d" || state === "in_zone" ? ["Olası dönüş", "May turn at"]
    : state === "awaiting_breakout" ? ["Kırılım fiyatı", "Break price"] : ["Hedef", "Target"];

function noteFor(p: LivePatternRaw, state: PatternLifecycle, prz: { low: number; high: number }, barsAway: number): (L: LFn) => string {
  const target = p.targetPrice !== undefined ? fmtP(p.targetPrice) : "—";
  const stop = p.stopLoss !== undefined ? fmtP(p.stopLoss) : "—";
  const level = p.breakoutLevel !== undefined ? fmtP(p.breakoutLevel) : "—";
  const above = p.signal === "bullish";
  switch (state) {
    case "awaiting_d":
    case "in_zone":
      return (L) => L(
        `D bölgesi ${fmtP(prz.low)}–${fmtP(prz.high)}${barsAway ? `, bacak simetrisine göre yaklaşık ${barsAway} mum sonra` : ""}. Bu bir kâr hedefi değil, dönüş aranan bölgedir; dönüş pivotu oluşmadan formasyon tamamlanmış sayılmaz.`,
        `D zone ${fmtP(prz.low)}–${fmtP(prz.high)}${barsAway ? `, roughly ${barsAway} candles away by leg symmetry` : ""}. This is where a reversal is sought, not a profit target; the pattern is not complete until a reversal pivot forms.`,
      );
    case "awaiting_breakout":
      return (L) => L(
        `Şekil hazır ama teyitsiz: 4 saatlik kapanış ${level} seviyesinin ${above ? "üstüne çıkmadan" : "altına inmeden"} formasyon tamamlanmaz. Kırılırsa ölçülen hedef ${target}, stop ${stop}.`,
        `The shape is there but unconfirmed: it completes only on a 4-hour close ${above ? "above" : "below"} ${level}. If it breaks, measured target ${target}, stop ${stop}.`,
      );
    case "active":
      return (L) => L(`Teyitli ve hâlâ geçerli. Hedef ${target}, stop ${stop}.`, `Confirmed and still valid. Target ${target}, stop ${stop}.`);
    case "target_hit":
      return (L) => L(`Sonuçlandı: fiyat ${target} hedefini gördü. Yeni işlem kanıtı değildir.`, `Resolved: price reached the ${target} target. Not evidence for a new trade.`);
    case "stopped":
      return (L) => L(`Sonuçlandı: kapanış ${stop} stop seviyesini geçti.`, `Resolved: a close crossed the ${stop} stop.`);
    case "expired":
      return (L) => L("Ne hedef ne stop beklenen sürede görüldü; formasyon bayatladı.", "Neither target nor stop was reached in time; the pattern is stale.");
  }
}

function ratioLabels(p: LivePatternRaw, isForming: boolean): DetectedPattern["ratios"] {
  const r = p.ratios;
  if (!r) return [];
  const out: DetectedPattern["ratios"] = [];
  if (r.ab) out.push({ legFrom: 1, legTo: 2, label: `AB=${r.ab.toFixed(2)}·XA` });
  if (r.bc) out.push({ legFrom: 2, legTo: 3, label: `BC=${r.bc.toFixed(2)}·AB` });
  // Oluşan formasyonda CD bacağı ölçülmemiştir; yalnız D'nin ideal XA (Cypher: XC) oranı bilinir
  if (r.xd) out.push({ legFrom: 3, legTo: 4, label: `D${isForming ? "≈" : "="}${r.xd.toFixed(2)}·${p.name === "Cypher" ? "XC" : "XA"}` });
  return out;
}

/** Backend formasyonları → grafik modeli. `livePrice` yoksa son 4 saatlik kapanış kullanılır. */
export function mapLivePatterns(raws: LivePatternRaw[], candles: LiveCandle[], livePrice?: number): DetectedPattern[] {
  if (!raws.length || candles.length < 20) return [];

  // Pivotları mumlara ZAMAN ile eşle (backend'in mum dizisi ile buradaki /api/data/ohlcv dizisi
  // ayrı isteklerdir; ham index kayabilir). Son mumdan ilerideki D, bar sayısına çevrilir.
  const tsToIdx = new Map<number, number>();
  candles.forEach((c, i) => tsToIdx.set(Math.round(c.ts / 1000), i));
  const lastIdx = candles.length - 1;
  const lastTs = Math.round(candles[lastIdx].ts / 1000);
  const lastPrice = livePrice ?? candles[lastIdx].c;

  return pickPatterns(raws).map((p, pi): DetectedPattern => {
    const tfSec = tfMinutes(p.timeframe) * 60;
    const alignIdx = (v: { index: number; time?: number }): number => {
      const t = Number(v.time ?? 0);
      if (t > lastTs) return lastIdx + Math.max(1, Math.round((t - lastTs) / tfSec));
      return tsToIdx.get(t) ?? v.index;
    };
    const state = lifecycleOf(p);
    const isForming = state === "awaiting_d" || state === "in_zone";
    const entries = Object.entries(p.points)
      .filter(([, v]) => Number.isFinite(v.index) && v.price > 0)
      .map(([k, v]) => [k, { ...v, index: alignIdx(v) }] as [string, { index: number; price: number }]);
    const pivotEntries = (isForming ? entries.filter(([k]) => k !== "D") : entries).sort((a, b) => a[1].index - b[1].index);
    const dPoint = entries.find(([k]) => k === "D")?.[1];
    const lastPivot = pivotEntries[pivotEntries.length - 1][1];

    const start = Math.max(0, pivotEntries[0][1].index - CONTEXT_BARS);
    const resolvedIdx = p.resolvedAt !== undefined ? tsToIdx.get(p.resolvedAt) : undefined;
    // Geçerli formasyonda grafik bugüne kadar uzanır; sonuçlananda sonucun görüldüğü bara kadar
    const end = Math.min(lastIdx, resolvedIdx !== undefined ? resolvedIdx + CONTEXT_BARS : lastIdx);
    const projIdx = isForming && dPoint ? dPoint.index : lastPivot.index;
    const projPrice = p.projected?.price ?? dPoint?.price ?? lastPivot.price;
    const prz = p.prz ?? { low: projPrice, high: projPrice };

    const invalidation = p.invalidation ?? p.stopLoss;
    // Bozulma kapanışla ölçülür (sunucu); koşan mumun anlık fiyatı tek başına bozmaz
    const broken = state === "stopped";
    const cardPrice = isForming ? projPrice : state === "awaiting_breakout" ? p.breakoutLevel : p.targetPrice;

    return {
      id: `${p.name}-${p.signal}-${lastPivot.index}-${pi}`,
      name: (L) => L(p.nameTr, p.name),
      tf: p.timeframe,
      dirUp: p.signal === "bullish",
      fit: Math.max(0, Math.min(100, p.confidence)),
      state,
      isProjection: isForming,
      status: (L) => L(...STATUS_TEXT[state]),
      priceLabel: (L) => L(...PRICE_LABEL(state)),
      targetPrice: cardPrice !== undefined ? fmtP(cardPrice) : "—",
      targetNote: noteFor(p, state, prz, Math.max(0, projIdx - lastIdx)),
      pivots: pivotEntries.map(([tag, v]) => ({ i: v.index - start, p: v.price, tag })),
      projected: { i: projIdx - start, p: projPrice },
      przLow: prz.low,
      przHigh: prz.high,
      ratios: ratioLabels(p, isForming),
      candles: candles.slice(start, end + 1).map(({ o, h, l, c, ts }) => ({ o, h, l, c, t: Math.round(ts / 1000) })),
      invalidation,
      broken,
      lastPrice: FINISHED.has(state) ? undefined : lastPrice,
      targetLevel: isForming ? undefined : p.targetPrice,
      breakoutLevel: p.breakoutLevel,
    };
  });
}

// ── Pattern chart (inside modal) ───────────────────────────────────────────

function PatternChart({ pat }: { pat: DetectedPattern }) {
  const { L } = useNeuralLocale();
  const W = 860, H = 380, PAD = 16, PAD_R = 104;
  const { isProjection } = pat;
  const total = Math.max(isProjection ? pat.projected.i + 4 : 0, pat.candles.length + 2);
  const [hover, setHover] = useState<{ x: number; y: number } | null>(null);

  let lo = Math.min(...pat.candles.map((c) => c.l), isProjection ? pat.przLow : Infinity);
  let hi = Math.max(...pat.candles.map((c) => c.h), isProjection ? pat.przHigh : -Infinity);
  // bozulma + gerçek hedef çizgileri görünür kalsın; aralığı en fazla %35 genişletsinler
  for (const lvl of [pat.invalidation, pat.targetLevel, pat.breakoutLevel]) {
    if (Number.isFinite(lvl)) {
      const range = hi - lo || 1;
      if (lvl! < lo) lo = Math.max(lvl!, lo - range * 0.35);
      if (lvl! > hi) hi = Math.min(lvl!, hi + range * 0.35);
    }
  }
  const vpad = (hi - lo) * 0.08;
  lo -= vpad; hi += vpad;

  const toY = (p: number) => PAD + (1 - (p - lo) / (hi - lo)) * (H - PAD * 2);
  const toX = (i: number) => PAD + (i / total) * (W - PAD - PAD_R);
  const fromY = (y: number) => lo + (1 - (y - PAD) / (H - PAD * 2)) * (hi - lo);
  const fromX = (x: number) => ((x - PAD) / (W - PAD - PAD_R)) * total;

  const lastPivot = pat.pivots[pat.pivots.length - 1];
  const invY = Number.isFinite(pat.invalidation) ? toY(pat.invalidation!) : null;
  const tpY =
    Number.isFinite(pat.targetLevel) && pat.targetLevel! > lo && pat.targetLevel! < hi
      ? toY(pat.targetLevel!)
      : null;
  const nowY =
    Number.isFinite(pat.lastPrice) && pat.lastPrice! > lo && pat.lastPrice! < hi
      ? toY(pat.lastPrice!)
      : null;

  const breakY = Number.isFinite(pat.breakoutLevel) ? toY(pat.breakoutLevel!) : null;

  // Demo mumlarında zaman yoksa sentetik üret (son bar = şimdi varsayımı)
  const tfSec = tfMinutes(pat.tf) * 60;
  const timeAt = (i: number): number | null => {
    const c = pat.candles[Math.min(i, pat.candles.length - 1)];
    if (c?.t) return c.t + (i > pat.candles.length - 1 ? (i - (pat.candles.length - 1)) * tfSec : 0);
    const nowS = Math.floor(Date.now() / 1000);
    return nowS - (pat.candles.length - 1 - i) * tfSec;
  };

  // ── Hover crosshair hesapları ──
  const hoverInfo = (() => {
    if (!hover) return null;
    const iRaw = Math.round(fromX(hover.x));
    if (iRaw < 0 || iRaw > total) return null;
    const i = Math.max(0, Math.min(iRaw, total));
    const snapX = toX(i);
    const candle = i < pat.candles.length ? pat.candles[i] : null;
    const t = timeAt(i);
    return { i, snapX, candle, t, price: fromY(hover.y), y: hover.y };
  })();

  const onMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    setHover({ x: ((e.clientX - r.left) / r.width) * W, y: ((e.clientY - r.top) / r.height) * H });
  };

  // pivot polyline
  const pivotPath = pat.pivots.map((pv, i) => `${i === 0 ? "M" : "L"} ${toX(pv.i)} ${toY(pv.p)}`).join(" ");
  const projPath = `M ${toX(lastPivot.i)} ${toY(lastPivot.p)} L ${toX(pat.projected.i)} ${toY(pat.projected.p)}`;

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="h-auto w-full min-w-[640px] cursor-crosshair"
      role="img"
      aria-label={pat.name(L)}
      onMouseMove={onMove}
      onMouseLeave={() => setHover(null)}
    >
      {/* candles */}
      {pat.candles.map((c, i) => {
        const x = toX(i);
        const up = c.c >= c.o;
        const col = up ? "#34D399" : "#F87171";
        const cw = (W - PAD - PAD_R) / total;
        return (
          <motion.g key={i} initial={{ opacity: 0 }} animate={{ opacity: 0.65 }} transition={{ delay: Math.min(i * 0.015, 0.5) }}>
            <line x1={x} x2={x} y1={toY(c.h)} y2={toY(c.l)} stroke={col} strokeOpacity="0.5" strokeWidth="1" />
            <rect x={x - cw * 0.26} y={toY(Math.max(c.o, c.c))} width={cw * 0.52} height={Math.max(1, Math.abs(toY(c.o) - toY(c.c)))} fill={col} fillOpacity="0.6" rx="0.5" />
          </motion.g>
        );
      })}

      {/* PRZ zone (yalnız D beklenirken) */}
      {isProjection && <motion.rect
        x={toX(pat.projected.i) - 34}
        y={toY(pat.przHigh)}
        width={68}
        height={Math.max(3, toY(pat.przLow) - toY(pat.przHigh))}
        rx="4"
        fill={pat.dirUp ? "rgba(52,211,153,0.12)" : "rgba(248,113,113,0.12)"}
        stroke={pat.dirUp ? "#34D399" : "#F87171"}
        strokeOpacity="0.45"
        strokeDasharray="4 3"
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 1.2, duration: 0.5 }}
      />}

      {/* pivot legs */}
      <motion.path
        d={pivotPath}
        fill="none"
        stroke="#7DAAFF"
        strokeWidth="1.8"
        strokeLinejoin="round"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 1, ease: "easeInOut", delay: 0.3 }}
      />

      {/* projected leg */}
      {isProjection && <motion.path
        d={projPath}
        fill="none"
        stroke={pat.dirUp ? "#34D399" : "#F87171"}
        strokeWidth="1.6"
        strokeDasharray="6 5"
        initial={{ pathLength: 0, opacity: 0 }}
        animate={{ pathLength: 1, opacity: 0.9 }}
        transition={{ delay: 1.1, duration: 0.8 }}
      />}

      {/* D target: pulsing rings + label */}
      {isProjection && <g>
        <circle cx={toX(pat.projected.i)} cy={toY(pat.projected.p)} r="4.5" fill={pat.dirUp ? "#34D399" : "#F87171"} />
        <text x={toX(pat.projected.i) + 12} y={toY(pat.projected.p) - 10} fill={pat.dirUp ? "#34D399" : "#F87171"} fontSize="13" fontWeight="700">
          D? {fmtP(pat.projected.p)}
        </text>
        <text x={toX(pat.projected.i) + 12} y={toY(pat.projected.p) + 6} fill="#B8C2D4" fontSize="13">
          {L("olası dönüş", "may turn here")}
        </text>
      </g>}

      {/* boyun / kenar: formasyonu tamamlayan (tamamlamış) kırılım seviyesi */}
      {breakY !== null && (
        <g>
          <line x1={PAD} x2={W - PAD_R + 62} y1={breakY} y2={breakY} stroke="#FBBF24" strokeOpacity="0.8" strokeWidth="1.2" strokeDasharray="6 4" />
          <text x={W - PAD_R - 4} y={breakY - 5} textAnchor="end" fill="#FBBF24" fontSize="13">
            {L("Kırılım seviyesi", "Break level")} {fmtP(pat.breakoutLevel!)}
          </text>
        </g>
      )}

      {/* GERÇEK HEDEF çizgisi (yalnız tamamlanmış formasyon — D bölgesi değil) */}
      {tpY !== null && (
        <g>
          <motion.line
            x1={PAD} x2={W - PAD_R + 62} y1={tpY} y2={tpY}
            stroke="#34D399" strokeWidth="1.4" strokeDasharray="7 5"
            initial={{ opacity: 0 }}
            animate={{ opacity: 0.9 }}
          />
          <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.0 }}>
            <rect x={PAD + 2} y={tpY - 26} width={132} height={22} rx="11" fill="#04060C" stroke="#34D399" strokeOpacity="0.6" strokeWidth="0.6" />
            <text x={PAD + 8} y={tpY - 10.5} fill="#34D399" fontSize="13" fontWeight="700">
              {L("Hedef", "Target")} {fmtP(pat.targetLevel!)}
            </text>
          </motion.g>
        </g>
      )}

      {/* pivot dots + tags */}
      {pat.pivots.map((pv, i) => (
        <motion.g key={pv.tag} initial={{ opacity: 0, scale: 0 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.35 + i * 0.18, type: "spring", stiffness: 300, damping: 16 }}>
          <circle cx={toX(pv.i)} cy={toY(pv.p)} r="4" fill="#04060C" stroke="#7DAAFF" strokeWidth="1.6" />
          <text x={toX(pv.i)} y={toY(pv.p) - 9} textAnchor="middle" fill="#F4F8FF" fontSize="13" fontWeight="700">
            {pv.tag}
          </text>
        </motion.g>
      ))}

      {/* current price line (subtle) */}
      {nowY !== null && (
        <g>
          <line x1={PAD} x2={W - PAD_R + 62} y1={nowY} y2={nowY} stroke="#F4F8FF" strokeOpacity="0.35" strokeWidth="1" strokeDasharray="2 4" />
          <text x={W - 4} y={nowY - 4} textAnchor="end" fill="#F4F8FF" fillOpacity="0.75" fontSize="13">
            {L("Şimdi", "Now")} {fmtP(pat.lastPrice!)}
          </text>
        </g>
      )}

      {/* PATTERN BROKE — bozulma çizgisi */}
      {invY !== null && (
        <g>
          <line x1={PAD} x2={W - PAD_R + 62} y1={invY} y2={invY} stroke="#F87171" strokeWidth="1.4" strokeDasharray={pat.broken ? undefined : "8 5"} />
          {/* label */}
          <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.9 }}>
            <rect x={PAD + 2} y={invY - 26} width={pat.broken ? 150 : 210} height={22} rx="11" fill="#04060C" stroke="#F87171" strokeOpacity="0.6" strokeWidth="0.6" />
            <text x={PAD + 8} y={invY - 10.5} fill="#F87171" fontSize="13" fontWeight="700">
              {pat.broken
                ? `${L("Bozuldu", "Broken")} · ${fmtP(pat.invalidation!)}`
                : `${fmtP(pat.invalidation!)} ${pat.dirUp ? L("altında bozulur", "and below breaks it") : L("üstünde bozulur", "and above breaks it")}`}
            </text>
          </motion.g>
        </g>
      )}

      {/* fib ratio labels on legs */}
      {pat.ratios.filter((r) => r.label).map((r, i) => {
        const a = pat.pivots[r.legFrom] ?? pat.pivots[pat.pivots.length - 1];
        const b = r.legTo < pat.pivots.length ? pat.pivots[r.legTo] : { i: pat.projected.i, p: pat.projected.p };
        const mx = (toX(a.i) + toX(b.i)) / 2;
        const my = (toY(a.p) + toY(b.p)) / 2;
        return (
          <motion.text key={r.label} x={mx} y={my - 8} textAnchor="middle" fill="#B8C2D4" fontSize="13"
            initial={{ opacity: 0 }} animate={{ opacity: 0.9 }} transition={{ delay: 1.3 + i * 0.15 }}>
            {r.label}
          </motion.text>
        );
      })}

      {/* ── HOVER CROSSHAIR: fiyat + tarih + mum OHLC ── */}
      {hoverInfo && (
        <g pointerEvents="none">
          {/* dikey çizgi (mum hizasına yapışır) */}
          <line x1={hoverInfo.snapX} x2={hoverInfo.snapX} y1={PAD} y2={H - PAD}
            stroke="#F4F8FF" strokeOpacity="0.35" strokeWidth="0.8" strokeDasharray="3 3" />
          {/* yatay çizgi (imleç fiyatı) */}
          <line x1={PAD} x2={W - PAD_R + 62} y1={hoverInfo.y} y2={hoverInfo.y}
            stroke="#F4F8FF" strokeOpacity="0.3" strokeWidth="0.8" strokeDasharray="3 3" />
          {/* sağda fiyat rozeti */}
          <g>
            <rect x={W - PAD_R + 40} y={hoverInfo.y - 9} width={PAD_R - 44} height={18} rx="3"
              fill="#483748" fillOpacity="0.92" stroke="#F4F8FF" strokeOpacity="0.5" strokeWidth="0.6" />
            <text x={W - PAD_R + 46} y={hoverInfo.y + 3.5} fill="#F4F8FF" fontSize="13"
              fontWeight="700">
              {fmtP(hoverInfo.price)}
            </text>
          </g>
          {/* altta tarih rozeti */}
          {hoverInfo.t !== null && (
            <g>
              <rect x={Math.min(Math.max(hoverInfo.snapX - 38, PAD), W - PAD_R - 40)} y={H - PAD - 16}
                width={76} height={15} rx="3"
                fill="#483748" fillOpacity="0.92" stroke="#F4F8FF" strokeOpacity="0.5" strokeWidth="0.6" />
              <text x={Math.min(Math.max(hoverInfo.snapX - 38, PAD), W - PAD_R - 40) + 38} y={H - PAD - 5}
                textAnchor="middle" fill="#F4F8FF" fontSize="13" fontWeight="700">
                {fmtT(hoverInfo.t)}{hoverInfo.candle ? "" : " ?"}
              </text>
            </g>
          )}
          {/* mumun üstünde OHLC bilgi çipi */}
          {hoverInfo.candle && (() => {
            const c = hoverInfo.candle;
            const up = c.c >= c.o;
            const boxX = Math.min(Math.max(hoverInfo.snapX - 92, PAD), W - PAD_R - 306);
            return (
              <g>
                <rect x={boxX} y={PAD + 2} width={300} height={22} rx="11"
                  fill="#04060C" fillOpacity="0.94" stroke={up ? "#34D399" : "#F87171"} strokeOpacity="0.45" strokeWidth="0.7" />
                <text x={boxX + 7} y={PAD + 17} fontSize="13" fill={up ? "#34D399" : "#F87171"}>
                  {`${L("Açılış", "Open")} ${fmtP(c.o)}  ${L("Kapanış", "Close")} ${fmtP(c.c)}`}
                </text>
              </g>
            );
          })()}
          {/* mum vurgusu */}
          {hoverInfo.candle && (
            <rect
              x={hoverInfo.snapX - ((W - PAD - PAD_R) / total) * 0.4}
              y={toY(hoverInfo.candle.h) - 2}
              width={((W - PAD - PAD_R) / total) * 0.8}
              height={Math.max(4, toY(hoverInfo.candle.l) - toY(hoverInfo.candle.h) + 4)}
              rx="2" fill="none" stroke="#F4F8FF" strokeOpacity="0.55" strokeWidth="0.8"
            />
          )}
        </g>
      )}
    </svg>
  );
}

// ── List + modal ───────────────────────────────────────────────────────────

export default function PatternsPanel({ patterns, scanned, loading, symbol }: { patterns: DetectedPattern[]; scanned: boolean; loading?: boolean; symbol?: string }) {
  const { L } = useNeuralLocale();
  const [sel, setSel] = useState<DetectedPattern | null>(null);
  const dialogPanel = useRef<HTMLDivElement>(null);
  useDialogFocus(sel !== null, dialogPanel);
  useOverlayFeedback(sel !== null);

  // ESC ile kapat — ModelDetailModal ile aynı davranış
  useEffect(() => {
    if (!sel) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSel(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sel]);

  return (
    <>
      <div className="space-y-2.5">
        {patterns.length === 0 && (
          <NoData loading={loading}>
            {scanned ? L("4 saatlik grafikte şu an tespit edilen şekil yok.", "No shape is showing on the 4-hour chart right now.") : undefined}
          </NoData>
        )}
        {patterns.map((p) => (
          <button key={p.id} type="button" onClick={() => setSel(p)} className="flex w-full items-center gap-3 rounded-2xl bg-raised p-4 text-left transition-colors hover:bg-overlay">
            <DirIcon dir={p.dirUp ? "BUY" : "SELL"} size={24} />
            <span className="min-w-0 flex-1">
              <span className="block font-semibold">{p.name(L)}</span>
              <span className={`block text-sm ${p.broken ? "text-down" : p.state === "active" ? "text-up" : "text-ink-2"}`}>{p.status(L)}</span>
            </span>
            <span className="shrink-0 text-right">
              <span className="block text-sm text-ink-2">{p.priceLabel(L)}</span>
              <span className="block font-semibold tabular-nums">{p.targetPrice}</span>
            </span>
          </button>
        ))}
      </div>
      <div className="mt-5 border-t border-line/10 pt-5">
        <ShadowAccuracyCard symbol={symbol} sources={["pattern"]} />
      </div>

      {/* detail modal — portal: transform'lu ata elemanlar position:fixed'i
          kırdığı için body'ye render edilir; modal her zaman viewport ortasında */}
      {typeof document !== "undefined" &&
        createPortal(
      <AnimatePresence>
        {sel && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-[90] flex items-center justify-center bg-[#020307]/75 p-4"
            onClick={() => setSel(null)}
            role="dialog"
            aria-modal="true"
            aria-label={sel.name(L)}
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.97, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.98, y: 10, transition: { duration: DURATION.quick } }}
              transition={SPRING.snappy}
              ref={dialogPanel}
              tabIndex={-1}
              onClick={(e) => e.stopPropagation()}
              className="max-h-[92vh] outline-none w-[min(96vw,1000px)] overflow-y-auto rounded-3xl bg-panel shadow-elev-3"
            >
              <div className="sticky top-0 z-10 flex items-center gap-3 bg-panel px-5 py-4">
                <DirIcon dir={sel.dirUp ? "BUY" : "SELL"} size={26} />
                <div className="min-w-0 flex-1">
                  <h2 className="font-display !text-xl font-bold">{sel.name(L)}</h2>
                  <p className={`text-[15px] ${sel.broken ? "text-down" : "text-ink-2"}`}>{sel.status(L)} · {L(timeframeLabel(sel.tf, true), sel.tf)}</p>
                </div>
                <button type="button" onClick={() => setSel(null)} aria-label={L("Kapat", "Close")} className="flex h-11 w-11 items-center justify-center rounded-full text-ink-2 hover:bg-raised hover:text-ink">
                  <X size={20} aria-hidden />
                </button>
              </div>
              <div className="px-5 pb-6">
                <div className="overflow-x-auto rounded-2xl bg-canvas p-3" tabIndex={0} role="region" aria-label={L("Şeklin grafiği", "Chart of the shape")}>
                  <PatternChart pat={sel} />
                </div>
                <dl className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
                  {([
                    [sel.priceLabel(L), sel.targetPrice],
                    [L("Bozulma fiyatı", "Breaks at"), sel.invalidation !== undefined ? fmtP(sel.invalidation) : "—"],
                    [L("Şu anki fiyat", "Price now"), sel.lastPrice !== undefined ? fmtP(sel.lastPrice) : "—"],
                    [L("Şekle benzerlik", "Match to the shape"), wholePercent(sel.fit)],
                  ] as const).map(([label, value]) => (
                    <div key={label}>
                      <dt className="text-sm text-ink-2">{label}</dt>
                      <dd className="text-lg font-semibold tabular-nums">{value}</dd>
                    </div>
                  ))}
                </dl>
                <p className="mt-2 text-sm text-ink-2">{L("Benzerlik oranı başarı olasılığı değildir.", "The match is not a probability of success.")}</p>

                <p className="mt-4 text-[15px] leading-relaxed">
                  {sel.targetNote(L)}
                  {sel.invalidation !== undefined && !sel.broken && !FINISHED.has(sel.state) && (
                    <span className="text-ink-2">
                      {" "}{L(
                        `4 saatlik mum ${fmtP(sel.invalidation)} seviyesinin ${sel.dirUp ? "altında" : "üstünde"} kapanırsa formasyon bozulur (kırmızı çizgi); fitil yetmez.`,
                        `A 4-hour close ${sel.dirUp ? "below" : "above"} ${fmtP(sel.invalidation)} breaks the pattern (red line); a wick is not enough.`
                      )}
                    </span>
                  )}
                </p>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>,
          document.body
        )}
    </>
  );
}

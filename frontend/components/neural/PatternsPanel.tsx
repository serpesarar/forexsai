"use client";

/**
 * PatternsPanel — "Tespit Edilen Formasyonlar" list + detail modal.
 * Each detected pattern row opens a chart: pivot points (X-A-B-C-D)
 * are marked on the candles, legs draw themselves in, fib ratios label
 * the legs, and a comet repeatedly glides from C toward the PROJECTED
 * D completion zone (PRZ) which pulses with target rings + price tag.
 */

import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useOverlayFeedback } from "@/lib/feedback";
import { DURATION, SPRING } from "@/lib/feedback/tokens";
import { Shapes, X } from "lucide-react";
import { useNeuralLocale, type LFn } from "./i18n";
import type { LivePatternRaw, LiveCandle, PatternLifecycle } from "@/lib/api/neural";
import { NoData } from "./panels";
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
  p >= 1000 ? p.toLocaleString("en-US", { maximumFractionDigits: 0 }) : p.toFixed(2);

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
  active: ["TEYİTLİ · GEÇERLİ", "CONFIRMED · ACTIVE"],
  awaiting_breakout: ["KIRILIM BEKLENİYOR", "AWAITING BREAKOUT"],
  awaiting_d: ["D AYAĞI BEKLENİYOR", "AWAITING D LEG"],
  in_zone: ["FİYAT D BÖLGESİNDE", "PRICE IN D ZONE"],
  target_hit: ["HEDEFE ULAŞTI ✓", "TARGET REACHED ✓"],
  stopped: ["BOZULDU ✗", "BROKEN ✗"],
  expired: ["SÜRESİ DOLDU", "EXPIRED"],
};

/** Karttaki ana fiyatın ne olduğu. */
const PRICE_LABEL = (state: PatternLifecycle): [string, string] =>
  state === "awaiting_d" || state === "in_zone" ? ["D BÖLGESİ", "D ZONE"]
    : state === "awaiting_breakout" ? ["KIRILIM SEVİYESİ", "BREAK LEVEL"] : ["HEDEF", "TARGET"];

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
      className="w-full h-auto cursor-crosshair"
      role="img"
      aria-label={pat.name(L)}
      onMouseMove={onMove}
      onMouseLeave={() => setHover(null)}
    >
      {/* candles */}
      {pat.candles.map((c, i) => {
        const x = toX(i);
        const up = c.c >= c.o;
        const col = up ? "#34d399" : "#f87171";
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
        stroke={pat.dirUp ? "#34d399" : "#f87171"}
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
        stroke="#22d3ee"
        strokeWidth="1.8"
        strokeLinejoin="round"
        style={{ filter: "drop-shadow(0 0 5px rgba(34,211,238,0.7))" }}
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 1, ease: "easeInOut", delay: 0.3 }}
      />

      {/* projected leg */}
      {isProjection && <motion.path
        d={projPath}
        fill="none"
        stroke={pat.dirUp ? "#34d399" : "#f87171"}
        strokeWidth="1.6"
        strokeDasharray="6 5"
        initial={{ pathLength: 0, opacity: 0 }}
        animate={{ pathLength: 1, opacity: 0.9 }}
        transition={{ delay: 1.1, duration: 0.8 }}
      />}

      {/* comet gliding toward D (only for forming patterns) */}
      {isProjection && (
        <>
          <motion.circle
            r="4"
            fill="#fff"
            style={{ filter: `drop-shadow(0 0 8px ${pat.dirUp ? "#34d399" : "#f87171"})` }}
            initial={{ cx: toX(lastPivot.i), cy: toY(lastPivot.p), opacity: 0 }}
            animate={{
              cx: [toX(lastPivot.i), toX(pat.projected.i)],
              cy: [toY(lastPivot.p), toY(pat.projected.p)],
              opacity: [0, 1, 1, 0.2],
            }}
            transition={{ repeat: Infinity, duration: 2.2, delay: 1.6, repeatDelay: 0.8, ease: "easeInOut" }}
          />
          {/* comet tail */}
          <motion.circle
            r="8"
            fill={pat.dirUp ? "rgba(52,211,153,0.25)" : "rgba(248,113,113,0.25)"}
            initial={{ cx: toX(lastPivot.i), cy: toY(lastPivot.p), opacity: 0 }}
            animate={{
              cx: [toX(lastPivot.i), toX(pat.projected.i)],
              cy: [toY(lastPivot.p), toY(pat.projected.p)],
              opacity: [0, 0.8, 0.8, 0],
            }}
            transition={{ repeat: Infinity, duration: 2.2, delay: 1.55, repeatDelay: 0.8, ease: "easeInOut" }}
          />
        </>
      )}

      {/* D target: pulsing rings + label */}
      {isProjection && <g>
          <>
            <motion.circle
              cx={toX(pat.projected.i)} cy={toY(pat.projected.p)} r="7" fill="none"
              stroke={pat.dirUp ? "#34d399" : "#f87171"} strokeWidth="1.4"
              animate={{ r: [7, 18], opacity: [0.9, 0] }}
              transition={{ repeat: Infinity, duration: 1.8, delay: 1.4 }}
            />
            <motion.circle
              cx={toX(pat.projected.i)} cy={toY(pat.projected.p)} r="7" fill="none"
              stroke={pat.dirUp ? "#34d399" : "#f87171"} strokeWidth="1"
              animate={{ r: [7, 26], opacity: [0.5, 0] }}
              transition={{ repeat: Infinity, duration: 1.8, delay: 2.1 }}
            />
          </>
        <circle cx={toX(pat.projected.i)} cy={toY(pat.projected.p)} r="4.5" fill={pat.dirUp ? "#34d399" : "#f87171"} style={{ filter: `drop-shadow(0 0 8px ${pat.dirUp ? "#34d399" : "#f87171"})` }} />
        <text x={toX(pat.projected.i) + 12} y={toY(pat.projected.p) - 10} fill={pat.dirUp ? "#6ee7b7" : "#fca5a5"} fontSize="10" fontFamily="monospace" fontWeight="700" letterSpacing="0.08em">
          D? {fmtP(pat.projected.p)}
        </text>
        <text x={toX(pat.projected.i) + 12} y={toY(pat.projected.p) + 4} fill="#8B93A3" fontSize="8" fontFamily="monospace">
          {L("dönüş bölgesi (PRZ)", "reversal zone")}
        </text>
      </g>}

      {/* boyun / kenar: formasyonu tamamlayan (tamamlamış) kırılım seviyesi */}
      {breakY !== null && (
        <g>
          <line x1={PAD} x2={W - PAD_R + 62} y1={breakY} y2={breakY} stroke="#fbbf24" strokeOpacity="0.8" strokeWidth="1.2" strokeDasharray="6 4" />
          <text x={W - PAD_R - 4} y={breakY - 5} textAnchor="end" fill="#fcd34d" fontSize="9" fontFamily="monospace">
            {L("KIRILIM SEVİYESİ", "BREAK LEVEL")} {fmtP(pat.breakoutLevel!)}
          </text>
        </g>
      )}

      {/* GERÇEK HEDEF çizgisi (yalnız tamamlanmış formasyon — D bölgesi değil) */}
      {tpY !== null && (
        <g>
          <motion.line
            x1={PAD} x2={W - PAD_R + 62} y1={tpY} y2={tpY}
            stroke="#34d399" strokeWidth="1.4" strokeDasharray="7 5"
            initial={{ opacity: 0 }}
            animate={{ opacity: [0.55, 0.9, 0.55] }}
            transition={{ repeat: Infinity, duration: 2.2, ease: "easeInOut" }}
            style={{ filter: "drop-shadow(0 0 5px rgba(52,211,153,0.8))" }}
          />
          <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.0 }}>
            <rect x={PAD + 2} y={tpY - 22} width={132} height={16} rx="3" fill="rgba(6,78,59,0.55)" stroke="#34d399" strokeOpacity="0.6" strokeWidth="0.6" />
            <text x={PAD + 8} y={tpY - 10.5} fill="#a7f3d0" fontSize="9" fontFamily="monospace" fontWeight="700" letterSpacing="0.08em">
              ◎ {L("HEDEF", "TARGET")} {fmtP(pat.targetLevel!)}
            </text>
          </motion.g>
        </g>
      )}

      {/* pivot dots + tags */}
      {pat.pivots.map((pv, i) => (
        <motion.g key={pv.tag} initial={{ opacity: 0, scale: 0 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.35 + i * 0.18, type: "spring", stiffness: 300, damping: 16 }}>
          <circle cx={toX(pv.i)} cy={toY(pv.p)} r="4" fill="#0a0f1c" stroke="#22d3ee" strokeWidth="1.6" />
          <text x={toX(pv.i)} y={toY(pv.p) - 9} textAnchor="middle" fill="#67e8f9" fontSize="11" fontFamily="monospace" fontWeight="700">
            {pv.tag}
          </text>
        </motion.g>
      ))}

      {/* current price line (subtle) */}
      {nowY !== null && (
        <g>
          <line x1={PAD} x2={W - PAD_R + 62} y1={nowY} y2={nowY} stroke="#67e8f9" strokeOpacity="0.35" strokeWidth="1" strokeDasharray="2 4" />
          <text x={W - 4} y={nowY - 4} textAnchor="end" fill="#67e8f9" fillOpacity="0.75" fontSize="8" fontFamily="monospace">
            {L("ŞİMDİ", "NOW")} {fmtP(pat.lastPrice!)}
          </text>
        </g>
      )}

      {/* PATTERN BROKE — kırmızı lazer bozulma çizgisi */}
      {invY !== null && (
        <g>
          {/* laser glow underlay */}
          <motion.line
            x1={PAD} x2={W - PAD_R + 62} y1={invY} y2={invY}
            stroke="#ef4444" strokeWidth="6" strokeLinecap="round"
            initial={{ opacity: 0 }}
            animate={{ opacity: pat.broken ? [0.22, 0.4, 0.22] : [0.1, 0.26, 0.1] }}
            transition={{ repeat: Infinity, duration: 1.6, ease: "easeInOut" }}
            style={{ filter: "blur(3px)" }}
          />
          {/* laser core */}
          <motion.line
            x1={PAD} x2={W - PAD_R + 62} y1={invY} y2={invY}
            stroke={pat.broken ? "#ff2d2d" : "#ef4444"} strokeWidth="1.6"
            strokeDasharray={pat.broken ? undefined : "12 7"}
            initial={{ opacity: 0 }}
            animate={{ opacity: pat.broken ? 1 : [0.6, 1, 0.6], strokeDashoffset: pat.broken ? 0 : [0, -38] }}
            transition={{ repeat: Infinity, duration: 1.6, ease: "linear" }}
            style={{ filter: "drop-shadow(0 0 6px rgba(239,68,68,0.95)) drop-shadow(0 0 14px rgba(239,68,68,0.45))" }}
          />
          {/* label */}
          <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.9 }}>
            <rect x={PAD + 2} y={invY - 22} width={pat.broken ? 168 : 208} height={16} rx="3" fill="rgba(127,29,29,0.55)" stroke="#ef4444" strokeOpacity="0.6" strokeWidth="0.6" />
            <text x={PAD + 8} y={invY - 10.5} fill="#fecaca" fontSize="9" fontFamily="monospace" fontWeight="700" letterSpacing="0.08em">
              {pat.broken
                ? `✗ ${L("BOZULDU", "BROKEN")} · ${fmtP(pat.invalidation!)}`
                : `⚠ ${fmtP(pat.invalidation!)} ${pat.dirUp ? L("ALTI", "BELOW") : L("ÜSTÜ", "ABOVE")} = ${L("BOZULUR", "BROKEN")}`}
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
          <motion.text key={r.label} x={mx} y={my - 8} textAnchor="middle" fill="#B0B8C5" fontSize="8.5" fontFamily="monospace"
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
            stroke="#67e8f9" strokeOpacity="0.35" strokeWidth="0.8" strokeDasharray="3 3" />
          {/* yatay çizgi (imleç fiyatı) */}
          <line x1={PAD} x2={W - PAD_R + 62} y1={hoverInfo.y} y2={hoverInfo.y}
            stroke="#67e8f9" strokeOpacity="0.3" strokeWidth="0.8" strokeDasharray="3 3" />
          {/* sağda fiyat rozeti */}
          <g>
            <rect x={W - PAD_R + 40} y={hoverInfo.y - 9} width={PAD_R - 44} height={18} rx="3"
              fill="#0e7490" fillOpacity="0.92" stroke="#67e8f9" strokeOpacity="0.5" strokeWidth="0.6" />
            <text x={W - PAD_R + 46} y={hoverInfo.y + 3.5} fill="#e0f2fe" fontSize="9.5"
              fontFamily="monospace" fontWeight="700">
              {fmtP(hoverInfo.price)}
            </text>
          </g>
          {/* altta tarih rozeti */}
          {hoverInfo.t !== null && (
            <g>
              <rect x={Math.min(Math.max(hoverInfo.snapX - 38, PAD), W - PAD_R - 40)} y={H - PAD - 16}
                width={76} height={15} rx="3"
                fill="#0e7490" fillOpacity="0.92" stroke="#67e8f9" strokeOpacity="0.5" strokeWidth="0.6" />
              <text x={Math.min(Math.max(hoverInfo.snapX - 38, PAD), W - PAD_R - 40) + 38} y={H - PAD - 5}
                textAnchor="middle" fill="#e0f2fe" fontSize="9" fontFamily="monospace" fontWeight="700">
                {fmtT(hoverInfo.t)}{hoverInfo.candle ? "" : " ?"}
              </text>
            </g>
          )}
          {/* mumun üstünde OHLC bilgi çipi */}
          {hoverInfo.candle && (() => {
            const c = hoverInfo.candle;
            const up = c.c >= c.o;
            const boxX = Math.min(Math.max(hoverInfo.snapX - 92, PAD), W - PAD_R - 190);
            return (
              <g>
                <rect x={boxX} y={PAD + 2} width={184} height={17} rx="4"
                  fill="#0a0f1c" fillOpacity="0.94" stroke={up ? "#34d399" : "#f87171"} strokeOpacity="0.45" strokeWidth="0.7" />
                <text x={boxX + 7} y={PAD + 14} fontSize="8.5" fontFamily="monospace" fill={up ? "#6ee7b7" : "#fca5a5"} letterSpacing="0.03em">
                  {`A:${fmtP(c.o)} Y:${fmtP(c.h)} D:${fmtP(c.l)} K:${fmtP(c.c)}`}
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
              rx="2" fill="none" stroke="#67e8f9" strokeOpacity="0.55" strokeWidth="0.8"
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
            {scanned ? L("4 saatlik grafikte şu an tespit edilen formasyon yok.", "No pattern is detected on the 4-hour chart right now.") : undefined}
          </NoData>
        )}
        {patterns.map((p, i) => (
          <motion.button
            key={p.id}
            type="button"
            onClick={() => setSel(p)}
            initial={{ opacity: 0, y: 14 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            whileHover={{ scale: 1.015, y: -1 }}
            transition={{ delay: i * 0.09, duration: 0.45 }}
            className="group flex w-full items-center gap-3.5 rounded-xl border border-white/[0.06] bg-white/[0.02] px-4 py-3 text-left transition-all hover:border-cyan-400/30 hover:bg-white/[0.04]"
          >
            <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border ${
              p.dirUp ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400" : "border-red-500/30 bg-red-500/10 text-red-400"
            }`}>
              <Shapes size={16} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="flex items-center gap-2">
                <span className="text-[13px] font-medium text-gray-200">{p.name(L)}</span>
                <span className="rounded border border-white/10 px-1.5 py-0.5 font-mono text-[8px] tracking-[0.2em] text-gray-500">{p.tf}</span>
              </span>
              <span className="mt-1.5 flex items-center gap-2">
                <span className="h-1 w-24 overflow-hidden rounded-full bg-white/[0.06]">
                  <motion.span
                    className={`block h-full rounded-full ${p.dirUp ? "bg-emerald-400/80" : "bg-red-400/80"}`}
                    initial={{ width: 0 }}
                    whileInView={{ width: `${p.fit}%` }}
                    viewport={{ once: true }}
                    transition={{ duration: 0.9, delay: 0.3 + i * 0.1 }}
                  />
                </span>
                <span className="font-mono text-[9px] text-gray-600">{L("uyum", "fit")} %{p.fit}</span>
                <span className={`font-mono text-[8px] tracking-[0.2em] ${p.broken ? "text-red-400" : FINISHED.has(p.state) ? "text-gray-500" : p.state === "active" ? "text-cyan-300" : "text-amber-300/80"}`}>
                  {p.status(L)}
                </span>
              </span>
            </span>
            <span className="text-right shrink-0">
              <span className="block font-mono text-xs text-gray-300">{p.targetPrice}</span>
              <span className="font-mono text-[8px] tracking-[0.2em] text-gray-600">
                {p.priceLabel(L)}
              </span>
            </span>
            <span className="font-mono text-[10px] text-cyan-400/0 group-hover:text-cyan-400/90 transition-colors shrink-0" aria-hidden>↗</span>
          </motion.button>
        ))}
      </div>
      <p className="mt-3 text-[13px] font-light text-gray-400">
        <span className="mr-1.5 text-cyan-500/70">◆</span>
        {L("Formasyona tıkla: tespit noktaları, kırılım seviyesi ve beklenen D bölgesi grafikte açılır.", "Click a pattern to see its pivots, break level and expected D zone on the chart.")}
      </p>

      {/* %60+ formasyonların sızıntısız sanal-işlem doğrulama karnesi */}
      <div className="mt-4 border-t border-white/[0.05] pt-3">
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
            className="fixed inset-0 z-[90] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4"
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
              onClick={(e) => e.stopPropagation()}
              className="w-[min(96vw,1100px)] max-h-[92vh] overflow-y-auto rounded-2xl border border-white/10 bg-canvas"
              style={{ boxShadow: `0 0 60px -18px ${sel.dirUp ? "rgba(52,211,153,0.35)" : "rgba(248,113,113,0.35)"}, 0 50px 120px -30px rgba(0,0,0,1)` }}
            >
              <div className="sticky top-0 z-10 flex items-center gap-3 border-b border-white/[0.07] bg-canvas/95 backdrop-blur px-5 py-4">
                <span className={`h-2.5 w-2.5 rounded-full ${sel.dirUp ? "bg-emerald-400" : "bg-red-400"}`} style={{ boxShadow: `0 0 10px ${sel.dirUp ? "#34d399" : "#f87171"}` }} />
                <h2 className="flex-1 text-sm font-bold tracking-wide text-white">
                  {sel.name(L)} <span className="ml-1.5 font-mono text-[10px] text-gray-500">{sel.tf}</span>
                </h2>
                <span className={`rounded-md border px-2.5 py-1 font-mono text-[10px] font-bold ${
                  sel.broken
                    ? "border-red-500/60 bg-red-500/15 text-red-300"
                    : sel.dirUp ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300" : "border-red-500/40 bg-red-500/10 text-red-300"
                }`}>
                  {sel.status(L)}
                </span>
                <button onClick={() => setSel(null)} aria-label={L("Kapat", "Close")} className="flex items-center justify-center rounded-lg border border-white/10 text-gray-400 hover:text-white hover:bg-white/[0.06] transition-colors">
                  <X size={16} />
                </button>
              </div>
              <div className="p-5">
                <div className="rounded-xl border border-white/[0.06] bg-black/40 p-3">
                  <PatternChart pat={sel} />
                </div>

                {/* key levels */}
                <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                    <div className="font-mono text-[8px] tracking-[0.2em] text-gray-600">
                      {sel.priceLabel(L)}
                    </div>
                    <div className={`mt-0.5 font-mono text-sm ${sel.dirUp ? "text-emerald-300" : "text-red-300"}`}>{sel.targetPrice}</div>
                    {sel.isProjection && (
                      <div className="font-mono text-[7.5px] text-gray-600">
                        {L("dönüş beklenen bölge — kâr hedefi değil", "expected reversal zone — not a profit target")}
                      </div>
                    )}
                  </div>
                  <div className={`rounded-lg border px-3 py-2 ${sel.broken ? "border-red-500/50 bg-red-500/10" : "border-red-500/25 bg-red-500/[0.04]"}`}>
                    <div className="font-mono text-[8px] tracking-[0.2em] text-red-400/80">{L("BOZULMA SINIRI", "BREAK LEVEL")}</div>
                    <div className="mt-0.5 font-mono text-sm text-red-300">
                      {sel.invalidation !== undefined ? fmtP(sel.invalidation) : "—"}
                    </div>
                  </div>
                  <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                    <div className="font-mono text-[8px] tracking-[0.2em] text-gray-600">{L("GEOMETRİ UYUMU", "GEOMETRY FIT")}</div>
                    <div className="mt-0.5 font-mono text-sm text-cyan-300">%{sel.fit}</div>
                    <div className="font-mono text-[7.5px] text-gray-600">{L("başarı olasılığı değildir", "not a success probability")}</div>
                  </div>
                  <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                    <div className="font-mono text-[8px] tracking-[0.2em] text-gray-600">{L("ŞİMDİKİ FİYAT", "CURRENT PRICE")}</div>
                    <div className="mt-0.5 font-mono text-sm text-gray-200">
                      {sel.lastPrice !== undefined ? fmtP(sel.lastPrice) : "—"}
                    </div>
                  </div>
                </div>

                {/* broken warning */}
                {sel.broken && (
                  <div className="mt-3 flex items-center gap-2.5 rounded-lg border border-red-500/40 bg-red-500/10 px-3.5 py-2.5">
                    <span className="font-mono text-sm text-red-400">✗</span>
                    <p className="text-[12.5px] font-light text-red-200/90">
                      {L(
                        "Bu formasyon BOZULDU — fiyat bozulma sınırını geçti, senaryo artık geçersiz.",
                        "This pattern is BROKEN — price crossed the invalidation level, the scenario is no longer valid."
                      )}
                    </p>
                  </div>
                )}

                <p className="mt-4 text-[13px] font-light leading-relaxed text-gray-400">
                  <span className="mr-1.5 text-cyan-500/70">◆</span>
                  {sel.targetNote(L)}
                  {sel.invalidation !== undefined && !sel.broken && !FINISHED.has(sel.state) && (
                    <span className="text-red-300/80">
                      {" "}{L(
                        `4 saatlik mum ${fmtP(sel.invalidation)} seviyesinin ${sel.dirUp ? "altında" : "üstünde"} kapanırsa formasyon bozulur (kırmızı çizgi); fitil yetmez.`,
                        `A 4-hour close ${sel.dirUp ? "below" : "above"} ${fmtP(sel.invalidation)} breaks the pattern (red line); a wick is not enough.`
                      )}
                    </span>
                  )}
                </p>
                <p className="mt-4 text-center font-mono text-[9px] tracking-[0.25em] text-gray-700">
                  {L("MOTOR ÇIKTISI · 4 SAATLİK MT5 MUMLARI", "ENGINE OUTPUT · 4-HOUR MT5 CANDLES")}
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

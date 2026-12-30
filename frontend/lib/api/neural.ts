"use client";

/**
 * Neural panel live-data layer.
 * Pulls from the running FastAPI backend (prices and candles come from the
 * MT5 box). Every source is optional: a source that fails stays undefined and
 * the panel says "no data" — nothing is ever filled in with sample values.
 *
 * Sources:
 *  price+TA     GET /api/data/cached/{symbol}
 *  regime       GET /api/panel/regime/{symbol}
 *  votes        GET /api/panel/{emel|pulse|pulse-ml|pulse-v3|smc}/{symbol}
 *  macro/VIX    GET /api/macro-gauges
 *  news         GET /api/newsfeed/latest?symbol=
 *  calendar     GET /api/calendar/live?symbol=
 *  feed health  GET /api/datahub/status
 *  decisions    GET /api/meta/history?symbol=
 *  active sig   GET /api/signals/active
 *  candles      GET /api/data/ohlcv?symbol=&timeframe=1h&limit=600
 *  history      GET /api/learning/predictions?symbol=&limit=200
 *  signal map   GET /api/learning/signal-map?symbol=&hours=
 *  patterns     GET /api/patterns/{symbol}?timeframe=4h  (+4h candles)
 *  debate       GET /api/bias-test/recent-runs
 *  whale/COT    GET /api/whale/dashboard
 *  oil intel    GET /api/panel/oil-baltic-intelligence   (USOIL only)
 */

import { formatNumber, formatQuote } from "@/lib/market/format";
import { useEffect, useState } from "react";
import { buildApiUrl } from "./base";
import { fetchLiveCalendar, type CalendarEvent } from "./liveCalendar";
import { changeFromPreviousDay, ema, rsi } from "@/lib/market/indicators";
import { bucketSignals, buildSignalSegments, type MapSegment, type SignalHour } from "@/lib/market/signalMap";

const TIMEOUT_MS = 15_000;
/** Sinyal haritasında gösterilen 1 saatlik mum sayısı. */
const CHART_BARS = 64;
/** 64 işlem saatini hafta sonu ve tatille birlikte kapsayan takvim süresi. */
const SIGNAL_MAP_HOURS = 168;
/** /predictions tek yanıtta en çok bu kadar satır döner. */
const PREDICTIONS_LIMIT = 200;
/** EMA200'ün oturması için gereken en az saatlik mum. */
const EMA_MIN_BARS = 400;
/** Tartışma kararı bu kadar günden eskiyse "bugünün kararı" diye gösterilmez. */
const DEBATE_MAX_AGE_DAYS = 2;
/** Gerçek BDTI/BCTI yüzlerle ölçülür; altındaki değer kaynaktan yanlış okunmuştur. */
const BALTIC_INDEX_FLOOR = 100;

async function get<T = any>(endpoint: string): Promise<T | null> {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(buildApiUrl(endpoint), { signal: ctrl.signal });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  } finally {
    clearTimeout(t);
  }
}

// ── helpers ────────────────────────────────────────────────────────────────

export type LiveDir = "BUY" | "SELL" | "HOLD";

function normDir(raw: unknown): LiveDir | null {
  const s = String(raw ?? "").toUpperCase();
  if (s.includes("BUY") || s === "LONG" || s === "UP" || s === "BULLISH") return "BUY";
  if (s.includes("SELL") || s === "SHORT" || s === "DOWN" || s === "BEARISH") return "SELL";
  if (s.includes("HOLD") || s.includes("WAIT") || s.includes("NEUTRAL") || s === "NONE") return "HOLD";
  return null;
}

function pickDir(o: any): LiveDir | null {
  if (!o || typeof o !== "object") return null;
  return (
    normDir(o.direction) ?? normDir(o.signal) ?? normDir(o.ml_direction) ??
    normDir(o.final_signal) ?? normDir(o.recommendation) ?? normDir(o?.data?.direction) ?? null
  );
}

function pickConf(o: any): number | null {
  if (!o || typeof o !== "object") return null;
  const cands = [o.confidence, o.ml_confidence, o.score, o.final_confidence, o?.data?.confidence];
  for (const c of cands) {
    const n = Number(c);
    if (Number.isFinite(n) && n > 0) return Math.round(n <= 1 ? n * 100 : n);
  }
  return null;
}

const fmtPrice = formatQuote;

/** Makro göstergeler: backend anahtarı → ekran adı. */
const MACRO_KEYS: [string, string][] = [["dxy", "DXY"], ["yield_curve", "10Y−2Y"], ["risk_ratio", "RISK"]];

/** Whale dashboard uses short names. */
const WHALE_KEY: Record<string, string> = {
  "NDX.INDX": "NASDAQ",
  "GDAXI.INDX": "DAX",
  XAUUSD: "XAUUSD",
  "USOIL.FOREX": "USOIL",
};

// ── result shape ───────────────────────────────────────────────────────────

export interface LiveVote { id: string; dir: LiveDir; conf: number }
export interface LiveNews {
  time: string; title: string; titleEn: string;
  sentiment: "pos" | "neg" | "neu"; impact: 1 | 2 | 3; source: string; url?: string;
}
export interface LiveCandle { o: number; h: number; l: number; c: number; ts: number }
export interface LiveActive {
  dir: LiveDir; entry: number; tps: number[]; sl: number; conf: number;
  targetsHit: boolean[]; model: string;
}

/** Çekirdeğin (meta motor) kayda geçmiş kararı. */
export interface LiveDecision { ts: number; dir: LiveDir; conf: number; combo: string }
/** Bir modelin kayda geçmiş sinyali ve bugünkü durumu. */
export interface LiveSignalEvent {
  ts: number; model: string; dir: LiveDir; conf: number; status: string; entry: number;
}
/** Fiyat beslemesinin sağlığı: MT5 kaydedicisinden mi geliyor, taze mi. */
export interface LiveFeed { source: string; fromMt5: boolean; lastBarTs: number; stale: boolean }

export interface LiveEmelCheck { id: number; name: string; status: "pass" | "warning" | "fail"; label: string; details: string }
export interface LiveTimeframe { tf: string; trend: string; score: number; max: number }
export interface LiveZone { kind: "bullish" | "bearish"; low: number; high: number; filled?: boolean }
export interface LiveBreak { kind: "bullish" | "bearish"; price: number }
/** Model pencerelerinin gösterdiği ham motor çıktısı. */
export interface LiveDetails {
  ml?: { probUp: number; probDown: number; scores: { key: "technical" | "momentum" | "trend"; value: number }[]; reasons: string[]; levels: { type: string; price: number }[] };
  emel?: { checks: LiveEmelCheck[] };
  pulse1?: { score: number; notes: string[]; parts: { key: string; pts: number }[] };
  pulse2?: { score: number; notes: string[]; parts: { key: string; pts: number }[] };
  pulse3?: { score: number; notes: string[]; timeframes: LiveTimeframe[] };
  smc?: { trend: string; orderBlocks: LiveZone[]; fvgs: LiveZone[]; bos: LiveBreak[]; choch: LiveBreak[] };
}

/** Formasyonun bugünkü hâli (backend `lifecycle`). */
export type PatternLifecycle =
  | "active" | "awaiting_breakout" | "awaiting_d" | "in_zone" | "target_hit" | "stopped" | "expired";

export interface LivePatternPoint { index: number; price: number; time?: number }
export interface LivePatternRaw {
  name: string;
  nameTr: string;
  category: string;
  signal: "bullish" | "bearish";
  status: "COMPLETED" | "FORMING";
  confidence: number;
  timeframe: string;
  points: Record<string, LivePatternPoint>;
  projected?: { price: number; time?: number };
  targetPrice?: number;
  stopLoss?: number;
  invalidation?: number;
  invalidated?: boolean;
  lifecycle?: PatternLifecycle;
  /** Harmonik D bölgesinin gerçek sınırları (Fibonacci aralığı). */
  prz?: { low: number; high: number };
  /** Klasik formasyonda kapanışla kırılması gereken boyun/kenar. */
  breakoutLevel?: number;
  /** Sonuçlandığı barın açılışı (epoch sn). */
  resolvedAt?: number;
  ratios?: Record<string, number>;
}

export interface LiveDebate {
  bias: string;
  conf: number;
  reason: string;
  label: string;
  mode?: string;
  date?: string;
}

export interface LiveWhale {
  pressure: number;
  label: string;
  specLongPct: number;
  specNet: number;
  commNet: number;
  reportDate: string;
}

export interface LiveOil {
  regime: string;
  bias: string;
  conf: number;
  recession: number;
  bdti: number | null;
  bcti: number | null;
  storageMmBbl: number | null;
  vessels: number | null;
  physical: number;
}

export interface LiveTa {
  rsi14?: number;
  emaBullStack?: boolean;
  emaBearStack?: boolean;
  emaText?: string;
  trend?: string;
}

/** Doğrulanmış çekirdek verdikti — backend meta_analysis_engine (6 model füzyonu).
 *  Bu, shadow_trade_tracker'ın `meta` kaynağıyla SIZINTISIZ ölçtüğü ile AYNI
 *  motordur; panel artık kendi istemci-taraflı tahminini göstermez. */
export interface LiveCore {
  dir: LiveDir;
  conf: number;
  strength?: string;
  combo?: string;
  agreement?: number;
}

export interface NeuralLive {
  price?: { value: number; text: string; changePct: number | null; up: boolean };
  regime?: { raw: string };
  votes?: Partial<Record<string, LiveVote>>;
  core?: LiveCore;
  vix?: { value: number; asOf?: number; source?: string };
  macroTiles?: { key: string; label: string; value: string; z: number | null }[];
  news?: LiveNews[];
  active?: LiveActive | null;
  /** Sinyal haritası (son 64 saatlik mum). */
  candles?: LiveCandle[];
  /** Gösterge hesabı için uzun saatlik seri. */
  hourly?: LiveCandle[];
  feed?: LiveFeed;
  decisions?: LiveDecision[];
  signalEvents?: LiveSignalEvent[];
  /** null → takvim kaynağına ulaşılamadı. */
  calendar?: CalendarEvent[] | null;
  details?: LiveDetails;
  segments?: MapSegment[];
  patterns?: LivePatternRaw[];
  patternCandles?: LiveCandle[];
  debate?: LiveDebate;
  whale?: LiveWhale;
  oil?: LiveOil;
  ta?: LiveTa;
  sourcesOk: number;
  sourcesTotal: number;
  loading: boolean;
}

// ── parsers ────────────────────────────────────────────────────────────────

const numOrNull = (v: unknown): number | null =>
  v == null || !Number.isFinite(Number(v)) ? null : Number(v);

const balticIndex = (v: unknown): number | null => {
  const n = numOrNull(v);
  return n !== null && n >= BALTIC_INDEX_FLOOR ? n : null;
};

const clockLabel = (ts: number): string => {
  if (!Number.isFinite(ts)) return "—";
  const d = new Date(ts);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
};

const texts = (v: unknown): string[] =>
  Array.isArray(v) ? Array.from(new Set(v.map((x) => String(x).trim()).filter(Boolean))) : [];

/** RSI ve EMA dizilimi — 1 saatlik MT5 mumlarından. */
function hourlyTa(bars: LiveCandle[]): LiveTa | undefined {
  const rsi14 = rsi(bars);
  if (rsi14 === null) return undefined;
  const ta: LiveTa = { rsi14: Math.round(rsi14) };
  const closes = bars.map((b) => b.c);
  if (closes.length < EMA_MIN_BARS) return ta;
  const [e20, e50, e200] = [20, 50, 200].map((n) => ema(closes, n).at(-1)!);
  const last = closes.at(-1)!;
  ta.emaBullStack = last > e20 && e20 > e50 && e50 > e200;
  ta.emaBearStack = last < e20 && e20 < e50 && e50 < e200;
  ta.emaText = ta.emaBullStack ? "20>50>200 ▲" : ta.emaBearStack ? "20<50<200 ▼" : "";
  return ta;
}

/** Saatlik sinyal şeridi; iki kaynak da yoksa undefined. */
function parseSignalMap(raw: any, history: any[], candles: LiveCandle[]): MapSegment[] | undefined {
  if (raw?.available && Array.isArray(raw.hours)) {
    return buildSignalSegments(candles, raw.hours as SignalHour[], Number(raw.covered_from));
  }
  if (!Array.isArray(history) || !history.length) return undefined;
  const events = history
    .map((h) => ({ ts: Date.parse(h.created_at ?? ""), dir: normDir(h.ml_direction) }))
    .filter((e) => Number.isFinite(e.ts));
  if (!events.length) return undefined;
  const oldest = Math.min(...events.map((e) => e.ts)) / 1000;
  return buildSignalSegments(candles, bucketSignals(events), events.length < PREDICTIONS_LIMIT ? 0 : oldest);
}

function parseSignalEvents(rows: any[]): LiveSignalEvent[] {
  if (!Array.isArray(rows)) return [];
  return rows
    .map((r) => ({
      ts: Date.parse(r.created_at ?? ""),
      model: String(r.model_type ?? r.strategy ?? "?"),
      dir: normDir(r.ml_direction) as LiveDir,
      conf: pickConf(r) ?? 0,
      status: String(r.status ?? ""),
      entry: Number(r.ml_entry_price ?? 0),
    }))
    .filter((e) => Number.isFinite(e.ts) && e.dir)
    .sort((a, b) => b.ts - a.ts)
    .slice(0, 8);
}

function parseDecisions(raw: any): LiveDecision[] {
  const rows: any[] = Array.isArray(raw?.data) ? raw.data : [];
  return rows
    .map((r) => ({
      ts: Date.parse(r.created_at ?? ""),
      dir: normDir(r.direction) as LiveDir,
      conf: Math.round(Number(r.confidence) || 0),
      combo: String(r.source_combo ?? ""),
    }))
    .filter((d) => Number.isFinite(d.ts) && d.dir)
    .sort((a, b) => a.ts - b.ts);
}

function parseFeed(raw: any, code: string): LiveFeed | undefined {
  const st = raw?.price_staleness?.[code];
  const source = String(raw?.price_sources?.[code] ?? "");
  const lastBarTs = Number(st?.latest_candle);
  if (!Number.isFinite(lastBarTs) || !source) return undefined;
  return { source, fromMt5: source.startsWith("mt5"), lastBarTs, stale: st.stale === true };
}

const kindOf = (v: unknown): "bullish" | "bearish" => (String(v) === "bearish" ? "bearish" : "bullish");

function parseSmc(raw: any): LiveDetails["smc"] {
  if (!raw?.structure) return undefined;
  const breaks = (v: any): LiveBreak[] =>
    (Array.isArray(v) ? v : []).map((b: any) => ({
      // Kırılan seviye gösterilir; kırılım barının kapanışı değil
      kind: kindOf(b.type), price: Number(b.broken_level ?? b.prev_swing ?? b.price), i: Number(b.index),
    }))
      .filter((b) => Number.isFinite(b.price)).sort((a, b) => b.i - a.i).slice(0, 3);
  return {
    trend: String(raw.trend ?? ""),
    orderBlocks: (raw.order_blocks ?? []).slice(0, 4).map((z: any) => ({ kind: kindOf(z.type), low: Number(z.zone_low), high: Number(z.zone_high) })),
    fvgs: (raw.structure.fvg ?? []).filter((z: any) => !z.filled).slice(-4)
      .map((z: any) => ({ kind: kindOf(z.direction), low: Number(z.low), high: Number(z.high), filled: false })),
    bos: breaks(raw.structure.bos),
    choch: breaks(raw.structure.choch),
  };
}

const scoreParts = (raw: any): { key: string; pts: number }[] =>
  Object.entries(raw ?? {})
    .filter(([, v]: [string, any]) => v && Number.isFinite(Number(v.pts)) && v.display_only !== true)
    .map(([key, v]: [string, any]) => ({ key, pts: Number(v.pts) }));

function parseDetails(src: Record<"mlPred" | "emel" | "pulse" | "pulseMl" | "pulseV3" | "smc", any>): LiveDetails {
  const { mlPred: ml, emel, pulse, pulseMl, pulseV3, smc } = src;
  return {
    ml: ml?.direction ? {
      probUp: Number(ml.probability_up ?? 0), probDown: Number(ml.probability_down ?? 0),
      scores: (["technical", "momentum", "trend"] as const).map((key) => ({ key, value: Number(ml[`${key}_score`] ?? 0) })),
      reasons: texts(ml.reasoning),
      levels: (ml.key_levels ?? []).map((l: any) => ({ type: String(l.type), price: Number(l.price) })).filter((l: any) => Number.isFinite(l.price)),
    } : undefined,
    emel: Array.isArray(emel?.checks) ? {
      checks: emel.checks.map((c: any) => ({
        id: Number(c.id), name: String(c.name), status: c.status, label: String(c.label ?? ""),
        details: String(c.comment ?? c.subtitle ?? ""),
      })),
    } : undefined,
    pulse1: pulse?.signal ? { score: Number(pulse.pulse_score ?? 0), notes: texts(pulse.decision_notes), parts: scoreParts(pulse.score_breakdown) } : undefined,
    pulse2: pulseMl?.signal ? { score: Number(pulseMl.pulse_score ?? 0), notes: texts(pulseMl.details?.notes), parts: scoreParts(pulseMl.score_breakdown) } : undefined,
    pulse3: pulseV3?.timeframes ? {
      score: Number(pulseV3.pulse_score ?? 0), notes: texts(pulseV3.notes),
      timeframes: Object.entries(pulseV3.timeframes).map(([tf, v]: [string, any]) => ({
        tf, trend: String(v?.trend ?? ""), score: Number(v?.raw_score ?? 0), max: Number(v?.max ?? 0),
      })),
    } : undefined,
    smc: parseSmc(smc),
  };
}

export type NeuralSnapshot = Omit<NeuralLive, "loading">;

/** Yavaş kaynak beklenirken ara görüntü üretme aralığı. */
const PARTIAL_INTERVAL_MS = 1200;

// ── fetch orchestration ────────────────────────────────────────────────────

const isOilCode = (code: string) => code === "USOIL.FOREX";

/** requestSources sırası: emel, pulse, pulse-ml, pulse-v3, smc, ML tahmini, meta kararı. */
const VOTE_SOURCES = new Set([2, 3, 4, 5, 6, 17, 18]);

/** `votesOnly`: ana ekranın yan paneli yalnız oyları ve ortak kararı ister, gerisi için sunucu yorulmaz. */
function requestSources(code: string, votesOnly: boolean): Promise<any>[] {
  const enc = encodeURIComponent(code);
  const sources: (() => Promise<any>)[] = [
    () => get(`/api/data/cached/${enc}`),
    () => get(`/api/panel/regime/${enc}`),
    () => get(`/api/panel/emel/${enc}`),
    () => get(`/api/panel/pulse/${enc}`),
    () => get(`/api/panel/pulse-ml/${enc}`),
    () => get(`/api/panel/pulse-v3/${enc}`),
    () => get(`/api/panel/smc/${enc}`),
    () => get(`/api/macro-gauges`),
    () => get(`/api/newsfeed/latest?symbol=${enc}&min_relevance=50&limit=6`),
    () => get(`/api/signals/active`),
    () => get(`/api/data/ohlcv?symbol=${enc}&timeframe=1h&limit=600`),
    () => get(`/api/learning/predictions?symbol=${enc}&limit=${PREDICTIONS_LIMIT}`),
    () => get(`/api/patterns/${enc}?timeframe=4h&limit=260`),
    () => get(`/api/data/ohlcv?symbol=${enc}&timeframe=4h&limit=260`),
    () => get(`/api/bias-test/recent-runs?limit=8`),
    () => get(`/api/whale/dashboard`),
    () => isOilCode(code) ? get(`/api/panel/oil-baltic-intelligence`) : Promise.resolve(null),
    () => get(`/api/prediction/${enc}?strategy=balanced`),
    // min_confidence=40 → shadow_trade_tracker'ın `meta` kaynağıyla BİREBİR aynı
    // eşik (get_meta_signal varsayılanı). Router varsayılanı 45 olduğu için
    // açıkça geçiliyor; aksi hâlde gösterilen ile karnesi tutulan ayrışırdı.
    () => get(`/api/meta/analyze/${enc}?risk_profile=balanced&min_confidence=40`),
    () => get(`/api/meta/history?symbol=${enc}&limit=12`),
    () => get(`/api/datahub/status`),
    () => fetchLiveCalendar(code).catch(() => null),
    () => get(`/api/learning/signal-map?symbol=${enc}&hours=${SIGNAL_MAP_HOURS}`),
  ];
  return sources.map((load, i) => (votesOnly && !VOTE_SOURCES.has(i) ? Promise.resolve(null) : load()));
}

/**
 * Sembolün canlı görüntüsü. `onPartial` verilirse yavaş kaynaklar beklenmeden,
 * o ana kadar gelenlerle ara görüntü üretilir.
 */
export async function fetchNeuralSnapshot(
  code: string,
  onPartial?: (partial: NeuralSnapshot) => void,
  votesOnly = false,
): Promise<NeuralSnapshot> {
  const results: any[] = [];
  const pending = requestSources(code, votesOnly).map((p, i) => p.then((v) => { results[i] = v; }));
  const timer = onPartial ? setInterval(() => {
    if (results.some(Boolean)) onPartial(assembleSnapshot(code, results));
  }, PARTIAL_INTERVAL_MS) : null;
  try {
    await Promise.all(pending);
  } finally {
    if (timer) clearInterval(timer);
  }
  return assembleSnapshot(code, results);
}

function assembleSnapshot(code: string, results: any[]): NeuralSnapshot {
  const isOil = isOilCode(code);
  const [
    cached, regime, emel, pulse, pulseMl, pulseV3, smc, gauges, newsRes, activeRes,
    ohlcv, history, patternsRes, patternOhlcv, recentRuns, whaleRes, oilRes,
    mlPred, metaRes, metaHistory, feedStatus, calendar, signalMap,
  ] = results;

  const out: NeuralSnapshot = { sourcesOk: 0, sourcesTotal: isOil ? 16 : 15 };

  // price + TA snapshot
  const parseCandles = (raw: any): LiveCandle[] | undefined => {
    const rows: any[] = raw?.data ?? raw?.candles ?? [];
    if (!Array.isArray(rows) || rows.length < 10) return undefined;
    const mapped = rows
      .map((r) => {
        const tsRaw = Number(r.timestamp ?? r.time ?? r.t ?? 0);
        return {
          o: Number(r.o ?? r.open),
          h: Number(r.h ?? r.high),
          l: Number(r.l ?? r.low),
          c: Number(r.c ?? r.close),
          ts: tsRaw * (tsRaw < 1e12 ? 1000 : 1),
        };
      })
      .filter((c) => [c.o, c.h, c.l, c.c].every(Number.isFinite));
    return mapped.length >= 10 ? mapped : undefined;
  };
  out.hourly = parseCandles(ohlcv);
  const snap = (cached as any)?.data?.ta_snapshot ?? (cached as any)?.data ?? cached;
  const priceVal = Number(snap?.current_price ?? snap?.price);
  if (Number.isFinite(priceVal) && priceVal > 0) {
    // Sunucudaki change_pct/RSI/EMA Yahoo günlük mumundan gelir; burada MT5 saatlik
    // mumlarından hesaplanır.
    const chg = changeFromPreviousDay(out.hourly ?? [], priceVal);
    out.price = { value: priceVal, text: fmtPrice(priceVal), changePct: chg, up: (chg ?? 0) >= 0 };
    out.sourcesOk++;
  }
  out.ta = hourlyTa(out.hourly ?? []);

  // regime
  const regRaw = (regime as any)?.regime ?? (regime as any)?.market_regime ?? (regime as any)?.data?.regime;
  if (typeof regRaw === "string" && regRaw) {
    out.regime = { raw: regRaw };
    out.sourcesOk++;
  }

  // votes — 6 model. `ml` daha önce BURADA EKSİKTİ: canlı veri hiç gelmediği
  // için panel demo sabitine (BUY %82) düşüyor, o sabit de çekirdek verdiktine
  // karışıyordu. Artık gerçek ML tahmini çekiliyor.
  const voteSrc: [string, any][] = [
    ["ml", mlPred], ["emel", emel], ["pulse1", pulse],
    ["pulse2", pulseMl], ["pulse3", pulseV3], ["smc", smc],
  ];
  const votes: Partial<Record<string, LiveVote>> = {};
  let anyVote = false;
  for (const [id, raw] of voteSrc) {
    const dir = pickDir(raw);
    if (dir) {
      votes[id] = { id, dir, conf: pickConf(raw) ?? 0 };
      anyVote = true;
    }
  }
  if (anyVote) {
    out.votes = votes;
    out.sourcesOk++;
  }

  // çekirdek verdikti — backend meta motoru (shadow tracker'ın ölçtüğü motorun
  // TA KENDİSİ). Gelmezse `core` boş kalır ve panel HOLD gösterir; istemci
  // tarafında ensemble UYDURULMAZ.
  const metaData = (metaRes as any)?.data;
  if (metaData && (metaRes as any)?.success !== false) {
    const dir = normDir(metaData.direction);
    if (dir) {
      out.core = {
        dir,
        conf: Math.round(Number(metaData.confidence) || 0),
        strength: typeof metaData.strength === "string" ? metaData.strength : undefined,
        combo: typeof metaData.source_combo === "string" ? metaData.source_combo : undefined,
        agreement: Number.isFinite(Number(metaData.agreement_ratio))
          ? Number(metaData.agreement_ratio)
          : undefined,
      };
      out.sourcesOk++;
    }
  }

  // macro gauges → VIX + tiles
  const gaugeArr: any[] = (gauges as any)?.gauges ?? [];
  if (Array.isArray(gaugeArr) && gaugeArr.length) {
    const byKey = (k: string) => gaugeArr.find((g) => String(g.key).toLowerCase().includes(k));
    const vix = byKey("vix");
    if (vix && Number.isFinite(Number(vix.value))) {
      const asOf = Date.parse(vix.as_of ?? "");
      out.vix = {
        value: Number(vix.value),
        asOf: Number.isFinite(asOf) ? asOf : undefined,
        source: vix.source ? String(vix.source) : undefined,
      };
    }
    const tiles: NeuralLive["macroTiles"] = [];
    for (const [k, label] of MACRO_KEYS) {
      const g = byKey(k);
      if (g && g.status === "live" && Number.isFinite(Number(g.value))) {
        tiles.push({
          key: k,
          label,
          value: formatNumber(Number(g.value)),
          z: g.z_score == null || !Number.isFinite(Number(g.z_score)) ? null : Number(g.z_score),
        });
      }
    }
    if (tiles.length) out.macroTiles = tiles;
    if (out.vix || tiles.length) out.sourcesOk++;
  }

  // haber motoru — yön üretmez, bu yüzden duygu etiketi "nötr" kalır
  const stories: any[] = (newsRes as any)?.items ?? [];
  if (Array.isArray(stories) && stories.length) {
    out.news = stories.slice(0, 5).map((n) => {
      const relevance = Number(n.relevance ?? 0);
      return {
        time: clockLabel(Date.parse(n.published_at ?? n.first_seen_at)),
        title: String(n.headline ?? ""),
        titleEn: String(n.headline ?? ""),
        sentiment: "neu" as const,
        impact: (relevance >= 85 ? 3 : relevance >= 65 ? 2 : 1) as 1 | 2 | 3,
        source: String(n.first_source_name ?? "").toUpperCase(),
        url: /^https?:/.test(String(n.url)) ? String(n.url) : undefined,
      };
    });
    out.sourcesOk++;
  }

  // active signal
  const sigs: any[] = (activeRes as any)?.signals ?? [];
  if (Array.isArray(sigs)) {
    const mine = sigs.filter((s) => String(s.symbol) === code && pickDir(s));
    if (mine.length) {
      mine.sort((a, b) => (pickConf(b) ?? 0) - (pickConf(a) ?? 0));
      const s = mine[0];
      const tgts = s.targets ?? {};
      const hit = s.targets_hit ?? {};
      const keys = Object.keys(tgts).sort();
      out.active = {
        dir: pickDir(s) as LiveDir,
        entry: Number(s.ml_entry_price ?? s.entry_price ?? 0),
        tps: keys.slice(0, 3).map((k) => Number(tgts[k])).filter((n) => Number.isFinite(n)),
        sl: Number(s.stop_price ?? s.stop_loss ?? s.sl ?? 0),
        conf: pickConf(s) ?? 0,
        targetsHit: keys.slice(0, 3).map((k) => Boolean(hit[k])),
        model: String(s.model_type ?? s.strategy ?? "model"),
      };
    } else {
      out.active = null;
    }
    out.sourcesOk++;
  }

  // candles (1h, signal map)

  out.candles = out.hourly?.slice(-CHART_BARS);
  if (out.candles) out.sourcesOk++;

  // signal map: saatlik sunucu özeti; yoksa son tahminlerden (kapsamadığı kısım "bilinmiyor" kalır)
  const hist: any[] = (history as any)?.predictions ?? (history as any)?.data ?? (history as any)?.items ?? [];
  if (out.candles) {
    out.segments = parseSignalMap(signalMap, hist, out.candles);
    if (out.segments) out.sourcesOk++;
  }

  out.signalEvents = parseSignalEvents(hist);
  out.decisions = parseDecisions(metaHistory);
  if (out.decisions.length) out.sourcesOk++;
  out.feed = parseFeed(feedStatus, code);
  if (out.feed) out.sourcesOk++;
  out.calendar = calendar === undefined ? undefined : calendar?.available ? calendar.events : null;
  if (out.calendar) out.sourcesOk++;
  out.details = parseDetails({ mlPred, emel, pulse, pulseMl, pulseV3, smc });

  // chart patterns (4h) + matching candle series
  // Boş liste = tarandı, formasyon yok. undefined = tarama sonucu gelmedi (iki durum ekranda ayrılır).
  const scanned = (patternsRes as any)?.success === true && !(patternsRes as any).error && !!out.patternCandles;
  const rawPatterns: any[] = (patternsRes as any)?.patterns ?? [];
  if (scanned) {
    out.patterns = [];
    out.sourcesOk++;
  }
  out.patternCandles = parseCandles(patternOhlcv);
  if (Array.isArray(rawPatterns) && rawPatterns.length && out.patternCandles) {
    out.patterns = rawPatterns
      .filter((p) => p?.points && (p.signal === "bullish" || p.signal === "bearish"))
      .map((p) => ({
        name: String(p.name ?? "Pattern"),
        nameTr: String(p.name_tr ?? p.name ?? "Formasyon"),
        category: String(p.category ?? "classic"),
        signal: p.signal,
        status: p.status === "FORMING" ? "FORMING" : "COMPLETED",
        confidence: Math.round(Number(p.confidence ?? 0)),
        timeframe: String(p.timeframe ?? "4h").toUpperCase(),
        points: Object.fromEntries(
          Object.entries(p.points as Record<string, any>).map(([k, v]) => [
            k,
            { index: Number(v?.index ?? 0), price: Number(v?.price ?? 0), time: Number(v?.time ?? 0) },
          ])
        ),
        projected: p.projected_d
          ? { price: Number(p.projected_d.price), time: Number(p.projected_d.time ?? 0) }
          : undefined,
        targetPrice: Number.isFinite(Number(p.target_price)) ? Number(p.target_price) : undefined,
        stopLoss: Number.isFinite(Number(p.stop_loss)) ? Number(p.stop_loss) : undefined,
        invalidation: Number.isFinite(Number(p.invalidation_price)) ? Number(p.invalidation_price) : undefined,
        invalidated: p.invalidated === true,
        lifecycle: p.lifecycle ?? undefined,
        prz: p.prz ? { low: Number(p.prz.low), high: Number(p.prz.high) } : undefined,
        breakoutLevel: Number.isFinite(p.breakout_level) ? Number(p.breakout_level) : undefined,
        resolvedAt: Number.isFinite(p.resolved_at) ? Number(p.resolved_at) : undefined,
        ratios: p.fib_ratios ?? undefined,
      }));
  }

  // debate council (latest CIO run for this symbol)
  const latest = (recentRuns as any)?.latest_by_symbol;
  if (latest && typeof latest === "object") {
    const entry = latest[code] ?? latest[code.split(".")[0]] ?? null;
    const age = Date.now() - Date.parse(entry?.ny_date ?? "");
    if (entry && age <= DEBATE_MAX_AGE_DAYS * 86_400_000) {
      out.debate = {
        bias: String(entry.predicted_bias ?? "neutral"),
        conf: Math.round(Number(entry.confidence ?? 0)),
        reason: String(entry.reason_summary ?? ""),
        label: String(entry.run_label ?? ""),
        mode: entry.trade_mode ? String(entry.trade_mode) : undefined,
        date: entry.ny_date ? String(entry.ny_date) : undefined,
      };
      out.sourcesOk++;
    }
  }

  // whale / COT
  const wsym = (whaleRes as any)?.data?.symbols?.[WHALE_KEY[code] ?? ""];
  // "fallback" = sunucunun sabit yedek sayıları; gerçek CFTC raporu değildir.
  if (wsym && wsym.data_source === "live") {
    out.whale = {
      pressure: Number(wsym.whale_pressure ?? 0),
      label: String(wsym.pressure_label ?? "Neutral"),
      specLongPct: Number(wsym.spec_long_percent ?? 0),
      specNet: Number(wsym.speculators_net ?? 0),
      commNet: Number(wsym.commercials_net ?? 0),
      reportDate: String(wsym.report_date ?? ""),
    };
    out.sourcesOk++;
  }

  // oil physical-market intelligence (USOIL only)
  if (isOil) {
    const o = oilRes as any;
    if (o?.available) {
      out.oil = {
        regime: String(o.signal?.market_regime ?? "-"),
        bias: String(o.signal?.oil_bias ?? "-"),
        conf: Math.round(Number(o.signal?.confidence ?? 0)),
        recession: Math.round(Number(o.signal?.recession_probability ?? 0)),
        bdti: balticIndex(o.baltic?.bdti_value),
        bcti: balticIndex(o.baltic?.bcti_value),
        storageMmBbl: o.storage?.source_mode === "live" ? numOrNull(o.storage?.floating_storage_mm_bbl) : null,
        vessels: o.storage?.source_mode === "live" ? numOrNull(o.storage?.floating_storage_vessels) : null,
        physical: Math.round(Number(o.signal?.physical_score ?? 0)),
      };
      out.sourcesOk++;
    }
  }

  return out;
}

// ── hook ───────────────────────────────────────────────────────────────────

export function useNeuralLive(code: string, refreshMs = 45_000, votesOnly = false): NeuralLive {
  const [state, setState] = useState<NeuralLive>({ sourcesOk: 0, sourcesTotal: 15, loading: true });

  useEffect(() => {
    // Kapanış yerel: sembol değişince eski sembolün geç gelen yanıtı yazılamaz.
    let cancelled = false;
    // Sembol değişince önceki sembolün verisi ekranda kalmasın.
    setState({ sourcesOk: 0, sourcesTotal: 15, loading: true });

    const run = async (first: boolean) => {
      const showPartial = (p: NeuralSnapshot) => {
        if (!cancelled) setState({ ...p, loading: true });
      };
      const r = await fetchNeuralSnapshot(code, first ? showPartial : undefined, votesOnly);
      if (!cancelled) setState({ ...r, loading: false });
    };
    void run(true);
    const timer = setInterval(() => void run(false), refreshMs);

    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [code, refreshMs, votesOnly]);

  return state;
}

import { formatNumber } from "@/lib/market/format";
import type {
  AetherBundleResponse,
  AetherCandle,
  AetherTimeframe,
  CanonicalSymbol,
  ConfluenceZone,
  FiboLevel,
  FvgItem,
  GexWallsOverlay,
  HarmonicOverlay,
  LiveSignalLadder,
  MarketProfileOverlay,
  NewsMarkerItem,
  OrderBlockItem,
  SrZoneItem,
  StructureBreakItem,
  SymbolRegistryItem,
  TimeMachineOverlay,
  TrendChannelOverlay,
} from "./types";

// Default fallback registry (all 19 instruments — synced live with GET /api/aether/symbols)
export const DEFAULT_SYMBOL_REGISTRY: SymbolRegistryItem[] = [
  { symbol: "NDX.INDX", label: "NDX", full_name: "NASDAQ 100", asset_class: "index", decimals: 2, threshold_pct: 0.25, has_gex: true, news_aliases: ["NDX", "NASDAQ", "NAS100", "QQQ"] },
  { symbol: "GDAXI.INDX", label: "DAX", full_name: "DAX 40", asset_class: "index", decimals: 2, threshold_pct: 0.25, has_gex: false, news_aliases: ["DAX", "GDAXI", "GER40", "DE40"] },
  { symbol: "XAUUSD", label: "XAUUSD", full_name: "GOLD / XAUUSD", asset_class: "metal", decimals: 2, threshold_pct: 0.15, has_gex: false, news_aliases: ["XAU", "GOLD", "ALTIN"] },
  { symbol: "USOIL.FOREX", label: "USOIL", full_name: "WTI CRUDE OIL", asset_class: "energy", decimals: 2, threshold_pct: 0.4, has_gex: false, news_aliases: ["USOIL", "WTI", "OIL", "PETROL", "CRUDE"] },
  { symbol: "US500", label: "US500", full_name: "S&P 500", asset_class: "index", decimals: 2, threshold_pct: 0.2, has_gex: false, news_aliases: ["US500", "SPX", "SP500", "S&P 500"] },
  { symbol: "US30", label: "US30", full_name: "DOW JONES 30", asset_class: "index", decimals: 2, threshold_pct: 0.2, has_gex: false, news_aliases: ["US30", "DOW", "DJI"] },
  { symbol: "XAGUSD", label: "XAGUSD", full_name: "SILVER / USD", asset_class: "metal", decimals: 3, threshold_pct: 0.28, has_gex: false, news_aliases: ["XAG", "SILVER", "GÜMÜŞ", "GUMUS"] },
  { symbol: "UKOIL", label: "BRENT", full_name: "BRENT CRUDE OIL", asset_class: "energy", decimals: 2, threshold_pct: 0.4, has_gex: false, news_aliases: ["UKOIL", "BRENT", "PETROL", "OIL"] },
  { symbol: "EURUSD", label: "EURUSD", full_name: "EUR / USD", asset_class: "fx", decimals: 5, threshold_pct: 0.12, has_gex: false, news_aliases: ["EURUSD", "EUR", "EURO", "DOLAR"] },
  { symbol: "GBPUSD", label: "GBPUSD", full_name: "GBP / USD", asset_class: "fx", decimals: 5, threshold_pct: 0.14, has_gex: false, news_aliases: ["GBPUSD", "GBP", "STERLIN", "POUND"] },
  { symbol: "USDJPY", label: "USDJPY", full_name: "USD / JPY", asset_class: "jpy_fx", decimals: 3, threshold_pct: 0.15, has_gex: false, news_aliases: ["USDJPY", "JPY", "YEN"] },
  { symbol: "USDCHF", label: "USDCHF", full_name: "USD / CHF", asset_class: "fx", decimals: 5, threshold_pct: 0.12, has_gex: false, news_aliases: ["USDCHF", "CHF", "FRANC", "İSVİÇRE"] },
  { symbol: "AUDUSD", label: "AUDUSD", full_name: "AUD / USD", asset_class: "fx", decimals: 5, threshold_pct: 0.15, has_gex: false, news_aliases: ["AUDUSD", "AUD", "AUSSIE"] },
  { symbol: "USDCAD", label: "USDCAD", full_name: "USD / CAD", asset_class: "fx", decimals: 5, threshold_pct: 0.13, has_gex: false, news_aliases: ["USDCAD", "CAD", "KANADA"] },
  { symbol: "GBPJPY", label: "GBPJPY", full_name: "GBP / JPY", asset_class: "jpy_fx", decimals: 3, threshold_pct: 0.18, has_gex: false, news_aliases: ["GBPJPY", "GBP", "JPY"] },
  { symbol: "USDTRY", label: "USDTRY", full_name: "USD / TRY", asset_class: "fx", decimals: 4, threshold_pct: 0.18, has_gex: false, news_aliases: ["USDTRY", "TRY", "TL", "DOLAR", "LIRA"] },
  { symbol: "BTCUSD", label: "BTCUSD", full_name: "BITCOIN / USD", asset_class: "crypto", decimals: 2, threshold_pct: 0.75, has_gex: false, news_aliases: ["BTC", "BITCOIN", "KRİPTO", "CRYPTO"] },
  { symbol: "ETHUSD", label: "ETHUSD", full_name: "ETHEREUM / USD", asset_class: "crypto", decimals: 2, threshold_pct: 0.8, has_gex: false, news_aliases: ["ETH", "ETHEREUM", "KRİPTO", "CRYPTO"] },
  { symbol: "SOLUSD", label: "SOLUSD", full_name: "SOLANA / USD", asset_class: "crypto", decimals: 2, threshold_pct: 1.0, has_gex: false, news_aliases: ["SOL", "SOLANA", "KRİPTO", "CRYPTO"] },
];

export function resolveSymbolDisplay(
  symbol: string,
  registry: SymbolRegistryItem[] = DEFAULT_SYMBOL_REGISTRY,
  bundleProfile?: SymbolRegistryItem
): SymbolRegistryItem {
  if (bundleProfile && bundleProfile.symbol) return bundleProfile;
  const upper = symbol.toUpperCase();
  const found = registry.find(
    (item) => item.symbol.toUpperCase() === upper || item.label.toUpperCase() === upper
  );
  if (found) return found;

  // Auto-profile any brand new symbol on the client as well
  const base = upper.split(".")[0];
  const isFx = base.length === 6 && !base.startsWith("XAU") && !base.startsWith("BTC");
  const isJpy = isFx && base.endsWith("JPY");
  return {
    symbol,
    label: base.slice(0, 8),
    full_name: base,
    asset_class: isJpy ? "jpy_fx" : isFx ? "fx" : "custom",
    decimals: isJpy ? 3 : isFx ? 5 : 2,
    threshold_pct: isFx ? 0.12 : 0.25,
    has_gex: false,
  };
}

export const TF_MINUTES: Record<AetherTimeframe, number> = {
  "5m": 5,
  "15m": 15,
  "30m": 30,
  "1h": 60,
  "4h": 240,
  "1d": 1440,
};

export interface ComputedChartModel {
  symbol: CanonicalSymbol;
  label: string;
  assetClass: string;
  decimals: number;
  timeframe: AetherTimeframe;
  isLive: boolean;
  candles: AetherCandle[];
  haCandles: AetherCandle[];
  ema20: number[];
  ema50: number[];
  vwap: number[];
  atr: number;
  trend: string;
  orderBlocks: OrderBlockItem[];
  fvgs: FvgItem[];
  structures: StructureBreakItem[];
  srZones: SrZoneItem[];
  historicalSr: SrZoneItem[];
  harmonic: HarmonicOverlay | null;
  classic: NonNullable<AetherBundleResponse["patterns"]>["classic"];
  fibo: { startIdx: number; levels: FiboLevel[] } | null;
  channel: TrendChannelOverlay | null;
  profile: MarketProfileOverlay | null;
  gex: GexWallsOverlay | null;
  timeMachine: TimeMachineOverlay | null;
  confluenceZones: ConfluenceZone[];
  signal: LiveSignalLadder | null;
  fakeoutLabel: string;
  newsItems: NewsMarkerItem[];
  matchedNews: NewsMarkerItem[];
  thresholdPct: number;
}

export function formatPrice(val: number, decimals = 2): string {
  if (!Number.isFinite(val)) return "—";
  return formatNumber(val, decimals);
}

/** Gün içi mumlar ziyaretçinin kendi saatiyle yazılır (sitenin geri kalanı gibi); günlük mumun tarihi UTC günüdür. */
export function formatTimestamp(ms: number, timeframe?: AetherTimeframe): string {
  const d = new Date(ms);
  const pad = (n: number) => String(n).padStart(2, "0");
  if (timeframe === "1d") {
    const yy = String(d.getUTCFullYear()).slice(-2);
    return `${pad(d.getUTCDate())}/${pad(d.getUTCMonth() + 1)}/${yy}`;
  }
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function computeHeikinAshi(candles: AetherCandle[], decimals = 2): AetherCandle[] {
  const out: AetherCandle[] = [];
  let prevHaOpen = 0;
  let prevHaClose = 0;
  for (let i = 0; i < candles.length; i++) {
    const c = candles[i];
    const haClose = (c.open + c.high + c.low + c.close) / 4;
    // Keep unrounded float64 state across bars to eliminate cumulative rounding drift
    const haOpen = i === 0 ? (c.open + c.close) / 2 : (prevHaOpen + prevHaClose) / 2;
    const haHigh = Math.max(c.high, haOpen, haClose);
    const haLow = Math.min(c.low, haOpen, haClose);
    prevHaOpen = haOpen;
    prevHaClose = haClose;
    out.push({
      timestamp: c.timestamp,
      open: +haOpen.toFixed(decimals),
      high: +haHigh.toFixed(decimals),
      low: +haLow.toFixed(decimals),
      close: +haClose.toFixed(decimals),
      volume: c.volume,
    });
  }
  return out;
}

export function computeEMA(candles: AetherCandle[], period: number): number[] {
  if (!candles.length) return [];
  const p = Math.max(1, Math.min(period, candles.length));
  const k = 2 / (period + 1);
  const out: number[] = new Array(candles.length);
  // Standard institutional SMA seed over the first `p` bars
  let sum = 0;
  for (let i = 0; i < p; i++) {
    sum += candles[i].close;
    out[i] = sum / (i + 1);
  }
  let prev = out[p - 1];
  for (let i = p; i < candles.length; i++) {
    prev = candles[i].close * k + prev * (1 - k);
    out[i] = prev;
  }
  return out;
}

export type VwapAnchorMode = "day" | "week" | "month" | "none";

export function computeVWAP(candles: AetherCandle[], resetMode: boolean | VwapAnchorMode = "day"): number[] {
  const mode: VwapAnchorMode = resetMode === true ? "day" : resetMode === false ? "none" : resetMode;
  const out: number[] = [];
  let cumPV = 0;
  let cumV = 0;
  let prevKey = -1;
  for (const c of candles) {
    if (mode !== "none" && Number.isFinite(c.timestamp) && c.timestamp > 0) {
      let periodKey = -1;
      if (mode === "day") {
        periodKey = Math.floor(c.timestamp / 86_400_000);
      } else if (mode === "week") {
        // ISO week reset on Monday 00:00 UTC (1970-01-01 was Thursday -> +3 days aligns to Monday)
        periodKey = Math.floor((c.timestamp + 3 * 86_400_000) / (7 * 86_400_000));
      } else if (mode === "month") {
        const dt = new Date(c.timestamp);
        periodKey = dt.getUTCFullYear() * 12 + dt.getUTCMonth();
      }
      if (periodKey !== prevKey) {
        cumPV = 0;
        cumV = 0;
        prevKey = periodKey;
      }
    }
    const tp = (c.high + c.low + c.close) / 3;
    const v = Math.max(1, c.volume || 1);
    cumPV += tp * v;
    cumV += v;
    out.push(cumPV / cumV);
  }
  return out;
}

export function computeATR(candles: AetherCandle[], period = 14): number {
  if (candles.length < 2) return 1;
  const trs: number[] = [];
  for (let i = 1; i < candles.length; i++) {
    const c = candles[i];
    const pc = candles[i - 1].close;
    trs.push(Math.max(c.high - c.low, Math.abs(c.high - pc), Math.abs(c.low - pc)));
  }
  if (trs.length <= period) {
    return trs.reduce((a, b) => a + b, 0) / Math.max(1, trs.length);
  }
  // Wilder's Smoothed ATR (RMA) matching backend & MT5/TradingView
  let atr = trs.slice(0, period).reduce((a, b) => a + b, 0) / period;
  for (let i = period; i < trs.length; i++) {
    atr = (atr * (period - 1) + trs[i]) / period;
  }
  return atr;
}

function sortedQuantile(vals: number[], q: number): number {
  if (!vals.length) return 0;
  const s = [...vals].sort((a, b) => a - b);
  const pos = Math.max(0, Math.min(1, q)) * (s.length - 1);
  const lo = Math.floor(pos);
  const hi = Math.min(s.length - 1, lo + 1);
  return s[lo] + (s[hi] - s[lo]) * (pos - lo);
}

function findFractalPivots(candles: AetherCandle[], left: number, right: number): { highs: number[]; lows: number[] } {
  const n = candles.length;
  const highs: number[] = [];
  const lows: number[] = [];
  for (let i = left; i < n - right; i++) {
    const hi = candles[i].high;
    const lo = candles[i].low;
    let isHi = true;
    let strictHi = false;
    let isLo = true;
    let strictLo = false;
    for (let k = 1; k <= left; k++) {
      if (hi < candles[i - k].high) isHi = false;
      if (hi > candles[i - k].high) strictHi = true;
      if (lo > candles[i - k].low) isLo = false;
      if (lo < candles[i - k].low) strictLo = true;
    }
    for (let k = 1; k <= right; k++) {
      if (hi < candles[i + k].high) isHi = false;
      if (hi > candles[i + k].high) strictHi = true;
      if (lo > candles[i + k].low) isLo = false;
      if (lo < candles[i + k].low) strictLo = true;
    }
    if (isHi && strictHi) highs.push(i);
    if (isLo && strictLo) lows.push(i);
  }
  return { highs, lows };
}

function collectMultiScalePivots(candles: AetherCandle[], maxPivots = 28): { highs: number[]; lows: number[]; earlyHi: number; earlyLo: number } {
  const n = candles.length;
  const fine = findFractalPivots(candles, 3, 3);
  const macro = n >= 20 ? findFractalPivots(candles, 6, 6) : { highs: [] as number[], lows: [] as number[] };

  const earlyEnd = Math.max(10, Math.floor(n * 0.72));
  let earlyHi = 0;
  let earlyLo = 0;
  for (let i = 1; i < earlyEnd; i++) {
    if (candles[i].high > candles[earlyHi].high) earlyHi = i;
    if (candles[i].low < candles[earlyLo].low) earlyLo = i;
  }

  const protectedHi = new Set<number>([...macro.highs, earlyHi]);
  const protectedLo = new Set<number>([...macro.lows, earlyLo]);

  const mergeAndCap = (indices: number[], isHigh: boolean, prot: Set<number>, anchor: number): number[] => {
    const uniq = Array.from(new Set(indices)).sort((a, b) => a - b);
    if (!uniq.length) return [];
    const merged: number[] = [uniq[0]];
    for (let k = 1; k < uniq.length; k++) {
      const idx = uniq[k];
      const prev = merged[merged.length - 1];
      if (idx - prev < 5) {
        if (isHigh) {
          if (candles[idx].high > candles[prev].high) merged[merged.length - 1] = idx;
        } else {
          if (candles[idx].low < candles[prev].low) merged[merged.length - 1] = idx;
        }
      } else {
        merged.push(idx);
      }
    }
    if (merged.length <= maxPivots) return merged;

    const prominence = (i: number): number => {
      const w0 = Math.max(0, i - 12);
      const w1 = Math.min(n, i + 13);
      let prom = 0;
      if (isHigh) {
        let opp = Infinity;
        for (let k = w0; k < w1; k++) if (candles[k].low < opp) opp = candles[k].low;
        prom = Math.max(0, candles[i].high - opp);
      } else {
        let opp = -Infinity;
        for (let k = w0; k < w1; k++) if (candles[k].high > opp) opp = candles[k].high;
        prom = Math.max(0, opp - candles[i].low);
      }
      const boost = prot.has(i) ? 1.25 : 1.0;
      return prom * boost * (1.0 + 0.12 * (i / Math.max(1, n)));
    };

    const top = [...merged].sort((a, b) => prominence(b) - prominence(a)).slice(0, maxPivots);
    if (!top.includes(anchor)) top[top.length - 1] = anchor;
    return Array.from(new Set(top)).sort((a, b) => a - b);
  };

  const highs = mergeAndCap([...fine.highs, ...macro.highs, earlyHi], true, protectedHi, earlyHi);
  const lows = mergeAndCap([...fine.lows, ...macro.lows, earlyLo], false, protectedLo, earlyLo);
  return { highs, lows, earlyHi, earlyLo };
}

export interface ChannelComputeOptions {
  fallbackLookback?: number;
  /** Optional locked origin bar index for interactive user span control (maximum consistency). */
  lockedStartIdx?: number | null;
}

/**
 * V2 Multi-Scale Pivot-Anchored + Joint Parallel-Rail OLS Trend Channel Detector.
 *
 * 1) Combines fine (L=3) and macro (L=6) fractal pivots across full loaded history (up to 360+ bars).
 * 2) Evaluates swing-high pairs, swing-low pairs, and multi-window HLC3 OLS Raff envelopes.
 * 3) Refines top candidates via exact closed-form Joint Parallel-Rail OLS slope (b*) over both
 *    confirmed upper and lower touch sets simultaneously, adopting strictly improving fits.
 * 4) Supports optional `lockedStartIdx` so dragging the canvas cursor or Span slider re-solves
 *    the exact mathematically consistent channel locked to that exact horizon.
 */
export function computeRegressionChannel(
  candles: AetherCandle[],
  options: number | ChannelComputeOptions = 60
): TrendChannelOverlay | null {
  const fullN = candles.length;
  if (fullN < 16) return null;

  const fallbackLookback = typeof options === "number" ? options : options.fallbackLookback ?? 60;
  const lockedStartIdx = typeof options === "number" ? null : options.lockedStartIdx ?? null;

  // Research-validated Auto window (W=420B -> 87.0% OOS rail bounce + <8ms execution on 1,200+ bar histories).
  // Manual lockedStartIdx mode uses the full history so users can drag back across all 1,200+ bars!
  const autoOff = lockedStartIdx === null && fullN > 420 ? fullN - 420 : 0;
  const src = autoOff > 0 ? candles.slice(autoOff) : candles;
  const n = src.length;
  const shiftResult = (ch: TrendChannelOverlay | null): TrendChannelOverlay | null => {
    if (!ch || autoOff === 0) return ch;
    return {
      ...ch,
      startIdx: ch.startIdx + autoOff,
      endIdx: ch.endIdx + autoOff,
      upperTouches: ch.upperTouches?.map((i) => i + autoOff),
      lowerTouches: ch.lowerTouches?.map((i) => i + autoOff),
    };
  };

  const atr = Math.max(computeATR(src.slice(-200), 14), 1e-9);
  const endIdx = n - 1;

  // Exact O(1) prefix sums for OLS over any suffix [startIdx .. n-1]
  const prefC = new Float64Array(n + 1);
  const prefIC = new Float64Array(n + 1);
  const prefC2 = new Float64Array(n + 1);
  for (let i = 0; i < n; i++) {
    const ci = src[i].close;
    prefC[i + 1] = prefC[i] + ci;
    prefIC[i + 1] = prefIC[i] + i * ci;
    prefC2[i + 1] = prefC2[i] + ci * ci;
  }

  // Exact O(1) suffix peak/trough indices
  const sufPeak = new Int32Array(n);
  const sufTrough = new Int32Array(n);
  sufPeak[endIdx] = endIdx;
  sufTrough[endIdx] = endIdx;
  for (let i = endIdx - 1; i >= 0; i--) {
    sufPeak[i] = src[i].high >= src[sufPeak[i + 1]].high ? i : sufPeak[i + 1];
    sufTrough[i] = src[i].low <= src[sufTrough[i + 1]].low ? i : sufTrough[i + 1];
  }

  const o1SlopeOk = (startIdx: number, slope: number, strictOrigin: boolean): boolean => {
    const span = endIdx - startIdx + 1;
    if (span < (strictOrigin ? 38 : 30) || !Number.isFinite(slope)) return false;
    const sumC = prefC[n] - prefC[startIdx];
    const my = sumC / span;
    const mx = (span - 1) * 0.5;
    const sumXC = prefIC[n] - prefIC[startIdx] - startIdx * sumC;
    const sxx = (span * (span * span - 1)) / 12;
    const sxy = sumXC - span * mx * my;
    const ssTot = prefC2[n] - prefC2[startIdx] - span * my * my;
    if (ssTot <= 1e-12 || sxx <= 1e-12) return false;
    const olsSlope = sxy / sxx;
    const olsSsRes = Math.max(0, ssTot - olsSlope * sxy);
    const olsR2 = Math.max(0, Math.min(0.99, 1 - olsSsRes / ssTot));
    const candSsRes = Math.max(0, ssTot - 2 * slope * sxy + slope * slope * sxx);
    const candR2 = Math.max(0, Math.min(0.99, 1 - candSsRes / ssTot));
    if (candSsRes > ssTot * 1.04) return false;
    if (Math.abs(slope * span) > 2.0 * atr && candR2 < 0.14) return false;
    if (olsR2 >= 0.25 && (slope * olsSlope <= 0 || candR2 < olsR2 * 0.65)) return false;
    const slopeGapAtr = (Math.abs(slope - olsSlope) * span) / atr;
    if (olsR2 < 0.15 && slopeGapAtr > 2.5) return false;
    if (strictOrigin) {
      const maxLag = Math.min(18, Math.max(8, Math.floor(span * 0.08)));
      if (slope < -atr * 0.015 && sufPeak[startIdx] - startIdx > maxLag) return false;
      if (slope > atr * 0.015 && sufTrough[startIdx] - startIdx > maxLag) return false;
    }
    return true;
  };

  // Re-alias local candles reference to `src` for all internal calculations
  candles = src;

  const countRailTouches = (
    startIdx: number,
    slope: number,
    uStart: number,
    lStart: number,
    tolTouch: number,
    pivList: number[],
    isUpper: boolean
  ): number[] => {
    const touched: number[] = [];
    for (const idx of pivList) {
      if (idx < startIdx) continue;
      const rail = (isUpper ? uStart : lStart) + slope * (idx - startIdx);
      const px = isUpper ? candles[idx].high : candles[idx].low;
      if (Math.abs(px - rail) <= tolTouch) {
        if (!touched.length || idx - touched[touched.length - 1] >= 5) {
          touched.push(idx);
        }
      }
    }
    return touched;
  };

  const evaluateCandidate = (
    startIdx: number,
    slope: number,
    upperStart: number,
    lowerStart: number,
    ph: number[],
    pl: number[],
    method: "pivot_high" | "pivot_low" | "adaptive_lr" | "joint_ols",
    strictOrigin = true
  ): (TrendChannelOverlay & { _score: number }) | null => {
    const span = endIdx - startIdx + 1;
    const width = upperStart - lowerStart;
    const minSpan = strictOrigin ? 38 : 30;
    if (span < minSpan || width <= atr * 1.2 || !Number.isFinite(width) || !Number.isFinite(slope)) {
      return null;
    }

    // Exact OLS of closes inside [startIdx .. endIdx]
    const mx = (span - 1) / 2;
    let sumY = 0;
    for (let i = startIdx; i < n; i++) sumY += candles[i].close;
    const my = sumY / span;
    let sxx = 0;
    let sxy = 0;
    let ssTot = 0;
    for (let x = 0; x < span; x++) {
      const dx = x - mx;
      const dy = candles[startIdx + x].close - my;
      sxx += dx * dx;
      sxy += dx * dy;
      ssTot += dy * dy;
    }
    if (ssTot <= 1e-12 || sxx <= 1e-12) return null;
    const olsSlope = sxy / sxx;
    const olsInt = my - olsSlope * mx;
    let olsSsRes = 0;
    let candSsRes = 0;
    const candInt = my - slope * mx;
    for (let x = 0; x < span; x++) {
      const c = candles[startIdx + x].close;
      olsSsRes += (c - (olsInt + olsSlope * x)) ** 2;
      candSsRes += (c - (candInt + slope * x)) ** 2;
    }
    const olsR2 = Math.max(0, Math.min(0.99, 1 - olsSsRes / ssTot));
    const candR2 = Math.max(0, Math.min(0.99, 1 - candSsRes / ssTot));

    // 1) Slope-Trend Consistency Guard
    if (candSsRes > ssTot * 1.04) return null;
    if (Math.abs(slope * span) > 2.0 * atr && candR2 < 0.14) return null;
    if (olsR2 >= 0.25 && (slope * olsSlope <= 0 || candR2 < olsR2 * 0.65)) return null;
    const slopeGapAtr = (Math.abs(slope - olsSlope) * span) / atr;
    if (olsR2 < 0.15 && slopeGapAtr > 2.5) return null;

    // 2) Trend-Origin Alignment Guard (descending starts tightly at peak; ascending starts tightly at trough)
    let originAnchored = false;
    if (strictOrigin) {
      const maxOriginLag = Math.min(18, Math.max(8, Math.floor(span * 0.08)));
      if (slope < -atr * 0.015) {
        let peakI = startIdx;
        for (let i = startIdx + 1; i < n; i++) if (candles[i].high > candles[peakI].high) peakI = i;
        const lag = peakI - startIdx;
        if (lag > maxOriginLag) return null;
        if (lag > 3 && candles[peakI].high - candles[startIdx].low > 0.65 * width) return null;
        originAnchored = lag <= 4;
      } else if (slope > atr * 0.015) {
        let troughI = startIdx;
        for (let i = startIdx + 1; i < n; i++) if (candles[i].low < candles[troughI].low) troughI = i;
        const lag = troughI - startIdx;
        if (lag > maxOriginLag) return null;
        if (lag > 3 && candles[startIdx].high - candles[troughI].low > 0.65 * width) return null;
        originAnchored = lag <= 4;
      }
    }

    // 3) Containment & severe break check
    const tolClose = Math.max(0.35 * atr, 0.04 * width);
    const tolTouch = Math.max(0.45 * atr, 0.075 * width);
    let insideClose = 0;
    let severeBreaks = 0;
    let segHi = -Infinity;
    let segLo = Infinity;
    for (let i = startIdx; i < n; i++) {
      const dx = i - startIdx;
      const u = upperStart + slope * dx;
      const l = lowerStart + slope * dx;
      const c = candles[i].close;
      if (candles[i].high > segHi) segHi = candles[i].high;
      if (candles[i].low < segLo) segLo = candles[i].low;
      if (c >= l - tolClose && c <= u + tolClose) insideClose++;
      const over = Math.max(c - u, l - c, 0);
      if (over > Math.max(0.75 * atr, 0.12 * width)) severeBreaks++;
    }
    const containment = insideClose / span;
    const minCont = strictOrigin ? 0.88 : 0.84;
    if (containment < minCont || severeBreaks > Math.max(2, Math.floor(span * (strictOrigin ? 0.04 : 0.06)))) {
      return null;
    }

    // Current price relevance
    const uNow = upperStart + slope * (endIdx - startIdx);
    const lNow = lowerStart + slope * (endIdx - startIdx);
    const cNow = candles[endIdx].close;
    const nowOver = Math.max(cNow - uNow, lNow - cNow, 0);
    if (strictOrigin && nowOver > Math.max(1.2 * atr, 0.22 * width)) return null;

    // 4) Distinct pivot touch counting (spaced >= 5 bars)
    const upperTouches = countRailTouches(startIdx, slope, upperStart, lowerStart, tolTouch, ph, true);
    const lowerTouches = countRailTouches(startIdx, slope, upperStart, lowerStart, tolTouch, pl, false);
    if (
      upperTouches.length < 1 ||
      lowerTouches.length < 1 ||
      upperTouches.length + lowerTouches.length < (strictOrigin ? 3 : 2)
    ) {
      return null;
    }

    const segRange = Math.max(segHi - segLo, atr);
    const widthRatio = width / segRange;
    const compactness = Math.max(0, 1 - widthRatio);
    const balancedTouches =
      Math.min(upperTouches.length, 5) +
      Math.min(lowerTouches.length, 5) +
      (upperTouches.length >= 2 && lowerTouches.length >= 2 ? 1.4 : 0);
    const maturity = Math.min(1.25, Math.log(1 + span / 40) * 0.72);
    const originBonus = originAnchored ? 0.45 : 0;

    const score =
      candR2 * 3.4 +
      containment * 2.2 +
      balancedTouches * 0.55 +
      compactness * 2.4 +
      maturity * 1.45 +
      originBonus -
      (widthRatio > 0.9 ? 0.8 : 0) -
      severeBreaks * 0.3 -
      (nowOver / atr) * 0.35 -
      Math.min(1.5, slopeGapAtr * 0.15);

    const midStart = 0.5 * (upperStart + lowerStart);
    const halfWidth = 0.5 * width;
    const midNow = 0.5 * (uNow + lNow);
    const posPct = ((cNow - lNow) / Math.max(uNow - lNow, 1e-9)) * 100;

    return {
      startIdx,
      endIdx,
      slope,
      intercept: midStart,
      dev: halfWidth,
      r2: +candR2.toFixed(2),
      span,
      containment: +containment.toFixed(3),
      method,
      upperTouches,
      lowerTouches,
      positionPct: +posPct.toFixed(1),
      upperNow: uNow,
      midNow,
      lowerNow: lNow,
      _score: score,
    };
  };

  const refineJointOls = (
    cand: TrendChannelOverlay & { _score: number },
    ph: number[],
    pl: number[],
    strictOrigin: boolean
  ): TrendChannelOverlay & { _score: number } => {
    const uT = cand.upperTouches ?? [];
    const lT = cand.lowerTouches ?? [];
    if (uT.length < 2 || lT.length < 2) return cand;
    const sIdx = cand.startIdx;
    const ux = uT.map((i) => i - sIdx);
    const uy = uT.map((i) => candles[i].high);
    const lx = lT.map((j) => j - sIdx);
    const ly = lT.map((j) => candles[j].low);

    const mux = ux.reduce((a, b) => a + b, 0) / ux.length;
    const muy = uy.reduce((a, b) => a + b, 0) / uy.length;
    const mlx = lx.reduce((a, b) => a + b, 0) / lx.length;
    const mly = ly.reduce((a, b) => a + b, 0) / ly.length;

    let num = 0;
    let den = 0;
    for (let k = 0; k < ux.length; k++) {
      num += (ux[k] - mux) * (uy[k] - muy);
      den += (ux[k] - mux) ** 2;
    }
    for (let k = 0; k < lx.length; k++) {
      num += (lx[k] - mlx) * (ly[k] - mly);
      den += (lx[k] - mlx) ** 2;
    }
    if (den <= 1e-12) return cand;
    const bStar = num / den;

    const upAll: number[] = [];
    const loAll: number[] = [];
    for (let i = sIdx; i < n; i++) {
      const dx = i - sIdx;
      upAll.push(candles[i].high - bStar * dx);
      loAll.push(candles[i].low - bStar * dx);
    }
    const uQ = sortedQuantile(upAll, 0.985);
    const lQ = sortedQuantile(loAll, 0.015);
    const uTouchInt = muy - bStar * mux;
    const lTouchInt = mly - bStar * mlx;
    const uStart = Math.abs(uTouchInt - uQ) <= 0.55 * atr ? uTouchInt : uQ;
    const lStart = Math.abs(lTouchInt - lQ) <= 0.55 * atr ? lTouchInt : lQ;

    const refined = evaluateCandidate(sIdx, bStar, uStart, lStart, ph, pl, "joint_ols", strictOrigin);
    if (refined && refined._score >= cand._score) return refined;
    return cand;
  };

  // Manual horizon lock mode: user explicitly picked lockedStartIdx via canvas handle or Span slider
  if (lockedStartIdx !== null && n >= 32) {
    const locked = Math.max(0, Math.min(n - 32, Math.round(lockedStartIdx)));
    const { highs: ph, lows: pl } = collectMultiScalePivots(candles, n > 500 ? 20 : 24);
    const topCands: (TrendChannelOverlay & { _score: number })[] = [];
    const pushTop = (cand: (TrendChannelOverlay & { _score: number }) | null) => {
      if (!cand) return;
      if (topCands.length < 6) {
        topCands.push(cand);
        topCands.sort((a, b) => b._score - a._score);
      } else if (cand._score > topCands[topCands.length - 1]._score) {
        topCands[topCands.length - 1] = cand;
        topCands.sort((a, b) => b._score - a._score);
      }
    };

    const span = n - locked;
    const p1Max = locked + Math.max(18, Math.floor(span * 0.38));

    // A) Pivot-high anchored slopes inside [locked .. endIdx], O(1) pre-filtered for 60fps dragging
    const subPh = ph.filter((idx) => idx >= locked);
    const subPl = pl.filter((idx) => idx >= locked);
    for (let a = 0; a < subPh.length; a++) {
      const p1 = subPh[a];
      if (p1 > p1Max) break;
      for (let b = a + 1; b < subPh.length; b++) {
        const p2 = subPh[b];
        if (p2 - p1 < 8) continue;
        const slope = (candles[p2].high - candles[p1].high) / (p2 - p1);
        if (!o1SlopeOk(locked, slope, false)) continue;
        const uAtLocked = candles[p1].high - slope * (p1 - locked);
        const upRes: number[] = [];
        const loDiffs: number[] = [];
        for (let i = locked; i < n; i++) {
          const line = uAtLocked + slope * (i - locked);
          upRes.push(candles[i].high - line);
          loDiffs.push(candles[i].low - line);
        }
        const uStart = uAtLocked + Math.max(0, sortedQuantile(upRes, 0.98));
        let lowOff = sortedQuantile(loDiffs, 0.02);
        let bestPivDiff: number | null = null;
        let bestDist = Infinity;
        for (const pi of subPl) {
          const d = candles[pi].low - (uAtLocked + slope * (pi - locked));
          const dist = Math.abs(d - lowOff);
          if (dist < bestDist) {
            bestDist = dist;
            bestPivDiff = d;
          }
        }
        if (bestPivDiff !== null && bestDist <= 0.6 * atr) lowOff = bestPivDiff;
        pushTop(evaluateCandidate(locked, slope, uStart, uAtLocked + lowOff, ph, pl, "pivot_high", false));
      }
    }

    // B) Pivot-low anchored slopes inside [locked .. endIdx], O(1) pre-filtered for 60fps dragging
    for (let a = 0; a < subPl.length; a++) {
      const p1 = subPl[a];
      if (p1 > p1Max) break;
      for (let b = a + 1; b < subPl.length; b++) {
        const p2 = subPl[b];
        if (p2 - p1 < 8) continue;
        const slope = (candles[p2].low - candles[p1].low) / (p2 - p1);
        if (!o1SlopeOk(locked, slope, false)) continue;
        const lAtLocked = candles[p1].low - slope * (p1 - locked);
        const loRes: number[] = [];
        const upDiffs: number[] = [];
        for (let i = locked; i < n; i++) {
          const line = lAtLocked + slope * (i - locked);
          loRes.push(line - candles[i].low);
          upDiffs.push(candles[i].high - line);
        }
        const lStart = lAtLocked - Math.max(0, sortedQuantile(loRes, 0.98));
        let upOff = sortedQuantile(upDiffs, 0.98);
        let bestPivDiff: number | null = null;
        let bestDist = Infinity;
        for (const pi of subPh) {
          const d = candles[pi].high - (lAtLocked + slope * (pi - locked));
          const dist = Math.abs(d - upOff);
          if (dist < bestDist) {
            bestDist = dist;
            bestPivDiff = d;
          }
        }
        if (bestPivDiff !== null && bestDist <= 0.6 * atr) upOff = bestPivDiff;
        pushTop(evaluateCandidate(locked, slope, lAtLocked + upOff, lStart, ph, pl, "pivot_low", false));
      }
    }

    // C) Exact HLC3 OLS Raff channel anchored at `locked`
    const mx = (span - 1) / 2;
    let sumY = 0;
    const ys: number[] = new Array(span);
    for (let x = 0; x < span; x++) {
      const c = candles[locked + x];
      const y = (c.high + c.low + c.close) / 3;
      ys[x] = y;
      sumY += y;
    }
    const my = sumY / span;
    let sxx = 0;
    let sxy = 0;
    for (let x = 0; x < span; x++) {
      const dx = x - mx;
      sxx += dx * dx;
      sxy += dx * (ys[x] - my);
    }
    if (sxx > 1e-12) {
      const slope = sxy / sxx;
      const intercept = my - slope * mx;
      const upRes: number[] = [];
      const loRes: number[] = [];
      for (let x = 0; x < span; x++) {
        const reg = intercept + slope * x;
        upRes.push(candles[locked + x].high - reg);
        loRes.push(reg - candles[locked + x].low);
      }
      pushTop(
        evaluateCandidate(
          locked,
          slope,
          intercept + sortedQuantile(upRes, 0.97),
          intercept - sortedQuantile(loRes, 0.97),
          ph,
          pl,
          "adaptive_lr",
          false
        )
      );
    }

    if (topCands.length) {
      const refined = topCands.map((c) => refineJointOls(c, ph, pl, false));
      refined.sort((a, b) => b._score - a._score);
      const { _score: _unused, ...clean } = refined[0];
      return { ...clean, isManual: true };
    }
  } else if (n >= 38) {
    // Auto institutional V2 search over optimal 420-bar window (O(1) pre-filtered)
    const { highs: ph, lows: pl, earlyHi, earlyLo } = collectMultiScalePivots(candles, 24);
    const topCands: (TrendChannelOverlay & { _score: number })[] = [];
    const pushTop = (cand: (TrendChannelOverlay & { _score: number }) | null) => {
      if (!cand) return;
      if (topCands.length < 6) {
        topCands.push(cand);
        topCands.sort((a, b) => b._score - a._score);
      } else if (cand._score > topCands[topCands.length - 1]._score) {
        topCands[topCands.length - 1] = cand;
        topCands.sort((a, b) => b._score - a._score);
      }
    };

    // A) Swing-High anchored parallel channels
    for (let a = 0; a < ph.length; a++) {
      const p1 = ph[a];
      if (endIdx - p1 < 38) continue;
      for (let b = a + 1; b < ph.length; b++) {
        const p2 = ph[b];
        if (p2 - p1 < 8) continue;
        const slope = (candles[p2].high - candles[p1].high) / (p2 - p1);
        if (!o1SlopeOk(p1, slope, true)) continue;
        const uStart = candles[p1].high;
        const diffs: number[] = [];
        for (let i = p1; i < n; i++) diffs.push(candles[i].low - (uStart + slope * (i - p1)));
        let lowOff = sortedQuantile(diffs, 0.02);
        let bestPivDiff: number | null = null;
        let bestDist = Infinity;
        for (const pi of pl) {
          if (pi < p1) continue;
          const d = candles[pi].low - (uStart + slope * (pi - p1));
          const dist = Math.abs(d - lowOff);
          if (dist < bestDist) {
            bestDist = dist;
            bestPivDiff = d;
          }
        }
        if (bestPivDiff !== null && bestDist <= 0.6 * atr) lowOff = bestPivDiff;
        pushTop(evaluateCandidate(p1, slope, uStart, uStart + lowOff, ph, pl, "pivot_high", true));
      }
    }

    // B) Swing-Low anchored parallel channels
    for (let a = 0; a < pl.length; a++) {
      const p1 = pl[a];
      if (endIdx - p1 < 38) continue;
      for (let b = a + 1; b < pl.length; b++) {
        const p2 = pl[b];
        if (p2 - p1 < 8) continue;
        const slope = (candles[p2].low - candles[p1].low) / (p2 - p1);
        if (!o1SlopeOk(p1, slope, true)) continue;
        const lStart = candles[p1].low;
        const diffs: number[] = [];
        for (let i = p1; i < n; i++) diffs.push(candles[i].high - (lStart + slope * (i - p1)));
        let upOff = sortedQuantile(diffs, 0.98);
        let bestPivDiff: number | null = null;
        let bestDist = Infinity;
        for (const pi of ph) {
          if (pi < p1) continue;
          const d = candles[pi].high - (lStart + slope * (pi - p1));
          const dist = Math.abs(d - upOff);
          if (dist < bestDist) {
            bestDist = dist;
            bestPivDiff = d;
          }
        }
        if (bestPivDiff !== null && bestDist <= 0.6 * atr) upOff = bestPivDiff;
        pushTop(evaluateCandidate(p1, slope, lStart + upOff, lStart, ph, pl, "pivot_low", true));
      }
    }

    // C) Multi-window HLC3 OLS Raff-envelope candidates (60..420B + macro extremes, matching backend)
    const rawStarts = [60, 95, 135, 180, 240, 320, 420, n]
      .filter((lb) => n >= lb || lb === n)
      .map((lb) => Math.max(0, n - lb));
    const winStarts = Array.from(new Set([...rawStarts, earlyHi, earlyLo])).sort((a, b) => a - b);
    for (const sIdx of winStarts) {
      const span = n - sIdx;
      if (span < 38) continue;
      const mx = (span - 1) / 2;
      let sumY = 0;
      const ys: number[] = new Array(span);
      for (let x = 0; x < span; x++) {
        const c = candles[sIdx + x];
        const y = (c.high + c.low + c.close) / 3;
        ys[x] = y;
        sumY += y;
      }
      const my = sumY / span;
      let sxx = 0;
      let sxy = 0;
      for (let x = 0; x < span; x++) {
        const dx = x - mx;
        sxx += dx * dx;
        sxy += dx * (ys[x] - my);
      }
      if (sxx <= 1e-12) continue;
      const slope = sxy / sxx;
      if (!o1SlopeOk(sIdx, slope, true)) continue;
      const intercept = my - slope * mx;
      const upRes: number[] = [];
      const loRes: number[] = [];
      for (let x = 0; x < span; x++) {
        const reg = intercept + slope * x;
        upRes.push(candles[sIdx + x].high - reg);
        loRes.push(reg - candles[sIdx + x].low);
      }
      pushTop(
        evaluateCandidate(
          sIdx,
          slope,
          intercept + sortedQuantile(upRes, 0.97),
          intercept - sortedQuantile(loRes, 0.97),
          ph,
          pl,
          "adaptive_lr",
          true
        )
      );
    }

    if (topCands.length) {
      const refined = topCands.map((c) => refineJointOls(c, ph, pl, true));
      refined.sort((a, b) => b._score - a._score);
      const { _score: _unused, ...clean } = refined[0];
      return shiftResult(clean);
    }
  }

  // Fallback OLS Raff channel (outlier-resistant median half-range floor; honors lockedStartIdx if set)
  const startIdx =
    lockedStartIdx !== null
      ? Math.max(0, Math.min(n - 16, Math.round(lockedStartIdx)))
      : Math.max(0, n - Math.max(fallbackLookback, Math.min(n, 100)));
  const span = endIdx - startIdx + 1;
  const mx = (span - 1) / 2;
  let sumY = 0;
  for (let i = startIdx; i < n; i++) sumY += candles[i].close;
  const my = sumY / span;
  let sxx = 0;
  let sxy = 0;
  let ssTot = 0;
  for (let x = 0; x < span; x++) {
    const dx = x - mx;
    const dy = candles[startIdx + x].close - my;
    sxx += dx * dx;
    sxy += dx * dy;
    ssTot += dy * dy;
  }
  if (sxx <= 1e-12) return null;
  const slope = sxy / sxx;
  const intercept = my - slope * mx;
  let ssRes = 0;
  const upRes: number[] = [];
  const loRes: number[] = [];
  for (let x = 0; x < span; x++) {
    const c = candles[startIdx + x];
    const reg = intercept + slope * x;
    ssRes += (c.close - reg) ** 2;
    upRes.push(c.high - reg);
    loRes.push(reg - c.low);
  }
  const uStart = intercept + sortedQuantile(upRes, 0.95);
  const lStart = intercept - sortedQuantile(loRes, 0.95);
  const halfRanges = candles.slice(startIdx).map((c) => Math.max(0, (c.high - c.low) * 0.5));
  const medHalfRange = sortedQuantile(halfRanges, 0.5);
  const dev = Math.max(medHalfRange, 0.5 * (uStart - lStart));
  const midStart = 0.5 * (uStart + lStart);
  const midNow = midStart + slope * (endIdx - startIdx);
  const uNow = midNow + dev;
  const lNow = midNow - dev;
  const cNow = candles[endIdx].close;
  const posPct = ((cNow - lNow) / Math.max(uNow - lNow, 1e-9)) * 100;
  const r2 = ssTot > 0 ? Math.max(0, Math.min(0.99, 1 - ssRes / ssTot)) : 0;

  let insideClose = 0;
  const tolClose = Math.max(0.35 * atr, 0.04 * (dev * 2));
  for (let i = startIdx; i < n; i++) {
    const m = midStart + slope * (i - startIdx);
    const c = candles[i].close;
    if (c >= m - dev - tolClose && c <= m + dev + tolClose) insideClose++;
  }
  const { highs: fPh, lows: fPl } = collectMultiScalePivots(candles, 24);
  const tolTouch = Math.max(0.45 * atr, 0.075 * (dev * 2));
  const upperTouches = countRailTouches(startIdx, slope, midStart + dev, midStart - dev, tolTouch, fPh, true);
  const lowerTouches = countRailTouches(startIdx, slope, midStart + dev, midStart - dev, tolTouch, fPl, false);

  return shiftResult({
    startIdx,
    endIdx,
    slope,
    intercept: midStart,
    dev,
    r2: +r2.toFixed(2),
    span,
    containment: +(insideClose / span).toFixed(3),
    method: "fallback_lr",
    upperTouches,
    lowerTouches,
    positionPct: +posPct.toFixed(1),
    upperNow: uNow,
    midNow,
    lowerNow: lNow,
    isManual: lockedStartIdx !== null ? true : undefined,
  });
}

/**
 * Client-side mirror of research-validated Historical Macro S/R (strictly outside recent 240B range).
 * Runs seamlessly when backend payload lacks `historical_sr` or during offline preview.
 */
export function computeHistoricalMacroSr(
  candles: AetherCandle[],
  atr: number,
  recentSr: SrZoneItem[],
  decimals = 2,
  activeWindow = 240,
  clusterAtrMult = 0.5,
  bandAtrMult = 0.22
): SrZoneItem[] {
  const n = candles.length;
  if (n <= activeWindow + 30) return [];
  const currentPrice = candles[n - 1]?.close ?? 0;
  if (currentPrice <= 0) return [];

  const effAtr = Math.max(atr, currentPrice * 0.0005);
  const cutoff = n - activeWindow;
  let recHi = -Infinity;
  let recLo = Infinity;
  for (let i = cutoff; i < n; i++) {
    if (candles[i].high > recHi) recHi = candles[i].high;
    if (candles[i].low < recLo) recLo = candles[i].low;
  }

  const sw = 10;
  const pivots: { price: number; idx: number }[] = [];
  for (let i = sw; i < cutoff - sw; i++) {
    const h = candles[i].high;
    const l = candles[i].low;
    if (h > recHi) {
      let ok = true;
      let strict = false;
      for (let j = i - sw; j <= i + sw; j++) {
        if (j === i) continue;
        if (candles[j].high > h) {
          ok = false;
          break;
        }
        if (candles[j].high < h) strict = true;
      }
      if (ok && strict) pivots.push({ price: h, idx: i });
    }
    if (l < recLo) {
      let ok = true;
      let strict = false;
      for (let j = i - sw; j <= i + sw; j++) {
        if (j === i) continue;
        if (candles[j].low < l) {
          ok = false;
          break;
        }
        if (candles[j].low > l) strict = true;
      }
      if (ok && strict) pivots.push({ price: l, idx: i });
    }
  }
  if (!pivots.length) return [];

  const clusterTol = Math.max(effAtr * Math.max(0.75, clusterAtrMult * 1.45), currentPrice * 0.0005);
  const band = Math.max(effAtr * bandAtrMult * 1.15, currentPrice * 0.00025);
  pivots.sort((a, b) => a.price - b.price);
  const clusters: { price: number; idx: number }[][] = [];
  for (const pt of pivots) {
    if (!clusters.length) {
      clusters.push([pt]);
      continue;
    }
    const cur = clusters[clusters.length - 1];
    const mean = cur.reduce((s, x) => s + x.price, 0) / cur.length;
    if (pt.price - cur[0].price <= clusterTol * 1.4 && pt.price - mean <= clusterTol) {
      cur.push(pt);
    } else {
      clusters.push([pt]);
    }
  }

  const cands: (SrZoneItem & { _score: number; _dist: number })[] = [];
  for (const cl of clusters) {
    const center = cl.reduce((s, x) => s + x.price, 0) / cl.length;
    if (center >= recLo && center <= recHi) continue;
    if (recentSr.some((r) => Math.abs(center - r.price) < 0.75 * effAtr)) continue;
    const distAtr = Math.abs(center - currentPrice) / effAtr;
    if (distAtr > 24) continue;
    const originIdx = cl.reduce((m, x) => Math.max(m, x.idx), 0);
    const type: "support" | "resistance" = center > currentPrice ? "resistance" : "support";
    cands.push({
      type,
      price: +center.toFixed(decimals),
      band,
      touches: cl.length,
      isHistorical: true,
      originIdx,
      ageBars: n - 1 - originIdx,
      _score: cl.length * 3 + Math.max(0, 12 - distAtr * 0.5),
      _dist: distAtr,
    });
  }

  const pick = (side: "resistance" | "support"): SrZoneItem[] => {
    const pool = cands
      .filter((c) => c.type === side)
      .sort((a, b) => Number(a._dist > 10) - Number(b._dist > 10) || b._score - a._score);
    const out: SrZoneItem[] = [];
    const minSep = Math.max(clusterTol * 0.9, effAtr * 0.85);
    for (const item of pool) {
      if (out.some((p) => Math.abs(item.price - p.price) < minSep)) continue;
      const { _score: _s, _dist: _d, ...clean } = item;
      out.push(clean);
      if (out.length >= 3) break;
    }
    return out.sort((a, b) => Math.abs(a.price - currentPrice) - Math.abs(b.price - currentPrice));
  };

  return [...pick("resistance"), ...pick("support")];
}

export function computeVolumeProfile(candles: AetherCandle[], binsCount = 28): MarketProfileOverlay | null {
  if (candles.length < 10) return null;
  let minP = Infinity;
  let maxP = -Infinity;
  for (const c of candles) {
    minP = Math.min(minP, c.low);
    maxP = Math.max(maxP, c.high);
  }
  const span = maxP - minP;
  if (span <= 1e-12) return null;
  const binSize = span / binsCount;
  const bins = new Array<number>(binsCount).fill(0);

  const addSeg = (segLo: number, segHi: number, w: number) => {
    if (w <= 0) return;
    const b0 = Math.max(0, Math.min(binsCount - 1, Math.floor((segLo - minP) / binSize)));
    const b1 = Math.max(0, Math.min(binsCount - 1, Math.floor((segHi - minP) / binSize)));
    if (b0 === b1 || segHi <= segLo) {
      bins[b0] += w;
      return;
    }
    const segSpan = segHi - segLo;
    for (let b = b0; b <= b1; b++) {
      const binLo = minP + b * binSize;
      const binHi = binLo + binSize;
      const overlap = Math.max(0, Math.min(segHi, binHi) - Math.max(segLo, binLo));
      if (overlap > 0) bins[b] += w * (overlap / segSpan);
    }
  };

  for (const c of candles) {
    const vol = Math.max(1, c.volume || 1);
    const bLo = Math.min(c.open, c.close);
    const bHi = Math.max(c.open, c.close);
    if (bHi > bLo) {
      addSeg(bLo, bHi, vol * 0.7);
      addSeg(c.low, c.high, vol * 0.3);
    } else {
      addSeg(c.low, c.high, vol);
    }
  }

  const totalVol = bins.reduce((a, b) => a + b, 0);
  if (totalVol <= 0) return null;

  let pocBin = 0;
  for (let b = 1; b < binsCount; b++) if (bins[b] > bins[pocBin]) pocBin = b;

  // True CME 70% Value Area expansion outward from POC
  let vaVol = bins[pocBin];
  let loB = pocBin;
  let hiB = pocBin;
  while (vaVol < totalVol * 0.7 && (loB > 0 || hiB < binsCount - 1)) {
    const upV = hiB + 1 < binsCount ? bins[hiB + 1] : -1;
    const dnV = loB - 1 >= 0 ? bins[loB - 1] : -1;
    if (upV >= dnV && hiB + 1 < binsCount) {
      hiB += 1;
      vaVol += bins[hiB];
    } else if (loB - 1 >= 0) {
      loB -= 1;
      vaVol += bins[loB];
    } else {
      break;
    }
  }

  const poc = minP + (pocBin + 0.5) * binSize;
  const vah = minP + (hiB + 1.0) * binSize;
  const val = minP + loB * binSize;
  return { bins, minP, binSize, maxVol: Math.max(...bins, 1), poc, vah, val };
}

function mulberry32(seed: number) {
  let a = seed;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function generatePreviewCandles(symbol: string, tf: AetherTimeframe, decimals = 2): AetherCandle[] {
  const stepMs = TF_MINUTES[tf] * 60_000;
  const rand = mulberry32(symbol.charCodeAt(0) * 37 + TF_MINUTES[tf]);
  const total = 600; // Deep preview series supporting 240B active S/R + Historical Macro S/R + 420B Trend Channel.
  const upper = symbol.toUpperCase();
  const basePrice = upper.includes("NDX")
    ? 26800
    : upper.includes("DAX")
    ? 25800
    : upper.includes("XAU")
    ? 3780
    : upper.includes("OIL")
    ? 83.5
    : decimals >= 4
    ? 1.085
    : 100;
  const scale = basePrice * 0.0012;
  const now = Math.floor(Date.now()/stepMs)*stepMs;
  const out: AetherCandle[] = [];
  let prev = basePrice;
  for (let i = 0; i < total; i++) {
    const wave = Math.sin(i / 11) * scale * 2.2;
    const open = prev;
    const close = open + (rand() - 0.48) * scale * 2.4 + wave * 0.08;
    const hi = Math.max(open, close) + (0.2 + rand() * 0.7) * scale;
    const lo = Math.min(open, close) - (0.2 + rand() * 0.7) * scale;
    out.push({
      timestamp: now - (total - 1 - i) * stepMs,
      open: +open.toFixed(decimals),
      high: +hi.toFixed(decimals),
      low: +lo.toFixed(decimals),
      close: +close.toFixed(decimals),
      volume: Math.round(1000 + rand() * 1400),
    });
    prev = close;
  }
  return out;
}

export function hydrateChartModel(
  symbol: CanonicalSymbol,
  timeframe: AetherTimeframe,
  bundle: AetherBundleResponse | null,
  registry: SymbolRegistryItem[] = DEFAULT_SYMBOL_REGISTRY,
  options?: { lockedChannelSpan?: number | null; lang?: "tr" | "en" }
): ComputedChartModel {
  const symInfo = resolveSymbolDisplay(symbol, registry, bundle?.profile);
  const decimals = symInfo.decimals;
  const hasLiveCandles = Boolean(bundle?.candles && bundle.candles.length >= 20);
  const candles = hasLiveCandles ? bundle!.candles : generatePreviewCandles(symbol, timeframe, decimals);
  const n = candles.length;
  const atr = bundle?.atr && bundle.atr > 0 ? bundle.atr : computeATR(candles.slice(-200));
  const haCandles = computeHeikinAshi(candles, decimals);
  const ema20 = computeEMA(candles, 20);
  const ema50 = computeEMA(candles, 50);
  // Institutional period-anchored VWAP: Daily (<=1h), Weekly (4h), Monthly (1d) — zero 5-year cumulative drift!
  const vwapAnchor: VwapAnchorMode = timeframe === "1d" ? "month" : timeframe === "4h" ? "week" : "day";
  const vwap = computeVWAP(candles, vwapAnchor);

  // 1) Real Active-TF Order Blocks (NEVER fabricate dummy indices when live!)
  const rawObs = bundle?.smc?.order_blocks ?? [];
  const orderBlocks: OrderBlockItem[] = rawObs.map((ob: any) => ({
    type: String(ob.type || "bull").toLowerCase().includes("bear") ? "bear" : "bull",
    startIdx: Math.max(0, Math.min(n - 1, Number(ob.index ?? 0))),
    top: Number(ob.top ?? ob.zone_high ?? 0),
    bottom: Number(ob.bottom ?? ob.zone_low ?? 0),
    score: Math.round(Number(ob.score ?? 60)),
    mitigated: Boolean(ob.mitigated),
    label: ob.label || `${String(ob.type).includes("bear") ? "Supply" : "Demand"} OB · ${Math.round(Number(ob.score ?? 60))}`,
  }));

  // 2) Real Active-TF Fair Value Gaps
  const rawFvgs = bundle?.smc?.fvgs ?? [];
  const fvgs: FvgItem[] = rawFvgs.map((f: any) => ({
    type: String(f.type || f.direction || "bull").toLowerCase().includes("bear") ? "bear" : "bull",
    startIdx: Math.max(0, Math.min(n - 1, Number(f.index ?? 0))),
    endIdx: Math.max(0, Math.min(n - 1, Number(f.end_index ?? n - 1))),
    top: Number(f.top ?? f.high ?? 0),
    bottom: Number(f.bottom ?? f.low ?? 0),
    label: f.label || "FVG",
  }));

  // 3) Real Active-TF BOS & CHoCH Structures
  const rawStructs = bundle?.smc?.structures ?? [];
  const structures: StructureBreakItem[] = rawStructs
    .filter((st: any) => Number(st.price) > 0)
    .map((st: any) => ({
      kind: st.kind === "CHoCH" ? "CHoCH" : "BOS",
      dir: String(st.dir || "bull").toLowerCase().includes("bear") ? "bear" : "bull",
      fromIdx: Math.max(0, Math.min(n - 1, Number(st.from_index ?? 0))),
      toIdx: Math.max(0, Math.min(n - 1, Number(st.to_index ?? n - 1))),
      price: Number(st.price),
    }));

  // 4) Real Fakeout Radar Verdict (localized cleanly in TR & EN)
  const fkDet = bundle?.fakeout?.detector;
  const fkVerdict = bundle?.fakeout?.verdict;
  const pFake = fkDet?.p_fake ?? fkDet?.fake_prob ?? fkDet?.prob;
  const en = options?.lang === "en";
  const fkRaw = String(fkDet?.call ?? fkVerdict ?? "").toLowerCase();
  const fakeoutLabel =
    fkDet?.call && pFake != null && Number.isFinite(Number(pFake))
      ? en ? `false-break odds ${Math.round(Number(pFake))}%` : `sahte kırılım olasılığı %${Math.round(Number(pFake))}`
      : fkRaw.includes("genuine") ? (en ? "break looks real" : "kırılım gerçek görünüyor")
      : fkRaw.includes("fake") ? (en ? "break may be false" : "kırılım sahte olabilir")
      : "—";

  // Asset-class calibration (backend profile.calibration or matching institutional defaults)
  const assetClass = symInfo.asset_class || "index";
  const cal = bundle?.profile?.calibration ?? symInfo.calibration;
  const srBandMult =
    cal?.sr_zone_band_atr ??
    (assetClass === "fx" ? 0.18 : assetClass === "jpy_fx" ? 0.2 : assetClass === "crypto" ? 0.3 : 0.22);
  const mpLookback =
    cal?.mp_lookback_bars ?? (assetClass === "crypto" ? 160 : assetClass === "fx" || assetClass === "jpy_fx" ? 200 : 240);
  const slMult =
    cal?.signal_sl_atr ??
    (assetClass === "fx" ? 1.2 : assetClass === "jpy_fx" ? 1.3 : assetClass === "crypto" ? 1.65 : 1.35);
  const tp1Mult =
    cal?.signal_tp1_atr ??
    (assetClass === "fx" ? 1.4 : assetClass === "jpy_fx" ? 1.5 : assetClass === "crypto" ? 2.0 : 1.55);
  const tp2Mult =
    cal?.signal_tp2_atr ??
    (assetClass === "fx" ? 2.4 : assetClass === "jpy_fx" ? 2.6 : assetClass === "crypto" ? 3.4 : 2.6);

  // 5) Real Active-TF Support & Resistance (asset-class-proportional zone bands)
  const rawSr = bundle?.support_resistance ?? [];
  const srZones: SrZoneItem[] = rawSr.map((lvl: any, i: number) => ({
    type: lvl.type === "resistance" ? "resistance" : "support",
    price: Number(lvl.price),
    band: Number(lvl.band) > 0 ? Number(lvl.band) : atr * srBandMult,
    touches: Number(lvl.touches ?? lvl.touch_count ?? 2),
    fakeoutTag: i === 0 && lvl.type === "resistance" && fakeoutLabel !== "—" ? fakeoutLabel : undefined,
  }));

  // 5b) Research-Validated Historical Macro S/R (strictly outside recent 240B range)
  const rawHistSr = bundle?.historical_sr;
  const historicalSr: SrZoneItem[] = Array.isArray(rawHistSr)
    ? rawHistSr.map((lvl: any) => ({
        type: lvl.type === "resistance" ? "resistance" : "support",
        price: Number(lvl.price),
        band: Number(lvl.band) > 0 ? Number(lvl.band) : atr * srBandMult * 1.15,
        touches: Number(lvl.touches ?? 1),
        isHistorical: true,
        originIdx: lvl.originIdx != null ? Math.max(0, Math.min(n - 1, Number(lvl.originIdx))) : undefined,
        ageBars: lvl.ageBars != null ? Number(lvl.ageBars) : undefined,
      }))
    : computeHistoricalMacroSr(
        candles,
        atr,
        srZones,
        decimals,
        240,
        cal?.sr_cluster_atr_mult ?? (assetClass === "fx" ? 0.45 : assetClass === "crypto" ? 0.65 : 0.5),
        srBandMult
      );
  // 6) Real Active-TF Harmonic Pattern (honestly null if none detected on this TF!)
  const harmonic: HarmonicOverlay | null = bundle?.patterns?.harmonic ?? null;

  // 7) Real Active-TF Fibonacci
  const rawFib = bundle?.fibonacci?.levels ?? [];
  const fibLevels: FiboLevel[] = rawFib
    .map((f) => ({ ratio: Number(f.ratio), price: Number(f.price) }))
    .filter((f) => Number.isFinite(f.price) && f.price > 0);
  const fibo = fibLevels.length
    ? { startIdx: Math.max(0, Math.min(n - 1, Number(bundle?.fibonacci?.start_index ?? 0))), levels: fibLevels }
    : null;

  // 8) Real Active-TF Market Profile & GEX (uses asset-class window on fallback)
  const profile = bundle?.market_profile ?? computeVolumeProfile(candles.slice(-mpLookback));
  const gex: GexWallsOverlay | null =
    bundle?.gex && bundle.gex.call_wall && bundle.gex.put_wall
      ? {
          callWall: Number(bundle.gex.call_wall),
          gammaFlip: Number(bundle.gex.gamma_flip ?? candles[n - 1].close),
          putWall: Number(bundle.gex.put_wall),
        }
      : null;

  // 9) Real Timeframe-Scaled Time Machine %5-%95 Band (supports v3 dual-cone bands + vol_regime)
  const tmRaw = bundle?.time_machine?.band || bundle?.time_machine;
  const tmP05 = tmRaw?.p05 ?? tmRaw?.p5;
  const tmP95 = tmRaw?.p95;
  const rawVr = tmRaw?.vol_regime || tmRaw?.volRegime;
  const timeMachine: TimeMachineOverlay | null =
    tmRaw && tmP95 != null && tmP05 != null
      ? {
          p95: Number(tmP95),
          p75: Number(tmRaw.p75 ?? tmP95),
          p50: Number(tmRaw.p50 ?? candles[n - 1].close),
          p25: Number(tmRaw.p25 ?? tmP05),
          p05: Number(tmP05),
          horizonLabel: tmRaw.horizon_label || bundle?.timeframe_config?.tm_horizon_label || "60m",
          bands: Array.isArray(tmRaw.bands) ? tmRaw.bands : undefined,
          volRegime: rawVr
            ? {
                multiplier: Number(rawVr.multiplier ?? 1),
                slowMultiplier: rawVr.slow_multiplier != null ? Number(rawVr.slow_multiplier) : rawVr.slowMultiplier,
                label: String(rawVr.label ?? "normal"),
                labelTr: String(rawVr.label_tr ?? rawVr.labelTr ?? "Normal"),
                labelEn: String(rawVr.label_en ?? rawVr.labelEn ?? "Normal"),
              }
            : undefined,
        }
      : null;

  // 10) Real Active-TF Confluence Heatmap
  const confluenceZones: ConfluenceZone[] = bundle?.confluence_zones ?? [];

  // 11) Active-TF V2 Multi-Scale Pivot & Joint Parallel-Rail OLS Trend Channel
  const chLookback = bundle?.timeframe_config?.channel_lookback ?? (assetClass === "crypto" ? 48 : 60);
  const lockedSpan = options?.lockedChannelSpan ?? null;
  let channel: TrendChannelOverlay | null;
  if (lockedSpan !== null && n >= 16) {
    const clampedSpan = Math.max(32, Math.min(n, Math.round(lockedSpan)));
    const lockedStartIdx = Math.max(0, n - clampedSpan);
    channel = computeRegressionChannel(candles, { fallbackLookback: chLookback, lockedStartIdx });
  } else {
    const serverCh = bundle?.trend_channel ?? null;
    channel =
      serverCh && serverCh.positionPct != null
        ? serverCh
        : computeRegressionChannel(candles, { fallbackLookback: chLookback });
  }

  // 12) Active-TF ATR Reference Ladder (calibrated per asset class & SMC trend)
  const trendStr = bundle?.trend || "ranging";
  const isBull = trendStr === "bullish" || (trendStr === "ranging" && candles[n - 1].close >= candles[Math.max(0, n - 20)].close);
  const entryIdx = Math.max(0, n - 1);
  const entry = candles[entryIdx].close;
  const minPos = Math.pow(10, -decimals);
  const signal: LiveSignalLadder = {
    dir: isBull ? "BUY" : "SELL",
    model: `ATR · ${timeframe.toUpperCase()}`,
    entryIdx,
    entry,
    sl: +Math.max(minPos, entry + (isBull ? -atr * slMult : atr * slMult)).toFixed(decimals),
    tp1: +Math.max(minPos, entry + (isBull ? atr * tp1Mult : -atr * tp1Mult)).toFixed(decimals),
    tp2: +Math.max(minPos, entry + (isBull ? atr * tp2Mult : -atr * tp2Mult)).toFixed(decimals),
  };

  const rawNewsItems = bundle?.news?.all_items ?? [];
  const matchedNews =
    bundle?.news?.matched_markers ?? rawNewsItems.filter((item) => item.affects_current && item.candle_index !== null);
  // Guarantee 100% parity between newsItems[candle_index] and pinned matchedNews even against legacy backend payloads
  const matchedIds = new Set(matchedNews.map((m) => m.id));
  const newsItems = bundle?.news?.matched_markers
    ? rawNewsItems.map((item) =>
        item.candle_index !== null && !matchedIds.has(item.id) ? { ...item, candle_index: null } : item,
      )
    : rawNewsItems;

  return {
    symbol: symInfo.symbol,
    label: symInfo.label,
    assetClass,
    decimals,
    timeframe,
    isLive: hasLiveCandles && bundle?.is_live !== false,
    candles,
    haCandles,
    ema20,
    ema50,
    vwap,
    atr,
    trend: trendStr,
    orderBlocks,
    fvgs,
    structures,
    srZones,
    historicalSr,
    harmonic,
    classic: bundle?.patterns?.classic ?? null,
    fibo,
    channel,
    profile,
    gex,
    timeMachine,
    confluenceZones,
    signal,
    fakeoutLabel,
    newsItems,
    matchedNews,
    thresholdPct: bundle?.threshold_pct ?? symInfo.threshold_pct,
  };
}

/** Compose a branded Apple Space Black Matte or Paper Matte Light PNG analysis card from the active canvas */
export function renderAnalysisPngDataUrl(
  sourceCanvas: HTMLCanvasElement,
  meta: {
    symbol: string;
    timeframe: string;
    chartType: string;
    price: string;
    layersCount: number;
    preview?: boolean;
    lang?: "tr" | "en";
    theme?: "dark" | "light";
  }
): { dataUrl: string; filename: string } | null {
  const scale = Math.max(1, window.devicePixelRatio || 1);
  const light = meta.theme === "light";
  const narrow = sourceCanvas.width/scale < 570;
  const padHeader = Math.ceil((narrow ? 74 : 58)*scale);
  const padFooter = Math.ceil(36*scale);
  const out = document.createElement("canvas");
  out.width = sourceCanvas.width;
  out.height = sourceCanvas.height + padHeader + padFooter;
  const c = out.getContext("2d");
  if (!c) return null;

  c.fillStyle = light ? "#fbfcff" : "#121215";
  c.fillRect(0, 0, out.width, out.height);

  c.fillStyle = light ? "#f5f5f7" : "#101621";
  c.fillRect(0, 0, out.width, padHeader);
  c.strokeStyle = light ? "rgba(0,0,0,0.08)" : "rgba(255,255,255,0.065)";
  c.lineWidth = 1;
  c.beginPath();
  c.moveTo(0, padHeader);
  c.lineTo(out.width, padHeader);
  c.stroke();

  c.fillStyle = light ? "#162238" : "#F5F5F7";
  c.font = `600 ${15 * scale}px -apple-system, BlinkMacSystemFont, Inter, sans-serif`;
  const title = `${meta.preview ? "DEMO · " : ""}ForexSAI · ${meta.symbol} (${meta.timeframe.toUpperCase()})`;
  c.fillText(title, 18*scale, (narrow ? 26 : 34)*scale, out.width-36*scale);

  c.fillStyle = light ? "#255fce" : "#86abff";
  c.font = `600 ${14.5 * scale}px -apple-system, BlinkMacSystemFont, Inter, monospace`;
  const rightTxt = `${meta.price}  ·  ${meta.chartType.toUpperCase()}`;
  const tw = c.measureText(rightTxt).width;
  c.fillText(rightTxt, narrow ? 18*scale : out.width - tw - 18*scale, (narrow ? 53 : 34)*scale);

  c.drawImage(sourceCanvas, 0, padHeader);

  c.fillStyle = light ? "#f5f5f7" : "#101621";
  c.fillRect(0, padHeader + sourceCanvas.height, out.width, padFooter);
  c.strokeStyle = light ? "rgba(0,0,0,0.08)" : "rgba(255,255,255,0.065)";
  c.lineWidth = 1;
  c.beginPath();
  c.moveTo(0, padHeader + sourceCanvas.height);
  c.lineTo(out.width, padHeader + sourceCanvas.height);
  c.stroke();
  c.fillStyle = light ? "#57667e" : "#a6b6cf";
  c.font = `500 ${11 * scale}px -apple-system, BlinkMacSystemFont, Inter, sans-serif`;
  c.fillText(
    `Aether Studio  /  ${meta.layersCount} ${meta.lang === "tr" ? "katman" : "layers"}  ·  ${new Date().toISOString().slice(0, 16).replace("T", " ")} UTC`,
    18 * scale,
    padHeader + sourceCanvas.height + 22 * scale, out.width - 36*scale
  );

  return {
    dataUrl: out.toDataURL("image/png"),
    filename: `ForexSAI_${meta.symbol.replace(".", "_")}_${meta.timeframe}.png`,
  };
}

export function exportAnalysisPngCard(
  sourceCanvas: HTMLCanvasElement,
  meta: {
    symbol: string;
    timeframe: string;
    chartType: string;
    price: string;
    layersCount: number;
    preview?: boolean;
    lang?: "tr" | "en";
    theme?: "dark" | "light";
  }
): void {
  const rendered = renderAnalysisPngDataUrl(sourceCanvas, meta);
  if (!rendered) return;
  const link = document.createElement("a");
  link.download = rendered.filename;
  link.href = rendered.dataUrl;
  link.click();
}

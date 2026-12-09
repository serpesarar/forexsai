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
  harmonic: HarmonicOverlay | null;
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
  return val.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatTimestamp(ms: number): string {
  const d = new Date(ms);
  const dd = String(d.getUTCDate()).padStart(2, "0");
  const mo = String(d.getUTCMonth() + 1).padStart(2, "0");
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  return `${dd}/${mo} ${hh}:${mm}`;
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

export function computeVWAP(candles: AetherCandle[], resetDaily = true): number[] {
  const out: number[] = [];
  let cumPV = 0;
  let cumV = 0;
  let prevDay = -1;
  for (const c of candles) {
    if (resetDaily && Number.isFinite(c.timestamp) && c.timestamp > 0) {
      const dayKey = Math.floor(c.timestamp / 86_400_000);
      if (dayKey !== prevDay) {
        cumPV = 0;
        cumV = 0;
        prevDay = dayKey;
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

export function computeRegressionChannel(candles: AetherCandle[], lookback = 60): TrendChannelOverlay | null {
  if (candles.length < 16) return null;
  const startIdx = Math.max(0, candles.length - lookback);
  const endIdx = candles.length - 1;
  const n = endIdx - startIdx + 1;
  let sumX = 0,
    sumY = 0,
    sumXY = 0,
    sumXX = 0;
  for (let i = startIdx; i <= endIdx; i++) {
    const x = i - startIdx;
    const y = candles[i].close;
    sumX += x;
    sumY += y;
    sumXY += x * y;
    sumXX += x * x;
  }
  const denom = n * sumXX - sumX * sumX;
  if (Math.abs(denom) < 1e-9) return null;
  const slope = (n * sumXY - sumX * sumY) / denom;
  const intercept = (sumY - slope * sumX) / n;

  const wickResiduals: number[] = [];
  const halfRanges: number[] = [];
  let ssRes = 0;
  let ssTot = 0;
  const meanY = sumY / n;
  for (let i = startIdx; i <= endIdx; i++) {
    const reg = intercept + slope * (i - startIdx);
    wickResiduals.push(Math.max(Math.abs(candles[i].high - reg), Math.abs(candles[i].low - reg)));
    halfRanges.push(Math.max(0, (candles[i].high - candles[i].low) * 0.5));
    ssRes += (candles[i].close - reg) ** 2;
    ssTot += (candles[i].close - meanY) ** 2;
  }
  // Robust institutional ±2.0σ channel with median bar-range floor (never collapses on near-linear trends
  // and stays immune to single-bar outlier spikes)
  const stdDev = Math.sqrt(ssRes / Math.max(1, n - 2));
  halfRanges.sort((a, b) => a - b);
  const medHalfRange = halfRanges[Math.floor(halfRanges.length / 2)] || 0;
  wickResiduals.sort((a, b) => a - b);
  const p95Wick = wickResiduals[Math.min(wickResiduals.length - 1, Math.floor(wickResiduals.length * 0.95))] || 0;
  const sigmaBand = Math.max(stdDev * 2.0, medHalfRange * 1.25);
  const dev = Math.max(sigmaBand * 0.9, Math.min(sigmaBand * 1.15, p95Wick || sigmaBand));
  const r2 = ssTot > 0 ? Math.max(0, Math.min(0.99, 1 - ssRes / ssTot)) : 0;
  return { startIdx, endIdx, slope, intercept, dev, r2: +r2.toFixed(2) };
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
  const total = 115;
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
  const now = Date.now();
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
  registry: SymbolRegistryItem[] = DEFAULT_SYMBOL_REGISTRY
): ComputedChartModel {
  const symInfo = resolveSymbolDisplay(symbol, registry, bundle?.profile);
  const decimals = symInfo.decimals;
  const hasLiveCandles = Boolean(bundle?.candles && bundle.candles.length >= 20);
  const candles = hasLiveCandles ? bundle!.candles : generatePreviewCandles(symbol, timeframe, decimals);
  const n = candles.length;
  const atr = bundle?.atr && bundle.atr > 0 ? bundle.atr : computeATR(candles);
  const haCandles = computeHeikinAshi(candles, decimals);
  const ema20 = computeEMA(candles, 20);
  const ema50 = computeEMA(candles, 50);
  const vwap = computeVWAP(candles, timeframe !== "1d");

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

  // 4) Real Fakeout Radar Verdict
  const fkDet = bundle?.fakeout?.detector;
  const fkVerdict = bundle?.fakeout?.verdict;
  // Backend detector key is p_fake (fake_prob/prob never existed → label always showed 0%).
  const pFake = fkDet?.p_fake ?? fkDet?.fake_prob ?? fkDet?.prob;
  const fakeoutLabel = fkDet?.call
    ? pFake != null && Number.isFinite(Number(pFake))
      ? `${String(fkDet.call).toUpperCase()} · P(sahte) ${Math.round(Number(pFake))}%`
      : String(fkDet.call).toUpperCase()
    : fkVerdict
    ? String(fkVerdict).toUpperCase()
    : "—";

  // 5) Real Active-TF Support & Resistance
  const rawSr = bundle?.support_resistance ?? [];
  const srZones: SrZoneItem[] = rawSr.map((lvl: any, i: number) => ({
    type: lvl.type === "resistance" ? "resistance" : "support",
    price: Number(lvl.price),
    band: atr * 0.25,
    touches: Number(lvl.touches ?? lvl.touch_count ?? 2),
    fakeoutTag: i === 0 && lvl.type === "resistance" && fakeoutLabel !== "—" ? fakeoutLabel : undefined,
  }));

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

  // 8) Real Active-TF Market Profile & GEX
  const profile = bundle?.market_profile ?? computeVolumeProfile(candles);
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

  // 11) Active-TF Linear Regression Channel (scaled to TF lookback)
  const chLookback = bundle?.timeframe_config?.channel_lookback ?? 60;
  const channel = computeRegressionChannel(candles, chLookback);

  // 12) Active-TF ATR Reference Ladder (aligned to detected SMC trend)
  const trendStr = bundle?.trend || "ranging";
  const isBull = trendStr === "bullish" || (trendStr === "ranging" && candles[n - 1].close >= candles[Math.max(0, n - 20)].close);
  const entryIdx = Math.max(0, n - 1);
  const entry = candles[entryIdx].close;
  const signal: LiveSignalLadder = {
    dir: isBull ? "BUY" : "SELL",
    model: `ATR · ${timeframe.toUpperCase()}`,
    entryIdx,
    entry,
    sl: +(entry + (isBull ? -atr * 1.5 : atr * 1.5)).toFixed(decimals),
    tp1: +(entry + (isBull ? atr * 1.5 : -atr * 1.5)).toFixed(decimals),
    tp2: +(entry + (isBull ? atr * 2.5 : -atr * 2.5)).toFixed(decimals),
  };

  const newsItems = bundle?.news?.all_items ?? [];
  const matchedNews = bundle?.news?.matched_markers ?? newsItems.filter((item) => item.affects_current && item.candle_index !== null);

  return {
    symbol: symInfo.symbol,
    label: symInfo.label,
    decimals,
    timeframe,
    isLive: hasLiveCandles,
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
    harmonic,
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

/** Compose a branded Apple Space Black Matte PNG analysis card from the active canvas */
export function exportAnalysisPngCard(
  sourceCanvas: HTMLCanvasElement,
  meta: { symbol: string; timeframe: string; chartType: string; price: string; layersCount: number }
): void {
  const padHeader = 58;
  const padFooter = 36;
  const out = document.createElement("canvas");
  out.width = sourceCanvas.width;
  out.height = sourceCanvas.height + padHeader + padFooter;
  const c = out.getContext("2d");
  if (!c) return;

  c.fillStyle = "#121215";
  c.fillRect(0, 0, out.width, out.height);

  c.fillStyle = "#17171A";
  c.fillRect(0, 0, out.width, padHeader);
  c.strokeStyle = "rgba(255,255,255,0.065)";
  c.lineWidth = 1;
  c.beginPath();
  c.moveTo(0, padHeader);
  c.lineTo(out.width, padHeader);
  c.stroke();

  const scale = Math.max(1, window.devicePixelRatio || 1);
  c.fillStyle = "#F5F5F7";
  c.font = `600 ${15 * scale}px -apple-system, BlinkMacSystemFont, Inter, sans-serif`;
  c.fillText(`ForexSAI · Aether Studio  —  ${meta.symbol} (${meta.timeframe.toUpperCase()})`, 18 * scale, 34 * scale);

  c.fillStyle = "#2CA872";
  c.font = `600 ${14.5 * scale}px -apple-system, BlinkMacSystemFont, Inter, monospace`;
  const rightTxt = `${meta.price}  ·  ${meta.chartType.toUpperCase()}`;
  const tw = c.measureText(rightTxt).width;
  c.fillText(rightTxt, out.width - tw - 18 * scale, 34 * scale);

  c.drawImage(sourceCanvas, 0, padHeader);

  c.fillStyle = "#17171A";
  c.fillRect(0, padHeader + sourceCanvas.height, out.width, padFooter);
  c.strokeStyle = "rgba(255,255,255,0.065)";
  c.lineWidth = 1;
  c.beginPath();
  c.moveTo(0, padHeader + sourceCanvas.height);
  c.lineTo(out.width, padHeader + sourceCanvas.height);
  c.stroke();
  c.fillStyle = "#86868B";
  c.font = `500 ${11 * scale}px -apple-system, BlinkMacSystemFont, Inter, sans-serif`;
  c.fillText(
    `forexsai.com · ${meta.layersCount} Active Intelligence Layers · ${new Date().toISOString().slice(0, 16).replace("T", " ")} UTC`,
    18 * scale,
    padHeader + sourceCanvas.height + 22 * scale
  );

  const link = document.createElement("a");
  link.download = `ForexSAI_${meta.symbol.replace(".", "_")}_${meta.timeframe}.png`;
  link.href = out.toDataURL("image/png");
  link.click();
}

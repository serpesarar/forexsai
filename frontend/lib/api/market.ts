/**
 * Piyasa verisi istemcisi: MT5 fiyatı + saatlik mumlar, besleme sağlığı,
 * makro göstergeler ve model karnesi. Kaynak yoksa alan null kalır.
 */
import { useQuery } from "@tanstack/react-query";
import { buildApiUrl } from "./base";
import { changeFromPreviousDay, dailyRanges, type Bar } from "@/lib/market/indicators";

const REFRESH_MS = 30_000;
const SLOW_REFRESH_MS = 5 * 60_000;
/** İki broker gününü tatil sonrası da kapsayacak saatlik mum sayısı. */
const QUOTE_BARS = 60;
const SPARK_BARS = 48;

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(buildApiUrl(path));
  if (!res.ok) throw new Error(`${path} → HTTP ${res.status}`);
  return res.json();
}

export const CORE_MARKETS = [
  { code: "NDX.INDX", slug: "ndx", name: ["NASDAQ 100", "NASDAQ 100"] },
  { code: "GDAXI.INDX", slug: "dax", name: ["DAX 40", "DAX 40"] },
  { code: "XAUUSD", slug: "xauusd", name: ["Altın / USD", "Gold / USD"] },
  { code: "USOIL.FOREX", slug: "usoil", name: ["WTI Petrol", "WTI Crude"] },
] as const satisfies readonly { code: string; slug: string; name: readonly [string, string] }[];

export interface MarketQuote {
  code: string;
  price: number;
  /** Önceki broker günü kapanışına göre; mum yoksa null. */
  changePct: number | null;
  change: number | null;
  dayHigh: number | null;
  dayLow: number | null;
  lastBarTs: number | null;
  /** Son iki günün saatlik kapanışları, küçük çizgi için. */
  spark: number[];
}

function toBars(raw: any): Bar[] {
  const rows: any[] = Array.isArray(raw?.data) ? raw.data : [];
  return rows
    .map((c) => ({ o: Number(c.open), h: Number(c.high), l: Number(c.low), c: Number(c.close), ts: Number(c.timestamp ?? 0) }))
    .filter((c) => c.ts > 0 && c.o > 0 && c.h > 0 && c.l > 0 && c.c > 0);
}

export function buildQuote(code: string, price: number, bars: Bar[]): MarketQuote {
  const pct = changeFromPreviousDay(bars, price);
  const today = dailyRanges(bars).at(-1);
  return {
    code,
    price,
    changePct: pct,
    change: pct === null ? null : price - price / (1 + pct / 100),
    dayHigh: today ? Math.max(today.high, price) : null,
    dayLow: today ? Math.min(today.low, price) : null,
    lastBarTs: bars.at(-1)?.ts ?? null,
    spark: bars.slice(-SPARK_BARS).map((b) => b.c),
  };
}

export async function fetchQuote(code: string): Promise<MarketQuote | null> {
  const enc = encodeURIComponent(code);
  const [cached, ohlcv] = await Promise.all([
    getJson<any>(`/api/data/cached/${enc}`),
    getJson<any>(`/api/data/ohlcv?symbol=${enc}&timeframe=1h&limit=${QUOTE_BARS}`).catch(() => null),
  ]);
  const price = Number(cached?.data?.ta_snapshot?.current_price);
  return Number.isFinite(price) && price > 0 ? buildQuote(code, price, toBars(ohlcv)) : null;
}

export async function fetchCoreQuotes(): Promise<Record<string, MarketQuote>> {
  const quotes = await Promise.all(CORE_MARKETS.map((m) => fetchQuote(m.code).catch(() => null)));
  return Object.fromEntries(quotes.filter((q): q is MarketQuote => q !== null).map((q) => [q.code, q]));
}

interface ChangeEntry { change_pct?: number; up?: boolean }

/** Toplu fiyat listesindeki değişimi MT5 mumundan hesaplananla değiştirir; hesaplanamayan ana sembolde boş bırakır. */
export function mergeCoreChange<T extends ChangeEntry>(batch: Record<string, T>, core: Record<string, MarketQuote>): Record<string, T> {
  const merged = { ...batch };
  for (const { code } of CORE_MARKETS) {
    if (!merged[code]) continue;
    const pct = core[code]?.changePct ?? undefined;
    merged[code] = { ...merged[code], change_pct: pct, up: (pct ?? 0) >= 0 };
  }
  return merged;
}

export function useCoreQuotes() {
  return useQuery({ queryKey: ["market", "quotes"], queryFn: fetchCoreQuotes, refetchInterval: REFRESH_MS, retry: 1 });
}

export interface MacroGauge { key: string; status: string; value: number | null; as_of?: string; source?: string }

export function useMacroGauges() {
  return useQuery({
    queryKey: ["market", "macro"],
    queryFn: async () => (await getJson<{ gauges?: MacroGauge[] }>("/api/macro-gauges")).gauges ?? [],
    refetchInterval: SLOW_REFRESH_MS,
    retry: 1,
  });
}

export interface FeedStatus {
  price_sources: Record<string, string>;
  price_staleness: Record<string, { latest_candle: number | null; hours_old: number | null; stale: boolean }>;
}

export function useFeedStatus() {
  return useQuery<FeedStatus>({
    queryKey: ["market", "feed"],
    queryFn: () => getJson("/api/datahub/status"),
    refetchInterval: REFRESH_MS,
    retry: 1,
  });
}

export interface ModelTrack {
  strategy: string;
  total_predictions: number;
  with_outcome: number;
  target_hits: number;
  stop_hits: number;
  target_hit_rate: number;
  expired: number;
}

export function useModelTrackRecord(days: number) {
  return useQuery({
    queryKey: ["market", "track-record", days],
    queryFn: async () => (await getJson<{ models?: ModelTrack[] }>(`/api/learning/accuracy-by-model?days=${days}`)).models ?? [],
    staleTime: SLOW_REFRESH_MS,
    retry: 1,
  });
}

/** PULSE 3'ün zaman dilimi başına ölçtüğü trend: `{ "4h": "BULLISH", … }`. */
export function useTimeframeTrends(code: string) {
  return useQuery<Record<string, string>>({
    queryKey: ["market", "tf-trends", code],
    queryFn: async () => {
      const raw = await getJson<{ timeframes?: Record<string, { trend?: string }> }>(`/api/panel/pulse-v3/${encodeURIComponent(code)}`);
      return Object.fromEntries(Object.entries(raw.timeframes ?? {}).map(([tf, v]) => [tf, String(v?.trend ?? "")]));
    },
    refetchInterval: REFRESH_MS * 2,
    retry: 1,
  });
}

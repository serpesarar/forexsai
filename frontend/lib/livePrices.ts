/**
 * Anlık fiyat deposu. React dışında durur: saniyede birkaç kez gelen fiyat bütün sayfayı değil,
 * yalnız dinleyen parçayı (grafiğin canlı katmanı, başlıktaki fiyat) tazeler.
 */
export interface LiveQuote { price: number; ts: number }
export interface LiveMinute { ts: number; open: number; high: number; low: number; close: number }

const MINUTE = 60_000;
/** Sunucu mumları 45 saniyede bir tazelenir; birkaç saatlik geçmiş kopmalara da yeter. */
const KEEP_MINUTES = 360;

const quotes = new Map<string, LiveQuote>();
const minutes = new Map<string, LiveMinute[]>();
const listeners = new Map<string, Set<() => void>>();

export const getLiveQuote = (symbol: string) => quotes.get(symbol) ?? null;
export const getLiveMinutes = (symbol: string): readonly LiveMinute[] => minutes.get(symbol) ?? [];

/** ts: ms. Eldekinden eski fiyat atılır; dakikada bir gelen kapanış, anlık fiyatı geriye çekemez. */
export function pushLivePrice(symbol: string, price: number, ts: number): boolean {
  if (!(price > 0) || !Number.isFinite(price) || !Number.isFinite(ts)) return false;
  const current = quotes.get(symbol);
  if (current && ts < current.ts) return false;
  quotes.set(symbol, { price, ts });

  const list = minutes.get(symbol) ?? [];
  if (!list.length) minutes.set(symbol, list);
  // Dakika kapanışı tam sınıra damgalanır; ait olduğu dakikaya yazılsın diye 1 ms geri alınır.
  const start = Math.floor((ts - 1) / MINUTE) * MINUTE;
  const bar = list[list.length - 1];
  if (bar && bar.ts === start) {
    bar.high = Math.max(bar.high, price);
    bar.low = Math.min(bar.low, price);
    bar.close = price;
  } else {
    list.push({ ts: start, open: price, high: price, low: price, close: price });
    if (list.length > KEEP_MINUTES) list.shift();
  }
  if (current?.price !== price || !bar || bar.ts !== start) listeners.get(symbol)?.forEach((fn) => fn());
  return true;
}

export function subscribeLivePrice(symbol: string, fn: () => void): () => void {
  const set = listeners.get(symbol) ?? new Set();
  listeners.set(symbol, set.add(fn));
  return () => void set.delete(fn);
}

export function resetLivePrices() {
  quotes.clear();
  minutes.clear();
}

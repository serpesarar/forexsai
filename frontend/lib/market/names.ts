/** Sembollerin günlük dildeki adları. Kodlar (NDX.INDX) yalnız arka plana aittir, ekranda görünmez. */
const NAMES: Record<string, readonly [tr: string, en: string]> = {
  "NDX.INDX": ["Nasdaq 100", "Nasdaq 100"],
  "GDAXI.INDX": ["DAX 40", "DAX 40"],
  XAUUSD: ["Altın", "Gold"],
  "USOIL.FOREX": ["Petrol (WTI)", "Oil (WTI)"],
  US500: ["S&P 500", "S&P 500"],
  US30: ["Dow Jones", "Dow Jones"],
  XAGUSD: ["Gümüş", "Silver"],
  UKOIL: ["Petrol (Brent)", "Oil (Brent)"],
  EURUSD: ["Euro / Dolar", "Euro / Dollar"],
  GBPUSD: ["Sterlin / Dolar", "Pound / Dollar"],
  USDJPY: ["Dolar / Yen", "Dollar / Yen"],
  USDCHF: ["Dolar / Frank", "Dollar / Franc"],
  AUDUSD: ["Avustralya Doları", "Australian Dollar"],
  USDCAD: ["Dolar / Kanada Doları", "Dollar / Canadian Dollar"],
  GBPJPY: ["Sterlin / Yen", "Pound / Yen"],
  USDTRY: ["Dolar / Türk Lirası", "Dollar / Turkish Lira"],
  BTCUSD: ["Bitcoin", "Bitcoin"],
  ETHUSD: ["Ethereum", "Ethereum"],
  SOLUSD: ["Solana", "Solana"],
};

export function marketName(symbol: string, tr: boolean, fallback?: string): string {
  const pair = NAMES[symbol];
  return pair ? pair[tr ? 0 : 1] : fallback || symbol;
}

/** Kendi görüş sayfası olan dört ana piyasa. */
export const SIGNAL_PAGES = [
  { symbol: "NDX.INDX", slug: "ndx" },
  { symbol: "GDAXI.INDX", slug: "dax" },
  { symbol: "XAUUSD", slug: "xauusd" },
  { symbol: "USOIL.FOREX", slug: "usoil" },
] as const;

export const signalSlug = (symbol: string): string | undefined => SIGNAL_PAGES.find((p) => p.symbol === symbol)?.slug;

/** Türkçede yüzde işareti başa, ondalık virgülle yazılır: %0,42 · 0.42% */
export function formatPercent(value: number, tr: boolean): string {
  const n = Math.abs(value).toLocaleString(tr ? "tr-TR" : "en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return tr ? `%${n}` : `${n}%`;
}

const TIMEFRAME_TR: Record<string, string> = { "1m": "1 dk", "5m": "5 dk", "15m": "15 dk", "30m": "30 dk", "1h": "1 sa", "4h": "4 sa", "1d": "1 gün" };

/** Zaman dilimi kodu ("1h") → düğmelerdeki kısa yazı ("1 sa"). */
export const timeframeLabel = (tf: string, tr: boolean): string => (tr ? TIMEFRAME_TR[tf.toLowerCase()] ?? tf : tf);

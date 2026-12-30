/** Örnek görünümün mumları. Rastgelelik yok: sunucu ve tarayıcı aynı çizimi üretir. */
export interface Candle { o: number; h: number; l: number; c: number }

const CLOSES = [
  38, 41, 39, 44, 48, 46, 51, 55, 52, 57, 61, 59, 56, 52, 54, 49, 45, 47, 42, 39,
  41, 37, 40, 45, 43, 48, 52, 50, 55, 53, 58, 63, 60, 57, 59, 55, 58, 62, 65, 63, 67, 70,
];

export const CANDLES: Candle[] = CLOSES.map((c, i) => {
  const o = i === 0 ? 36 : CLOSES[i - 1];
  const wick = (n: number) => 1 + ((i * n) % 5) * 0.7;
  return { o, c, h: Math.max(o, c) + wick(7), l: Math.min(o, c) - wick(3) };
});

export const LEVELS = { resistance: 74, support: 40, entry: 70, target: 77, stop: 64 };

/** Beklenen aralık zamanla genişler: [adım, alt, üst]. */
export const BAND: [number, number, number][] = [[0, 70, 70], [2, 67.6, 72.8], [4, 66.4, 74.4], [7, 65, 76.2], [10, 64, 77.6]];

export const VOTES = ["buy", "buy", "hold", "buy", "buy", "sell"] as const;

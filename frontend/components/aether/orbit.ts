import type { AetherCandle, NewsMarkerItem } from "./types";

export function linkedIndex(item: NewsMarkerItem, candles: AetherCandle[]) {
  const i = item.candle_index;
  return item.affects_current && Number.isInteger(i) && i !== null && i >= 0 && i < candles.length ? i : null;
}

export function newsWindow(item: NewsMarkerItem, candles: AetherCandle[]) {
  const i = linkedIndex(item, candles);
  if (i === null) return null;
  const start = Math.max(0, i - 6);
  return { bars: candles.slice(start, i + 7), focus: i - start };
}

/**
 * Sinyal haritası: saat başına AL/SAT sayısından mum şeridi.
 *
 * Kural: bir mumun rengi YALNIZ o saatte yazılan sinyallerden gelir. Eski sinyal ileri taşınmaz;
 * okunmamış geçmiş "nötr" değil "bilinmiyor"dur.
 */

export type MapDir = "BUY" | "SELL" | "HOLD" | "UNKNOWN";
export interface SignalHour { ts: number; buy: number; sell: number }
export interface MapSegment { from: number; to: number; dir: MapDir }

const HOUR_S = 3600;

const hourOf = (epochS: number) => Math.floor(epochS / HOUR_S) * HOUR_S;

/** Tek tek sinyalleri saatlere böler (sunucu özeti yoksa yedek yol). */
export function bucketSignals(events: { ts: number; dir: string | null }[]): SignalHour[] {
  const hours = new Map<number, SignalHour>();
  for (const e of events) {
    if (e.dir !== "BUY" && e.dir !== "SELL") continue;
    const ts = hourOf(e.ts / 1000);
    const h = hours.get(ts) ?? { ts, buy: 0, sell: 0 };
    if (e.dir === "BUY") h.buy++;
    else h.sell++;
    hours.set(ts, h);
  }
  return Array.from(hours.values()).sort((a, b) => a.ts - b.ts);
}

/** Saatin yönü: çoğunluk; sinyal yoksa veya eşitse HOLD. */
function hourDir(h: SignalHour | undefined): MapDir {
  if (!h || h.buy === h.sell) return "HOLD";
  return h.buy > h.sell ? "BUY" : "SELL";
}

/** Ardışık aynı yönlü mumları tek şeritte toplar. `coveredFrom` (epoch sn) öncesi bilinmiyor. */
export function buildSignalSegments(candles: { ts: number }[], hours: SignalHour[], coveredFrom: number): MapSegment[] {
  const byHour = new Map(hours.map((h) => [h.ts, h]));
  const segments: MapSegment[] = [];
  candles.forEach((c, i) => {
    const ts = hourOf(c.ts / 1000);
    const dir = ts < coveredFrom ? "UNKNOWN" : hourDir(byHour.get(ts));
    const last = segments[segments.length - 1];
    if (last && last.dir === dir) last.to = i;
    else segments.push({ from: i, to: i, dir });
  });
  return segments;
}

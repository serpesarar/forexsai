/** Gerçek mumlardan gösterge hesapları (Wilder yumuşatması; MT5 varsayılan periyotları). */

export interface Bar { o: number; h: number; l: number; c: number; ts: number }

const HOUR_MS = 3_600_000;
/** Broker günü New York 17:00'de döner (sunucu saati = New York + 7). */
const BROKER_DAY_SHIFT_H = 7;
/** Bundan az saatlik barı olan gün (tatil, pazar açılışı) ortalamaya girmez. */
const MIN_BARS_PER_DAY = 12;

export function ema(values: number[], period: number): number[] {
  if (values.length < period) return [];
  const k = 2 / (period + 1);
  let prev = values.slice(0, period).reduce((a, b) => a + b, 0) / period;
  const out = [prev];
  for (let i = period; i < values.length; i++) {
    prev = values[i] * k + prev * (1 - k);
    out.push(prev);
  }
  return out;
}

export function rsi(bars: Bar[], period = 14): number | null {
  if (bars.length <= period) return null;
  let gain = 0;
  let loss = 0;
  for (let i = 1; i < bars.length; i++) {
    const d = bars[i].c - bars[i - 1].c;
    const g = Math.max(d, 0);
    const l = Math.max(-d, 0);
    if (i <= period) {
      gain += g / period;
      loss += l / period;
    } else {
      gain = (gain * (period - 1) + g) / period;
      loss = (loss * (period - 1) + l) / period;
    }
  }
  if (loss === 0) return gain === 0 ? 50 : 100;
  return 100 - 100 / (1 + gain / loss);
}

/** MACD(12,26,9) histogramı: son değer ve bir önceki. */
export function macdHistogram(bars: Bar[]): { value: number; previous: number } | null {
  const closes = bars.map((b) => b.c);
  const fast = ema(closes, 12);
  const slow = ema(closes, 26);
  if (slow.length < 10) return null;
  const line = slow.map((s, i) => fast[i + (fast.length - slow.length)] - s);
  const signal = ema(line, 9);
  const hist = signal.map((s, i) => line[i + (line.length - signal.length)] - s);
  if (hist.length < 2) return null;
  return { value: hist[hist.length - 1], previous: hist[hist.length - 2] };
}

function trueRange(bar: Bar, prev: Bar): number {
  return Math.max(bar.h - bar.l, Math.abs(bar.h - prev.c), Math.abs(bar.l - prev.c));
}

export function atr(bars: Bar[], period = 14): number | null {
  if (bars.length <= period) return null;
  let value = 0;
  for (let i = 1; i < bars.length; i++) {
    const tr = trueRange(bars[i], bars[i - 1]);
    value = i <= period ? value + tr / period : (value * (period - 1) + tr) / period;
  }
  return value;
}

export function adx(bars: Bar[], period = 14): number | null {
  if (bars.length < period * 2 + 1) return null;
  let tr = 0;
  let plus = 0;
  let minus = 0;
  let result = 0;
  for (let i = 1; i < bars.length; i++) {
    const up = bars[i].h - bars[i - 1].h;
    const down = bars[i - 1].l - bars[i].l;
    const decay = i <= period ? 1 : (period - 1) / period;
    tr = tr * decay + trueRange(bars[i], bars[i - 1]);
    plus = plus * decay + (up > down && up > 0 ? up : 0);
    minus = minus * decay + (down > up && down > 0 ? down : 0);
    if (i < period) continue;
    const sum = plus + minus;
    const dx = tr > 0 && sum > 0 ? (100 * Math.abs(plus - minus)) / sum : 0;
    const n = i - period; // 0'dan başlayan DX sırası
    result = n < period ? result + dx / period : (result * (period - 1) + dx) / period;
  }
  return result;
}

const nyHourFmt = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York", hourCycle: "h23",
  year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit",
});

/** Barın ait olduğu broker günü ("YYYY-MM-DD"). */
export function brokerDay(ts: number): string {
  const p = Object.fromEntries(nyHourFmt.formatToParts(new Date(ts)).map((x) => [x.type, x.value]));
  const ny = Date.UTC(Number(p.year), Number(p.month) - 1, Number(p.day), Number(p.hour));
  return new Date(ny + BROKER_DAY_SHIFT_H * HOUR_MS).toISOString().slice(0, 10);
}

export interface DayRange { day: string; high: number; low: number; bars: number }

export function dailyRanges(hourly: Bar[]): DayRange[] {
  const days = new Map<string, DayRange>();
  for (const b of hourly) {
    const day = brokerDay(b.ts);
    const cur = days.get(day);
    if (cur) {
      cur.high = Math.max(cur.high, b.h);
      cur.low = Math.min(cur.low, b.l);
      cur.bars += 1;
    } else {
      days.set(day, { day, high: b.h, low: b.l, bars: 1 });
    }
  }
  return Array.from(days.values());
}

/** Günlük ortalama ranj ve bugünün bunun yüzde kaçını kullandığı. */
export function averageDailyRange(hourly: Bar[], period = 14): { adr: number; today: number; usedPct: number } | null {
  const days = dailyRanges(hourly);
  const today = days[days.length - 1];
  // İlk gün pencere başında yarım kalmış olabilir.
  const full = days.slice(1, -1).filter((d) => d.bars >= MIN_BARS_PER_DAY).slice(-period);
  if (!today || full.length < 5) return null;
  const adr = full.reduce((a, d) => a + (d.high - d.low), 0) / full.length;
  const range = today.high - today.low;
  return adr > 0 ? { adr, today: range, usedPct: (range / adr) * 100 } : null;
}

/** Bir önceki broker gününün son saatlik kapanışına göre yüzde değişim. */
export function changeFromPreviousDay(hourly: Bar[], price: number): number | null {
  const last = hourly[hourly.length - 1];
  if (!last) return null;
  const today = brokerDay(last.ts);
  for (let i = hourly.length - 1; i >= 0; i--) {
    if (brokerDay(hourly[i].ts) !== today) return ((price - hourly[i].c) / hourly[i].c) * 100;
  }
  return null;
}

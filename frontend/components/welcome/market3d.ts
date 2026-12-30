/**
 * Ana sayfadaki üç boyutlu mum piyasasının matematiği: örnek fiyat yürüyüşü ve perspektif.
 * Çizim yok, DOM yok. Fiyatlar uydurmadır, hiçbir yerde gerçek veri gibi gösterilmez.
 */

export interface Candle { o: number; h: number; l: number; c: number }
export interface Reading { up: boolean; trend: "up" | "down" | "flat"; calm: boolean }

type Rand = () => number;

export function seedCandles(count: number, rand: Rand, phase = 0): Candle[] {
  const out: Candle[] = [];
  let price = 100;
  for (let i = 0; i < count; i++) {
    const o = price;
    const c = o + Math.sin(i / 7 + phase) * 0.55 + (rand() - 0.5) * 1.9;
    out.push({ o, c, h: Math.max(o, c) + rand() * 0.9, l: Math.min(o, c) - rand() * 0.9 });
    price = c;
  }
  return out;
}

export function ema(values: number[], period: number): number[] {
  const k = 2 / (period + 1);
  let prev = values[0] ?? 0;
  return values.map((v) => (prev = v * k + prev * (1 - k)));
}

export function range(candles: Candle[]): [number, number] {
  let lo = Infinity;
  let hi = -Infinity;
  for (const c of candles) {
    if (c.l < lo) lo = c.l;
    if (c.h > hi) hi = c.h;
  }
  const pad = (hi - lo) * 0.08 || 1;
  return [lo - pad, hi + pad];
}

export function read(candles: Candle[]): Reading {
  const last = candles[candles.length - 1];
  const line = ema(candles.map((c) => c.c), 10);
  const [lo, hi] = range(candles);
  const slope = (line[line.length - 1] - line[Math.max(0, line.length - 6)]) / (hi - lo);
  const recent = candles.slice(-5).reduce((sum, c) => sum + (c.h - c.l), 0) / 5;
  const usual = candles.reduce((sum, c) => sum + (c.h - c.l), 0) / candles.length;
  return { up: last.c >= last.o, trend: slope > 0.05 ? "up" : slope < -0.05 ? "down" : "flat", calm: recent <= usual };
}

/** Son mumu canlı büyüten, süresi dolunca kapatıp yenisini açan örnek piyasa. */
export class SampleMarket {
  candles: Candle[];
  live: Candle;
  /** Canlı mumun yaşı, 0 ile 1 arası. Sahne bu kadar sola kayar. */
  age = 0;
  /** Sai mumu iterken true: fiyat kendi başına oynamaz, mum kapanmaz */
  held = false;
  private push = 0;

  constructor(private count: number, private rand: Rand, private secondsPerCandle: number, phase = 0) {
    this.candles = seedCandles(count, rand, phase);
    const c = this.candles[count - 1].c;
    this.live = { o: c, h: c, l: c, c };
  }

  /** Ziyaretçi dokunduğunda fiyatı iter: artı yukarı, eksi aşağı. */
  nudge(direction: number) {
    this.push = direction * 5;
  }

  /** Canlı mumu hedefe doğru taşır (Sai'nin boynuzu). */
  carry(target: number, amount: number) {
    const { live } = this;
    this.push = 0;
    live.c += (target - live.c) * amount;
    live.h = Math.max(live.h, live.c);
    live.l = Math.min(live.l, live.c);
  }

  /** Mum kapandıysa true döner. */
  step(dt: number): boolean {
    if (this.held) return false;
    const { live } = this;
    live.c += ((this.rand() - 0.5) * 9 + this.push) * dt;
    this.push *= Math.exp(-dt * 2.2);
    live.h = Math.max(live.h, live.c);
    live.l = Math.min(live.l, live.c);
    this.age += dt / this.secondsPerCandle;
    if (this.age < 1) return false;
    this.age = 0;
    this.candles.push({ ...live });
    if (this.candles.length > this.count) this.candles.shift();
    this.live = { o: live.c, h: live.c, l: live.c, c: live.c };
    return true;
  }
}

export interface Camera { yaw: number; pitch: number; distance: number; focal: number; cx: number; cy: number }
export type Point = [x: number, y: number, depth: number];

/** Dünya → ekran. y yukarı, z ekranın içine doğru; zemin y = 0. */
export function project(cam: Camera, x: number, y: number, z: number): Point {
  const cosY = Math.cos(cam.yaw);
  const sinY = Math.sin(cam.yaw);
  const x1 = x * cosY + z * sinY;
  const z1 = z * cosY - x * sinY;
  const cosP = Math.cos(cam.pitch);
  const sinP = Math.sin(cam.pitch);
  const depth = Math.max(cam.distance * 0.12, cam.distance + z1 * cosP - y * sinP);
  const scale = cam.focal / depth;
  return [cam.cx + x1 * scale, cam.cy - (y * cosP + z1 * sinP) * scale, depth];
}

/** Saat yönündeki yüzler kameraya bakar. */
export function facing(a: Point, b: Point, c: Point): boolean {
  return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0;
}

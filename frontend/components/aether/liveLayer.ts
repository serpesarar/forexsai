/** Grafiğin canlı katmanı: oluşmakta olan mum ve fiyat etiketi. Ana çizimden ayrı durur, her fiyatta yalnız bu tazelenir. */
import type { LiveMinute } from "@/lib/livePrices";
import { formatPrice } from "./chartMath";
import type { AetherCandle, ChartType } from "./types";

export interface FormingBar extends AetherCandle { through?: number }
export interface LiveBars { bars: AetherCandle[]; /** Son mum hâlâ açık: canlı mum onun yerine çizilir */ replacesLast: boolean }

/** Son kapanıştan bu kadar uzak fiyat başka bir kaynağın eski verisidir, kullanılmaz. */
const MAX_GAP = 0.05;

/** Kapanmış son mumdan sonraki mum(lar): sunucunun verdiği başlangıç + o andan beri gelen anlık fiyatlar. */
export function buildLiveBars(
  last: AetherCandle | undefined, tfMs: number, seed: readonly FormingBar[], minutes: readonly LiveMinute[], price: number, ts: number,
): LiveBars | null {
  if (!last || !(price > 0) || Math.abs(price / last.close - 1) > MAX_GAP) return null;
  const at = ts - 1;
  if (at < last.timestamp) return null;
  const replacesLast = at < last.timestamp + tfMs;
  const start = replacesLast ? last.timestamp : last.timestamp + tfMs;
  const bars = new Map<number, AetherCandle>();
  if (replacesLast) bars.set(last.timestamp, { ...last });
  let through = start;
  for (const { through: end = 0, ...bar } of seed) {
    if (bar.timestamp < start) continue;
    bars.set(bar.timestamp, bar);
    through = Math.max(through, end);
  }
  let prevClose = last.close;
  for (const m of minutes) {
    if (m.ts < through) continue;
    const key = last.timestamp + Math.floor((m.ts - last.timestamp) / tfMs) * tfMs;
    const bar = bars.get(key);
    if (bar) {
      bar.high = Math.max(bar.high, m.high);
      bar.low = Math.min(bar.low, m.low);
      bar.close = m.close;
    } else {
      // İlk dakikayı baştan görmediysek açılış önceki kapanıştır; aksi hâlde mum ortadan başlardı.
      const open = m.ts === key && bars.size ? m.open : prevClose;
      bars.set(key, { timestamp: key, open, high: Math.max(open, m.high), low: Math.min(open, m.low), close: m.close, volume: 0 });
    }
    prevClose = m.close;
  }
  const list = [...bars.values()].sort((a, b) => a.timestamp - b.timestamp).slice(-3);
  if (!list.length) return null;
  const tip = list[list.length - 1];
  tip.close = price;
  tip.high = Math.max(tip.high, price);
  tip.low = Math.min(tip.low, price);
  return { bars: list, replacesLast };
}

export function toHeikin(bars: AetherCandle[], prev: AetherCandle | undefined): AetherCandle[] {
  let before = prev;
  return bars.map((b) => {
    const close = (b.open + b.high + b.low + b.close) / 4;
    const open = before ? (before.open + before.close) / 2 : (b.open + b.close) / 2;
    before = { ...b, open, close, high: Math.max(b.high, open, close), low: Math.min(b.low, open, close) };
    return before;
  });
}

export interface CandlePalette { bg: string; bull: string; bear: string; lineStroke: string }

/** Tek mum. Ana çizim ve canlı katman aynı kodu kullanır, görünüm birebir aynıdır. */
export function paintCandle(
  ctx: CanvasRenderingContext2D, type: ChartType, c: AetherCandle, x: number, barW: number, yOf: (p: number) => number,
  pal: CandlePalette, light: boolean, strong: boolean,
) {
  const yO = yOf(c.open), yH = yOf(c.high), yL = yOf(c.low), yC = yOf(c.close);
  const isUp = c.close >= c.open;
  const col = isUp ? pal.bull : pal.bear;
  ctx.strokeStyle = col;
  if (type === "bars") {
    ctx.lineWidth = Math.max(1.3, barW * 0.17);
    ctx.beginPath();
    ctx.moveTo(x, yH);
    ctx.lineTo(x, yL);
    ctx.moveTo(x - barW * 0.45, yO);
    ctx.lineTo(x, yO);
    ctx.moveTo(x, yC);
    ctx.lineTo(x + barW * 0.45, yC);
    ctx.stroke();
    return;
  }
  ctx.lineWidth = 1.15;
  ctx.beginPath();
  ctx.moveTo(x, yH);
  ctx.lineTo(x, yL);
  ctx.stroke();
  const top = Math.min(yO, yC);
  const bh = Math.max(1.8, Math.abs(yC - yO));
  if (type === "hollow" && isUp) {
    ctx.fillStyle = pal.bg;
    roundRect(ctx, x - barW / 2, top, barW, bh, 1.5);
    ctx.fill();
    ctx.lineWidth = 1.3;
    ctx.stroke();
    return;
  }
  if (!light && barW >= 3) {
    // Işıma: gölge bulanıklığı yüzlerce mumda ağır olduğu için geniş ve soluk bir gövde çizilir
    ctx.fillStyle = `rgba(${isUp ? "34,221,160" : "255,92,110"}, ${strong ? 0.26 : 0.13})`;
    roundRect(ctx, x - barW / 2 - 2.5, top - 2.5, barW + 5, bh + 5, 4);
    ctx.fill();
    const body = ctx.createLinearGradient(0, top, 0, top + bh);
    body.addColorStop(0, isUp ? "#6CF5C8" : "#FF8D99");
    body.addColorStop(0.35, col);
    body.addColorStop(1, isUp ? "#0FA877" : "#D93A4E");
    ctx.fillStyle = body;
  } else ctx.fillStyle = col;
  roundRect(ctx, x - barW / 2, top, barW, bh, 1.5);
  ctx.fill();
}

export function roundRect(c: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  const rad = Math.max(0, Math.min(r, w / 2, h / 2));
  c.beginPath();
  c.moveTo(x + rad, y);
  c.arcTo(x + w, y, x + w, y + h, rad);
  c.arcTo(x + w, y + h, x, y + h, rad);
  c.arcTo(x, y + h, x, y, rad);
  c.arcTo(x, y, x + w, y, rad);
  c.closePath();
}

/** Ana çizimin son ölçüleri; canlı katman aynı eksene oturur. */
export interface LiveGeometry {
  W: number; H: number; dpr: number; padLeft: number; padTop: number; plotW: number; plotH: number;
  pillX: number; pillW: number; barW: number; count: number; decimals: number; font: string; light: boolean;
  xOf: (i: number) => number; yOf: (p: number) => number; pal: CandlePalette; mouseY: number | null; prevClose: number;
}

export function paintLiveLayer(canvas: HTMLCanvasElement, g: LiveGeometry, type: ChartType, live: LiveBars | null, price: number) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const w = Math.round(g.W * g.dpr), h = Math.round(g.H * g.dpr);
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  ctx.setTransform(g.dpr, 0, 0, g.dpr, 0, 0);
  ctx.clearRect(0, 0, g.W, g.H);
  if (!live) return;

  const { padLeft, padTop, plotW, plotH, pal, light } = g;
  const first = g.count - (live.replacesLast ? 1 : 0);
  const tip = live.bars[live.bars.length - 1];
  const tipX = g.xOf(first + live.bars.length - 1);
  const y = Math.max(padTop, Math.min(padTop + plotH, g.yOf(price)));
  const lineType = type === "line" || type === "area" || type === "baseline";
  const rising = lineType ? price >= g.prevClose : tip.close >= tip.open;
  const col = rising ? pal.bull : pal.bear;

  ctx.save();
  ctx.beginPath();
  ctx.rect(padLeft, padTop, plotW, plotH);
  ctx.clip();
  ctx.strokeStyle = col;
  ctx.lineWidth = 0.85;
  ctx.setLineDash([2, 4]);
  ctx.beginPath();
  ctx.moveTo(padLeft, y);
  ctx.lineTo(padLeft + plotW, y);
  ctx.stroke();
  ctx.setLineDash([]);

  if (lineType) {
    ctx.strokeStyle = type === "baseline" ? col : pal.lineStroke;
    ctx.lineWidth = 1.9;
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(g.xOf(first - 1), g.yOf(g.prevClose));
    live.bars.forEach((b, i) => ctx.lineTo(g.xOf(first + i), g.yOf(b.close)));
    ctx.stroke();
  } else live.bars.forEach((b, i) => paintCandle(ctx, type, b, g.xOf(first + i), g.barW, g.yOf, pal, light, true));

  const halo = ctx.createRadialGradient(tipX, y, 0, tipX, y, 20);
  const rgb = rising ? "34,221,160" : "255,92,110";
  halo.addColorStop(0, `rgba(${rgb}, ${light ? 0.25 : 0.45})`);
  halo.addColorStop(1, `rgba(${rgb}, 0)`);
  ctx.fillStyle = halo;
  ctx.fillRect(tipX - 20, y - 20, 40, 40);
  if (lineType) {
    ctx.fillStyle = col;
    ctx.beginPath();
    ctx.arc(tipX, y, 3, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  // İmlecin fiyat etiketi üstte kalsın
  if (g.mouseY !== null && Math.abs(g.mouseY - y) < 24) return;
  ctx.fillStyle = col;
  roundRect(ctx, g.pillX, y - 12, g.pillW, 24, 12);
  ctx.fill();
  ctx.fillStyle = light ? "#FFFFFF" : "#04060C";
  ctx.font = g.font;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(formatPrice(price, g.decimals), g.pillX + g.pillW / 2, y + 0.5);
}

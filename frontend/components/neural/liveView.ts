/**
 * Canlı veriden ekran metni üretir. Kural: kaynak yoksa öğe üretilmez;
 * hiçbir fonksiyon örnek değer döndürmez.
 */
import { adx, atr, averageDailyRange, macdHistogram } from "@/lib/market/indicators";
import { formatDuration, sessionStates, type SessionState } from "@/lib/market/sessions";
import { formatNumber, formatQuote, wholePercent } from "@/lib/market/format";
import { timeframeLabel } from "@/lib/market/names";
import type { CalendarEvent } from "@/lib/api/liveCalendar";
import type { LiveDetails, NeuralLive } from "@/lib/api/neural";
import type { Dir, IndicatorItem, ModelVote, SessionInfo } from "./panels";
import type { LFn } from "./i18n";

export type Tone = "pos" | "neg" | "neutral";

/** Sinyal üretimi yüksek etkili olayın bu kadar dakika çevresinde risklidir. */
const EVENT_WARNING_MIN = 60;
const VIX_REGIME_THRESHOLD = 18.4;
const Z_NOTABLE = 1;
const LOG_LINES = 7;

export const fmtPrice = formatQuote;

const hhmm = (d: Date) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;

/** Bugünse saat, değilse gün.ay + saat. */
export function whenLabel(ts: number, now: Date): string {
  const d = new Date(ts);
  if (d.toDateString() === now.toDateString()) return hhmm(d);
  return `${String(d.getDate()).padStart(2, "0")}.${String(d.getMonth() + 1).padStart(2, "0")} ${hhmm(d)}`;
}

export function regimeView(raw: string | undefined, L: LFn): { comment: string; tone: Tone } | null {
  if (!raw) return null;
  const r = raw.toUpperCase();
  if (r.includes("TREND_UP") || r.includes("UPTREND"))
    return { tone: "pos", comment: L("Piyasa bir süredir yükseliyor. Sistem kısa düşüşleri alış yönünde okur.", "The market has been rising. The system reads short dips on the buy side.") };
  if (r.includes("TREND_DOWN") || r.includes("DOWNTREND"))
    return { tone: "neg", comment: L("Piyasa bir süredir düşüyor. Sistem kısa yükselişleri satış yönünde okur.", "The market has been falling. The system reads short bounces on the sell side.") };
  if (r.includes("RANG"))
    return { tone: "neutral", comment: L("Piyasa belli bir aralıkta gidip geliyor. Sistem aralığın kenarlarına bakar.", "The market is moving back and forth in a range. The system watches the edges.") };
  return { tone: "neutral", comment: L("Piyasa yön değiştiriyor olabilir; henüz net değil.", "The market may be changing direction; it isn't clear yet.") };
}

const MODELS: { id: string; name: [string, string]; engine: string }[] = [
  { id: "ml", name: ["Geçmişten öğrenen", "Pattern learner"], engine: "LightGBM" },
  { id: "emel", name: ["Kontrol listesi", "Checklist"], engine: "EMEL" },
  { id: "pulse1", name: ["Kısa vade", "Short term"], engine: "PULSE 1" },
  { id: "pulse2", name: ["Kısa vade ve öğrenen model", "Short term plus learner"], engine: "PULSE 2" },
  { id: "pulse3", name: ["Üç zaman dilimi", "Three timeframes"], engine: "PULSE 3" },
  { id: "smc", name: ["Büyük oyuncuların izi", "Large-player footprints"], engine: "SMC / ICT" },
];

export const trendArrow = (t: string) => (/up|bull/i.test(t) ? "▲" : /down|bear/i.test(t) ? "▼" : "▬");

function voteNote(id: string, d: LiveDetails | undefined, L: LFn): string {
  if (id === "ml" && d?.ml) return L(`Yükselme olasılığı %${Math.round(d.ml.probUp)}, düşme %${Math.round(d.ml.probDown)}.`, `Up probability ${Math.round(d.ml.probUp)}%, down ${Math.round(d.ml.probDown)}%.`);
  if (id === "emel" && d?.emel) {
    const n = d.emel.checks.length;
    const pass = d.emel.checks.filter((c) => c.status === "pass").length;
    const fail = d.emel.checks.filter((c) => c.status === "fail").length;
    return L(`${n} kontrolden ${pass} olumlu, ${fail} olumsuz.`, `${pass} of ${n} checks passed, ${fail} failed.`);
  }
  if (id === "pulse3" && d?.pulse3) return d.pulse3.timeframes.map((t) => `${L(timeframeLabel(t.tf, true), t.tf)} ${trendArrow(t.trend) === "▲" ? L("yukarı", "up") : trendArrow(t.trend) === "▼" ? L("aşağı", "down") : L("yatay", "flat")}`).join(", ");
  if ((id === "pulse1" || id === "pulse2") && d?.[id]) {
    const p = d[id]!;
    return L(`Puanı 100 üzerinden ${Math.round(p.score)}.`, `It scores ${Math.round(p.score)} out of 100.`);
  }
  if (id === "smc" && d?.smc) {
    const { orderBlocks: ob, fvgs } = d.smc;
    return L(`5 dakikalık grafikte ${ob.length} alıcı-satıcı bölgesi, ${fvgs.length} boşluk.`, `${ob.length} buyer-seller zones and ${fvgs.length} gaps on the 5-minute chart.`);
  }
  return "";
}

/** Yanıt vermeyen model `missing` işaretlenir; yön uydurulmaz. */
export function buildVotes(live: NeuralLive, L: LFn): ModelVote[] {
  return MODELS.map(({ id, name, engine }) => {
    const m = { id, label: L(...name), engine };
    const v = live.votes?.[m.id];
    if (!v) {
      const note = live.loading ? L("Bağlanıyor…", "Connecting…") : L("Model şu an yanıt vermiyor.", "The model isn't responding right now.");
      return { ...m, dir: "HOLD" as Dir, conf: 0, note, missing: true };
    }
    return { ...m, dir: v.dir, conf: v.conf, note: voteNote(m.id, live.details, L) };
  });
}

function rsiItem(v: number, L: LFn): IndicatorItem {
  const comment = v >= 70 ? L("Hızlı yükselmiş, yorulmuş olabilir.", "It has climbed fast and may be stretched.")
    : v <= 30 ? L("Hızlı düşmüş, yorulmuş olabilir.", "It has fallen fast and may be stretched.")
    : v >= 55 ? L("Alıcılar biraz daha güçlü.", "Buyers are a little stronger.")
    : v >= 45 ? L("Alıcı ve satıcı dengede.", "Buyers and sellers are balanced.")
    : L("Satıcılar biraz daha güçlü.", "Sellers are a little stronger.");
  return { name: L("RSI 14, saatlik", "RSI 14, hourly"), value: String(Math.round(v)), pct: v, status: v >= 70 || v <= 30 ? "warn" : v >= 55 ? "ok" : v < 45 ? "bad" : "neutral", comment };
}

function emaItem(ta: NonNullable<NeuralLive["ta"]>, L: LFn): IndicatorItem {
  const { emaBullStack: bull, emaBearStack: bear } = ta;
  return {
    name: L("EMA 20, 50 ve 200, saatlik", "EMA 20, 50 and 200, hourly"),
    value: ta.emaText || L("Karışık", "Mixed"),
    pct: bull ? 100 : bear ? 10 : 50,
    status: bull ? "ok" : bear ? "bad" : "warn",
    comment: bull ? L("Fiyat üç ortalamanın da üstünde.", "Price is above all three averages.")
      : bear ? L("Fiyat üç ortalamanın da altında.", "Price is below all three averages.")
      : L("Ortalamalar iç içe, net bir sıra yok.", "The averages are tangled, with no clear order."),
  };
}

/** Bütün göstergeler 1 saatlik MT5 mumlarından hesaplanır. */
export function buildIndicators(live: NeuralLive, L: LFn): IndicatorItem[] {
  const items: IndicatorItem[] = [];
  const bars = live.hourly ?? [];
  if (live.ta?.rsi14 !== undefined) items.push(rsiItem(live.ta.rsi14, L));
  const macd = macdHistogram(bars);
  const atrValue = atr(bars);
  if (macd && atrValue) {
    const growing = Math.abs(macd.value) > Math.abs(macd.previous);
    const up = macd.value >= 0;
    items.push({
      name: L("MACD, saatlik", "MACD, hourly"), value: `${up ? "+" : "−"}${fmtPrice(Math.abs(macd.value))}`,
      pct: Math.min(100, Math.max(0, 50 + (macd.value / atrValue) * 50)), status: up ? "ok" : "bad",
      comment: `${up ? L("Yukarı itiş", "The upward push") : L("Aşağı itiş", "The downward push")} ${growing ? L("güçleniyor.", "is getting stronger.") : L("zayıflıyor.", "is fading.")}`,
    });
  }
  const adxValue = adx(bars);
  if (adxValue !== null) items.push({
    name: L("ADX 14, saatlik", "ADX 14, hourly"), value: adxValue.toFixed(0), pct: Math.min(100, adxValue * 2), status: adxValue >= 25 ? "ok" : "neutral",
    comment: adxValue >= 25 ? L("Belirgin bir yönü var.", "It has a clear direction.") : L("Belirgin bir yönü yok.", "It has no clear direction."),
  });
  const last = bars[bars.length - 1]?.c;
  if (atrValue && last) {
    const pct = (atrValue / last) * 100;
    items.push({ name: L("ATR 14, saatlik", "ATR 14, hourly"), value: L(`%${formatNumber(pct)}`, `${formatNumber(pct)}%`), pct: Math.min(100, pct * 100), status: "neutral", comment: L(`Bir saatte ortalama ${fmtPrice(atrValue)} puan oynuyor.`, `It moves ${fmtPrice(atrValue)} points in an average hour.`) });
  }
  if (live.ta?.emaText !== undefined) items.push(emaItem(live.ta, L));
  const adr = averageDailyRange(bars);
  if (adr) items.push({
    name: L("Günlük hareket (ADR)", "Daily range (ADR)"), value: wholePercent(adr.usedPct),
    pct: Math.min(100, adr.usedPct), status: adr.usedPct >= 80 ? "warn" : "neutral",
    comment: L(`Bugün ${fmtPrice(adr.today)} puan oynadı, olağanı ${fmtPrice(adr.adr)}.`, `It moved ${fmtPrice(adr.today)} points today; ${fmtPrice(adr.adr)} is usual.`),
  });
  return items;
}

export function vixComment(value: number, L: LFn): { text: string; tone: Tone } {
  return value >= VIX_REGIME_THRESHOLD
    ? { tone: "neutral", text: L(`VIX, sistemin ${formatNumber(VIX_REGIME_THRESHOLD, 1)} eşiğinin üstünde. Sistem bu bölgede endekste alış yönünü destekler.`, `VIX is above the system's ${VIX_REGIME_THRESHOLD} threshold, where it supports the buy side on indices.`) }
    : { tone: "neutral", text: L(`VIX, sistemin ${formatNumber(VIX_REGIME_THRESHOLD, 1)} eşiğinin altında. Sistem bu bölgede endekste alış yönünü desteklemez.`, `VIX is below the system's ${VIX_REGIME_THRESHOLD} threshold, where it doesn't support the buy side on indices.`) };
}

export function macroComment(tiles: NonNullable<NeuralLive["macroTiles"]>, L: LFn): string {
  const z = tiles.find((t) => t.key === "dxy")?.z;
  if (z == null) return L("Değerler Yahoo Finance'ten gelir.", "Values come from Yahoo Finance.");
  if (z >= Z_NOTABLE) return L(`Dolar olağan seviyesine göre güçlü.`, `The dollar is stronger than usual.`);
  if (z <= -Z_NOTABLE) return L(`Dolar olağan seviyesine göre zayıf.`, `The dollar is weaker than usual.`);
  return L(`Dolar olağan seviyesinde.`, `The dollar is around its usual level.`);
}

function sessionSummary(states: SessionState[], now: Date, tr: boolean, L: LFn): string {
  const ny = states.find((s) => s.id === "NY")!;
  if (ny.open) return L(`New York kapanışına ${formatDuration(+ny.closesAt - +now, tr)} var.`, `${formatDuration(+ny.closesAt - +now, tr)} to the New York close.`);
  return L(`New York açılışına ${formatDuration(+ny.opensAt - +now, tr)} var.`, `${formatDuration(+ny.opensAt - +now, tr)} to the New York open.`);
}

/** `calendar` undefined → henüz gelmedi; null → alınamadı (olay yok denmez). */
export function buildSessions(calendar: CalendarEvent[] | null | undefined, now: Date, tr: boolean, L: LFn): { sessions: SessionInfo[]; summary: string; warning?: string } {
  const states = sessionStates(now);
  const sessions = states.map((s) => ({ name: s.id, open: s.open, range: `${hhmm(s.opensAt)}–${hhmm(s.closesAt)}` }));
  let summary = sessionSummary(states, now, tr, L);
  if (calendar === undefined) return { sessions, summary };
  if (!calendar) return { sessions, summary: `${summary} ${L("Ekonomik takvim şu an alınamıyor.", "The economic calendar is unavailable right now.")}` };
  const next = calendar.find((e) => e.impact === "High" && Date.parse(e.timestamp) > +now);
  if (!next) return { sessions, summary: `${summary} ${L("Bu hafta yüksek etkili başka veri yok.", "No more high-impact releases this week.")}` };
  const ts = Date.parse(next.timestamp);
  const label = `${whenLabel(ts, now)} · ${next.currency} ${next.title}`;
  summary = `${summary} ${L("Sıradaki yüksek etkili veri", "Next high-impact release")}: ${label}.`;
  const soon = ts - +now <= EVENT_WARNING_MIN * 60_000;
  return { sessions, summary, warning: soon ? L(`${formatDuration(ts - +now, tr)} sonra yüksek etkili veri: ${next.title}`, `High-impact release in ${formatDuration(ts - +now, tr)}: ${next.title}`) : undefined };
}

const STATUS_TEXT: Record<string, [string, string]> = {
  active: ["açık", "open"], completed: ["hedefe ulaştı", "hit target"], stopped: ["stop oldu", "stopped out"], expired: ["süresi doldu", "expired"],
};

/** Günlük: kayda geçmiş sinyaller, çekirdek kararları ve son MT5 mumu. */
export function buildLog(live: NeuralLive, now: Date, L: LFn): { t: string; msg: string }[] {
  const rows: { ts: number; msg: string }[] = [];
  const side = (d: string) => (d === "BUY" ? L("yukarı", "up") : d === "SELL" ? L("aşağı", "down") : L("kararsız", "undecided"));
  if (live.feed) rows.push({ ts: live.feed.lastBarTs, msg: live.feed.fromMt5 ? L("Yeni fiyat geldi", "New price received") : L(`Yeni fiyat geldi (${live.feed.source})`, `New price received (${live.feed.source})`) });
  for (const e of live.signalEvents ?? []) {
    const st = STATUS_TEXT[e.status];
    rows.push({ ts: e.ts, msg: `${e.model.toUpperCase()}: ${side(e.dir)} ${wholePercent(e.conf)}, ${L("giriş", "entry")} ${fmtPrice(e.entry)}${st ? `, ${L(st[0], st[1])}` : ""}` });
  }
  for (const d of live.decisions ?? []) rows.push({ ts: d.ts, msg: `${L("Ortak görüş", "Combined view")}: ${side(d.dir)} ${wholePercent(d.conf)}` });
  return rows.sort((a, b) => b.ts - a.ts).slice(0, LOG_LINES).map((r) => ({ t: whenLabel(r.ts, now), msg: r.msg }));
}

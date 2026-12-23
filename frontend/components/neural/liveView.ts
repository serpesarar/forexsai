/**
 * Canlı veriden ekran metni üretir. Kural: kaynak yoksa öğe üretilmez;
 * hiçbir fonksiyon örnek değer döndürmez.
 */
import { adx, atr, averageDailyRange, macdHistogram } from "@/lib/market/indicators";
import { formatDuration, sessionStates, type SessionState } from "@/lib/market/sessions";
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

export const fmtPrice = (p: number) =>
  p >= 1000 ? p.toLocaleString("en-US", { maximumFractionDigits: 1 }) : p.toFixed(2);

const hhmm = (d: Date) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;

/** Bugünse saat, değilse gün.ay + saat. */
export function whenLabel(ts: number, now: Date): string {
  const d = new Date(ts);
  if (d.toDateString() === now.toDateString()) return hhmm(d);
  return `${String(d.getDate()).padStart(2, "0")}.${String(d.getMonth() + 1).padStart(2, "0")} ${hhmm(d)}`;
}

export function regimeView(raw: string | undefined, L: LFn): { label: string; comment: string; tone: Tone } | null {
  if (!raw) return null;
  const r = raw.toUpperCase();
  const label = r.replace(/_/g, " ");
  if (r.includes("TREND_UP") || r.includes("UPTREND"))
    return { label, tone: "pos", comment: L("Piyasa yükseliş trendinde. Sistem geri çekilmeleri alım yönünde değerlendirir.", "The market is in an uptrend. The system reads pullbacks as buy-side setups.") };
  if (r.includes("TREND_DOWN") || r.includes("DOWNTREND"))
    return { label, tone: "neg", comment: L("Piyasa düşüş trendinde. Sistem tepkileri satış yönünde değerlendirir.", "The market is in a downtrend. The system reads bounces as sell-side setups.") };
  if (r.includes("RANG"))
    return { label, tone: "neutral", comment: L("Piyasa yatay bantta. Kenarlardan dönüş kurguları öne çıkıyor.", "The market is ranging. Setups off the edges come first.") };
  return { label, tone: "neutral", comment: L("Piyasa geçiş aşamasında. Yön henüz net değil.", "The market is in transition. Direction isn't settled yet.") };
}

const MODELS: { id: string; label: string; color: string }[] = [
  { id: "ml", label: "ML · LightGBM", color: "#6EA0FF" },
  { id: "emel", label: "EMEL", color: "#A78BFA" },
  { id: "pulse1", label: "PULSE 1", color: "#fb923c" },
  { id: "pulse2", label: "PULSE 2", color: "#f97316" },
  { id: "pulse3", label: "PULSE 3", color: "#ea580c" },
  { id: "smc", label: "SMC / ICT", color: "#14b8a6" },
];

export const trendArrow = (t: string) => (/up|bull/i.test(t) ? "▲" : /down|bear/i.test(t) ? "▼" : "▬");

function voteNote(id: string, d: LiveDetails | undefined, L: LFn): string {
  if (id === "ml" && d?.ml) return L(`Yükseliş olasılığı %${Math.round(d.ml.probUp)}, düşüş %${Math.round(d.ml.probDown)}.`, `Up probability ${Math.round(d.ml.probUp)}%, down ${Math.round(d.ml.probDown)}%.`);
  if (id === "emel" && d?.emel) {
    const n = d.emel.checks.length;
    const pass = d.emel.checks.filter((c) => c.status === "pass").length;
    const fail = d.emel.checks.filter((c) => c.status === "fail").length;
    return L(`${n} kontrolden ${pass} olumlu, ${fail} olumsuz.`, `${pass} of ${n} checks passed, ${fail} failed.`);
  }
  if (id === "pulse3" && d?.pulse3) return d.pulse3.timeframes.map((t) => `${t.tf} ${trendArrow(t.trend)}`).join(" · ");
  if ((id === "pulse1" || id === "pulse2") && d?.[id]) {
    const p = d[id]!;
    return p.notes[0] ?? L(`Skor ${Math.round(p.score)}/100.`, `Score ${Math.round(p.score)}/100.`);
  }
  if (id === "smc" && d?.smc) {
    const { orderBlocks: ob, fvgs } = d.smc;
    return L(`5 dk yapı: ${ob.length} emir bloğu, ${fvgs.length} açık FVG.`, `5m structure: ${ob.length} order blocks, ${fvgs.length} open FVGs.`);
  }
  return "";
}

/** Yanıt vermeyen model `missing` işaretlenir; yön uydurulmaz. */
export function buildVotes(live: NeuralLive, L: LFn): ModelVote[] {
  return MODELS.map((m) => {
    const v = live.votes?.[m.id];
    if (!v) {
      const note = live.loading ? L("Bağlanıyor…", "Connecting…") : L("Model şu an yanıt vermiyor.", "The model isn't responding right now.");
      return { ...m, dir: "HOLD" as Dir, conf: 0, note, missing: true };
    }
    return { ...m, dir: v.dir, conf: v.conf, note: voteNote(m.id, live.details, L) };
  });
}

function rsiItem(v: number, L: LFn): IndicatorItem {
  const comment = v >= 70 ? L("Aşırı alım bölgesi.", "Overbought zone.")
    : v <= 30 ? L("Aşırı satım bölgesi.", "Oversold zone.")
    : v >= 55 ? L("Momentum alıcılardan yana.", "Momentum favors buyers.")
    : v >= 45 ? L("Momentum nötr.", "Momentum is neutral.")
    : L("Momentum satıcılardan yana.", "Momentum favors sellers.");
  return { name: "RSI (14) · 1H", value: String(Math.round(v)), pct: v, status: v >= 70 || v <= 30 ? "warn" : v >= 55 ? "ok" : v < 45 ? "bad" : "neutral", comment };
}

function emaItem(ta: NonNullable<NeuralLive["ta"]>, L: LFn): IndicatorItem {
  const { emaBullStack: bull, emaBearStack: bear } = ta;
  return {
    name: L("EMA DİZİLİMİ · 1H", "EMA STACK · 1H"),
    value: ta.emaText || L("KARIŞIK", "MIXED"),
    pct: bull ? 100 : bear ? 10 : 50,
    status: bull ? "ok" : bear ? "bad" : "warn",
    comment: bull ? L("Fiyat üç ortalamanın da üzerinde.", "Price is above all three averages.")
      : bear ? L("Fiyat üç ortalamanın da altında.", "Price is below all three averages.")
      : L("Ortalamalar iç içe, net dizilim yok.", "The averages are intertwined, no clean stack."),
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
      name: "MACD · 1H", value: `${up ? "+" : "−"}${fmtPrice(Math.abs(macd.value))}`,
      pct: Math.min(100, Math.max(0, 50 + (macd.value / atrValue) * 50)), status: up ? "ok" : "bad",
      comment: `${up ? L("Histogram pozitif", "Histogram is positive") : L("Histogram negatif", "Histogram is negative")}, ${growing ? L("genişliyor.", "expanding.") : L("daralıyor.", "contracting.")}`,
    });
  }
  const adxValue = adx(bars);
  if (adxValue !== null) items.push({
    name: "ADX (14) · 1H", value: adxValue.toFixed(0), pct: Math.min(100, adxValue * 2), status: adxValue >= 25 ? "ok" : "neutral",
    comment: adxValue >= 25 ? L("Trend belirgin (25 üzeri).", "The trend is clear (above 25).") : L("Belirgin trend yok (25 altı).", "No clear trend (below 25)."),
  });
  const last = bars[bars.length - 1]?.c;
  if (atrValue && last) {
    const pct = (atrValue / last) * 100;
    items.push({ name: "ATR (14) · 1H", value: `%${pct.toFixed(2)}`, pct: Math.min(100, pct * 100), status: "neutral", comment: L(`Saatlik ortalama hareket ${fmtPrice(atrValue)} puan.`, `The average hourly move is ${fmtPrice(atrValue)} points.`) });
  }
  if (live.ta?.emaText !== undefined) items.push(emaItem(live.ta, L));
  const adr = averageDailyRange(bars);
  if (adr) items.push({
    name: L("GÜNLÜK RANJ (ADR)", "DAILY RANGE (ADR)"), value: L(`%${adr.usedPct.toFixed(0)} kullanıldı`, `${adr.usedPct.toFixed(0)}% used`),
    pct: Math.min(100, adr.usedPct), status: adr.usedPct >= 80 ? "warn" : "neutral",
    comment: L(`Bugün ${fmtPrice(adr.today)} puan, 14 günlük ortalama ${fmtPrice(adr.adr)}.`, `${fmtPrice(adr.today)} points today, the 14-day average is ${fmtPrice(adr.adr)}.`),
  });
  return items;
}

export function vixComment(value: number, L: LFn): { text: string; tone: Tone } {
  return value >= VIX_REGIME_THRESHOLD
    ? { tone: "neutral", text: L(`VIX ${VIX_REGIME_THRESHOLD} eşiğinin üzerinde. Sistemin VIX kapısı bu bölgede endekste alım yönünü destekler.`, `VIX is above the ${VIX_REGIME_THRESHOLD} threshold. In this zone the system's VIX gate favors index longs.`) }
    : { tone: "neutral", text: L(`VIX ${VIX_REGIME_THRESHOLD} eşiğinin altında. Sistemin VIX kapısı bu bölgede endekste alım yönünü desteklemez.`, `VIX is below the ${VIX_REGIME_THRESHOLD} threshold. In this zone the system's VIX gate doesn't favor index longs.`) };
}

export function macroComment(tiles: NonNullable<NeuralLive["macroTiles"]>, L: LFn): string {
  const z = tiles.find((t) => t.key === "dxy")?.z;
  if (z == null) return L("Değerler Yahoo Finance'ten gelir.", "Values come from Yahoo Finance.");
  const s = `${z >= 0 ? "+" : "−"}${Math.abs(z).toFixed(1)}σ`;
  if (z >= Z_NOTABLE) return L(`Dolar kendi ortalamasına göre güçlü (${s}).`, `The dollar is strong versus its own average (${s}).`);
  if (z <= -Z_NOTABLE) return L(`Dolar kendi ortalamasına göre zayıf (${s}).`, `The dollar is weak versus its own average (${s}).`);
  return L(`Dolar kendi ortalamasına yakın (${s}).`, `The dollar is near its own average (${s}).`);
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
  if (live.feed) rows.push({ ts: live.feed.lastBarTs, msg: live.feed.fromMt5 ? L("MT5'ten son mum alındı", "Latest candle received from MT5") : L(`Son mum alındı (kaynak: ${live.feed.source})`, `Latest candle received (source: ${live.feed.source})`) });
  for (const e of live.signalEvents ?? []) {
    const st = STATUS_TEXT[e.status];
    rows.push({ ts: e.ts, msg: `${e.model.toUpperCase()} ${e.dir} %${e.conf} · ${L("giriş", "entry")} ${fmtPrice(e.entry)}${st ? ` · ${L(st[0], st[1])}` : ""}` });
  }
  for (const d of live.decisions ?? []) rows.push({ ts: d.ts, msg: `${L("Çekirdek kararı", "Core decision")}: ${d.dir} %${d.conf}${d.combo ? ` (${d.combo})` : ""}` });
  return rows.sort((a, b) => b.ts - a.ts).slice(0, LOG_LINES).map((r) => ({ t: whenLabel(r.ts, now), msg: r.msg }));
}

/** Haberi, seçili zaman dilimindeki GERÇEK muma bağlar; mum yoksa (piyasa kapalı, veri boşluğu) en yakına yapıştırmaz. */
import type { ImpactCandle, NewsEvent, NewsImportance, ReactionVerdict } from "@/lib/api/newsReactions";

import { kindText, noteText } from "@/lib/market/newsText";

import { getTimeframeMs } from "./normalizeCandles";

const SESSION_ROLL_HOURS = 7; // New York 17:00 yeni işlem günüdür
const RANK: Record<NewsImportance, number> = { low: 0, medium: 1, high: 2, critical: 3 };
/** Olağan dışı sayılan yargılar: mumun üstüne parantezli not bunlar için yazılır. */
export const NOTABLE: ReadonlySet<ReactionVerdict> = new Set(["strong", "elevated", "reversed", "priced_in", "weak"]);

const nyParts = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});

/** İşlem günü sıra numarası (New York 17:00 sınırlı); Pazar akşamı Pazartesi'ye aittir. */
export function tradingDay(epochS: number): number {
  const p = Object.fromEntries(nyParts.formatToParts(epochS * 1000).map((x) => [x.type, Number(x.value)]));
  return Math.floor((Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) + SESSION_ROLL_HOURS * 3_600_000) / 86_400_000);
}

/** Haber anını içeren mumun başlangıcı; yoksa null. `candles` zamana göre sıralı olmalı. */
export function candleFor(ts: number, candles: ImpactCandle[], timeframe: string): number | null {
  if (timeframe === "1d") {
    const day = tradingDay(ts);
    return candles.find((c) => tradingDay(c.time) === day)?.time ?? null;
  }
  let lo = 0;
  let hi = candles.length - 1;
  let hit = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (candles[mid].time <= ts) { hit = mid; lo = mid + 1; } else hi = mid - 1;
  }
  return hit >= 0 && ts < candles[hit].time + getTimeframeMs(timeframe) / 1000 ? candles[hit].time : null;
}

/** Olağan dışı tepki önce, sonra önem, sonra erken gelen. */
export function compareEvents(a: NewsEvent, b: NewsEvent): number {
  const notable = (e: NewsEvent) => (e.reaction.verdict && NOTABLE.has(e.reaction.verdict) ? 1 : 0);
  return RANK[b.importance] - RANK[a.importance] || notable(b) - notable(a) || a.ts - b.ts;
}

/** Mum başlangıcı → o muma düşen olaylar (en önemlisi başta). Piyasa kapalıyken gelen haber muma bağlanmaz. */
export function groupByCandle(events: NewsEvent[], candles: ImpactCandle[], timeframe: string): Map<number, NewsEvent[]> {
  const out = new Map<number, NewsEvent[]>();
  for (const ev of events) {
    if (ev.reaction.status === "closed") continue;
    const time = candleFor(ev.ts, candles, timeframe);
    if (time === null) continue;
    out.set(time, [...(out.get(time) ?? []), ev]);
  }
  out.forEach((list) => list.sort(compareEvents));
  return out;
}

/** Mumun üstündeki kısa yazı: yalnız yüksek/kritik haberde; olağan dışı tepkide parantezli not eklenir. */
export function candleLabel(events: NewsEvent[], tr = true): string {
  const lead = events[0];
  if (!lead || RANK[lead.importance] < RANK.high) return "";
  const more = events.length > 1 ? ` +${events.length - 1}` : "";
  const note = lead.reaction.verdict && NOTABLE.has(lead.reaction.verdict) ? ` ${noteText(lead.reaction, tr)}` : "";
  return `${kindText(lead, tr)}${more}${note}`;
}

const CHAR_PX = 6.3;
const LABEL_GAP_PX = 10;

/** Üst üste binen etiketlerden önemlisini bırakır. `index`: mumun sırası, `priority`: büyük olan kazanır. */
export function visibleLabels(items: { index: number; text: string; priority: number }[], barSpacing: number): Set<number> {
  const placed: { from: number; to: number }[] = [];
  const keep = new Set<number>();
  for (const it of [...items].filter((x) => x.text).sort((a, b) => b.priority - a.priority || b.index - a.index)) {
    const half = (it.text.length * CHAR_PX + LABEL_GAP_PX) / 2;
    const box = { from: it.index * barSpacing - half, to: it.index * barSpacing + half };
    if (placed.some((p) => p.from < box.to && box.from < p.to)) continue;
    placed.push(box);
    keep.add(it.index);
  }
  return keep;
}

/** Etiket önceliği: önem, sonra olağan dışı tepki. */
export function labelPriority(events: NewsEvent[]): number {
  const v = events[0].reaction.verdict;
  return RANK[events[0].importance] * 2 + (v && NOTABLE.has(v) ? 1 : 0);
}

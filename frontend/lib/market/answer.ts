/**
 * Piyasa Asistanı'nın yanıtları: yalnız sistemdeki güncel verinin özeti.
 * Dil modeli yoktur, tavsiye üretmez; eksik veri atlanır.
 */
import type { NeuralLive } from "@/lib/api/neural";
import type { LFn } from "@/components/neural/i18n";
import { regimeView } from "@/components/neural/liveView";
import { formatNumber } from "./format";
import { averageDailyRange } from "./indicators";

const SYMBOL_WORDS: { code: string; name: [string, string]; pattern: RegExp }[] = [
  { code: "XAUUSD", name: ["Altın", "Gold"], pattern: /xau|gold|alt[ıi]n/i },
  { code: "NDX.INDX", name: ["Nasdaq 100", "Nasdaq 100"], pattern: /ndx|nas(daq|100)?\b|nasdaq/i },
  { code: "GDAXI.INDX", name: ["DAX 40", "DAX 40"], pattern: /dax|ger40|alman/i },
  { code: "USOIL.FOREX", name: ["Petrol (WTI)", "Oil (WTI)"], pattern: /oil|wti|petrol|crude/i },
];

export function detectSymbol(question: string) {
  return SYMBOL_WORDS.find((s) => s.pattern.test(question)) ?? null;
}

const num = (v: number) => formatNumber(v, 2, 0);

export function buildAnswer(name: string, live: NeuralLive, L: LFn): string {
  const lines: string[] = [];
  if (live.price) {
    const pct = live.price.changePct;
    const chg = pct === null ? "" : L(`, önceki güne göre ${pct >= 0 ? "+" : "−"}%${Math.abs(pct).toFixed(2)}`, `, ${pct >= 0 ? "+" : "−"}${Math.abs(pct).toFixed(2)}% versus the previous day`);
    lines.push(`${name}: ${num(live.price.value)}${chg}.`);
  }
  if (live.ta?.rsi14 !== undefined) lines.push(L(`Saatlik RSI ${live.ta.rsi14}.`, `Hourly RSI is ${live.ta.rsi14}.`));
  const adr = averageDailyRange(live.hourly ?? []);
  if (adr) lines.push(L(`Bugünkü hareket ${num(adr.today)} puan; günlük ortalamanın %${adr.usedPct.toFixed(0)} kadarı.`, `Today's range is ${num(adr.today)} points, ${adr.usedPct.toFixed(0)}% of the daily average.`));
  const regime = regimeView(live.regime?.raw, L);
  if (regime) lines.push(regime.comment);
  const votes = Object.values(live.votes ?? {});
  if (votes.length) {
    const count = (d: string) => votes.filter((v) => v.dir === d).length;
    lines.push(L(`${votes.length} modelden ${count("BUY")} tanesi yukarı, ${count("SELL")} tanesi aşağı diyor, ${count("HOLD")} tanesi kararsız.`, `Of ${votes.length} models, ${count("BUY")} say up, ${count("SELL")} say down and ${count("HOLD")} are undecided.`));
  }
  if (live.core) {
    const word = live.core.dir === "BUY" ? L("yukarı", "up") : live.core.dir === "SELL" ? L("aşağı", "down") : L("kararsız", "undecided");
    lines.push(L(`Ortak görüş: ${word}${live.core.conf ? ` (%${live.core.conf})` : ""}.`, `Combined view: ${word}${live.core.conf ? ` (${live.core.conf}%)` : ""}.`));
  }
  if (!lines.length) return L("Bu sembol için şu an veri alınamıyor.", "No data is available for this symbol right now.");
  return lines.join("\n");
}

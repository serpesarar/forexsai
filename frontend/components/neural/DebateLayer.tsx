"use client";

/**
 * DebateLayer — Tartışma Konseyi'nin (bias_debate_engine) son CIO kararı.
 * Yalnız güncel ve kayda geçmiş bir karar varsa çizilir; ajan replikleri
 * API'den gelmediği için gösterilmez.
 */

import { wholePercent } from "@/lib/market/format";
import { useNeuralLocale, type LFn } from "./i18n";
import type { LiveDebate } from "@/lib/api/neural";

const REASON_PREVIEW_CHARS = 260;

/** Localize a raw CIO bias string coming from bias_test (up/down/neutral/bullish/bearish/choppy). */
export function biasWord(bias: string, L: LFn): { word: string; cls: string } {
  const b = bias.toLowerCase();
  if (b.includes("up") || b.includes("bull") || b.includes("long"))
    return { word: L("Yukarı", "Up"), cls: "text-up" };
  if (b.includes("down") || b.includes("bear") || b.includes("short"))
    return { word: L("Aşağı", "Down"), cls: "text-down" };
  if (b.includes("chop") || b.includes("wait"))
    return { word: L("Karışık", "Choppy"), cls: "text-warn" };
  return { word: L("Nötr", "Neutral"), cls: "text-ink-2" };
}

export default function DebateLayer({ onOpen, live }: { onOpen: () => void; live: LiveDebate }) {
  const { L } = useNeuralLocale();
  const bias = biasWord(live.bias, L);
  const reason = live.reason.length > REASON_PREVIEW_CHARS ? `${live.reason.slice(0, REASON_PREVIEW_CHARS)}…` : live.reason;

  return (
    <button type="button" onClick={onOpen} className="mt-5 block w-full rounded-2xl bg-raised p-4 text-left transition-colors hover:bg-overlay">
      <span className="block text-sm text-ink-2">
        {L("Modellerin tartışmasından çıkan sonuç", "Where the models' debate ended")} · {live.date}
      </span>
      <span className={`mt-1 block text-lg font-semibold ${bias.cls}`}>
        {bias.word} <span className="font-normal text-ink-2">{wholePercent(live.conf)}</span>
      </span>
      {reason && <span className="mt-2 block text-[15px] leading-relaxed text-ink-2">{reason}</span>}
    </button>
  );
}

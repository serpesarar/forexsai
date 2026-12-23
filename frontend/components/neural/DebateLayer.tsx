"use client";

/**
 * DebateLayer — Tartışma Konseyi'nin (bias_debate_engine) son CIO kararı.
 * Yalnız güncel ve kayda geçmiş bir karar varsa çizilir; ajan replikleri
 * API'den gelmediği için gösterilmez.
 */

import { motion } from "framer-motion";
import { Scale } from "lucide-react";
import { useNeuralLocale, type LFn } from "./i18n";
import type { LiveDebate } from "@/lib/api/neural";

const REASON_PREVIEW_CHARS = 260;

/** Localize a raw CIO bias string coming from bias_test (up/down/neutral/bullish/bearish/choppy). */
export function biasWord(bias: string, L: LFn): { word: string; cls: string } {
  const b = bias.toLowerCase();
  if (b.includes("up") || b.includes("bull") || b.includes("long"))
    return { word: L("YUKARI", "UP"), cls: "text-up" };
  if (b.includes("down") || b.includes("bear") || b.includes("short"))
    return { word: L("AŞAĞI", "DOWN"), cls: "text-down" };
  if (b.includes("chop") || b.includes("wait"))
    return { word: L("KARIŞIK", "CHOPPY"), cls: "text-warn" };
  return { word: L("NÖTR", "NEUTRAL"), cls: "text-ink-2" };
}

export default function DebateLayer({ onOpen, live }: { onOpen: () => void; live: LiveDebate }) {
  const { L } = useNeuralLocale();
  const bias = biasWord(live.bias, L);
  const reason = live.reason.length > REASON_PREVIEW_CHARS ? `${live.reason.slice(0, REASON_PREVIEW_CHARS)}…` : live.reason;

  return (
    <motion.button
      type="button"
      onClick={onOpen}
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-40px" }}
      className="block w-full rounded-2xl border border-white/[0.08] bg-panel px-5 py-5 text-left transition-colors hover:bg-raised"
    >
      <span className="flex flex-wrap items-center gap-3">
        <Scale size={16} className="text-ink-3" aria-hidden />
        <span className="text-sm text-ink-2">{L("Tartışma Konseyi", "Debate Council")}</span>
        <span className={`font-mono text-sm font-bold ${bias.cls}`}>{bias.word} · %{live.conf}</span>
        <span className="ml-auto font-mono text-[11px] text-ink-3">{live.date} · {live.label}</span>
      </span>
      {reason && <span className="mt-3 block text-[13px] leading-relaxed text-ink-2">{reason}</span>}
    </motion.button>
  );
}

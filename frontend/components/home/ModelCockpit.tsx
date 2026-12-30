"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronRight, PanelRightClose, PanelRightOpen } from "lucide-react";
import ModelDetailModal, { type DetailKey } from "@/components/neural/ModelDetailModal";
import { opinionSentence } from "@/components/neural/Opinions";
import { useNeuralLocale } from "@/components/neural/i18n";
import { buildVotes } from "@/components/neural/liveView";
import { DIR_TONE, DirIcon, dirWord, type Dir, type ModelVote } from "@/components/neural/panels";
import { hexagon, hexSlice } from "@/components/ui/hexagon";
import { useNeuralLive } from "@/lib/api/neural";
import { useGrayRhino } from "@/lib/market/grayRhino";
import { wholePercent } from "@/lib/market/format";
import { marketName } from "@/lib/market/names";

const REFRESH_MS = 90_000;
const FILL: Record<Dir, string> = { BUY: "fill-up", SELL: "fill-down", HOLD: "fill-purple-400" };
const BAR: Record<Dir, string> = { BUY: "bg-up", SELL: "bg-down", HOLD: "bg-purple-400" };
const GLOW: Record<Dir, string> = { BUY: "var(--fx-up)", SELL: "var(--fx-down)", HOLD: "192 132 252" };
const CENTER = [110, 110] as const;
const R = 78;

/** Her dilim bir model. Yanıt vermeyen modelin dilimi boş kalır, oy uydurulmaz. */
function VoteHexagon({ votes, verdict, loading, hovered }: { votes: ModelVote[]; verdict: { dir: Dir; confidence: number } | null; loading: boolean; hovered: string | null }) {
  const { L } = useNeuralLocale();
  return (
    <div className="relative mx-auto h-[176px] w-[176px]">
      <svg viewBox="0 0 220 220" className="h-full w-full" aria-hidden>
        <defs>
          <radialGradient id="cockpit-glow">
            <stop offset="35%" stopColor={`rgb(${GLOW[verdict?.dir ?? "HOLD"]})`} stopOpacity={0.4} />
            <stop offset="100%" stopColor={`rgb(${GLOW[verdict?.dir ?? "HOLD"]})`} stopOpacity={0} />
          </radialGradient>
        </defs>
        <circle cx={110} cy={110} r={110} fill="url(#cockpit-glow)" />
        <g className="origin-center animate-[spin_60s_linear_infinite] motion-reduce:animate-none">
          <path d={hexagon(CENTER, R * 1.22)} strokeDasharray="2 8" strokeWidth={2} className="fill-none stroke-brand/45" />
        </g>
        {votes.map((v, i) => (
          <path
            key={v.id}
            d={hexSlice(CENTER, hovered === v.id ? R * 1.1 : R, i)}
            strokeWidth={3}
            className={`stroke-panel transition-[fill,opacity] duration-500 ${v.missing ? "fill-overlay" : FILL[v.dir]} ${loading && v.missing ? "animate-pulse" : ""} ${hovered && hovered !== v.id ? "opacity-40" : ""}`}
          />
        ))}
        <path d={hexagon(CENTER, R * 0.68)} className="fill-panel" />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        {verdict ? (
          <>
            <span className={`font-display text-[18px] font-bold leading-none ${DIR_TONE[verdict.dir]}`}>{dirWord(verdict.dir, L)}</span>
            {verdict.confidence > 0 && <span className="mt-1.5 text-[15px] font-semibold tabular-nums text-ink-2">{wholePercent(verdict.confidence)}</span>}
          </>
        ) : (
          <span className="text-[15px] text-ink-2">{loading ? "···" : L("Yok", "None")}</span>
        )}
      </div>
    </div>
  );
}

/** Grafiğin sağındaki panel: altı modelin o anki gerçek oyları. Satıra basınca modelin gerekçesi açılır. */
export function ModelCockpit({ symbol, slug, open, onOpenChange }: { symbol: string; slug: string; open: boolean; onOpenChange: (open: boolean) => void }) {
  const { L, locale } = useNeuralLocale();
  const live = useNeuralLive(symbol, REFRESH_MS, true);
  const votes = buildVotes(live, L);
  const verdict = live.core ? { dir: live.core.dir as Dir, confidence: live.core.conf } : null;
  const [hovered, setHovered] = useState<string | null>(null);
  const [detail, setDetail] = useState<DetailKey | null>(null);
  const name = marketName(symbol, locale === "tr");

  if (!open) {
    const label = L("Modellerin görüşünü aç", "Show model opinions");
    return (
      <button type="button" onClick={() => onOpenChange(true)} aria-label={label} title={label} className="flex w-12 shrink-0 flex-col items-center gap-3 rounded-3xl border border-line/[0.1] bg-panel py-4 text-ink-2 hover:border-line/30 hover:text-ink">
        <PanelRightOpen size={20} aria-hidden />
        {votes.map((v) => <span key={v.id} className={`h-3 w-3 rotate-45 ${v.missing ? "bg-overlay" : BAR[v.dir]}`} />)}
      </button>
    );
  }

  const hide = L("Paneli gizle", "Hide panel");
  return (
    <aside aria-label={L("Modellerin görüşü", "Model opinions")} className="flex w-[300px] shrink-0 flex-col overflow-hidden rounded-3xl border border-line/[0.1] bg-panel 2xl:w-[328px]">
      <div className="flex items-start gap-2 pl-5 pr-2 pt-4">
        <div className="min-w-0 flex-1" aria-live="polite">
          <h2 className="text-[14px] text-ink-2">{L(`${name} için altı model`, `Six models on ${name}`)}</h2>
          <p className="mt-0.5 font-display text-[19px] font-bold leading-snug">{opinionSentence(votes, live.loading, L)}</p>
        </div>
        <button type="button" onClick={() => onOpenChange(false)} aria-label={hide} title={hide} className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-ink-3 hover:bg-raised hover:text-ink">
          <PanelRightClose size={18} aria-hidden />
        </button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto [scrollbar-width:thin]">
        <VoteHexagon votes={votes} verdict={verdict} loading={live.loading} hovered={hovered} />
        <ul className="px-2">
          {votes.map((v) => (
            <li key={v.id}>
              <button
                type="button"
                disabled={v.missing}
                onClick={() => setDetail(v.id as DetailKey)}
                onMouseEnter={() => setHovered(v.id)}
                onMouseLeave={() => setHovered(null)}
                onFocus={() => setHovered(v.id)}
                onBlur={() => setHovered(null)}
                className="flex min-h-[42px] w-full items-center gap-2.5 rounded-xl px-3 text-left hover:bg-raised disabled:opacity-60"
              >
                {v.missing ? <span className="w-[18px] text-center text-ink-3" aria-hidden>·</span> : <DirIcon dir={v.dir} />}
                <span className="min-w-0 flex-1 truncate text-[15px] font-medium">{v.label}</span>
                <span className="sr-only">{v.missing ? v.note : dirWord(v.dir, L)}</span>
                {!v.missing && v.conf > 0 && (
                  <>
                    <span className="h-1.5 w-8 overflow-hidden rounded-full bg-overlay" aria-hidden>
                      <span className={`block h-full rounded-full ${BAR[v.dir]}`} style={{ width: `${Math.min(100, v.conf)}%` }} />
                    </span>
                    <span className="w-9 text-right text-[14px] tabular-nums text-ink-2">{wholePercent(v.conf)}</span>
                  </>
                )}
              </button>
            </li>
          ))}
        </ul>
      </div>
      <Link href={`/neural/${slug}`} className="m-2 flex min-h-[46px] items-center rounded-2xl bg-raised px-4 text-[15px] font-semibold hover:bg-overlay">
        <span className="flex-1">{L("Nedenlerini gör", "See the reasons")}</span>
        <ChevronRight size={18} className="text-brand" aria-hidden />
      </Link>
      <ModelDetailModal open={detail} onClose={() => setDetail(null)} votes={votes} details={live.details} debate={live.debate} />
    </aside>
  );
}

/** Telefonda grafiğin üstündeki tek satır: altı modelin özeti, basınca görüş sayfası açılır. Önemli veri yaklaşıyorsa altına yazar. */
export function ModelStrip({ symbol, slug }: { symbol: string; slug: string }) {
  const { L, locale } = useNeuralLocale();
  const live = useNeuralLive(symbol, REFRESH_MS, true);
  const votes = buildVotes(live, L);
  const rhino = useGrayRhino(locale === "tr");
  return (
    <Link href={`/neural/${slug}`} className="flex min-h-[48px] shrink-0 items-center gap-3 [@media(max-height:480px)]:hidden lg:mx-6 lg:mb-3 lg:rounded-2xl lg:border border-b border-line/[0.1] bg-gradient-to-r from-brand/[0.14] to-panel px-4 text-[15px] font-semibold">
      <svg viewBox="0 0 32 32" className="h-8 w-8 shrink-0" aria-hidden>
        {votes.map((v, i) => <path key={v.id} d={hexSlice([16, 16], 15, i)} strokeWidth={1.5} className={`stroke-panel ${v.missing ? "fill-overlay" : FILL[v.dir]}`} />)}
      </svg>
      <span className="min-w-0 flex-1 py-1.5 leading-5">
        <span className="block truncate">{opinionSentence(votes, live.loading, L)}</span>
        {rhino && <span className="block truncate text-[14px] font-medium text-warn">{rhino.left}: <span lang="en">{rhino.title}</span></span>}
      </span>
      <ChevronRight size={18} className="shrink-0 text-brand" aria-hidden />
    </Link>
  );
}

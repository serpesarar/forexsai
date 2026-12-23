"use client";

/**
 * ModelDetailModal — bir oy kartına tıklanınca o motorun GERÇEK son çıktısı:
 * ML olasılık ve gerekçeleri, EMEL kontrolleri, PULSE skor kırılımı, SMC
 * bölgeleri, konseyin CIO kararı. Motor yanıt vermediyse öyle yazılır.
 */

import { ReactNode, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X } from "lucide-react";
import { biasWord } from "./DebateLayer";
import { fmtPrice, trendArrow } from "./liveView";
import { NoData, type ModelVote } from "./panels";
import { useNeuralLocale, type LFn } from "./i18n";
import { useOverlayFeedback } from "@/lib/feedback";
import { DURATION, SPRING } from "@/lib/feedback/tokens";
import type { LiveBreak, LiveDebate, LiveDetails, LiveZone } from "@/lib/api/neural";

export type DetailKey = "ml" | "emel" | "pulse1" | "pulse2" | "pulse3" | "smc" | "debate";

const MAX_REASONS = 12;

function Bar({ label, value, color }: { label: string; value: number; color: string }) {
  const pct = Math.min(100, Math.max(0, value));
  return (
    <div>
      <div className="mb-1 flex justify-between text-[13px]">
        <span className="text-ink-2">{label}</span>
        <span className="font-mono text-ink">{value.toFixed(0)}</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.05]">
        <motion.div className="h-full rounded-full" style={{ background: color }} initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.5 }} />
      </div>
    </div>
  );
}

function Notes({ items }: { items: string[] }) {
  const { L } = useNeuralLocale();
  if (!items.length) return null;
  return (
    <div className="mt-6">
      <h3 className="mb-2 text-[13px] text-ink-3">{L("Motorun notları", "Engine notes")}</h3>
      <ul className="space-y-1.5 text-[13px] leading-relaxed text-ink-2">
        {items.slice(0, MAX_REASONS).map((n) => <li key={n}>{n}</li>)}
      </ul>
    </div>
  );
}

function MlDetail({ d }: { d: NonNullable<LiveDetails["ml"]> }) {
  const { L } = useNeuralLocale();
  const names = { technical: L("Teknik skor", "Technical score"), momentum: L("Momentum skoru", "Momentum score"), trend: L("Trend skoru", "Trend score") };
  return (
    <div>
      <div className="space-y-3.5">
        <Bar label={L("Yükseliş olasılığı (%)", "Up probability (%)")} value={d.probUp} color="rgb(var(--fx-up))" />
        <Bar label={L("Düşüş olasılığı (%)", "Down probability (%)")} value={d.probDown} color="rgb(var(--fx-down))" />
        {d.scores.map((s) => <Bar key={s.key} label={names[s.key]} value={s.value} color="#6EA0FF" />)}
      </div>
      {d.levels.length > 0 && (
        <dl className="mt-6 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {d.levels.slice(0, 6).map((l) => (
            <div key={`${l.type}-${l.price}`} className="rounded-lg border border-white/[0.08] bg-raised px-3 py-2">
              <dt className="text-[11px] text-ink-3">{l.type}</dt>
              <dd className="font-mono text-sm text-ink">{fmtPrice(l.price)}</dd>
            </div>
          ))}
        </dl>
      )}
      <Notes items={d.reasons} />
    </div>
  );
}

const CHECK_STYLE = {
  pass: { mark: "✓", cls: "text-up" },
  warning: { mark: "–", cls: "text-warn" },
  fail: { mark: "✗", cls: "text-down" },
} as const;

function EmelDetail({ d }: { d: NonNullable<LiveDetails["emel"]> }) {
  return (
    <ul className="divide-y divide-white/[0.06]">
      {d.checks.map((c) => {
        const s = CHECK_STYLE[c.status] ?? CHECK_STYLE.warning;
        return (
          <li key={c.id} className="flex gap-3 py-3">
            <span className={`w-4 shrink-0 text-center font-bold ${s.cls}`}>{s.mark}</span>
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="text-[13px] text-ink">{c.name}</span>
                <span className={`font-mono text-[11px] ${s.cls}`}>{c.label}</span>
              </span>
              {c.details && <span className="mt-0.5 block text-[12px] leading-relaxed text-ink-3">{c.details}</span>}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function partName(key: string, L: LFn): string {
  const names: Record<string, string> = {
    candle_10: L("Son 10 mum", "Last 10 candles"), ema_stack: L("EMA dizilimi", "EMA stack"), ema: "EMA", rsi: "RSI", macd: "MACD",
    volume: L("Hacim", "Volume"), h4_alignment: L("4 saatlik uyum", "4H alignment"), pattern: L("Formasyon", "Pattern"), ml: "ML",
  };
  return names[key] ?? key.replace(/_/g, " ");
}

function PulseDetail({ d, color }: { d: NonNullable<LiveDetails["pulse1"]>; color: string }) {
  const { L } = useNeuralLocale();
  return (
    <div>
      <Bar label={L("Toplam skor (100 üzerinden)", "Total score (out of 100)")} value={d.score} color={color} />
      <dl className="mt-5 grid grid-cols-2 gap-2 sm:grid-cols-3">
        {d.parts.map((p) => (
          <div key={p.key} className="rounded-lg border border-white/[0.08] bg-raised px-3 py-2">
            <dt className="text-[11px] text-ink-3">{partName(p.key, L)}</dt>
            <dd className="font-mono text-sm text-ink">{p.pts} {L("puan", "pts")}</dd>
          </div>
        ))}
      </dl>
      <Notes items={d.notes} />
    </div>
  );
}

function Pulse3Detail({ d }: { d: NonNullable<LiveDetails["pulse3"]> }) {
  const { L } = useNeuralLocale();
  return (
    <div>
      <div className="grid grid-cols-3 gap-3">
        {d.timeframes.map((t) => {
          const arrow = trendArrow(t.trend);
          return (
            <div key={t.tf} className="rounded-xl border border-white/[0.08] bg-raised p-4 text-center">
              <div className="font-mono text-[11px] text-ink-3">{t.tf}</div>
              <div className={`text-2xl font-bold ${arrow === "▲" ? "text-up" : arrow === "▼" ? "text-down" : "text-ink-3"}`}>{arrow}</div>
              <div className="mt-1 font-mono text-[11px] text-ink-2">{t.score}/{t.max} {L("puan", "pts")}</div>
            </div>
          );
        })}
      </div>
      <Notes items={d.notes} />
    </div>
  );
}

function ZoneList({ title, zones, empty }: { title: string; zones: LiveZone[]; empty: string }) {
  return (
    <div>
      <h3 className="mb-2 text-[13px] text-ink-3">{title}</h3>
      {zones.length === 0 ? <p className="text-[13px] text-ink-3">{empty}</p> : (
        <ul className="space-y-1.5 font-mono text-[13px]">
          {zones.map((z) => (
            <li key={`${z.low}-${z.high}`} className={z.kind === "bullish" ? "text-up" : "text-down"}>
              {z.kind === "bullish" ? "▲" : "▼"} {fmtPrice(z.low)} – {fmtPrice(z.high)}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const breakZones = (b: LiveBreak[]): LiveZone[] => b.map((x) => ({ kind: x.kind, low: x.price, high: x.price }));

function BreakList({ title, items, empty }: { title: string; items: LiveBreak[]; empty: string }) {
  return (
    <div>
      <h3 className="mb-2 text-[13px] text-ink-3">{title}</h3>
      {items.length === 0 ? <p className="text-[13px] text-ink-3">{empty}</p> : (
        <ul className="space-y-1.5 font-mono text-[13px]">
          {breakZones(items).map((z, i) => (
            <li key={`${z.low}-${i}`} className={z.kind === "bullish" ? "text-up" : "text-down"}>{z.kind === "bullish" ? "▲" : "▼"} {fmtPrice(z.low)}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function SmcDetail({ d }: { d: NonNullable<LiveDetails["smc"]> }) {
  const { L } = useNeuralLocale();
  const none = L("Şu an yok.", "None right now.");
  return (
    <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
      <ZoneList title={L("Emir blokları (5 dk)", "Order blocks (5m)")} zones={d.orderBlocks} empty={none} />
      <ZoneList title={L("Dolmamış FVG boşlukları", "Unfilled FVGs")} zones={d.fvgs} empty={none} />
      <BreakList title={L("Son yapı kırılımları (BOS)", "Latest breaks of structure (BOS)")} items={d.bos} empty={none} />
      <BreakList title={L("Son karakter değişimleri (CHoCH)", "Latest changes of character (CHoCH)")} items={d.choch} empty={none} />
    </div>
  );
}

function body(open: DetailKey, details: LiveDetails | undefined, debate: LiveDebate | undefined): ReactNode {
  switch (open) {
    case "ml": return details?.ml && <MlDetail d={details.ml} />;
    case "emel": return details?.emel && <EmelDetail d={details.emel} />;
    case "pulse1": return details?.pulse1 && <PulseDetail d={details.pulse1} color="#fb923c" />;
    case "pulse2": return details?.pulse2 && <PulseDetail d={details.pulse2} color="#f97316" />;
    case "pulse3": return details?.pulse3 && <Pulse3Detail d={details.pulse3} />;
    case "smc": return details?.smc && <SmcDetail d={details.smc} />;
    case "debate": return debate && <p className="text-sm leading-relaxed text-ink-2">{debate.reason}</p>;
  }
}

const TITLES: Record<DetailKey, [string, string]> = {
  ml: ["ML · LightGBM", "ML · LightGBM"],
  emel: ["EMEL · kontrol listesi", "EMEL · checklist"],
  pulse1: ["PULSE 1 · scalp motoru", "PULSE 1 · scalp engine"],
  pulse2: ["PULSE 2 · ML + teknik", "PULSE 2 · ML + technical"],
  pulse3: ["PULSE 3 · çoklu zaman dilimi", "PULSE 3 · multi-timeframe"],
  smc: ["SMC / ICT · yapı", "SMC / ICT · structure"],
  debate: ["Tartışma Konseyi · CIO kararı", "Debate Council · CIO verdict"],
};

function badge(open: DetailKey, votes: ModelVote[], debate: LiveDebate | undefined, L: LFn): { text: string; cls: string } {
  if (open === "debate") {
    if (!debate) return { text: "—", cls: "text-ink-3" };
    const b = biasWord(debate.bias, L);
    return { text: `${b.word} %${debate.conf}`, cls: b.cls };
  }
  const v = votes.find((x) => x.id === open);
  if (!v || v.missing) return { text: "—", cls: "text-ink-3" };
  if (v.dir === "HOLD") return { text: "HOLD", cls: "text-ink-2" };
  return { text: `${v.dir} %${v.conf}`, cls: v.dir === "BUY" ? "text-up" : "text-down" };
}

export default function ModelDetailModal({ open, onClose, votes, details, debate }: {
  open: DetailKey | null;
  onClose: () => void;
  votes: ModelVote[];
  details?: LiveDetails;
  debate?: LiveDebate;
}) {
  const { L } = useNeuralLocale();
  useOverlayFeedback(open !== null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const title = open ? L(...TITLES[open]) : "";
  const tag = open ? badge(open, votes, debate, L) : null;

  return (
    <AnimatePresence>
      {open && tag && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: DURATION.quick }}
          className="fixed inset-0 z-[90] flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
          onClick={onClose}
          role="dialog"
          aria-modal="true"
          aria-label={title}
        >
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10, scale: 0.98, transition: { duration: DURATION.quick } }}
            transition={SPRING.snappy}
            onClick={(e) => e.stopPropagation()}
            className="relative max-h-[86vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-white/[0.08] bg-panel shadow-elev-3"
          >
            <div className="sticky top-0 z-10 flex items-center gap-3 border-b border-white/[0.08] bg-panel px-5 py-4">
              <h2 className="flex-1 text-sm font-bold text-ink">{title}</h2>
              <span className={`font-mono text-[13px] font-bold ${tag.cls}`}>{tag.text}</span>
              <button onClick={onClose} aria-label={L("Kapat", "Close")} className="flex items-center justify-center rounded-lg p-2 text-ink-3 transition-colors hover:bg-raised hover:text-ink">
                <X size={16} />
              </button>
            </div>
            <div className="p-5 md:p-6">
              {body(open, details, debate) || <NoData>{L("Bu motor şu an ayrıntı göndermiyor.", "This engine isn't sending details right now.")}</NoData>}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

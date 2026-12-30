"use client";

/**
 * ModelDetailModal — bir oy kartına tıklanınca o motorun GERÇEK son çıktısı:
 * ML olasılık ve gerekçeleri, EMEL kontrolleri, PULSE skor kırılımı, SMC
 * bölgeleri, konseyin CIO kararı. Motor yanıt vermediyse öyle yazılır.
 */

import { ReactNode, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X } from "lucide-react";
import { biasWord } from "./DebateLayer";
import { fmtPrice, trendArrow } from "./liveView";
import { wholePercent } from "@/lib/market/format";
import { timeframeLabel } from "@/lib/market/names";
import { checkName, plainReason, splitReasons } from "@/lib/market/plainReason";
import { DIR_TONE, dirWord, NoData, type ModelVote } from "./panels";
import { useNeuralLocale, type LFn } from "./i18n";
import { useDialogFocus } from "@/components/ui/useDialogFocus";
import { useOverlayFeedback } from "@/lib/feedback";
import { DURATION, SPRING } from "@/lib/feedback/tokens";
import type { LiveBreak, LiveDebate, LiveDetails, LiveZone } from "@/lib/api/neural";

export type DetailKey = "ml" | "emel" | "pulse1" | "pulse2" | "pulse3" | "smc" | "debate";

const MAX_REASONS = 12;

function Bar({ label, value, color }: { label: string; value: number; color: string }) {
  const pct = Math.min(100, Math.max(0, value));
  return (
    <div>
      <div className="mb-1 flex justify-between text-[15px]">
        <span className="text-ink-2">{label}</span>
        <span className="text-ink">{value.toFixed(0)}</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-well">
        <motion.div className="h-full rounded-full" style={{ background: color }} initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.5 }} />
      </div>
    </div>
  );
}

function RawNotes({ items }: { items: string[] }) {
  const { L } = useNeuralLocale();
  if (!items.length) return null;
  return (
    <details className="mt-5 text-[15px] text-ink-2">
      <summary className="flex min-h-[44px] cursor-pointer items-center font-medium text-ink underline underline-offset-4">{L("Modelin ham notları", "The model's raw notes")}</summary>
      <ul className="space-y-1.5 pt-1 leading-relaxed">
        {items.slice(0, MAX_REASONS).map((n, i) => <li key={`${i}-${n}`} className="break-words">{n}</li>)}
      </ul>
    </details>
  );
}

function Notes({ items, lead = false }: { items: string[]; lead?: boolean }) {
  const { L, locale } = useNeuralLocale();
  const { plain, raw } = splitReasons(items, locale === "tr");
  return (
    <div className={lead ? "mb-6" : "mt-6"}>
      {plain.length > 0 && (
        <>
          <h3 className="mb-2 !text-[17px] font-semibold">{L("Neden böyle düşünüyor?", "Why does it think so?")}</h3>
          <ul className="list-disc space-y-1.5 pl-5 text-[16px] leading-relaxed marker:text-ink-3">
            {plain.map((n) => <li key={n}>{n}</li>)}
          </ul>
        </>
      )}
      <RawNotes items={raw} />
    </div>
  );
}

/** Backend seviye adları; tanınmayan ad olduğu gibi kalır. */
function levelName(type: string, L: LFn): string {
  const names: Record<string, string> = {
    EMA20: L("20 mumluk ortalama", "20-candle average"), EMA50: L("50 mumluk ortalama", "50-candle average"), EMA200: L("200 mumluk ortalama", "200-candle average"),
    "Boll Upper": L("Olağan aralığın üstü", "Top of usual range"), "Boll Lower": L("Olağan aralığın altı", "Bottom of usual range"),
  };
  return names[type] ?? type;
}

function MlDetail({ d }: { d: NonNullable<LiveDetails["ml"]> }) {
  const { L } = useNeuralLocale();
  const names = { technical: L("Grafik göstergeleri", "Chart readings"), momentum: L("Hız", "Momentum"), trend: L("Yönün gücü", "Trend strength") };
  return (
    <div>
      <Notes items={d.reasons} lead />
      <div className="space-y-3.5">
        <Bar label={L("Yükseliş olasılığı (%)", "Up probability (%)")} value={d.probUp} color="rgb(var(--fx-up))" />
        <Bar label={L("Düşüş olasılığı (%)", "Down probability (%)")} value={d.probDown} color="rgb(var(--fx-down))" />
        {d.scores.map((s) => <Bar key={s.key} label={names[s.key]} value={s.value} color="rgb(var(--fx-info))" />)}
      </div>
      {d.levels.length > 0 && (
        <dl className="mt-6 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {d.levels.slice(0, 6).map((l) => (
            <div key={`${l.type}-${l.price}`} className="rounded-2xl bg-raised px-3 py-2">
              <dt className="text-[15px] text-ink-2">{levelName(l.type, L)}</dt>
              <dd className="text-sm text-ink">{fmtPrice(l.price)}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

const CHECK_STYLE = {
  pass: { mark: "✓", cls: "text-up" },
  warning: { mark: "–", cls: "text-warn" },
  fail: { mark: "✗", cls: "text-down" },
} as const;

function EmelDetail({ d }: { d: NonNullable<LiveDetails["emel"]> }) {
  const { L, locale } = useNeuralLocale();
  const tr = locale === "tr";
  const words = { pass: L("Olumlu", "Good"), warning: L("Nötr", "Neutral"), fail: L("Olumsuz", "Not good") };
  const raw = d.checks.filter((c) => c.details && !plainReason(c.details, tr)).map((c) => `${checkName(c.name, tr)}: ${c.details}`);
  return (
    <>
    <ul className="divide-y divide-white/[0.06]">
      {d.checks.map((c) => {
        const sentence = c.details ? plainReason(c.details, tr) : null;
        const s = CHECK_STYLE[c.status] ?? CHECK_STYLE.warning;
        return (
          <li key={c.id} className="flex gap-3 py-3">
            <span className={`w-4 shrink-0 text-center font-bold ${s.cls}`} aria-hidden>{s.mark}</span>
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="text-[15px] text-ink">{checkName(c.name, tr)}</span>
                <span className={`text-[15px] ${s.cls}`}>{words[c.status] ?? words.warning}</span>
              </span>
              <span className="mt-0.5 block text-[15px] leading-relaxed text-ink-2">{sentence ?? c.label.toLocaleLowerCase(locale)}</span>
            </span>
          </li>
        );
      })}
    </ul>
    <RawNotes items={raw} />
    </>
  );
}

function partName(key: string, L: LFn): string {
  const names: Record<string, string> = {
    candle_10: L("Son 10 mum", "Last 10 candles"), ema_stack: L("Ortalamalar", "Averages"), ema: L("Ortalamalar", "Averages"), rsi: L("Aşırılık (RSI)", "Extremes (RSI)"), macd: L("Hız (MACD)", "Momentum (MACD)"),
    volume: L("Hacim", "Volume"), h4_alignment: L("4 saatlik uyum", "4H alignment"), pattern: L("Formasyon", "Pattern"), ml: L("Öğrenen model", "Learner"),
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
          <div key={p.key} className="rounded-2xl bg-raised px-3 py-2">
            <dt className="text-[15px] text-ink-2">{partName(p.key, L)}</dt>
            <dd className="text-sm text-ink">{p.pts} {L("puan", "pts")}</dd>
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
            <div key={t.tf} className="rounded-2xl bg-raised p-4 text-center">
              <div className="text-[15px] text-ink-2">{L(timeframeLabel(t.tf, true), t.tf)}</div>
              <div className={`text-2xl font-bold ${arrow === "▲" ? "text-up" : arrow === "▼" ? "text-down" : "text-ink-2"}`}>{arrow}</div>
              <div className="mt-1 text-[15px] text-ink-2">{t.score}/{t.max} {L("puan", "pts")}</div>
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
      <h3 className="mb-2 text-[15px] text-ink-2">{title}</h3>
      {zones.length === 0 ? <p className="text-[15px] text-ink-2">{empty}</p> : (
        <ul className="space-y-1.5 text-[15px]">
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
      <h3 className="mb-2 text-[15px] text-ink-2">{title}</h3>
      {items.length === 0 ? <p className="text-[15px] text-ink-2">{empty}</p> : (
        <ul className="space-y-1.5 text-[15px]">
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
      <ZoneList title={L("Alıcı ve satıcı bölgeleri", "Buyer and seller zones")} zones={d.orderBlocks} empty={none} />
      <ZoneList title={L("Henüz dolmamış boşluklar", "Gaps not filled yet")} zones={d.fvgs} empty={none} />
      <BreakList title={L("Yönü sürdüren kırılımlar", "Breaks that kept the direction")} items={d.bos} empty={none} />
      <BreakList title={L("Yönü çeviren kırılımlar", "Breaks that turned the direction")} items={d.choch} empty={none} />
    </div>
  );
}

function body(open: DetailKey, details: LiveDetails | undefined, debate: LiveDebate | undefined): ReactNode {
  switch (open) {
    case "ml": return details?.ml && <MlDetail d={details.ml} />;
    case "emel": return details?.emel && <EmelDetail d={details.emel} />;
    case "pulse1": return details?.pulse1 && <PulseDetail d={details.pulse1} color="rgb(var(--fx-info))" />;
    case "pulse2": return details?.pulse2 && <PulseDetail d={details.pulse2} color="rgb(var(--fx-info))" />;
    case "pulse3": return details?.pulse3 && <Pulse3Detail d={details.pulse3} />;
    case "smc": return details?.smc && <SmcDetail d={details.smc} />;
    case "debate": return debate && <p className="text-sm leading-relaxed text-ink-2">{debate.reason}</p>;
  }
}

const TITLES: Record<DetailKey, [string, string]> = {
  ml: ["Geçmişten öğrenen model", "Pattern learner"],
  emel: ["Kontrol listesi (EMEL)", "Checklist (EMEL)"],
  pulse1: ["Kısa vade (PULSE 1)", "Short term (PULSE 1)"],
  pulse2: ["Kısa vade ve öğrenen model (PULSE 2)", "Short term plus learner (PULSE 2)"],
  pulse3: ["Üç zaman dilimi (PULSE 3)", "Three timeframes (PULSE 3)"],
  smc: ["Büyük oyuncuların izi (SMC)", "Large-player footprints (SMC)"],
  debate: ["Modellerin tartışması", "The models' debate"],
};

function badge(open: DetailKey, votes: ModelVote[], debate: LiveDebate | undefined, L: LFn): { text: string; cls: string } {
  if (open === "debate") {
    if (!debate) return { text: "—", cls: "text-ink-2" };
    const b = biasWord(debate.bias, L);
    return { text: `${b.word} ${wholePercent(debate.conf)}`, cls: b.cls };
  }
  const v = votes.find((x) => x.id === open);
  if (!v || v.missing) return { text: "—", cls: "text-ink-2" };
  return { text: `${dirWord(v.dir, L)}${v.dir === "HOLD" ? "" : ` ${wholePercent(v.conf)}`}`, cls: DIR_TONE[v.dir] };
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
  const panel = useRef<HTMLDivElement>(null);
  useDialogFocus(open !== null, panel);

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
          className="fixed inset-0 z-[90] flex items-center justify-center bg-[#020307]/75 p-4"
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
            ref={panel}
            tabIndex={-1}
            onClick={(e) => e.stopPropagation()}
            className="relative outline-none max-h-[86vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-panel shadow-elev-3"
          >
            <div className="sticky top-0 z-10 flex items-center gap-3 border-b border-white/[0.08] bg-panel px-5 py-4">
              <h2 className="flex-1 font-display !text-xl font-bold">{title}</h2>
              <span className={`text-[15px] font-bold ${tag.cls}`}>{tag.text}</span>
              <button onClick={onClose} aria-label={L("Kapat", "Close")} className="flex h-11 w-11 items-center justify-center rounded-full text-ink-2 transition-colors hover:bg-raised hover:text-ink">
                <X size={20} aria-hidden />
              </button>
            </div>
            <div className="p-5 md:p-6">
              {body(open, details, debate) || <NoData>{L("Bu model şu an ayrıntı göndermiyor.", "This model isn't sending details right now.")}</NoData>}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

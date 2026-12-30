"use client";

/**
 * Hata Analizi Çalıştırıcı — araçları tek tıkla koşturur, canlı çıktı gösterir,
 * "Öğret" ile çıktıyı derse damıtıp motorlara enjekte eder.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  BrainCog,
  CheckCircle2,
  ChevronDown,
  Loader2,
  Play,
  Search,
  Sparkles,
  Terminal,
  X,
  XCircle,
} from "lucide-react";

import {
  type Analysis,
  type RunMeta,
  useAnalyses,
  useLearnFromRun,
  useRunDetail,
  useRuns,
  useStartRun,
} from "@/lib/api/evolution";
import { onOpenRun } from "./events";
import { Sheet } from "@/components/ui/Sheet";
import { toast } from "./toast";
import { Badge, EmptyState, GlassCard, PulseDot, Section, Skeleton, catLabel, cx, stagger, timeAgo } from "./ui";

const LEARN_TARGET_LABELS: Record<string, string> = {
  bias_debate: "Modellerin tartışması",
  claude_decider: "Claude",
  panel: "Yalnız bu sayfa",
};

const CATEGORY_ORDER = [
  "error_analysis",
  "performance",
  "pattern_mining",
  "calibration",
  "backtest",
  "data_repair",
  "other",
];

const CAT_ACCENT: Record<string, string> = {
  error_analysis: "#F87171",
  performance: "#7DAAFF",
  pattern_mining: "#7DAAFF",
  calibration: "#FBBF24",
  backtest: "#7DAAFF",
  data_repair: "#F2A277",
  other: "#B8C2D4",
};

function StatusBadge({ status }: { status: RunMeta["status"] }) {
  if (status === "running")
    return (
      <span className="flex items-center gap-1.5 text-[15px] font-medium text-up">
        <PulseDot /> çalışıyor
      </span>
    );
  if (status === "done")
    return (
      <span className="flex items-center gap-1 text-[15px] font-medium text-up">
        <CheckCircle2 size={12} /> bitti
      </span>
    );
  if (status === "timeout")
    return (
      <span className="flex items-center gap-1 text-[15px] font-medium text-warn">
        <XCircle size={12} /> zaman aşımı
      </span>
    );
  if (status === "interrupted")
    return (
      <span className="flex items-center gap-1 text-[15px] font-medium text-ink-2">
        <XCircle size={12} /> yarıda kesildi
      </span>
    );
  return (
    <span className="flex items-center gap-1 text-[15px] font-medium text-down">
      <XCircle size={12} /> hata
    </span>
  );
}

function AnalysisCard({
  analysis,
  accent,
  activeRun,
  onOpen,
  index,
}: {
  analysis: Analysis;
  accent: string;
  activeRun: RunMeta | undefined;
  onOpen: (runId: string) => void;
  index: number;
}) {
  const startRun = useStartRun();
  const isRemote = analysis.runnable_here === false; // MT5 kutusunda, Evrim Ajanı üzerinden koşar
  const running = activeRun?.status === "running";

  return (
    <motion.div
      {...stagger(index)}
      whileHover={{ y: -3 }}
      className={cx(
        "group relative flex flex-col overflow-hidden rounded-2xl border p-4 transition-colors",
        running ? "border-up/30 bg-up/[0.04]" : "border-line/10 bg-raised hover:border-line/10"
      )}
    >
      {/* üst renk şeridi */}
      <span className="absolute inset-x-0 top-0 h-[2px]" style={{ background: `linear-gradient(90deg, ${accent}, transparent)` }} />

      <div className="mb-1.5 flex items-start justify-between gap-2">
        <h4 className="text-[15px] font-semibold leading-snug text-ink">{analysis.name}</h4>
        {running ? (
          <button onClick={() => activeRun && onOpen(activeRun.run_id)} className="shrink-0 rounded-xl bg-up/15 p-2 text-up" title="Çıktıyı izle">
            <Loader2 size={15} className="animate-spin" />
          </button>
        ) : (
          <motion.button
            whileTap={{ scale: 0.9 }}
            onClick={() =>
              startRun.mutate(
                { analysisId: analysis.id },
                {
                  onSuccess: (run) => {
                    toast.success(isRemote ? `"${analysis.name}" MT5 bilgisayarına gönderildi` : `"${analysis.name}" başlatıldı`);
                    onOpen(run.run_id);
                  },
                  onError: (e) => toast.error(`Başlatılamadı: ${(e as Error).message}`),
                }
              )
            }
            disabled={startRun.isPending}
            className="shrink-0 rounded-xl p-2 text-ink transition disabled:opacity-50"
            style={
              isRemote
                ? { background: "linear-gradient(135deg, #FBBF24, #F2A277bb)", boxShadow: "0 6px 18px -6px #FBBF24" }
                : { background: `linear-gradient(135deg, ${accent}, ${accent}bb)`, boxShadow: `0 6px 18px -6px ${accent}` }
            }
            title={isRemote ? "MT5 bilgisayarında çalıştır" : "Çalıştır"}
          >
            <Play size={15} />
          </motion.button>
        )}
      </div>

      <p className="mb-3 flex-1 text-[15px] leading-relaxed text-ink-2">{analysis.what_it_does}</p>

      <div className="flex flex-wrap items-center gap-1.5">
        <Badge tone="slate">{analysis.est_runtime === "seconds" ? "saniyeler" : analysis.est_runtime === "minutes" ? "dakikalar" : "uzun"}</Badge>
        {analysis.kind === "endpoint" && <Badge tone="blue">API</Badge>}
        {(analysis.learn_targets?.length ?? 0) > 0 && (
          <Badge tone="purple">
            <Sparkles size={10} /> öğretilebilir
          </Badge>
        )}
        {isRemote && <Badge tone="amber">MT5 bilgisayarında çalışır</Badge>}
      </div>
      {startRun.isError && <p className="mt-1.5 text-[14px] text-down">{(startRun.error as Error).message}</p>}
    </motion.div>
  );
}

function RunDrawer({ runId, analyses, onClose }: { runId: string; analyses: Analysis[]; onClose: () => void }) {
  const { data: run } = useRunDetail(runId);
  const learn = useLearnFromRun();
  const analysis = analyses.find((a) => a.id === run?.analysis_id);
  const [targets, setTargets] = useState<string[]>(["panel"]);
  const [seeded, setSeeded] = useState(false);
  const outputRef = useRef<HTMLPreElement>(null);

  useEffect(() => {
    if (!seeded && analysis) {
      if (analysis.learn_targets?.length) setTargets(analysis.learn_targets);
      setSeeded(true);
    }
  }, [analysis, seeded]);

  useEffect(() => {
    if (run?.status === "running" && outputRef.current) {
      outputRef.current.scrollTop = outputRef.current.scrollHeight;
    }
  }, [run?.output, run?.status]);

  const toggle = (t: string) => setTargets((p) => (p.includes(t) ? p.filter((x) => x !== t) : [...p, t]));

  return (
    <Sheet
      wide
      onClose={onClose}
      title={run?.analysis_name ?? "Açılıyor"}
      badge={<span className="flex items-center gap-2">{run && <StatusBadge status={run.status} />}{run?.remote && <Badge tone="amber">MT5 bilgisayarı</Badge>}</span>}
    >

        <pre ref={outputRef} className="flex-1 overflow-auto whitespace-pre-wrap bg-well px-5 py-4 tabular-nums text-[15px] leading-relaxed text-ink-2">
          {run?.output?.trim() || (run?.status === "running" ? "Çıktı bekleniyor…" : "(çıktı yok)")}
        </pre>

        <div className="border-t border-line/10 px-5 py-4">
          <div className="mb-2.5 flex flex-wrap items-center gap-2">
            <span className="flex items-center gap-1.5 text-[14px] font-semibold text-ink-2">
              <BrainCog size={15} className="text-info" /> Kime öğretelim?
            </span>
            {Object.entries(LEARN_TARGET_LABELS).map(([key, label]) => (
              <button
                key={key}
                onClick={() => toggle(key)}
                className={cx(
                  "min-h-[44px] rounded-full px-4 text-[15px] font-medium transition",
                  targets.includes(key) ? "bg-info/25 text-info ring-1 ring-info/50" : "bg-white/5 text-ink-2 hover:text-ink"
                )}
              >
                {label}
              </button>
            ))}
            <motion.button
              whileTap={{ scale: 0.96 }}
              onClick={() =>
                run &&
                learn.mutate(
                  { runId: run.run_id, targets },
                  {
                    onSuccess: (l) => toast.success(`Ders kaydedildi: "${l.title}"`),
                    onError: (e) => toast.error(`Öğretilemedi: ${(e as Error).message}`),
                  }
                )
              }
              disabled={!run || run.status === "running" || learn.isPending || targets.length === 0}
              className="ml-auto flex items-center gap-1.5 min-h-[44px] rounded-full bg-brand px-3.5 text-[15px] font-semibold text-canvas transition disabled:opacity-40"
            >
              {learn.isPending ? <Loader2 size={13} className="animate-spin" /> : <Sparkles size={13} />}
              {learn.isPending ? "Ders çıkarılıyor…" : "Ders çıkar ve öğret"}
            </motion.button>
          </div>
          {learn.isSuccess && (
            <p className="text-[15px] text-up">Ders kaydedildi: "{learn.data.title}" — seçtiklerin bir sonraki kararlarında kullanacak.</p>
          )}
          {learn.isError && <p className="text-[15px] text-down">{(learn.error as Error).message}</p>}
          <p className="mt-1.5 text-[14px] text-ink-2">
            Bu sonuç kısa bir derse çevrilir. Seçtiklerin bir sonraki kararlarında bunu göz önüne alır.
          </p>
        </div>
    </Sheet>
  );
}

export default function AnalysisRunner() {
  const { data: analysesData, isLoading } = useAnalyses();
  const { data: runsData } = useRuns(30);
  const [openRunId, setOpenRunId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({ error_analysis: true, performance: true });

  // Komut paletinden başlatılan run'ın çekmecesini aç
  useEffect(() => onOpenRun(setOpenRunId), []);

  const analyses = useMemo(() => analysesData?.analyses ?? [], [analysesData]);
  const runs = runsData?.runs ?? [];

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return analyses;
    return analyses.filter((a) => a.name.toLowerCase().includes(q) || a.what_it_does.toLowerCase().includes(q) || a.id.toLowerCase().includes(q));
  }, [analyses, search]);

  const grouped = useMemo(() => {
    const g: Record<string, Analysis[]> = {};
    for (const a of filtered) (g[a.category] ??= []).push(a);
    return g;
  }, [filtered]);

  const orderedCats = useMemo(() => {
    const extras = Object.keys(grouped).filter((c) => !CATEGORY_ORDER.includes(c));
    return [...CATEGORY_ORDER, ...extras].filter((c) => grouped[c]?.length);
  }, [grouped]);

  const latestRunFor = (id: string) => runs.find((r) => r.analysis_id === id);
  const searching = search.trim().length > 0;

  return (
    <Section
      id="analiz"
      title="Neden yanıldı, ne öğrenebilir?"
      subtitle="Bir analiz çalıştır, sonucunu oku. İşe yararsa modellere öğret."
    >
      <div className="relative mb-5">
        <Search size={16} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-ink-2" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={`${analyses.length} analiz içinde ara`}
          className="w-full rounded-2xl bg-raised py-3 pl-11 pr-4 text-[16px] text-ink placeholder:text-ink-2 transition focus:border-info/50 focus:bg-raised focus:outline-none"
        />
      </div>

      {searching && filtered.length === 0 && <EmptyState text={`"${search}" ile eşleşen analiz yok.`} />}
      {isLoading && (
        <div className="space-y-3">
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-2/3" />
        </div>
      )}

      <div className="space-y-4">
        {orderedCats.map((cat) => {
          const isOpen = searching ? true : expanded[cat] ?? false;
          const accent = CAT_ACCENT[cat] ?? "#B8C2D4";
          return (
            <GlassCard key={cat}>
              <button onClick={() => setExpanded((p) => ({ ...p, [cat]: !isOpen }))} aria-expanded={isOpen} className="flex min-h-[44px] w-full items-center justify-between text-left">
                <span className="flex items-center gap-2.5 text-[16px] font-semibold text-ink">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: accent }} />
                  {catLabel(cat)}
                  <span className="text-[14px] font-normal text-ink-2">{grouped[cat].length}</span>
                </span>
                <ChevronDown size={17} className={cx("text-ink-2 transition-transform", isOpen && "rotate-180")} />
              </button>
              <AnimatePresence initial={false}>
                {isOpen && (
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.28 }} className="overflow-hidden">
                    <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                      {grouped[cat].map((a, i) => (
                        <AnalysisCard key={a.id} analysis={a} accent={accent} activeRun={latestRunFor(a.id)} onOpen={setOpenRunId} index={i} />
                      ))}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </GlassCard>
          );
        })}
      </div>

      {runs.length > 0 && (
        <GlassCard className="mt-4">
          <h3 className="mb-2.5 text-[16px] font-semibold text-ink-2">Son çalıştırdıkların</h3>
          <div className="space-y-1">
            {runs.slice(0, 8).map((r) => (
              <button key={r.run_id} onClick={() => setOpenRunId(r.run_id)} className="flex w-full items-center justify-between rounded-xl px-3 py-2 min-h-[44px] text-left text-[14px] transition hover:bg-raised">
                <span className="truncate text-ink-2">{r.analysis_name}</span>
                <span className="ml-3 flex shrink-0 items-center gap-3 text-ink-2">
                  <StatusBadge status={r.status} />
                  {timeAgo(r.started_at)}
                </span>
              </button>
            ))}
          </div>
        </GlassCard>
      )}

      <AnimatePresence>{openRunId && <RunDrawer runId={openRunId} analyses={analyses} onClose={() => setOpenRunId(null)} />}</AnimatePresence>
    </Section>
  );
}

"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Brain,
  CheckCircle2,
  Clock,
  Cpu,
  FlaskConical,
  Lock,
  Network,
  Play,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  TrendingDown,
  TrendingUp,
  XCircle,
} from "lucide-react";

import {
  AntigravityInboxItem,
  BrainActivityEvent,
  BrainGraphResponse,
  BrainOverviewResponse,
  HypothesisItem,
  LiveNewsPhaseItem,
  LiveTrackedNewsItem,
  NewsReactionItem,
  WikiPageItem,
  WikiSearchHit,
  secondBrainApi,
} from "@/lib/api/secondBrain";
import { useI18n } from "@/lib/i18n";
import KnowledgeGraphCanvas from "./KnowledgeGraphCanvas";

type BrainTab = "overview" | "graph" | "news" | "rd" | "wiki";

function formatSignedR(val?: number | null): string {
  if (val === null || val === undefined) return "—";
  return `${val >= 0 ? "+" : ""}${val.toFixed(3)}R`;
}

function formatPct(val?: number | null): string {
  if (val === null || val === undefined) return "—";
  return `${(val * 100).toFixed(1)}%`;
}

function actionStyle(action: string): { bg: string; text: string; border: string } {
  if (action === "ALLOCATE") {
    return { bg: "rgba(22,199,132,0.12)", text: "#16C784", border: "rgba(22,199,132,0.35)" };
  }
  if (action === "PAUSE_DANGER_ZONE" || action === "HOLD") {
    return { bg: "rgba(234,57,67,0.12)", text: "#EA3943", border: "rgba(234,57,67,0.35)" };
  }
  return { bg: "rgba(245,166,35,0.12)", text: "#F5A623", border: "rgba(245,166,35,0.35)" };
}

function evidenceBadgeColor(cls: string): string {
  if (cls === "A" || cls === "A-" || cls === "B+") return "#16C784";
  if (cls === "B" || cls === "B-") return "#4F8CFF";
  if (cls === "C+" || cls === "C") return "#F5A623";
  return "#EA3943";
}

export default function SecondBrainCockpit() {
  const { t } = useI18n();
  const [activeTab, setActiveTab] = useState<BrainTab>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  const [overview, setOverview] = useState<BrainOverviewResponse | null>(null);
  const [graph, setGraph] = useState<BrainGraphResponse | null>(null);
  const [activity, setActivity] = useState<BrainActivityEvent[]>([]);
  const [activityFilter, setActivityFilter] = useState<string>("ALL");
  const [newsProfiles, setNewsProfiles] = useState<NewsReactionItem[]>([]);
  const [livePhases, setLivePhases] = useState<LiveNewsPhaseItem[]>([]);
  const [liveTracked, setLiveTracked] = useState<LiveTrackedNewsItem[]>([]);
  const [agInbox, setAgInbox] = useState<AntigravityInboxItem[]>([]);
  const [hypotheses, setHypotheses] = useState<{ candidates: HypothesisItem[]; graveyard: HypothesisItem[] }>({
    candidates: [],
    graveyard: [],
  });
  const [wikiPages, setWikiPages] = useState<WikiPageItem[]>([]);
  const [selectedWikiPath, setSelectedWikiPath] = useState<string>("INDEX.md");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [searchHits, setSearchHits] = useState<WikiSearchHit[] | null>(null);

  // Graph controls
  const [graphSymbol, setGraphSymbol] = useState<string>("ALL");
  const [includeGraveyard, setIncludeGraveyard] = useState<boolean>(true);

  const loadAll = useCallback(async () => {
    try {
      setError(null);
      const [ov, gr, act, nr, hyp, wk, inb] = await Promise.all([
        secondBrainApi.getOverview(),
        secondBrainApi.getGraph(graphSymbol, includeGraveyard),
        secondBrainApi.getActivity(60, activityFilter),
        secondBrainApi.getNewsReactions("ALL"),
        secondBrainApi.getHypotheses(),
        secondBrainApi.getWiki(),
        secondBrainApi.getAntigravityInbox().catch(() => ({ ok: false, ai_provider: "ANTIGRAVITY_ONLY", unreviewed_count: 0, pending_events: [] })),
      ]);
      setOverview(ov);
      setGraph(gr);
      setActivity(act.events || []);
      setNewsProfiles(nr.profiles || []);
      setLivePhases(nr.live_phases || []);
      setLiveTracked(nr.live_tracked || []);
      setAgInbox(inb.pending_events || []);
      setHypotheses({ candidates: hyp.candidates || [], graveyard: hyp.graveyard || [] });
      setWikiPages(wk.pages || []);
    } catch (err: any) {
      setError(err?.message || t("SecondBrain.errorLoad"));
    } finally {
      setLoading(false);
    }
  }, [graphSymbol, includeGraveyard, activityFilter, t]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  // Poll while historical training is actively running
  useEffect(() => {
    if (overview?.training?.status !== "running") return;
    const timer = setInterval(() => {
      loadAll();
    }, 3500);
    return () => clearInterval(timer);
  }, [overview?.training?.status, loadAll]);

  const handleAction = async (kind: "sync" | "train" | "eval") => {
    setBusyAction(kind);
    try {
      if (kind === "sync") await secondBrainApi.syncNow();
      if (kind === "train") await secondBrainApi.trainHistorical();
      if (kind === "eval") await secondBrainApi.evaluateNow();
      await loadAll();
    } catch (err: any) {
      setError(err?.message || t("SecondBrain.errorLoad"));
    } finally {
      setBusyAction(null);
    }
  };

  const handleWikiSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim();
    if (q.length < 2) {
      setSearchHits(null);
      return;
    }
    try {
      const res = await secondBrainApi.searchWiki(q);
      setSearchHits(res.results || []);
      const act = await secondBrainApi.getActivity(60, activityFilter);
      setActivity(act.events || []);
    } catch {
      setSearchHits([]);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center bg-[#0B0F17] text-[#9AA4B2]">
        <div className="flex items-center gap-3">
          <RefreshCw className="h-5 w-5 animate-spin text-[#4F8CFF]" />
          <span className="text-sm font-medium">{t("SecondBrain.loading")}</span>
        </div>
      </div>
    );
  }

  const kpis = overview?.kpis;
  const sb = overview?.scoreboard;
  const training = overview?.training;
  const selectedWiki = wikiPages.find((p) => p.path === selectedWikiPath) || wikiPages[0];

  const tabs: Array<{ id: BrainTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: "overview", label: t("SecondBrain.tabOverview"), icon: Cpu },
    { id: "graph", label: t("SecondBrain.tabGraph"), icon: Network },
    { id: "news", label: t("SecondBrain.tabNews"), icon: Activity },
    { id: "rd", label: t("SecondBrain.tabRd"), icon: FlaskConical },
    { id: "wiki", label: t("SecondBrain.tabWiki"), icon: BookOpen },
  ];

  return (
    <div className="min-h-screen bg-[#0B0F17] text-[#E6EDF3]">
      <div className="mx-auto max-w-[1680px] space-y-6 px-6 py-6">
        {/* ── Executive Header ── */}
        <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-white/[0.06] bg-[#111827] p-6">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-[#4F8CFF]/30 bg-[#4F8CFF]/10">
                <Brain className="h-5 w-5 text-[#4F8CFF]" />
              </div>
              <h1 className="text-xl font-semibold tracking-tight text-[#E6EDF3]">
                {t("SecondBrain.pageTitle")}
              </h1>
              <span
                className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[11px] font-semibold tracking-wide"
                style={{
                  backgroundColor: sb?.eligible_for_live ? "rgba(22,199,132,0.14)" : "rgba(245,166,35,0.14)",
                  color: sb?.eligible_for_live ? "#16C784" : "#F5A623",
                  border: `1px solid ${sb?.eligible_for_live ? "rgba(22,199,132,0.35)" : "rgba(245,166,35,0.35)"}`,
                }}
              >
                <Lock className="h-3 w-3" />
                {sb?.eligible_for_live ? t("SecondBrain.badgeLive") : t("SecondBrain.badgeShadow")}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-md border border-[#4F8CFF]/35 bg-[#4F8CFF]/12 px-2.5 py-1 text-[11px] font-semibold tracking-wide text-[#4F8CFF]">
                <Cpu className="h-3 w-3" />
                {t("SecondBrain.badgeAntigravity")}
              </span>
            </div>
            <p className="max-w-3xl text-sm text-[#9AA4B2]">{t("SecondBrain.pageSubtitle")}</p>
          </div>

          {/* Action Controls */}
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => handleAction("sync")}
              className="inline-flex items-center gap-2 rounded-lg border border-white/[0.08] bg-[#141C2B] px-3.5 py-2 text-xs font-medium text-[#E6EDF3] transition hover:border-[#4F8CFF]/40 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 text-[#4F8CFF] ${busyAction === "sync" ? "animate-spin" : ""}`} />
              {busyAction === "sync" ? t("SecondBrain.btnRefreshing") : t("SecondBrain.btnSync")}
            </button>
            <button
              type="button"
              disabled={busyAction !== null || training?.status === "running"}
              onClick={() => handleAction("train")}
              className="inline-flex items-center gap-2 rounded-lg border border-[#4F8CFF]/35 bg-[#4F8CFF]/15 px-3.5 py-2 text-xs font-semibold text-[#E6EDF3] transition hover:bg-[#4F8CFF]/25 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5 text-[#4F8CFF]" />
              {training?.status === "running" ? t("SecondBrain.trainingRunning") : t("SecondBrain.btnTrain")}
            </button>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => handleAction("eval")}
              className="inline-flex items-center gap-2 rounded-lg border border-[#16C784]/35 bg-[#16C784]/12 px-3.5 py-2 text-xs font-semibold text-[#16C784] transition hover:bg-[#16C784]/20 disabled:opacity-50"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {t("SecondBrain.btnEvaluate")}
            </button>
          </div>
        </div>

        {error && (
          <div className="flex items-center gap-2.5 rounded-xl border border-[#EA3943]/40 bg-[#EA3943]/10 px-4 py-3 text-sm text-[#EA3943]">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* ── 6 Primary Institutional KPIs (strictly max 6 per group) ── */}
        {kpis && (
          <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-6">
            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                {t("SecondBrain.kpiNodes")}
              </div>
              <div className="mt-2 text-3xl font-bold tracking-tight text-[#E6EDF3]">{kpis.total_nodes}</div>
              <div className="mt-1 text-xs text-[#6B7280]">{kpis.total_edges} edges</div>
            </div>

            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                {t("SecondBrain.kpiLiveShadow")}
              </div>
              <div className="mt-2 flex items-baseline gap-1.5 text-3xl font-bold tracking-tight">
                <span className="text-[#16C784]">{kpis.live_strategies}</span>
                <span className="text-lg text-[#6B7280]">/</span>
                <span className="text-[#4F8CFF]">{kpis.shadow_strategies}</span>
              </div>
              <div className="mt-1 text-xs text-[#EA3943]">Class-X: {kpis.graveyard_x_count}</div>
            </div>

            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                {t("SecondBrain.kpiEpisodes")}
              </div>
              <div className="mt-2 text-3xl font-bold tracking-tight text-[#E6EDF3]">
                {kpis.total_episodes.toLocaleString()}
              </div>
              <div className="mt-1 text-xs text-[#6B7280]">SHA-256 OWM</div>
            </div>

            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                {t("SecondBrain.kpiNewsProfiles")}
              </div>
              <div className="mt-2 text-3xl font-bold tracking-tight text-[#38BDF8]">{kpis.news_profiles}</div>
              <div className="mt-1 text-xs text-[#6B7280]">T50 / T80 + Placebo</div>
            </div>

            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                {t("SecondBrain.kpiRdPassed")}
              </div>
              <div className="mt-2 flex items-baseline gap-1.5 text-3xl font-bold tracking-tight">
                <span className="text-[#16C784]">{kpis.rd_candidates}</span>
                <span className="text-lg text-[#6B7280]">/</span>
                <span className="text-[#EA3943]">{kpis.rd_graveyard}</span>
              </div>
              <div className="mt-1 text-xs text-[#6B7280]">6/6 Go-Live Gate</div>
            </div>

            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                {t("SecondBrain.kpiGraduation")}
              </div>
              <div className="mt-2 text-3xl font-bold tracking-tight text-[#F5A623]">
                {sb?.graduation_score ?? 0}/{sb?.graduation_total ?? 6}
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.08]">
                <div
                  className="h-full rounded-full bg-[#F5A623]/90 transition-all"
                  style={{ width: `${((sb?.graduation_score ?? 0) / (sb?.graduation_total ?? 6)) * 100}%` }}
                />
              </div>
            </div>
          </div>
        )}

        {/* ── Walk-Forward Training Status Strip ── */}
        {training && (
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-white/[0.06] bg-[#111827] px-5 py-3.5 text-xs">
            <div className="flex items-center gap-3">
              <Clock className="h-4 w-4 text-[#4F8CFF]" />
              <span className="font-semibold text-[#E6EDF3]">{t("SecondBrain.trainingTitle")}:</span>
              <span className="rounded bg-white/[0.06] px-2 py-0.5 font-mono uppercase text-[#16C784]">
                {training.status}
              </span>
              <span className="text-[#9AA4B2]">{training.current_stage}</span>
            </div>
            <div className="flex flex-wrap items-center gap-5 text-[#9AA4B2]">
              <span>
                {t("SecondBrain.trainingBars")}:{" "}
                <strong className="text-[#E6EDF3]">{(training.bars_processed || 0).toLocaleString()}</strong>
              </span>
              <span>
                {t("SecondBrain.trainingDays")}:{" "}
                <strong className="text-[#E6EDF3]">{(training.days_replayed || 0).toLocaleString()}</strong>
              </span>
              <span>
                {t("SecondBrain.trainingElapsed")}:{" "}
                <strong className="text-[#E6EDF3]">{training.elapsed_s}s</strong>
              </span>
              <div className="h-1.5 w-28 overflow-hidden rounded-full bg-white/[0.08]">
                <div
                  className="h-full rounded-full bg-[#4F8CFF]/90 transition-all"
                  style={{ width: `${Math.min(100, training.progress_pct || 0)}%` }}
                />
              </div>
            </div>
          </div>
        )}

        {/* ── Navigation Tabs ── */}
        <div className="flex flex-wrap gap-2 border-b border-white/[0.06] pb-3">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-medium transition ${
                  active
                    ? "border border-[#4F8CFF]/35 bg-[#141C2B] text-[#E6EDF3]"
                    : "border border-transparent text-[#9AA4B2] hover:bg-[#141C2B]/60 hover:text-[#E6EDF3]"
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? "text-[#4F8CFF]" : "text-[#6B7280]"}`} />
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* ══════════════════════════════════════════════════════════════════
            TAB 1: OVERVIEW & META-CIO
           ══════════════════════════════════════════════════════════════════ */}
        {activeTab === "overview" && overview && (
          <div className="space-y-6">
            {/* 4 Symbol Meta-CIO Cards */}
            <div>
              <h2 className="mb-3 text-xs font-medium uppercase tracking-[0.08em] text-[#9AA4B2]">
                {t("SecondBrain.cioSectionTitle")}
              </h2>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
                {overview.directives.map((d) => {
                  const st = actionStyle(d.action);
                  return (
                    <div
                      key={d.symbol}
                      className="flex flex-col justify-between rounded-xl border border-white/[0.06] bg-[#141C2B] p-5 transition hover:border-[#4F8CFF]/35"
                    >
                      <div className="space-y-3">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-base font-semibold text-[#E6EDF3]">{d.symbol}</span>
                          <span
                            className="rounded-md px-2 py-0.5 text-[11px] font-semibold"
                            style={{ backgroundColor: st.bg, color: st.text, border: `1px solid ${st.border}` }}
                          >
                            {d.action}
                          </span>
                        </div>

                        {/* Size Multiplier Bar */}
                        <div>
                          <div className="flex justify-between text-xs text-[#9AA4B2]">
                            <span>{t("SecondBrain.cioLotMultiplier")}</span>
                            <span className="font-mono font-semibold text-[#E6EDF3]">{d.lot_multiplier.toFixed(2)}×</span>
                          </div>
                          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.08]">
                            <div
                              className="h-full rounded-full"
                              style={{
                                width: `${Math.min(100, (d.lot_multiplier / 1.25) * 100)}%`,
                                backgroundColor: st.text,
                              }}
                            />
                          </div>
                        </div>

                        <div className="grid grid-cols-2 gap-2 text-xs">
                          <div className="rounded-lg bg-[#0B0F17] px-2.5 py-1.5">
                            <div className="text-[10px] uppercase text-[#6B7280]">{t("SecondBrain.cioRegime")}</div>
                            <div className="truncate font-medium text-[#E6EDF3]">{d.regime}</div>
                          </div>
                          <div className="rounded-lg bg-[#0B0F17] px-2.5 py-1.5">
                            <div className="text-[10px] uppercase text-[#6B7280]">{t("SecondBrain.cioNewsPhase")}</div>
                            <div className="truncate font-medium text-[#38BDF8]">{d.news_phase}</div>
                          </div>
                        </div>

                        <p className="text-xs leading-relaxed text-[#9AA4B2]">{d.reasoning}</p>

                        {d.active_strategies.length > 0 && (
                          <div className="space-y-1 pt-1">
                            <div className="text-[10px] uppercase tracking-[0.08em] text-[#6B7280]">
                              {t("SecondBrain.cioTopStrategies")}
                            </div>
                            {d.active_strategies.slice(0, 3).map((s) => (
                              <div
                                key={s.id}
                                className="flex items-center justify-between rounded bg-[#0B0F17] px-2 py-1 text-[11px]"
                              >
                                <span className="truncate text-[#E6EDF3]">{s.label}</span>
                                <span className="ml-2 shrink-0 font-mono text-[#16C784]">
                                  {s.evidence_class} {s.avg_r !== undefined && s.avg_r !== null ? formatSignedR(s.avg_r) : ""}
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>

                      <div className="mt-4 flex items-center justify-between border-t border-white/[0.06] pt-2.5 font-mono text-[10px] text-[#6B7280]">
                        <span>{d.mode}</span>
                        <span>SHA:{(d.decision_hash || "").slice(0, 10)}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Graduation Gate + Alarms + Live Brain Feed */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              {/* 6/6 Graduation Scoreboard */}
              {sb && (
                <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
                  <h3 className="text-base font-semibold text-[#E6EDF3]">{t("SecondBrain.graduationTitle")}</h3>
                  <p className="mt-1 text-xs text-[#9AA4B2]">{t("SecondBrain.graduationSubtitle")}</p>

                  <div className="mt-4 grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg bg-[#0B0F17] p-2.5">
                      <div className="text-[#6B7280]">{t("SecondBrain.scoreboardShadowDecisions")}</div>
                      <div className="mt-0.5 text-lg font-bold text-[#E6EDF3]">{sb.total_decisions}</div>
                    </div>
                    <div className="rounded-lg bg-[#0B0F17] p-2.5">
                      <div className="text-[#6B7280]">{t("SecondBrain.scoreboardResolved")}</div>
                      <div className="mt-0.5 text-lg font-bold text-[#4F8CFF]">{sb.resolved_decisions} / 150</div>
                    </div>
                    <div className="rounded-lg bg-[#0B0F17] p-2.5">
                      <div className="text-[#6B7280]">{t("SecondBrain.scoreboardShadowR")}</div>
                      <div className="mt-0.5 font-mono text-sm font-semibold text-[#16C784]">
                        {formatSignedR(sb.shadow_avg_r)}
                      </div>
                    </div>
                    <div className="rounded-lg bg-[#0B0F17] p-2.5">
                      <div className="text-[#6B7280]">{t("SecondBrain.scoreboardBotR")}</div>
                      <div className="mt-0.5 font-mono text-sm font-semibold text-[#9AA4B2]">
                        {formatSignedR(sb.bot_baseline_avg_r)}
                      </div>
                    </div>
                  </div>

                  <div className="mt-4 space-y-2">
                    {[
                      { ok: sb.graduation_gates.volume_150, label: t("SecondBrain.gateVolume") },
                      { ok: sb.graduation_gates.positive_ev, label: t("SecondBrain.gatePositiveEv") },
                      { ok: sb.graduation_gates.chronological_halves, label: t("SecondBrain.gateHalves") },
                      { ok: sb.graduation_gates.beats_or_matches_bot, label: t("SecondBrain.gateBeatsBot") },
                      { ok: sb.graduation_gates.guardrails_verified, label: t("SecondBrain.gateGuardrails") },
                      { ok: sb.graduation_gates.explicit_user_live_opt_in, label: t("SecondBrain.gateOptIn") },
                    ].map((g) => (
                      <div
                        key={g.label}
                        className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-[#0B0F17] px-3 py-2 text-xs"
                      >
                        <span className="text-[#E6EDF3]">{g.label}</span>
                        {g.ok ? (
                          <CheckCircle2 className="h-4 w-4 shrink-0 text-[#16C784]" />
                        ) : (
                          <XCircle className="h-4 w-4 shrink-0 text-[#6B7280]" />
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Active Danger Zones & Alarms */}
              <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
                <div className="mb-3 flex items-center gap-2">
                  <ShieldAlert className="h-4 w-4 text-[#F5A623]" />
                  <h3 className="text-base font-semibold text-[#E6EDF3]">{t("SecondBrain.alarmsTitle")}</h3>
                </div>
                {overview.alarms.length === 0 ? (
                  <p className="text-xs text-[#9AA4B2]">{t("SecondBrain.alarmsEmpty")}</p>
                ) : (
                  <div className="max-h-[380px] space-y-2.5 overflow-y-auto pr-1">
                    {overview.alarms.map((a, idx) => (
                      <div
                        key={`${a.code}-${idx}`}
                        className="rounded-lg border p-3 text-xs"
                        style={{
                          borderColor:
                            a.severity === "critical"
                              ? "rgba(234,57,67,0.35)"
                              : a.severity === "warning"
                              ? "rgba(245,166,35,0.35)"
                              : "rgba(255,255,255,0.06)",
                          backgroundColor: "#0B0F17",
                        }}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-semibold text-[#F5A623]">
                            {a.symbol || "GLOBAL"} · {a.code}
                          </span>
                        </div>
                        <p className="mt-1 leading-relaxed text-[#9AA4B2]">{a.message}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Live Brain Activity Terminal */}
              <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Terminal className="h-4 w-4 text-[#4F8CFF]" />
                    <h3 className="text-base font-semibold text-[#E6EDF3]">{t("SecondBrain.terminalTitle")}</h3>
                  </div>
                  <select
                    value={activityFilter}
                    onChange={(e) => setActivityFilter(e.target.value)}
                    className="rounded-md border border-white/[0.08] bg-[#0B0F17] px-2 py-1 text-[11px] text-[#E6EDF3]"
                  >
                    {["ALL", "INGEST", "TRAIN", "REFLECT", "HYPOTHESIS", "CIO_DECISION", "RECALL"].map((k) => (
                      <option key={k} value={k}>
                        {k === "ALL" ? t("SecondBrain.terminalFilterAll") : k}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="max-h-[380px] space-y-2 overflow-y-auto rounded-lg border border-white/[0.05] bg-[#0B0F17] p-3 font-mono text-[11px]">
                  {activity.length === 0 ? (
                    <div className="text-[#6B7280]">{t("SecondBrain.emptyState")}</div>
                  ) : (
                    activity.map((ev) => (
                      <div key={ev.id} className="border-b border-white/[0.04] pb-2 last:border-b-0">
                        <div className="flex items-center justify-between text-[10px] text-[#6B7280]">
                          <span className="font-semibold text-[#4F8CFF]">[{ev.kind}]</span>
                          <span>{ev.event_ts.slice(0, 19).replace("T", " ")} UTC</span>
                        </div>
                        <div className="mt-0.5 text-[#E6EDF3]">{ev.title}</div>
                        {ev.detail && <div className="mt-0.5 text-[#9AA4B2]">{ev.detail}</div>}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
            {/* Antigravity 7/24 Event Inbox */}
            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-base font-semibold text-[#E6EDF3]">
                    {t("SecondBrain.agInboxTitle")} ({agInbox.length})
                  </h3>
                  <p className="text-xs text-[#9AA4B2]">{t("SecondBrain.agInboxSubtitle")}</p>
                </div>
                <span className="rounded border border-[#4F8CFF]/30 bg-[#4F8CFF]/10 px-2.5 py-1 font-mono text-[11px] text-[#4F8CFF]">
                  ANTIGRAVITY_ONLY
                </span>
              </div>
              {agInbox.length === 0 ? (
                <p className="text-xs text-[#9AA4B2]">{t("SecondBrain.agInboxEmpty")}</p>
              ) : (
                <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 xl:grid-cols-3">
                  {agInbox.slice(0, 9).map((ev) => (
                    <div key={ev.id} className="rounded-lg border border-white/[0.06] bg-[#0B0F17] p-3 text-xs">
                      <div className="flex items-center justify-between font-mono text-[10px]">
                        <span className="font-semibold text-[#F5A623]">
                          {ev.event_kind} · {ev.symbol || "GLOBAL"}
                        </span>
                        <span className="text-[#6B7280]">{(ev.created_at || "").slice(0, 16).replace("T", " ")}</span>
                      </div>
                      <p className="mt-1 text-[#E6EDF3]">{ev.headline}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ══════════════════════════════════════════════════════════════════
            TAB 2: TEMPORAL KNOWLEDGE GRAPH
           ══════════════════════════════════════════════════════════════════ */}
        {activeTab === "graph" && graph && (
          <KnowledgeGraphCanvas
            nodes={graph.nodes}
            edges={graph.edges}
            selectedSymbol={graphSymbol}
            onSymbolChange={setGraphSymbol}
            includeGraveyard={includeGraveyard}
            onIncludeGraveyardChange={setIncludeGraveyard}
          />
        )}

        {/* ══════════════════════════════════════════════════════════════════
            TAB 3: NEWS REACTION SPEED LAB (T50 / T80)
           ══════════════════════════════════════════════════════════════════ */}
        {activeTab === "news" && (
          <div className="space-y-6">
            {/* Live News Absorption Radar */}
            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <h3 className="mb-4 text-base font-semibold text-[#E6EDF3]">{t("SecondBrain.newsLiveTitle")}</h3>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
                {livePhases.map((lp) => {
                  const isShock = lp.phase === "SHOCK_ABSORBING" || lp.phase === "PRE_EVENT_CAUTION";
                  return (
                    <div key={lp.symbol} className="rounded-lg border border-white/[0.06] bg-[#0B0F17] p-4">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-[#E6EDF3]">{lp.symbol}</span>
                        <span
                          className="rounded px-2 py-0.5 font-mono text-[10px] font-semibold"
                          style={{
                            backgroundColor: isShock ? "rgba(245,166,35,0.16)" : "rgba(22,199,132,0.14)",
                            color: isShock ? "#F5A623" : "#16C784",
                          }}
                        >
                          {lp.phase}
                        </span>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-[#9AA4B2]">{lp.advice}</p>
                      {(lp.expected_t50_min || lp.expected_t80_min) && (
                        <div className="mt-2 font-mono text-[11px] text-[#38BDF8]">
                          T50: {lp.expected_t50_min}m · T80: {lp.expected_t80_min}m
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Live Breaking News Reaction Tracker */}
            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <h3 className="mb-3 text-base font-semibold text-[#E6EDF3]">
                {t("SecondBrain.liveTrackedTitle")} ({liveTracked.length})
              </h3>
              {liveTracked.length === 0 ? (
                <p className="text-xs text-[#9AA4B2]">{t("SecondBrain.liveTrackedEmpty")}</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-white/[0.08] text-[11px] uppercase tracking-[0.06em] text-[#6B7280]">
                        <th className="py-2 pr-3">{t("SecondBrain.newsColSymbol")}</th>
                        <th className="py-2 pr-3">{t("SecondBrain.colHeadline")}</th>
                        <th className="py-2 pr-3 text-right">{t("SecondBrain.colPriceT0")}</th>
                        <th className="py-2 pr-3 text-right">+5m (bp)</th>
                        <th className="py-2 pr-3 text-right">+15m (bp)</th>
                        <th className="py-2 pr-3 text-right">+60m (bp)</th>
                        <th className="py-2 pr-3 text-right">+240m (bp)</th>
                        <th className="py-2 text-right">{t("SecondBrain.colStatus")}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.04]">
                      {liveTracked.slice(0, 20).map((lt) => (
                        <tr key={lt.id} className="hover:bg-white/[0.02]">
                          <td className="py-2 pr-3 font-mono text-[#4F8CFF]">{lt.symbol}</td>
                          <td className="max-w-md truncate py-2 pr-3 text-[#E6EDF3]">{lt.headline}</td>
                          <td className="py-2 pr-3 text-right font-mono text-[#9AA4B2]">
                            {lt.price_t0 != null ? lt.price_t0.toFixed(2) : "—"}
                          </td>
                          {[lt.ret_5m_bp, lt.ret_15m_bp, lt.ret_60m_bp, lt.ret_240m_bp].map((v, i) => (
                            <td
                              key={i}
                              className="py-2 pr-3 text-right font-mono"
                              style={{ color: v == null ? "#6B7280" : v >= 0 ? "#16C784" : "#EA3943" }}
                            >
                              {v == null ? "—" : `${v >= 0 ? "+" : ""}${v.toFixed(1)}`}
                            </td>
                          ))}
                          <td className="py-2 text-right font-mono text-[11px] text-[#38BDF8]">{lt.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Historical Reaction Speed Table */}
            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <h3 className="mb-4 text-base font-semibold text-[#E6EDF3]">{t("SecondBrain.newsHistTitle")}</h3>
              {newsProfiles.length === 0 ? (
                <p className="text-sm text-[#9AA4B2]">{t("SecondBrain.emptyState")}</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-white/[0.08] text-[11px] uppercase tracking-[0.06em] text-[#6B7280]">
                        <th className="py-2.5 pr-3">{t("SecondBrain.newsColSymbol")}</th>
                        <th className="py-2.5 pr-3">{t("SecondBrain.newsColEvent")}</th>
                        <th className="py-2.5 pr-3">{t("SecondBrain.newsColVix")}</th>
                        <th className="py-2.5 pr-3 text-right">{t("SecondBrain.newsColN")}</th>
                        <th className="py-2.5 pr-3 text-right">{t("SecondBrain.newsColT50")}</th>
                        <th className="py-2.5 pr-3 text-right">{t("SecondBrain.newsColT80")}</th>
                        <th className="py-2.5 pr-3 text-right">{t("SecondBrain.newsColVolHl")}</th>
                        <th className="py-2.5 pr-3 text-right">{t("SecondBrain.newsColCont60")}</th>
                        <th className="py-2.5 pr-3 text-right">{t("SecondBrain.newsColPlacebo")}</th>
                        <th className="py-2.5 pr-3 text-right">{t("SecondBrain.newsColDrift60")}</th>
                        <th className="py-2.5 pr-3">{t("SecondBrain.newsColSignature")}</th>
                        <th className="py-2.5 text-right">{t("SecondBrain.newsColClass")}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.04]">
                      {newsProfiles.map((rx) => {
                        const driftPos = (rx.drift_60m_bp ?? 0) >= 0;
                        return (
                          <tr key={rx.id} className="hover:bg-white/[0.02]">
                            <td className="py-2.5 pr-3 font-medium text-[#E6EDF3]">{rx.symbol}</td>
                            <td className="py-2.5 pr-3 font-mono text-[#38BDF8]">{rx.event_type}</td>
                            <td className="py-2.5 pr-3 text-[#9AA4B2]">{rx.vix_bucket}</td>
                            <td className="py-2.5 pr-3 text-right font-mono text-[#E6EDF3]">{rx.sample_n}</td>
                            <td className="py-2.5 pr-3 text-right font-mono text-[#E6EDF3]">{rx.t50_median_min ?? "—"}</td>
                            <td className="py-2.5 pr-3 text-right font-mono text-[#E6EDF3]">{rx.t80_median_min ?? "—"}</td>
                            <td className="py-2.5 pr-3 text-right font-mono text-[#9AA4B2]">{rx.vol_halflife_min ?? "—"}m</td>
                            <td className="py-2.5 pr-3 text-right font-mono text-[#E6EDF3]">
                              {formatPct(rx.continuation_60m_rate)}
                            </td>
                            <td className="py-2.5 pr-3 text-right font-mono text-[#6B7280]">
                              {formatPct(rx.placebo_cont_60m_rate)}
                            </td>
                            <td
                              className="py-2.5 pr-3 text-right font-mono font-semibold"
                              style={{ color: driftPos ? "#16C784" : "#EA3943" }}
                            >
                              {rx.drift_60m_bp !== null && rx.drift_60m_bp !== undefined
                                ? `${driftPos ? "+" : ""}${rx.drift_60m_bp.toFixed(1)}`
                                : "—"}
                            </td>
                            <td className="py-2.5 pr-3 font-mono text-[11px] text-[#9AA4B2]">{rx.signature}</td>
                            <td className="py-2.5 text-right">
                              <span
                                className="rounded px-1.5 py-0.5 font-mono text-[11px] font-semibold"
                                style={{
                                  backgroundColor: `${evidenceBadgeColor(rx.evidence_class)}20`,
                                  color: evidenceBadgeColor(rx.evidence_class),
                                }}
                              >
                                {rx.evidence_class}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

        {/* ══════════════════════════════════════════════════════════════════
            TAB 4: AUTONOMOUS R&D HYPOTHESIS LAB (6/6 GO-LIVE GATE)
           ══════════════════════════════════════════════════════════════════ */}
        {activeTab === "rd" && (
          <div className="space-y-6">
            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <h3 className="text-base font-semibold text-[#E6EDF3]">{t("SecondBrain.rdTitle")}</h3>
              <p className="mt-1 text-xs text-[#9AA4B2]">{t("SecondBrain.rdSubtitle")}</p>

              {/* Passed Shadow Candidates */}
              <div className="mt-5">
                <h4 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.08em] text-[#16C784]">
                  <TrendingUp className="h-4 w-4" />
                  {t("SecondBrain.rdCandidates")} ({hypotheses.candidates.length})
                </h4>
                <div className="space-y-3">
                  {hypotheses.candidates.map((h) => (
                    <div key={h.id} className="rounded-lg border border-[#16C784]/25 bg-[#0B0F17] p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="font-mono text-xs text-[#4F8CFF]">{h.id}</span>
                          <span className="mx-2 text-[#6B7280]">·</span>
                          <span className="text-sm font-semibold text-[#E6EDF3]">{h.title}</span>
                        </div>
                        <span className="rounded bg-[#16C784]/15 px-2.5 py-0.5 font-mono text-xs font-semibold text-[#16C784]">
                          {h.gates_passed}/{h.gates_total} · {h.evidence_class}
                        </span>
                      </div>
                      <div className="mt-1.5 font-mono text-[11px] text-[#9AA4B2]">{h.rule_spec}</div>
                      <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4 lg:grid-cols-7">
                        <div><span className="text-[#6B7280]">n:</span> <strong className="font-mono">{h.sample_n}</strong></div>
                        <div><span className="text-[#6B7280]">{t("SecondBrain.rdColIsR")}:</span> <strong className="font-mono">{formatSignedR(h.is_avg_r)}</strong></div>
                        <div><span className="text-[#6B7280]">{t("SecondBrain.rdColOosR")}:</span> <strong className="font-mono text-[#16C784]">{formatSignedR(h.oos_avg_r)}</strong></div>
                        <div><span className="text-[#6B7280]">{t("SecondBrain.rdColWr")}:</span> <strong className="font-mono">{formatPct(h.oos_wr)}</strong></div>
                        <div><span className="text-[#6B7280]">{t("SecondBrain.rdColHalves")}:</span> <strong className="font-mono">{formatSignedR(h.h1_r)} / {formatSignedR(h.h2_r)}</strong></div>
                        <div><span className="text-[#6B7280]">{t("SecondBrain.rdColStress")}:</span> <strong className="font-mono">{formatSignedR(h.spread_stress_r)}</strong></div>
                        <div><span className="text-[#6B7280]">{t("SecondBrain.rdColBoot")}:</span> <strong className="font-mono">{formatPct(h.bootstrap_p_ev)}</strong></div>
                      </div>
                      <p className="mt-2 text-xs text-[#9AA4B2]">{h.verdict_reason}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Class-X Graveyard */}
              <div className="mt-6">
                <h4 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.08em] text-[#EA3943]">
                  <TrendingDown className="h-4 w-4" />
                  {t("SecondBrain.rdGraveyard")} ({hypotheses.graveyard.length})
                </h4>
                <div className="space-y-3">
                  {hypotheses.graveyard.map((h) => (
                    <div key={h.id} className="rounded-lg border border-[#EA3943]/25 bg-[#0B0F17] p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="font-mono text-xs text-[#EA3943]">{h.id}</span>
                          <span className="mx-2 text-[#6B7280]">·</span>
                          <span className="text-sm font-semibold text-[#E6EDF3]">{h.title}</span>
                        </div>
                        <span className="rounded bg-[#EA3943]/15 px-2.5 py-0.5 font-mono text-xs font-semibold text-[#EA3943]">
                          {h.gates_passed}/{h.gates_total} · X
                        </span>
                      </div>
                      <div className="mt-1.5 font-mono text-[11px] text-[#9AA4B2]">{h.rule_spec}</div>
                      <div className="mt-2.5 flex flex-wrap gap-4 font-mono text-xs text-[#9AA4B2]">
                        <span>n={h.sample_n}</span>
                        <span>OOS={formatSignedR(h.oos_avg_r)}</span>
                        <span>H1/H2={formatSignedR(h.h1_r)}/{formatSignedR(h.h2_r)}</span>
                        <span>1.5×Spread={formatSignedR(h.spread_stress_r)}</span>
                        <span>Boot P={formatPct(h.bootstrap_p_ev)}</span>
                      </div>
                      <p className="mt-1.5 text-xs text-[#EA3943]/90">{h.verdict_reason}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ══════════════════════════════════════════════════════════════════
            TAB 5: KARPATHY LLM WIKI & QMD HYBRID RECALL SEARCH
           ══════════════════════════════════════════════════════════════════ */}
        {activeTab === "wiki" && (
          <div className="space-y-6">
            {/* QMD Search Box */}
            <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5">
              <h3 className="mb-3 text-base font-semibold text-[#E6EDF3]">{t("SecondBrain.wikiSearchTitle")}</h3>
              <form onSubmit={handleWikiSearch} className="flex flex-wrap gap-2.5">
                <div className="relative flex-1 min-w-[260px]">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#6B7280]" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder={t("SecondBrain.wikiSearchPlaceholder")}
                    className="w-full rounded-lg border border-white/[0.08] bg-[#0B0F17] py-2 pl-9 pr-3 text-sm text-[#E6EDF3] placeholder-[#6B7280] outline-none focus:border-[#4F8CFF]/50"
                  />
                </div>
                <button
                  type="submit"
                  className="rounded-lg border border-[#4F8CFF]/40 bg-[#4F8CFF]/15 px-4 py-2 text-xs font-semibold text-[#E6EDF3] hover:bg-[#4F8CFF]/25"
                >
                  {t("SecondBrain.wikiSearchBtn")}
                </button>
              </form>

              {searchHits !== null && (
                <div className="mt-4 space-y-2.5">
                  {searchHits.length === 0 ? (
                    <p className="text-xs text-[#9AA4B2]">{t("SecondBrain.wikiNoResults")}</p>
                  ) : (
                    searchHits.map((hit) => (
                      <div key={hit.id} className="rounded-lg border border-white/[0.06] bg-[#0B0F17] p-3.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#E6EDF3]">{hit.title}</span>
                          <div className="flex items-center gap-2 font-mono text-[11px]">
                            <span style={{ color: evidenceBadgeColor(hit.evidence_class) }}>{hit.evidence_class}</span>
                            <span className="text-[#6B7280]">
                              {t("SecondBrain.scoreLabel")}: {hit.score}
                            </span>
                          </div>
                        </div>
                        <div className="mt-0.5 font-mono text-[10px] text-[#4F8CFF]">{hit.path}</div>
                        <p className="mt-1.5 whitespace-pre-wrap text-[#9AA4B2]">{hit.snippet}</p>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>

            {/* Wiki Browser */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
              <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-4">
                <h4 className="mb-3 text-xs font-semibold uppercase tracking-[0.08em] text-[#9AA4B2]">
                  {t("SecondBrain.wikiPagesTitle")} ({wikiPages.length})
                </h4>
                <div className="space-y-1">
                  {wikiPages.map((p) => (
                    <button
                      key={p.path}
                      type="button"
                      onClick={() => setSelectedWikiPath(p.path)}
                      className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs transition ${
                        selectedWiki?.path === p.path
                          ? "border border-[#4F8CFF]/35 bg-[#0B0F17] text-[#E6EDF3]"
                          : "text-[#9AA4B2] hover:bg-[#0B0F17]/60 hover:text-[#E6EDF3]"
                      }`}
                    >
                      <span className="truncate font-mono">{p.path}</span>
                    </button>
                  ))}
                </div>
              </div>

              <div className="rounded-xl border border-white/[0.06] bg-[#141C2B] p-5 lg:col-span-3">
                {selectedWiki ? (
                  <pre className="max-h-[580px] overflow-auto whitespace-pre-wrap rounded-lg border border-white/[0.05] bg-[#0B0F17] p-4 font-mono text-xs leading-relaxed text-[#E6EDF3]">
                    {selectedWiki.content}
                  </pre>
                ) : (
                  <p className="text-sm text-[#9AA4B2]">{t("SecondBrain.emptyState")}</p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

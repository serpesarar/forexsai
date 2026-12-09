import { authenticatedFetch } from "./authenticatedFetch";
import { buildApiUrl } from "./base";

export interface BrainNodeItem {
  id: string;
  node_type: string;
  label: string;
  symbol?: string | null;
  evidence_class: string;
  status: string;
  valid_from?: string | null;
  valid_until?: string | null;
  metrics: Record<string, any>;
  summary: string;
  updated_at?: string;
}

export interface BrainEdgeItem {
  id: string;
  source_id: string;
  target_id: string;
  relation: string;
  weight: number;
  evidence_class: string;
  sample_n: number;
  avg_r?: number | null;
  win_rate?: number | null;
  valid_from?: string | null;
  valid_until?: string | null;
  metadata?: Record<string, any>;
}

export interface BrainGraphResponse {
  ok: boolean;
  nodes: BrainNodeItem[];
  edges: BrainEdgeItem[];
  stats: {
    node_count: number;
    edge_count: number;
    by_type: Record<string, number>;
    by_evidence_class: Record<string, number>;
  };
}

export interface BrainActivityEvent {
  id: string;
  event_ts: string;
  kind: string;
  severity: string;
  symbol?: string | null;
  title: string;
  detail: string;
  audit_hash?: string | null;
}

export interface NewsReactionItem {
  id: string;
  symbol: string;
  event_type: string;
  vix_bucket: string;
  sample_n: number;
  t50_median_min?: number | null;
  t80_median_min?: number | null;
  vol_halflife_min?: number | null;
  impulse_5m_abs_bp?: number | null;
  continuation_15m_rate?: number | null;
  continuation_60m_rate?: number | null;
  continuation_240m_rate?: number | null;
  drift_60m_bp?: number | null;
  drift_240m_bp?: number | null;
  placebo_cont_60m_rate?: number | null;
  placebo_drift_60m_bp?: number | null;
  bootstrap_p_val?: number | null;
  signature: string;
  evidence_class: string;
}

export interface LiveNewsPhaseItem {
  symbol: string;
  phase: string;
  active_event?: string | null;
  expected_t50_min?: number | null;
  expected_t80_min?: number | null;
  advice: string;
  recent_stories: Array<{ title: string; relevance?: number; age_min?: number | null; source?: string }>;
  profiles_available: number;
}

export interface HypothesisItem {
  id: string;
  title: string;
  symbol: string;
  category: string;
  rule_spec: string;
  status: string;
  evidence_class: string;
  gates_passed: number;
  gates_total: number;
  sample_n: number;
  is_avg_r?: number | null;
  oos_avg_r?: number | null;
  oos_wr?: number | null;
  h1_r?: number | null;
  h2_r?: number | null;
  spread_stress_r?: number | null;
  bootstrap_p_ev?: number | null;
  placebo_diff_r?: number | null;
  causality_ok: boolean;
  verdict_reason: string;
}

export interface CioDirectiveItem {
  id: string;
  decided_at: string;
  symbol: string;
  mode: string;
  action: string;
  lot_multiplier: number;
  confidence: number;
  regime: string;
  news_phase: string;
  active_strategies: Array<{
    id: string;
    label: string;
    status: string;
    evidence_class: string;
    wr?: number | null;
    avg_r?: number | null;
    sharpe?: number | null;
  }>;
  guardrails: Record<string, any>;
  reasoning: string;
  entry_price?: number | null;
  decision_hash?: string;
}

export interface ShadowScoreboard {
  execution_mode: string;
  total_decisions: number;
  resolved_decisions: number;
  shadow_wr?: number | null;
  shadow_avg_r?: number | null;
  bot_baseline_avg_r?: number | null;
  graduation_gates: {
    volume_150: boolean;
    positive_ev: boolean;
    chronological_halves: boolean;
    beats_or_matches_bot: boolean;
    guardrails_verified: boolean;
    explicit_user_live_opt_in: boolean;
  };
  graduation_score: number;
  graduation_total: number;
  eligible_for_live: boolean;
}

export interface LiveTrackedNewsItem {
  id: string;
  story_id: string;
  symbol: string;
  headline: string;
  event_type: string;
  source: string;
  relevance: number;
  seen_at: string;
  price_t0: number;
  ret_5m_bp?: number | null;
  ret_15m_bp?: number | null;
  ret_60m_bp?: number | null;
  ret_240m_bp?: number | null;
  status: string;
}

export interface AntigravityInboxItem {
  id: string;
  created_at: string;
  event_kind: string;
  symbol?: string | null;
  severity: string;
  headline: string;
  reviewed: boolean;
  antigravity_verdict?: string | null;
}

export interface BrainOverviewResponse {
  ok: boolean;
  ai_provider?: string;
  generated_at: string;
  antigravity?: {
    ai_provider: string;
    external_llm_apis_used: boolean;
    deepseek_enabled: boolean;
    kimi_enabled: boolean;
    claude_cli_used: boolean;
    unreviewed_events: number;
  };
  kpis: {
    total_nodes: number;
    total_edges: number;
    live_strategies: number;
    shadow_strategies: number;
    graveyard_x_count: number;
    total_episodes: number;
    news_profiles: number;
    rd_candidates: number;
    rd_graveyard: number;
    wiki_pages: number;
  };
  training: {
    status: string;
    progress_pct: number;
    current_stage: string;
    bars_processed: number;
    days_replayed: number;
    episodes_written: number;
    elapsed_s: number;
    finished_at?: string | null;
    error?: string | null;
  };
  scoreboard: ShadowScoreboard;
  directives: CioDirectiveItem[];
  alarms: Array<{
    symbol?: string | null;
    severity: string;
    code: string;
    message: string;
    decided_at?: string;
  }>;
}

export interface WikiPageItem {
  path: string;
  title: string;
  size_bytes: number;
  preview: string;
  content: string;
}

export interface WikiSearchHit {
  id: string;
  source_type: string;
  title: string;
  path: string;
  symbol?: string | null;
  evidence_class: string;
  status?: string | null;
  score: number;
  snippet: string;
}

async function fetchJson<T>(endpoint: string, init?: RequestInit): Promise<T> {
  const res = await authenticatedFetch(buildApiUrl(endpoint), {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} on ${endpoint}`);
  }
  return res.json() as Promise<T>;
}

export const secondBrainApi = {
  getOverview: () => fetchJson<BrainOverviewResponse>("/api/brain/overview"),
  getGraph: (symbol = "ALL", includeGraveyard = true) =>
    fetchJson<BrainGraphResponse>(
      `/api/brain/graph?symbol=${encodeURIComponent(symbol)}&include_graveyard=${includeGraveyard}&limit=160`
    ),
  getActivity: (limit = 60, kind = "ALL") =>
    fetchJson<{ ok: boolean; events: BrainActivityEvent[] }>(
      `/api/brain/activity?limit=${limit}&kind=${encodeURIComponent(kind)}`
    ),
  getNewsReactions: (symbol = "ALL") =>
    fetchJson<{
      ok: boolean;
      profiles: NewsReactionItem[];
      live_phases: LiveNewsPhaseItem[];
      live_tracked?: LiveTrackedNewsItem[];
    }>(`/api/brain/news-reactions?symbol=${encodeURIComponent(symbol)}`),
  getAntigravityInbox: () =>
    fetchJson<{ ok: boolean; ai_provider: string; unreviewed_count: number; pending_events: AntigravityInboxItem[] }>(
      "/api/brain/antigravity/inbox?unreviewed_only=true&limit=25"
    ),
  getHypotheses: () =>
    fetchJson<{ ok: boolean; total: number; candidates: HypothesisItem[]; graveyard: HypothesisItem[]; items: HypothesisItem[] }>(
      "/api/brain/hypotheses"
    ),
  getWiki: () => fetchJson<{ ok: boolean; count: number; pages: WikiPageItem[] }>("/api/brain/wiki"),
  searchWiki: (q: string) =>
    fetchJson<{ ok: boolean; query: string; count: number; results: WikiSearchHit[] }>(
      `/api/brain/wiki/search?q=${encodeURIComponent(q)}&limit=15`
    ),
  syncNow: () => fetchJson<{ ok: boolean }>("/api/brain/sync", { method: "POST" }),
  trainHistorical: () => fetchJson<{ ok: boolean; status: string }>("/api/brain/train-historical", { method: "POST" }),
  evaluateNow: () => fetchJson<{ ok: boolean }>("/api/brain/evaluate-now", { method: "POST" }),
};

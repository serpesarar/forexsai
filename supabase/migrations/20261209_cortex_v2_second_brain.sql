-- CORTEX v2: ForexSAI Institutional Second Brain
-- Temporal Knowledge Graph, Outcome-Weighted Trade Memory, News Reaction Lab,
-- Autonomous R&D Hypothesis Gate, and Guardrailed Meta-CIO Shadow Decisions.
-- All tables are strictly isolated from live signal execution tables.

CREATE TABLE IF NOT EXISTS public.cortex_v2_nodes (
    id TEXT PRIMARY KEY,
    node_type TEXT NOT NULL,           -- symbol | strategy | regime | news_event | lesson | danger_zone | pitfall
    label TEXT NOT NULL,
    symbol TEXT,
    evidence_class TEXT DEFAULT 'C',   -- A | B+ | B | B- | C+ | C | X
    status TEXT DEFAULT 'ACTIVE',      -- LIVE | SHADOW | CANDIDATE | GRAVEYARD | ACTIVE | ALERT
    valid_from TIMESTAMPTZ,
    valid_until TIMESTAMPTZ,
    metrics_json JSONB DEFAULT '{}'::jsonb,
    summary TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cortex_v2_nodes_type_sym
    ON public.cortex_v2_nodes (node_type, symbol);
CREATE INDEX IF NOT EXISTS idx_cortex_v2_nodes_class_status
    ON public.cortex_v2_nodes (evidence_class, status);

CREATE TABLE IF NOT EXISTS public.cortex_v2_edges (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES public.cortex_v2_nodes(id) ON DELETE CASCADE,
    target_id TEXT NOT NULL REFERENCES public.cortex_v2_nodes(id) ON DELETE CASCADE,
    relation TEXT NOT NULL,            -- PERFORMS_IN | FAILS_IN | TRIGGERED_BY | CONFLICTS_WITH | LEARNED_FROM | GUARDS
    weight DOUBLE PRECISION DEFAULT 0.0,
    evidence_class TEXT DEFAULT 'C',
    sample_n INTEGER DEFAULT 0,
    avg_r DOUBLE PRECISION,
    win_rate DOUBLE PRECISION,
    valid_from TIMESTAMPTZ,
    valid_until TIMESTAMPTZ,
    metadata_json JSONB DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cortex_v2_edges_src_tgt
    ON public.cortex_v2_edges (source_id, target_id);

CREATE TABLE IF NOT EXISTS public.cortex_v2_episodes (
    id TEXT PRIMARY KEY,
    episode_ts_utc TIMESTAMPTZ NOT NULL,
    symbol TEXT NOT NULL,
    source TEXT NOT NULL,              -- bot_trade | prediction_log | shadow_pattern | decider | historical_replay | news_event
    strategy_id TEXT,
    direction TEXT,
    regime TEXT,
    vix_level DOUBLE PRECISION,
    news_context TEXT,
    outcome TEXT,                      -- WIN | LOSS | EXPIRE | NEUTRAL | OPEN
    pnl_r DOUBLE PRECISION,
    pnl_bp DOUBLE PRECISION,
    mfe_r DOUBLE PRECISION,
    mae_r DOUBLE PRECISION,
    autopsy_tag TEXT,                  -- WIN_clean | WIN_lucky | LOSS_instant | LOSS_reversal | REGIME_MISMATCH | NEWS_SHOCK
    counterfactual_r DOUBLE PRECISION,
    payload_json JSONB DEFAULT '{}'::jsonb,
    prev_hash TEXT,
    entry_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cortex_v2_episodes_sym_ts
    ON public.cortex_v2_episodes (symbol, episode_ts_utc DESC);
CREATE INDEX IF NOT EXISTS idx_cortex_v2_episodes_source
    ON public.cortex_v2_episodes (source, outcome);

CREATE TABLE IF NOT EXISTS public.cortex_v2_news_reactions (
    id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    event_type TEXT NOT NULL,          -- CPI | NFP | FOMC | UNSCHEDULED_SHOCK | LIVE_STORY
    vix_bucket TEXT DEFAULT 'ALL',     -- ALL | LOW_VIX | ELEVATED_VIX | HIGH_VIX
    sample_n INTEGER NOT NULL DEFAULT 0,
    t50_median_min DOUBLE PRECISION,
    t80_median_min DOUBLE PRECISION,
    vol_halflife_min DOUBLE PRECISION,
    impulse_5m_abs_bp DOUBLE PRECISION,
    continuation_15m_rate DOUBLE PRECISION,
    continuation_60m_rate DOUBLE PRECISION,
    continuation_240m_rate DOUBLE PRECISION,
    drift_60m_bp DOUBLE PRECISION,
    drift_240m_bp DOUBLE PRECISION,
    placebo_cont_60m_rate DOUBLE PRECISION,
    placebo_drift_60m_bp DOUBLE PRECISION,
    bootstrap_p_val DOUBLE PRECISION,
    signature TEXT,                    -- SCHEDULED_DRIFT | SCHEDULED_WHIPSAW | UNSCHEDULED_REVERT | NEUTRAL
    evidence_class TEXT DEFAULT 'C',
    details_json JSONB DEFAULT '{}'::jsonb,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cortex_v2_news_sym_evt
    ON public.cortex_v2_news_reactions (symbol, event_type);

CREATE TABLE IF NOT EXISTS public.cortex_v2_hypotheses (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    symbol TEXT NOT NULL,
    category TEXT NOT NULL,            -- news_reaction | regime_guard | autopsy_filter | strategy_sizing
    rule_spec TEXT NOT NULL,
    status TEXT NOT NULL,              -- CANDIDATE_SHADOW | GRAVEYARD_X | TESTING | PROMOTED_LIVE
    evidence_class TEXT NOT NULL DEFAULT 'C',
    gates_passed INTEGER NOT NULL DEFAULT 0,
    gates_total INTEGER NOT NULL DEFAULT 6,
    sample_n INTEGER DEFAULT 0,
    is_avg_r DOUBLE PRECISION,
    oos_avg_r DOUBLE PRECISION,
    oos_wr DOUBLE PRECISION,
    h1_r DOUBLE PRECISION,
    h2_r DOUBLE PRECISION,
    spread_stress_r DOUBLE PRECISION,
    bootstrap_p_ev DOUBLE PRECISION,
    placebo_diff_r DOUBLE PRECISION,
    causality_ok BOOLEAN DEFAULT FALSE,
    verdict_reason TEXT,
    metrics_json JSONB DEFAULT '{}'::jsonb,
    evaluated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.cortex_v2_shadow_decisions (
    id TEXT PRIMARY KEY,
    decided_at TIMESTAMPTZ NOT NULL,
    symbol TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'SHADOW', -- SHADOW | LIVE_GUARDRAILED
    action TEXT NOT NULL,                -- ALLOCATE | REDUCE_HALF | PAUSE_DANGER_ZONE | WAIT_NEWS_ABSORPTION | SHADOW_BUY | SHADOW_SELL | HOLD
    lot_multiplier DOUBLE PRECISION DEFAULT 1.0,
    confidence DOUBLE PRECISION DEFAULT 0.0,
    regime TEXT,
    news_phase TEXT,
    active_strategies_json JSONB DEFAULT '[]'::jsonb,
    guardrails_json JSONB DEFAULT '{}'::jsonb,
    reasoning TEXT,
    entry_price DOUBLE PRECISION,
    resolved_outcome TEXT,
    resolved_r DOUBLE PRECISION,
    bot_baseline_r DOUBLE PRECISION,
    prev_hash TEXT,
    decision_hash TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_cortex_v2_shadow_sym_ts
    ON public.cortex_v2_shadow_decisions (symbol, decided_at DESC);

CREATE TABLE IF NOT EXISTS public.cortex_v2_activity (
    id TEXT PRIMARY KEY,
    event_ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    kind TEXT NOT NULL,                -- INGEST | RECALL | REFLECT | ALARM | HYPOTHESIS | TRAIN | CIO_DECISION
    severity TEXT NOT NULL DEFAULT 'info', -- info | positive | warning | critical
    symbol TEXT,
    title TEXT NOT NULL,
    detail TEXT,
    audit_hash TEXT
);

CREATE INDEX IF NOT EXISTS idx_cortex_v2_activity_ts
    ON public.cortex_v2_activity (event_ts DESC);

CREATE TABLE IF NOT EXISTS public.cortex_v2_live_news_tracking (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    headline TEXT NOT NULL,
    event_type TEXT DEFAULT 'LIVE_STORY',
    source TEXT DEFAULT '',
    relevance INTEGER DEFAULT 0,
    seen_at TIMESTAMPTZ NOT NULL,
    price_t0 DOUBLE PRECISION NOT NULL,
    ret_5m_bp DOUBLE PRECISION,
    ret_15m_bp DOUBLE PRECISION,
    ret_60m_bp DOUBLE PRECISION,
    ret_240m_bp DOUBLE PRECISION,
    t50_observed_min DOUBLE PRECISION,
    status TEXT DEFAULT 'TRACKING',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cortex_v2_live_news_sym_seen
    ON public.cortex_v2_live_news_tracking (symbol, seen_at DESC);

CREATE TABLE IF NOT EXISTS public.cortex_v2_antigravity_inbox (
    id TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event_kind TEXT NOT NULL,
    symbol TEXT,
    severity TEXT DEFAULT 'info',
    headline TEXT NOT NULL,
    payload_json JSONB DEFAULT '{}'::jsonb,
    reviewed BOOLEAN DEFAULT FALSE,
    reviewed_at TIMESTAMPTZ,
    antigravity_verdict TEXT
);

CREATE INDEX IF NOT EXISTS idx_cortex_v2_inbox_reviewed_ts
    ON public.cortex_v2_antigravity_inbox (reviewed, created_at DESC);

-- Row Level Security: locked down; service_role bypasses RLS automatically, zero anonymous access.
ALTER TABLE public.cortex_v2_nodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cortex_v2_edges ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cortex_v2_episodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cortex_v2_news_reactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cortex_v2_hypotheses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cortex_v2_shadow_decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cortex_v2_activity ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cortex_v2_live_news_tracking ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cortex_v2_antigravity_inbox ENABLE ROW LEVEL SECURITY;

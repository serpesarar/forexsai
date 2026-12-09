"""Data contracts, constants, and tamper-evident SHA-256 chain helpers for CORTEX v2."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

# Strictly Antigravity-only AI engine policy (no DeepSeek, no Kimi, no Claude CLI in CORTEX v2)
AI_BRAIN_PROVIDER: str = "ANTIGRAVITY_ONLY"
FORBIDDEN_LLM_PROVIDERS: tuple[str, ...] = ("deepseek", "kimi", "moonshot", "anthropic", "claude")

CANONICAL_SYMBOLS: tuple[str, ...] = (
    "NDX.INDX",
    "GDAXI.INDX",
    "XAUUSD",
    "USOIL.FOREX",
)

SYMBOL_ALIASES: dict[str, str] = {
    "NDX": "NDX.INDX",
    "NDX.INDX": "NDX.INDX",
    "NAS100": "NDX.INDX",
    "USTEC": "NDX.INDX",
    "USATECHIDXUSD": "NDX.INDX",
    "NQ": "NDX.INDX",
    "NASDAQ": "NDX.INDX",
    "GDAXI": "GDAXI.INDX",
    "GDAXI.INDX": "GDAXI.INDX",
    "GER40": "GDAXI.INDX",
    "DAX": "GDAXI.INDX",
    "DAX40": "GDAXI.INDX",
    "DEUIDXEUR": "GDAXI.INDX",
    "XAU": "XAUUSD",
    "XAUUSD": "XAUUSD",
    "GOLD": "XAUUSD",
    "GC": "XAUUSD",
    "USOIL": "USOIL.FOREX",
    "USOIL.FOREX": "USOIL.FOREX",
    "SPOTCRUDE": "USOIL.FOREX",
    "XTIUSD": "USOIL.FOREX",
    "CL.COMM": "USOIL.FOREX",
    "WTI": "USOIL.FOREX",
    "OIL": "USOIL.FOREX",
    "LIGHTCMDUSD": "USOIL.FOREX",
}

_SORTED_ALIASES: tuple[tuple[str, str], ...] = tuple(
    sorted(SYMBOL_ALIASES.items(), key=lambda kv: len(kv[0]), reverse=True)
)
_TOKEN_SPLIT_RE = re.compile(r"[^A-Z0-9\.]+")

EVIDENCE_RANK: dict[str, int] = {
    "A": 7,
    "A-": 6,
    "B+": 5,
    "B": 4,
    "B-": 3,
    "C+": 2,
    "C": 1,
    "C-": 0,
    "X": -1,
    "X*": -1,
}

# Go-live gate thresholds matching CLAUDE.md Rule #2
GO_LIVE_MIN_EVENTS: int = 150
GO_LIVE_BOOTSTRAP_PROB: float = 0.90
GO_LIVE_SPREAD_STRESS_MULT: float = 1.5
SHADOW_GRADUATION_MIN_DECISIONS: int = 150


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def normalize_symbol(raw: Optional[str]) -> Optional[str]:
    """Normalize any broker/research ticker into canonical ForexSAI symbol.

    Uses exact match first, then whole-token match, then longest-alias-first
    so short aliases like 'NDX' NEVER collide with '.INDX' in 'GDAXI.INDX'.
    """
    if not raw:
        return None
    key = str(raw).strip().upper()
    if key in SYMBOL_ALIASES:
        return SYMBOL_ALIASES[key]
    tokens = [tok for tok in _TOKEN_SPLIT_RE.split(key) if tok]
    for tok in tokens:
        if tok in SYMBOL_ALIASES:
            return SYMBOL_ALIASES[tok]
    # Check longest aliases with non-letter boundary guard (prevents NDX matching INDX)
    for alias, canon in _SORTED_ALIASES:
        if re.search(rf"(?<![A-Z0-9]){re.escape(alias)}(?![A-Z0-9])", key):
            return canon
    return key


def compute_audit_hash(payload: dict[str, Any], prev_hash: Optional[str] = None) -> str:
    """Compute tamper-evident SHA-256 hash chaining *prev_hash* and canonical JSON."""
    serialized = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    material = f"{prev_hash or 'GENESIS'}|{serialized}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


@dataclass
class BrainNode:
    id: str
    node_type: str  # symbol | strategy | regime | news_event | lesson | danger_zone | pitfall
    label: str
    symbol: Optional[str] = None
    evidence_class: str = "C"
    status: str = "ACTIVE"  # LIVE | SHADOW | CANDIDATE | GRAVEYARD | ACTIVE | ALERT
    valid_from: Optional[str] = None
    valid_until: Optional[str] = None
    metrics: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BrainEdge:
    id: str
    source_id: str
    target_id: str
    relation: str  # PERFORMS_IN | FAILS_IN | TRIGGERED_BY | CONFLICTS_WITH | LEARNED_FROM | GUARDS
    weight: float = 0.0
    evidence_class: str = "C"
    sample_n: int = 0
    avg_r: Optional[float] = None
    win_rate: Optional[float] = None
    valid_from: Optional[str] = None
    valid_until: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TradeEpisode:
    id: str
    episode_ts_utc: str
    symbol: str
    source: str
    strategy_id: Optional[str] = None
    direction: Optional[str] = None
    regime: Optional[str] = None
    vix_level: Optional[float] = None
    news_context: Optional[str] = None
    outcome: Optional[str] = None
    pnl_r: Optional[float] = None
    pnl_bp: Optional[float] = None
    mfe_r: Optional[float] = None
    mae_r: Optional[float] = None
    autopsy_tag: Optional[str] = None
    counterfactual_r: Optional[float] = None
    payload: dict[str, Any] = field(default_factory=dict)
    prev_hash: Optional[str] = None
    entry_hash: str = ""

    def seal(self, prev_hash: Optional[str] = None) -> "TradeEpisode":
        self.prev_hash = prev_hash
        body = {
            "id": self.id,
            "episode_ts_utc": self.episode_ts_utc,
            "symbol": self.symbol,
            "source": self.source,
            "strategy_id": self.strategy_id,
            "direction": self.direction,
            "outcome": self.outcome,
            "pnl_r": self.pnl_r,
            "autopsy_tag": self.autopsy_tag,
        }
        self.entry_hash = compute_audit_hash(body, prev_hash)
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class NewsReactionProfile:
    id: str
    symbol: str
    event_type: str  # CPI | NFP | FOMC | UNSCHEDULED_SHOCK
    vix_bucket: str = "ALL"
    sample_n: int = 0
    t50_median_min: Optional[float] = None
    t80_median_min: Optional[float] = None
    vol_halflife_min: Optional[float] = None
    impulse_5m_abs_bp: Optional[float] = None
    continuation_15m_rate: Optional[float] = None
    continuation_60m_rate: Optional[float] = None
    continuation_240m_rate: Optional[float] = None
    drift_60m_bp: Optional[float] = None
    drift_240m_bp: Optional[float] = None
    placebo_cont_60m_rate: Optional[float] = None
    placebo_drift_60m_bp: Optional[float] = None
    bootstrap_p_val: Optional[float] = None
    signature: str = "NEUTRAL"  # SCHEDULED_DRIFT | SCHEDULED_WHIPSAW | UNSCHEDULED_REVERT | NEUTRAL
    evidence_class: str = "C"
    details: dict[str, Any] = field(default_factory=dict)
    computed_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HypothesisResult:
    id: str
    title: str
    symbol: str
    category: str
    rule_spec: str
    status: str  # CANDIDATE_SHADOW | GRAVEYARD_X | TESTING | PROMOTED_LIVE
    evidence_class: str = "C"
    gates_passed: int = 0
    gates_total: int = 6
    sample_n: int = 0
    is_avg_r: Optional[float] = None
    oos_avg_r: Optional[float] = None
    oos_wr: Optional[float] = None
    h1_r: Optional[float] = None
    h2_r: Optional[float] = None
    spread_stress_r: Optional[float] = None
    bootstrap_p_ev: Optional[float] = None
    placebo_diff_r: Optional[float] = None
    causality_ok: bool = False
    verdict_reason: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)
    evaluated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ShadowDecision:
    id: str
    decided_at: str
    symbol: str
    mode: str  # SHADOW | LIVE_GUARDRAILED
    action: str  # ALLOCATE | REDUCE_HALF | PAUSE_DANGER_ZONE | WAIT_NEWS_ABSORPTION | SHADOW_BUY | SHADOW_SELL | HOLD
    lot_multiplier: float = 1.0
    confidence: float = 0.0
    regime: str = "UNKNOWN"
    news_phase: str = "CLEAR"
    active_strategies: list[dict[str, Any]] = field(default_factory=list)
    guardrails: dict[str, Any] = field(default_factory=dict)
    reasoning: str = ""
    entry_price: Optional[float] = None
    resolved_outcome: Optional[str] = None
    resolved_r: Optional[float] = None
    bot_baseline_r: Optional[float] = None
    prev_hash: Optional[str] = None
    decision_hash: str = ""

    def seal(self, prev_hash: Optional[str] = None) -> "ShadowDecision":
        self.prev_hash = prev_hash
        body = {
            "id": self.id,
            "decided_at": self.decided_at,
            "symbol": self.symbol,
            "mode": self.mode,
            "action": self.action,
            "lot_multiplier": round(self.lot_multiplier, 4),
            "regime": self.regime,
            "news_phase": self.news_phase,
            "entry_price": self.entry_price,
        }
        self.decision_hash = compute_audit_hash(body, prev_hash)
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BrainActivity:
    id: str
    kind: str  # INGEST | RECALL | REFLECT | ALARM | HYPOTHESIS | TRAIN | CIO_DECISION
    title: str
    detail: str = ""
    severity: str = "info"  # info | positive | warning | critical
    symbol: Optional[str] = None
    event_ts: str = field(default_factory=utc_now_iso)
    audit_hash: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify_trade_autopsy(
    outcome: Optional[str],
    mfe_r: Optional[float],
    mae_r: Optional[float],
    pnl_r: Optional[float] = None,
    regime_mismatch: bool = False,
    news_shock: bool = False,
) -> str:
    """Classify a resolved trade path into an actionable autopsy tag."""
    if news_shock and (outcome == "LOSS" or (pnl_r is not None and pnl_r < 0)):
        return "NEWS_SHOCK"
    if regime_mismatch and (outcome == "LOSS" or (pnl_r is not None and pnl_r < 0)):
        return "REGIME_MISMATCH"
    norm = (outcome or "").upper()
    if norm in ("WIN", "COMPLETED"):
        if mae_r is not None and mae_r >= 0.80:
            return "WIN_lucky"
        return "WIN_clean"
    if norm in ("LOSS", "STOPPED"):
        if mfe_r is not None and mfe_r >= 0.60:
            return "LOSS_reversal"
        if mfe_r is not None and mfe_r < 0.25:
            return "LOSS_instant"
        return "LOSS_standard"
    if norm == "EXPIRE":
        return "TIME_EXPIRE"
    return "OPEN_OR_NEUTRAL"

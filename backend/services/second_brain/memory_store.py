"""Hybrid Memory Store for CORTEX v2: Local SQLite (WAL) + Karpathy LLM Wiki + QMD Hybrid Recall.

Design inspirations:
  - getzep/graphiti: Temporal knowledge graph edges with valid_from / valid_until windows
  - mnemox-ai/tradememory-protocol: 5-layer Outcome-Weighted Memory + SHA-256 tamper-evident chain
  - Karpathy LLM Wiki + tobi/qmd: Self-maintained Markdown wiki + local BM25 + token-coverage
    + evidence-class re-ranked hybrid search (zero external API keys required)
  - Optional Supabase mirror (fail-open; never breaks if offline or migration not applied yet)
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import sqlite3
import threading
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .schema import (
    BrainActivity,
    BrainEdge,
    BrainNode,
    CANONICAL_SYMBOLS,
    EVIDENCE_RANK,
    HypothesisResult,
    NewsReactionProfile,
    ShadowDecision,
    TradeEpisode,
    utc_now_iso,
)

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "second_brain"  # backend-relative (Railway root = backend/)
DEFAULT_DB_PATH = Path(os.getenv("CORTEX_V2_DB_PATH") or (DEFAULT_DATA_DIR / "cortex_v2.db"))
# Which process wrote a shadow decision. Railway's disk is wiped on every deploy, so its decisions
# are mirrored to Supabase and restored on start; the writer tag keeps the Mac's local experiments
# out of production's graduation scoreboard (2026-12-09 audit).
CORTEX_WRITER: str = os.getenv("CORTEX_V2_WRITER") or ("railway" if os.getenv("RAILWAY_ENVIRONMENT") else "local")
DEFAULT_WIKI_DIR = DEFAULT_DATA_DIR / "wiki"

_TR_FOLD = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosucgiosu")
_TOKEN_RE = re.compile(r"[a-zA-Z0-9_+\-]{2,}")
_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "how", "many", "what", "when", "does", "why",
    "bir", "ve", "ile", "icin", "olan", "daha", "gibi", "ama", "veya", "her",
    "son", "var", "yok", "bu", "su", "tum", "ise", "cok", "kac", "nasil", "neden",
    "hangi", "ne", "zaman", "sure", "surer", "dakika", "dk",
})


def _parse_json(val: Any, fallback: Any) -> Any:
    if isinstance(val, (dict, list)):
        return val
    try:
        return json.loads(val) if val else fallback
    except Exception:
        return fallback


def _fold_tr(text: str) -> str:
    return text.translate(_TR_FOLD).lower()


def _tokenize(text: str) -> list[str]:
    if not text:
        return []
    tokens = _TOKEN_RE.findall(_fold_tr(text))
    return [t for t in tokens if t not in _STOPWORDS]


class SecondBrainStore:
    """Thread-safe SQLite + Markdown Wiki + QMD-style local hybrid search store."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        wiki_dir: Optional[Path] = None,
        enable_supabase_mirror: bool = False,
    ) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.wiki_dir = Path(wiki_dir) if wiki_dir else DEFAULT_WIKI_DIR
        self.enable_supabase_mirror = enable_supabase_mirror or (
            os.getenv("CORTEX_V2_SUPABASE_MIRROR", "0") == "1"
        )
        self._lock = threading.RLock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.wiki_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            with self._connect() as conn:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS nodes (
                        id TEXT PRIMARY KEY,
                        node_type TEXT NOT NULL,
                        label TEXT NOT NULL,
                        symbol TEXT,
                        evidence_class TEXT DEFAULT 'C',
                        status TEXT DEFAULT 'ACTIVE',
                        valid_from TEXT,
                        valid_until TEXT,
                        metrics_json TEXT DEFAULT '{}',
                        summary TEXT DEFAULT '',
                        updated_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_nodes_type_sym ON nodes(node_type, symbol);

                    CREATE TABLE IF NOT EXISTS edges (
                        id TEXT PRIMARY KEY,
                        source_id TEXT NOT NULL,
                        target_id TEXT NOT NULL,
                        relation TEXT NOT NULL,
                        weight REAL DEFAULT 0.0,
                        evidence_class TEXT DEFAULT 'C',
                        sample_n INTEGER DEFAULT 0,
                        avg_r REAL,
                        win_rate REAL,
                        valid_from TEXT,
                        valid_until TEXT,
                        metadata_json TEXT DEFAULT '{}',
                        updated_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_edges_src_tgt ON edges(source_id, target_id);

                    CREATE TABLE IF NOT EXISTS episodes (
                        id TEXT PRIMARY KEY,
                        episode_ts_utc TEXT NOT NULL,
                        symbol TEXT NOT NULL,
                        source TEXT NOT NULL,
                        strategy_id TEXT,
                        direction TEXT,
                        regime TEXT,
                        vix_level REAL,
                        news_context TEXT,
                        outcome TEXT,
                        pnl_r REAL,
                        pnl_bp REAL,
                        mfe_r REAL,
                        mae_r REAL,
                        autopsy_tag TEXT,
                        counterfactual_r REAL,
                        payload_json TEXT DEFAULT '{}',
                        prev_hash TEXT,
                        entry_hash TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_episodes_sym_ts ON episodes(symbol, episode_ts_utc DESC);
                    CREATE INDEX IF NOT EXISTS idx_episodes_src_out ON episodes(source, outcome);

                    CREATE TABLE IF NOT EXISTS news_reactions (
                        id TEXT PRIMARY KEY,
                        symbol TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        vix_bucket TEXT DEFAULT 'ALL',
                        sample_n INTEGER DEFAULT 0,
                        t50_median_min REAL,
                        t80_median_min REAL,
                        vol_halflife_min REAL,
                        impulse_5m_abs_bp REAL,
                        continuation_15m_rate REAL,
                        continuation_60m_rate REAL,
                        continuation_240m_rate REAL,
                        drift_60m_bp REAL,
                        drift_240m_bp REAL,
                        placebo_cont_60m_rate REAL,
                        placebo_drift_60m_bp REAL,
                        bootstrap_p_val REAL,
                        signature TEXT DEFAULT 'NEUTRAL',
                        evidence_class TEXT DEFAULT 'C',
                        details_json TEXT DEFAULT '{}',
                        computed_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_news_sym_evt ON news_reactions(symbol, event_type);

                    CREATE TABLE IF NOT EXISTS hypotheses (
                        id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        symbol TEXT NOT NULL,
                        category TEXT NOT NULL,
                        rule_spec TEXT NOT NULL,
                        status TEXT NOT NULL,
                        evidence_class TEXT DEFAULT 'C',
                        gates_passed INTEGER DEFAULT 0,
                        gates_total INTEGER DEFAULT 6,
                        sample_n INTEGER DEFAULT 0,
                        is_avg_r REAL,
                        oos_avg_r REAL,
                        oos_wr REAL,
                        h1_r REAL,
                        h2_r REAL,
                        spread_stress_r REAL,
                        bootstrap_p_ev REAL,
                        placebo_diff_r REAL,
                        causality_ok INTEGER DEFAULT 0,
                        verdict_reason TEXT DEFAULT '',
                        metrics_json TEXT DEFAULT '{}',
                        evaluated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS shadow_decisions (
                        id TEXT PRIMARY KEY,
                        decided_at TEXT NOT NULL,
                        symbol TEXT NOT NULL,
                        mode TEXT NOT NULL DEFAULT 'SHADOW',
                        action TEXT NOT NULL,
                        lot_multiplier REAL DEFAULT 1.0,
                        confidence REAL DEFAULT 0.0,
                        regime TEXT DEFAULT 'UNKNOWN',
                        news_phase TEXT DEFAULT 'CLEAR',
                        active_strategies_json TEXT DEFAULT '[]',
                        guardrails_json TEXT DEFAULT '{}',
                        reasoning TEXT DEFAULT '',
                        entry_price REAL,
                        resolved_outcome TEXT,
                        resolved_r REAL,
                        bot_baseline_r REAL,
                        prev_hash TEXT,
                        decision_hash TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_shadow_sym_ts ON shadow_decisions(symbol, decided_at DESC);

                    CREATE TABLE IF NOT EXISTS activity (
                        id TEXT PRIMARY KEY,
                        event_ts TEXT NOT NULL,
                        kind TEXT NOT NULL,
                        severity TEXT NOT NULL DEFAULT 'info',
                        symbol TEXT,
                        title TEXT NOT NULL,
                        detail TEXT DEFAULT '',
                        audit_hash TEXT
                    );
                    CREATE INDEX IF NOT EXISTS idx_activity_ts ON activity(event_ts DESC);

                    CREATE TABLE IF NOT EXISTS brain_meta (
                        key TEXT PRIMARY KEY,
                        value_json TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS live_news_tracking (
                        id TEXT PRIMARY KEY,
                        story_id TEXT NOT NULL,
                        symbol TEXT NOT NULL,
                        headline TEXT NOT NULL,
                        event_type TEXT DEFAULT 'LIVE_STORY',
                        source TEXT DEFAULT '',
                        relevance INTEGER DEFAULT 0,
                        seen_at TEXT NOT NULL,
                        price_t0 REAL NOT NULL,
                        ret_5m_bp REAL,
                        ret_15m_bp REAL,
                        ret_60m_bp REAL,
                        ret_240m_bp REAL,
                        t50_observed_min REAL,
                        status TEXT DEFAULT 'TRACKING',
                        updated_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_live_news_status ON live_news_tracking(status, seen_at DESC);

                    CREATE TABLE IF NOT EXISTS antigravity_inbox (
                        id TEXT PRIMARY KEY,
                        created_at TEXT NOT NULL,
                        event_kind TEXT NOT NULL,      -- BREAKING_NEWS | PRICE_SHOCK | CLOSED_TRADE | REGIME_SHIFT | SHADOW_DRIFT
                        symbol TEXT,
                        severity TEXT DEFAULT 'info',
                        headline TEXT NOT NULL,
                        payload_json TEXT DEFAULT '{}',
                        reviewed INTEGER DEFAULT 0,
                        reviewed_at TEXT,
                        antigravity_verdict TEXT
                    );
                    CREATE INDEX IF NOT EXISTS idx_ag_inbox_rev ON antigravity_inbox(reviewed, created_at DESC);
                    """
                )

    # ── Meta key-value state ──────────────────────────────────────────────────
    def set_meta(self, key: str, value: Any) -> None:
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO brain_meta(key, value_json, updated_at) VALUES (?, ?, ?)",
                    (key, json.dumps(value, default=str, ensure_ascii=False), utc_now_iso()),
                )

    def get_meta(self, key: str, default: Any = None) -> Any:
        with self._lock:
            with self._connect() as conn:
                row = conn.execute("SELECT value_json FROM brain_meta WHERE key = ?", (key,)).fetchone()
                if not row:
                    return default
                try:
                    return json.loads(row["value_json"])
                except Exception:
                    return default

    # ── Temporal Knowledge Graph (Nodes & Edges) ──────────────────────────────
    def upsert_nodes(self, nodes: list[BrainNode]) -> int:
        if not nodes:
            return 0
        with self._lock:
            with self._connect() as conn:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO nodes(
                        id, node_type, label, symbol, evidence_class, status,
                        valid_from, valid_until, metrics_json, summary, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            n.id, n.node_type, n.label, n.symbol, n.evidence_class,
                            n.status, n.valid_from, n.valid_until,
                            json.dumps(n.metrics, default=str, ensure_ascii=False),
                            n.summary, n.updated_at or utc_now_iso(),
                        )
                        for n in nodes
                    ],
                )
        self._mirror_supabase("cortex_v2_nodes", [
            {
                "id": n.id, "node_type": n.node_type, "label": n.label, "symbol": n.symbol,
                "evidence_class": n.evidence_class, "status": n.status,
                "valid_from": n.valid_from, "valid_until": n.valid_until,
                "metrics_json": n.metrics, "summary": n.summary,
            }
            for n in nodes
        ])
        return len(nodes)

    def upsert_edges(self, edges: list[BrainEdge]) -> int:
        if not edges:
            return 0
        with self._lock:
            with self._connect() as conn:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO edges(
                        id, source_id, target_id, relation, weight, evidence_class,
                        sample_n, avg_r, win_rate, valid_from, valid_until,
                        metadata_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            e.id, e.source_id, e.target_id, e.relation, e.weight,
                            e.evidence_class, e.sample_n, e.avg_r, e.win_rate,
                            e.valid_from, e.valid_until,
                            json.dumps(e.metadata, default=str, ensure_ascii=False),
                            e.updated_at or utc_now_iso(),
                        )
                        for e in edges
                    ],
                )
        return len(edges)

    def get_graph(
        self,
        symbol: Optional[str] = None,
        node_types: Optional[list[str]] = None,
        include_graveyard: bool = True,
        limit_nodes: int = 250,
    ) -> dict[str, Any]:
        with self._lock:
            with self._connect() as conn:
                clauses: list[str] = []
                params: list[Any] = []
                if symbol and symbol.upper() != "ALL":
                    clauses.append("(symbol = ? OR symbol IS NULL OR node_type = 'symbol')")
                    params.append(symbol)
                if node_types:
                    placeholders = ",".join("?" for _ in node_types)
                    clauses.append(f"node_type IN ({placeholders})")
                    params.extend(node_types)
                if not include_graveyard:
                    clauses.append("evidence_class NOT IN ('X', 'X*')")
                where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                node_rows = conn.execute(
                    f"""SELECT * FROM nodes {where}
                    ORDER BY CASE node_type
                        WHEN 'symbol' THEN 1
                        WHEN 'regime' THEN 2
                        WHEN 'danger_zone' THEN 3
                        WHEN 'news_event' THEN 4
                        WHEN 'strategy' THEN 5
                        WHEN 'lesson' THEN 6
                        ELSE 7
                    END ASC, updated_at DESC LIMIT ?""",
                    [*params, limit_nodes],
                ).fetchall()
                nodes = []
                node_ids: set[str] = set()
                for r in node_rows:
                    node_ids.add(r["id"])
                    nodes.append({
                        "id": r["id"],
                        "node_type": r["node_type"],
                        "label": r["label"],
                        "symbol": r["symbol"],
                        "evidence_class": r["evidence_class"],
                        "status": r["status"],
                        "valid_from": r["valid_from"],
                        "valid_until": r["valid_until"],
                        "metrics": json.loads(r["metrics_json"] or "{}"),
                        "summary": r["summary"],
                        "updated_at": r["updated_at"],
                    })

                edges = []
                if node_ids:
                    edge_rows = conn.execute("SELECT * FROM edges ORDER BY abs(weight) DESC LIMIT 600").fetchall()
                    for er in edge_rows:
                        if er["source_id"] in node_ids and er["target_id"] in node_ids:
                            edges.append({
                                "id": er["id"],
                                "source_id": er["source_id"],
                                "target_id": er["target_id"],
                                "relation": er["relation"],
                                "weight": er["weight"],
                                "evidence_class": er["evidence_class"],
                                "sample_n": er["sample_n"],
                                "avg_r": er["avg_r"],
                                "win_rate": er["win_rate"],
                                "valid_from": er["valid_from"],
                                "valid_until": er["valid_until"],
                                "metadata": json.loads(er["metadata_json"] or "{}"),
                            })

                by_type = Counter(n["node_type"] for n in nodes)
                by_class = Counter(n["evidence_class"] for n in nodes)
                return {
                    "nodes": nodes,
                    "edges": edges,
                    "stats": {
                        "node_count": len(nodes),
                        "edge_count": len(edges),
                        "by_type": dict(by_type),
                        "by_evidence_class": dict(by_class),
                    },
                }

    # ── Outcome-Weighted Episodic Trade Memory (SHA-256 chained) ──────────────
    def _last_episode_hash(self, conn: sqlite3.Connection) -> Optional[str]:
        row = conn.execute(
            "SELECT entry_hash FROM episodes ORDER BY created_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
        return row["entry_hash"] if row else None

    def upsert_episodes(self, episodes: list[TradeEpisode]) -> int:
        if not episodes:
            return 0
        now_iso = utc_now_iso()
        with self._lock:
            with self._connect() as conn:
                prev_hash = self._last_episode_hash(conn)
                rows_to_insert = []
                for ep in episodes:
                    if not ep.entry_hash:
                        ep.seal(prev_hash)
                    prev_hash = ep.entry_hash
                    rows_to_insert.append((
                        ep.id, ep.episode_ts_utc, ep.symbol, ep.source, ep.strategy_id,
                        ep.direction, ep.regime, ep.vix_level, ep.news_context, ep.outcome,
                        ep.pnl_r, ep.pnl_bp, ep.mfe_r, ep.mae_r, ep.autopsy_tag,
                        ep.counterfactual_r,
                        json.dumps(ep.payload, default=str, ensure_ascii=False),
                        ep.prev_hash, ep.entry_hash, now_iso,
                    ))
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO episodes(
                        id, episode_ts_utc, symbol, source, strategy_id, direction,
                        regime, vix_level, news_context, outcome, pnl_r, pnl_bp,
                        mfe_r, mae_r, autopsy_tag, counterfactual_r, payload_json,
                        prev_hash, entry_hash, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows_to_insert,
                )
        return len(episodes)

    def recall_outcome_weighted_episodes(
        self,
        symbol: str,
        regime: Optional[str] = None,
        news_context: Optional[str] = None,
        sources: Optional[list[str]] = None,
        limit: int = 30,
    ) -> dict[str, Any]:
        """Outcome-Weighted Memory recall inspired by tradememory-protocol.

        Weights past episodes by context match (regime/news), recency decay,
        and outcome clarity (resolved R). Never invents edge when sample is thin.
        """
        with self._lock:
            with self._connect() as conn:
                if sources:
                    ph = ",".join("?" for _ in sources)
                    rows = conn.execute(
                        f"""
                        SELECT * FROM episodes
                        WHERE symbol = ?
                          AND source IN ({ph})
                          AND outcome IN ('WIN', 'LOSS', 'EXPIRE', 'COMPLETED', 'STOPPED')
                        ORDER BY episode_ts_utc DESC LIMIT 1500
                        """,
                        (symbol, *sources),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT * FROM episodes
                        WHERE symbol = ? AND outcome IN ('WIN', 'LOSS', 'EXPIRE', 'COMPLETED', 'STOPPED')
                        ORDER BY episode_ts_utc DESC LIMIT 1500
                        """,
                        (symbol,),
                    ).fetchall()

        if not rows:
            return {
                "symbol": symbol,
                "matched_n": 0,
                "weighted_wr": None,
                "weighted_avg_r": None,
                "autopsy_breakdown": {},
                "recent_episodes": [],
            }

        scored: list[tuple[float, dict[str, Any]]] = []
        now = datetime.now(timezone.utc)
        for r in rows:
            w = 1.0
            if regime and r["regime"]:
                w *= 2.0 if str(r["regime"]).upper() == str(regime).upper() else 0.5
            if news_context and r["news_context"]:
                w *= 1.8 if str(r["news_context"]).upper() == str(news_context).upper() else 0.7
            # Exponential recency decay (half-life ~180 days)
            try:
                ts = datetime.fromisoformat(str(r["episode_ts_utc"]).replace("Z", "+00:00"))
                age_days = max(0.0, (now - ts).total_seconds() / 86400.0)
                w *= math.exp(-age_days / 260.0)
            except Exception:
                pass
            item = {
                "id": r["id"],
                "episode_ts_utc": r["episode_ts_utc"],
                "source": r["source"],
                "strategy_id": r["strategy_id"],
                "direction": r["direction"],
                "regime": r["regime"],
                "news_context": r["news_context"],
                "outcome": r["outcome"],
                "pnl_r": r["pnl_r"],
                "pnl_bp": r["pnl_bp"],
                "autopsy_tag": r["autopsy_tag"],
                "weight": round(w, 4),
            }
            scored.append((w, item))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = [item for _, item in scored[: max(limit, 50)]]
        w_sum = sum(it["weight"] for it in top) or 1.0
        win_w = sum(it["weight"] for it in top if str(it["outcome"]).upper() in ("WIN", "COMPLETED"))
        r_vals = [(it["weight"], it["pnl_r"]) for it in top if it["pnl_r"] is not None]
        w_avg_r = (
            sum(w * r for w, r in r_vals) / sum(w for w, _ in r_vals)
            if r_vals else None
        )
        autopsy_counts = Counter(it["autopsy_tag"] or "UNKNOWN" for it in top)
        return {
            "symbol": symbol,
            "matched_n": len(top),
            "weighted_wr": round(win_w / w_sum, 4),
            "weighted_avg_r": round(w_avg_r, 4) if w_avg_r is not None else None,
            "autopsy_breakdown": dict(autopsy_counts),
            "recent_episodes": top[:limit],
        }

    def get_episode_stats(self) -> dict[str, Any]:
        with self._lock:
            with self._connect() as conn:
                total = conn.execute("SELECT COUNT(*) AS c FROM episodes").fetchone()["c"]
                by_sym = conn.execute(
                    """
                    SELECT symbol, COUNT(*) AS n,
                           SUM(CASE WHEN UPPER(outcome) IN ('WIN', 'COMPLETED') THEN 1 ELSE 0 END) AS wins,
                           SUM(CASE WHEN UPPER(outcome) IN ('LOSS', 'STOPPED') THEN 1 ELSE 0 END) AS losses,
                           AVG(pnl_r) AS avg_r
                    FROM episodes GROUP BY symbol
                    """
                ).fetchall()
                by_autopsy = conn.execute(
                    "SELECT autopsy_tag, COUNT(*) AS n FROM episodes GROUP BY autopsy_tag ORDER BY n DESC"
                ).fetchall()
                return {
                    "total_episodes": total,
                    "by_symbol": [
                        {
                            "symbol": r["symbol"],
                            "n": r["n"],
                            "wins": r["wins"] or 0,
                            "losses": r["losses"] or 0,
                            "avg_r": round(r["avg_r"], 4) if r["avg_r"] is not None else None,
                        }
                        for r in by_sym
                    ],
                    "by_autopsy_tag": {
                        (r["autopsy_tag"] or "UNCLASSIFIED"): r["n"] for r in by_autopsy
                    },
                }

    # ── News Reaction Speed Profiles ──────────────────────────────────────────
    def upsert_news_reactions(self, profiles: list[NewsReactionProfile]) -> int:
        if not profiles:
            return 0
        with self._lock:
            with self._connect() as conn:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO news_reactions(
                        id, symbol, event_type, vix_bucket, sample_n,
                        t50_median_min, t80_median_min, vol_halflife_min,
                        impulse_5m_abs_bp, continuation_15m_rate, continuation_60m_rate,
                        continuation_240m_rate, drift_60m_bp, drift_240m_bp,
                        placebo_cont_60m_rate, placebo_drift_60m_bp, bootstrap_p_val,
                        signature, evidence_class, details_json, computed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            p.id, p.symbol, p.event_type, p.vix_bucket, p.sample_n,
                            p.t50_median_min, p.t80_median_min, p.vol_halflife_min,
                            p.impulse_5m_abs_bp, p.continuation_15m_rate, p.continuation_60m_rate,
                            p.continuation_240m_rate, p.drift_60m_bp, p.drift_240m_bp,
                            p.placebo_cont_60m_rate, p.placebo_drift_60m_bp, p.bootstrap_p_val,
                            p.signature, p.evidence_class,
                            json.dumps(p.details, default=str, ensure_ascii=False),
                            p.computed_at or utc_now_iso(),
                        )
                        for p in profiles
                    ],
                )
        return len(profiles)

    def list_news_reactions(self, symbol: Optional[str] = None) -> list[dict[str, Any]]:
        with self._lock:
            with self._connect() as conn:
                if symbol and symbol.upper() != "ALL":
                    rows = conn.execute(
                        "SELECT * FROM news_reactions WHERE symbol = ? ORDER BY event_type, vix_bucket",
                        (symbol,),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM news_reactions ORDER BY symbol, event_type, vix_bucket"
                    ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["details"] = json.loads(d.pop("details_json", "{}") or "{}")
            out.append(d)
        return out

    # ── Autonomous R&D Hypotheses ─────────────────────────────────────────────
    def upsert_hypotheses(self, items: list[HypothesisResult]) -> int:
        if not items:
            return 0
        with self._lock:
            with self._connect() as conn:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO hypotheses(
                        id, title, symbol, category, rule_spec, status, evidence_class,
                        gates_passed, gates_total, sample_n, is_avg_r, oos_avg_r, oos_wr,
                        h1_r, h2_r, spread_stress_r, bootstrap_p_ev, placebo_diff_r,
                        causality_ok, verdict_reason, metrics_json, evaluated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            h.id, h.title, h.symbol, h.category, h.rule_spec, h.status,
                            h.evidence_class, h.gates_passed, h.gates_total, h.sample_n,
                            h.is_avg_r, h.oos_avg_r, h.oos_wr, h.h1_r, h.h2_r,
                            h.spread_stress_r, h.bootstrap_p_ev, h.placebo_diff_r,
                            1 if h.causality_ok else 0, h.verdict_reason,
                            json.dumps(h.metrics, default=str, ensure_ascii=False),
                            h.evaluated_at or utc_now_iso(),
                        )
                        for h in items
                    ],
                )
        return len(items)

    def list_hypotheses(self, status: Optional[str] = None) -> list[dict[str, Any]]:
        with self._lock:
            with self._connect() as conn:
                if status:
                    rows = conn.execute(
                        "SELECT * FROM hypotheses WHERE status = ? ORDER BY gates_passed DESC, oos_avg_r DESC",
                        (status,),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM hypotheses ORDER BY gates_passed DESC, oos_avg_r DESC"
                    ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["causality_ok"] = bool(d["causality_ok"])
            d["metrics"] = json.loads(d.pop("metrics_json", "{}") or "{}")
            out.append(d)
        return out

    # ── Meta-CIO Shadow Decisions (SHA-256 chained) ───────────────────────────
    def record_shadow_decision(self, decision: ShadowDecision) -> ShadowDecision:
        with self._lock:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT decision_hash FROM shadow_decisions ORDER BY decided_at DESC, rowid DESC LIMIT 1"
                ).fetchone()
                prev_hash = row["decision_hash"] if row else None
                decision.guardrails = {**(decision.guardrails or {}), "writer": CORTEX_WRITER}
                if not decision.decision_hash:
                    decision.seal(prev_hash)
                conn.execute(
                    """
                    INSERT OR REPLACE INTO shadow_decisions(
                        id, decided_at, symbol, mode, action, lot_multiplier, confidence,
                        regime, news_phase, active_strategies_json, guardrails_json,
                        reasoning, entry_price, resolved_outcome, resolved_r,
                        bot_baseline_r, prev_hash, decision_hash
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        decision.id, decision.decided_at, decision.symbol, decision.mode,
                        decision.action, decision.lot_multiplier, decision.confidence,
                        decision.regime, decision.news_phase,
                        json.dumps(decision.active_strategies, default=str, ensure_ascii=False),
                        json.dumps(decision.guardrails, default=str, ensure_ascii=False),
                        decision.reasoning, decision.entry_price,
                        decision.resolved_outcome, decision.resolved_r, decision.bot_baseline_r,
                        decision.prev_hash, decision.decision_hash,
                    ),
                )
        self.mirror_shadow_decision(decision.id)
        return decision

    def _shadow_mirror_enabled(self) -> bool:
        return self.enable_supabase_mirror or CORTEX_WRITER == "railway"

    def mirror_shadow_decision(self, decision_id: str) -> int:
        """Upsert one shadow decision to Supabase so the scoreboard survives redeploys."""
        if not self._shadow_mirror_enabled():
            return 0
        with self._lock:
            with self._connect() as conn:
                r = conn.execute("SELECT * FROM shadow_decisions WHERE id = ?", (decision_id,)).fetchone()
        if r is None:
            return 0
        return self._mirror_supabase("cortex_v2_shadow_decisions", [{
            "id": r["id"], "decided_at": r["decided_at"], "symbol": r["symbol"],
            "mode": r["mode"], "action": r["action"], "lot_multiplier": r["lot_multiplier"],
            "confidence": r["confidence"], "regime": r["regime"], "news_phase": r["news_phase"],
            "active_strategies_json": _parse_json(r["active_strategies_json"], []),
            "guardrails_json": _parse_json(r["guardrails_json"], {}),
            "reasoning": r["reasoning"], "entry_price": r["entry_price"],
            "resolved_outcome": r["resolved_outcome"], "resolved_r": r["resolved_r"],
            "bot_baseline_r": r["bot_baseline_r"], "prev_hash": r["prev_hash"],
            "decision_hash": r["decision_hash"],
        }], force=True)

    def restore_shadow_decisions_from_supabase(self, limit: int = 5000) -> int:
        """On an empty local DB, reload this writer's own decisions from Supabase (fail-open)."""
        if not self._shadow_mirror_enabled():
            return 0
        with self._lock:
            with self._connect() as conn:
                if conn.execute("SELECT COUNT(*) FROM shadow_decisions").fetchone()[0] > 0:
                    return 0
        try:
            from database.supabase_client import get_supabase_client, is_db_available
            if not is_db_available():
                return 0
            client = get_supabase_client()
            res = (
                client.table("cortex_v2_shadow_decisions").select("*")
                .eq("guardrails_json->>writer", CORTEX_WRITER)
                .order("decided_at", desc=False).limit(limit).execute()
            )
            rows = (res.get("data") if isinstance(res, dict) else getattr(res, "data", None)) or []
        except Exception as exc:
            logger.warning("[second_brain] shadow decision restore skipped: %s", exc)
            return 0
        with self._lock:
            with self._connect() as conn:
                for r in rows:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO shadow_decisions(
                            id, decided_at, symbol, mode, action, lot_multiplier, confidence,
                            regime, news_phase, active_strategies_json, guardrails_json,
                            reasoning, entry_price, resolved_outcome, resolved_r,
                            bot_baseline_r, prev_hash, decision_hash
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            r["id"], r["decided_at"], r["symbol"], r.get("mode"), r.get("action"),
                            r.get("lot_multiplier"), r.get("confidence"), r.get("regime"), r.get("news_phase"),
                            json.dumps(r.get("active_strategies_json") or [], ensure_ascii=False),
                            json.dumps(r.get("guardrails_json") or {}, ensure_ascii=False),
                            r.get("reasoning"), r.get("entry_price"), r.get("resolved_outcome"),
                            r.get("resolved_r"), r.get("bot_baseline_r"), r.get("prev_hash"), r.get("decision_hash"),
                        ),
                    )
        if rows:
            logger.info("[second_brain] restored %d shadow decisions (writer=%s) from Supabase", len(rows), CORTEX_WRITER)
        return len(rows)

    def list_shadow_decisions(
        self, symbol: Optional[str] = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        with self._lock:
            with self._connect() as conn:
                if symbol and symbol.upper() != "ALL":
                    rows = conn.execute(
                        "SELECT * FROM shadow_decisions WHERE symbol = ? ORDER BY decided_at DESC LIMIT ?",
                        (symbol, limit),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM shadow_decisions ORDER BY decided_at DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["active_strategies"] = json.loads(d.pop("active_strategies_json", "[]") or "[]")
            d["guardrails"] = json.loads(d.pop("guardrails_json", "{}") or "{}")
            out.append(d)
        return out

    def get_shadow_scoreboard(self) -> dict[str, Any]:
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute("SELECT * FROM shadow_decisions ORDER BY decided_at ASC").fetchall()
        total = len(rows)
        # Exclude frozen-feed skips so disconnected/stale data NEVER inflates graduation volume
        resolved = [
            r for r in rows
            if r["resolved_r"] is not None and r["resolved_outcome"] != "FROZEN_FEED_SKIP"
        ]
        n_res = len(resolved)
        distinct_days = len({str(r["decided_at"])[:10] for r in resolved})
        # Active exposure WR excludes 0.0x protective pauses/holds (which are still credited in avg_r vs bot_baseline_r)
        active_resolved = [r for r in resolved if float(r["lot_multiplier"] or 0.0) > 0 and abs(float(r["resolved_r"] or 0.0)) > 1e-9]
        wins = sum(1 for r in active_resolved if float(r["resolved_r"]) > 0)
        avg_r = sum(float(r["resolved_r"]) for r in resolved) / n_res if n_res else None
        bot_vals = [float(r["bot_baseline_r"]) for r in resolved if r["bot_baseline_r"] is not None]
        bot_avg_r = sum(bot_vals) / len(bot_vals) if bot_vals else None
        # Graduation readiness out of 6 criteria (requires >= 150 independent events across >= 15 calendar days!)
        h1_ok = False
        h2_ok = False
        if n_res >= 20 and distinct_days >= 4:
            mid = n_res // 2
            h1_ok = sum(float(r["resolved_r"]) for r in resolved[:mid]) > 0
            h2_ok = sum(float(r["resolved_r"]) for r in resolved[mid:]) > 0
        gates = {
            "volume_150": n_res >= 150 and distinct_days >= 15,
            "positive_ev": avg_r is not None and avg_r > 0,
            "chronological_halves": h1_ok and h2_ok,
            "beats_or_matches_bot": (avg_r is not None and bot_avg_r is not None and avg_r >= bot_avg_r),
            # Was hard-coded True. No component verifies the guardrails against outcomes yet, and
            # this scoreboard measures long-only 4h exposure × lot size, not strategy trades — so it
            # can never by itself satisfy CLAUDE.md Rule 2 (2026-12-09 audit).
            "guardrails_verified": False,
            "explicit_user_live_opt_in": os.getenv("CORTEX_V2_EXECUTION_MODE", "SHADOW").upper() == "LIVE_GUARDRAILED",
        }
        return {
            "execution_mode": os.getenv("CORTEX_V2_EXECUTION_MODE", "SHADOW").upper(),
            "total_decisions": total,
            "resolved_decisions": n_res,
            "active_resolved": len(active_resolved),
            "distinct_days": distinct_days,
            "shadow_wr": round(wins / len(active_resolved), 4) if active_resolved else None,
            "shadow_avg_r": round(avg_r, 4) if avg_r is not None else None,
            "bot_baseline_avg_r": round(bot_avg_r, 4) if bot_avg_r is not None else None,
            "graduation_gates": gates,
            "graduation_score": sum(1 for v in gates.values() if v),
            "graduation_total": len(gates),
            "eligible_for_live": all(gates.values()),
            "writer": CORTEX_WRITER,
            "measures": "long-only 4h price change × CIO lot multiplier vs 1.0× buy-and-hold (not bot or strategy trades)",
        }

    # ── Brain Activity Stream ─────────────────────────────────────────────────
    def log_activity(
        self,
        kind: str,
        title: str,
        detail: str = "",
        severity: str = "info",
        symbol: Optional[str] = None,
        audit_hash: Optional[str] = None,
    ) -> BrainActivity:
        act = BrainActivity(
            id=f"act_{uuid.uuid4().hex[:12]}",
            kind=kind,
            title=title,
            detail=detail,
            severity=severity,
            symbol=symbol,
            event_ts=utc_now_iso(),
            audit_hash=audit_hash,
        )
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO activity(id, event_ts, kind, severity, symbol, title, detail, audit_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        act.id, act.event_ts, act.kind, act.severity,
                        act.symbol, act.title, act.detail, act.audit_hash,
                    ),
                )
                # Keep activity bounded (last 2000 events)
                conn.execute(
                    """
                    DELETE FROM activity WHERE id NOT IN (
                        SELECT id FROM activity ORDER BY event_ts DESC LIMIT 2000
                    )
                    """
                )
        return act

    def list_activity(self, limit: int = 80, kind: Optional[str] = None) -> list[dict[str, Any]]:
        with self._lock:
            with self._connect() as conn:
                if kind and kind.upper() != "ALL":
                    rows = conn.execute(
                        "SELECT * FROM activity WHERE kind = ? ORDER BY event_ts DESC LIMIT ?",
                        (kind.upper(), limit),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM activity ORDER BY event_ts DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
        return [dict(r) for r in rows]

    # ── Karpathy LLM Wiki Generation & QMD-Style Local Hybrid Search ──────────
    def rebuild_wiki(self) -> dict[str, Any]:
        """Compile structured DB state into interlinked Markdown LLM Wiki pages."""
        self.wiki_dir.mkdir(parents=True, exist_ok=True)
        (self.wiki_dir / "symbols").mkdir(exist_ok=True)
        (self.wiki_dir / "news").mkdir(exist_ok=True)
        (self.wiki_dir / "hypotheses").mkdir(exist_ok=True)

        graph = self.get_graph(include_graveyard=True, limit_nodes=500)
        nodes = graph["nodes"]
        reactions = self.list_news_reactions()
        hypotheses = self.list_hypotheses()
        ep_stats = self.get_episode_stats()
        now = utc_now_iso()

        pages_written = 0

        # 1. Per-symbol living dossier pages
        for sym in CANONICAL_SYMBOLS:
            sym_nodes = [n for n in nodes if n.get("symbol") == sym]
            live_strats = [n for n in sym_nodes if n["node_type"] == "strategy" and n["status"] == "LIVE"]
            shadow_strats = [n for n in sym_nodes if n["node_type"] == "strategy" and n["status"] == "SHADOW"]
            refuted = [n for n in sym_nodes if n["evidence_class"] in ("X", "X*")]
            dangers = [n for n in sym_nodes if n["node_type"] == "danger_zone"]
            sym_reacts = [r for r in reactions if r["symbol"] == sym]

            lines = [
                "---",
                f"title: {sym} Living Brain Dossier",
                f"symbol: {sym}",
                f"updated_at: {now}",
                "layer: wiki",
                "---",
                "",
                f"# {sym} — Canlı Strateji ve Rejim Dosyası",
                "",
                f"Backlinks: [[INDEX]] · [[graveyard_X]] · [[news/{sym}_reactions]]",
                "",
                f"## Aktif / Canlı Stratejiler ({len(live_strats)})",
            ]
            for s in live_strats[:25]:
                m = s.get("metrics") or {}
                lines.append(
                    f"- **{s['label']}** (`{s['evidence_class']}`, LIVE) — "
                    f"WR: {m.get('wr', '—')}, Avg R: {m.get('avg_r', '—')}, n={m.get('n', '—')}. {s['summary']}"
                )
            lines.append("")
            lines.append(f"## Gölge Adaylar ({len(shadow_strats)})")
            for s in shadow_strats[:25]:
                m = s.get("metrics") or {}
                lines.append(
                    f"- **{s['label']}** (`{s['evidence_class']}`, SHADOW) — "
                    f"WR: {m.get('wr', '—')}, Avg R: {m.get('avg_r', '—')}, n={m.get('n', '—')}. {s['summary']}"
                )
            lines.append("")
            lines.append(f"## Bilinen Tehlike Bölgeleri ({len(dangers)})")
            for dz in dangers:
                lines.append(f"- ⚠️ **{dz['label']}** (`{dz['evidence_class']}`): {dz['summary']}")
            lines.append("")
            lines.append(f"## Haber Reaksiyon Hızı Özeti ({len(sym_reacts)} profil)")
            for rx in sym_reacts:
                lines.append(
                    f"- **{rx['event_type']}** ({rx['vix_bucket']}, n={rx['sample_n']}): "
                    f"T50={rx['t50_median_min']}dk, T80={rx['t80_median_min']}dk, "
                    f"Vol yarı-ömrü={rx['vol_halflife_min']}dk, 60dk devam=%{round((rx['continuation_60m_rate'] or 0)*100, 1)}, "
                    f"imza=`{rx['signature']}` (`{rx['evidence_class']}`)"
                )
            lines.append("")
            lines.append(f"## Elenen / Çürütülen Fikirler ({len(refuted)})")
            for x in refuted[:20]:
                lines.append(f"- ❌ **{x['label']}** (`{x['evidence_class']}`): {x['summary']}")

            (self.wiki_dir / "symbols" / f"{sym}.md").write_text("\n".join(lines), encoding="utf-8")
            pages_written += 1

        # 2. Per-symbol news reaction lab pages
        for sym in CANONICAL_SYMBOLS:
            sym_reacts = [r for r in reactions if r["symbol"] == sym]
            lines = [
                "---",
                f"title: {sym} News & Macro Reaction Profile",
                f"symbol: {sym}",
                f"updated_at: {now}",
                "layer: news_reaction_lab",
                "---",
                "",
                f"# {sym} — Haber Tepki Hızı ve Emilim Karnesi (T50 / T80)",
                "",
                f"Backlinks: [[INDEX]] · [[symbols/{sym}]]",
                "",
                "| Olay | VIX Bandı | n | T50 (dk) | T80 (dk) | Vol Yarı Ömür | 60dk Devam | Plasebo 60dk | İmza | Sınıf |",
                "|---|---|---:|---:|---:|---:|---:|---:|---|---|",
            ]
            for rx in sym_reacts:
                c60 = f"{rx['continuation_60m_rate']*100:.1f}%" if rx["continuation_60m_rate"] is not None else "—"
                p60 = f"{rx['placebo_cont_60m_rate']*100:.1f}%" if rx["placebo_cont_60m_rate"] is not None else "—"
                lines.append(
                    f"| {rx['event_type']} | {rx['vix_bucket']} | {rx['sample_n']} | "
                    f"{rx['t50_median_min']} | {rx['t80_median_min']} | {rx['vol_halflife_min']} | "
                    f"{c60} | {p60} | {rx['signature']} | {rx['evidence_class']} |"
                )
            (self.wiki_dir / "news" / f"{sym}_reactions.md").write_text("\n".join(lines), encoding="utf-8")
            pages_written += 1

        # 3. Graveyard (Class X) — so the brain never repeats dead ideas
        grave_nodes = [n for n in nodes if n["evidence_class"] in ("X", "X*")]
        grave_hyps = [h for h in hypotheses if h["status"] == "GRAVEYARD_X"]
        glines = [
            "---",
            "title: Refuted Ideas & Class-X Graveyard",
            f"updated_at: {now}",
            "evidence_class: X",
            "---",
            "",
            "# Elenen Fikirler Mezarlığı (Sınıf X — Tekrar Deneme Kilidi)",
            "",
            "Backlinks: [[INDEX]] · [[hypotheses/rd_lab]]",
            "",
            f"Toplam çürütülen kayıt: {len(grave_nodes) + len(grave_hyps)}",
            "",
            "## Otonom R&D Sınavından Kalan Hipotezler",
        ]
        for h in grave_hyps:
            glines.append(
                f"- ❌ **{h['title']}** ({h['symbol']}, {h['gates_passed']}/{h['gates_total']} kapı, "
                f"OOS R={h['oos_avg_r']}, n={h['sample_n']}): {h['verdict_reason']}"
            )
        glines.append("")
        glines.append("## Kapı Defteri & Kartlardan Elenenler")
        for n in grave_nodes[:60]:
            glines.append(f"- ❌ **{n['label']}** ({n.get('symbol') or 'GENEL'}): {n['summary']}")
        (self.wiki_dir / "graveyard_X.md").write_text("\n".join(glines), encoding="utf-8")
        pages_written += 1

        # 4. R&D Hypothesis Lab page
        hlines = [
            "---",
            "title: Autonomous R&D Hypothesis Lab",
            f"updated_at: {now}",
            "layer: rd_agent",
            "---",
            "",
            "# Otonom R&D Hipotez Sınavı (6/6 Go-Live Gate)",
            "",
            "Backlinks: [[INDEX]] · [[graveyard_X]]",
            "",
        ]
        for h in hypotheses:
            badge = "✅ ADAY" if h["status"] == "CANDIDATE_SHADOW" else "❌ ELENDİ"
            hlines.append(
                f"### {badge} — {h['title']} (`{h['symbol']}` · `{h['evidence_class']}`)\n"
                f"- Kural: `{h['rule_spec']}`\n"
                f"- Kapılar: **{h['gates_passed']}/{h['gates_total']}** · n={h['sample_n']} · "
                f"IS R={h['is_avg_r']} · OOS R={h['oos_avg_r']} · H1={h['h1_r']} / H2={h['h2_r']} · "
                f"Spread×1.5={h['spread_stress_r']} · Bootstrap P={h['bootstrap_p_ev']}\n"
                f"- Gerekçe: {h['verdict_reason']}\n"
            )
        (self.wiki_dir / "hypotheses" / "rd_lab.md").write_text("\n".join(hlines), encoding="utf-8")
        pages_written += 1

        # 5. Master INDEX.md
        idx_lines = [
            "---",
            "title: CORTEX v2 Second Brain Index",
            f"updated_at: {now}",
            "---",
            "",
            "# ForexSAI CORTEX v2 — Yaşayan Trading Bilgi Grafı (LLM Wiki)",
            "",
            f"- Düğüm sayısı: **{graph['stats']['node_count']}** · Bağlantı: **{graph['stats']['edge_count']}**",
            f"- Epizodik işlem/olay hafızası: **{ep_stats['total_episodes']}**",
            f"- Haber reaksiyon profilleri: **{len(reactions)}**",
            f"- Otonom hipotez testleri: **{len(hypotheses)}**",
            "",
            "## Sembol Dosyaları",
            *[f"- [[symbols/{s}]] · [[news/{s}_reactions]]" for s in CANONICAL_SYMBOLS],
            "",
            "## Araştırma & Hafıza",
            "- [[hypotheses/rd_lab]] — 6/6 Go-Live Gate Hipotez Laboratuvarı",
            "- [[graveyard_X]] — Sınıf X Elenenler Mezarlığı (Aynı Hatayı Tekrarlama Kilidi)",
        ]
        (self.wiki_dir / "INDEX.md").write_text("\n".join(idx_lines), encoding="utf-8")
        pages_written += 1

        return {"pages_written": pages_written, "wiki_dir": str(self.wiki_dir), "updated_at": now}

    def list_wiki_pages(self) -> list[dict[str, Any]]:
        if not self.wiki_dir.exists():
            return []
        pages = []
        for path in sorted(self.wiki_dir.rglob("*.md")):
            rel = str(path.relative_to(self.wiki_dir))
            text = path.read_text(encoding="utf-8", errors="ignore")
            title = rel
            for line in text.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
            pages.append({
                "path": rel,
                "title": title,
                "size_bytes": path.stat().st_size,
                "preview": text[:280].strip(),
                "content": text,
            })
        return pages

    def hybrid_recall_search(self, query: str, limit: int = 12) -> list[dict[str, Any]]:
        """QMD-inspired local hybrid search (BM25 + token coverage + evidence-class re-ranking)
        across BOTH LLM Wiki markdown chunks and Temporal Knowledge Graph nodes.
        """
        q_tokens = _tokenize(query)
        if not q_tokens:
            return []

        docs: list[dict[str, Any]] = []
        # 1. Wiki pages split by section
        for page in self.list_wiki_pages():
            sections = re.split(r"\n(?=#{1,3}\s)", page["content"])
            for i, sec in enumerate(sections):
                sec_clean = sec.strip()
                if len(sec_clean) < 20:
                    continue
                docs.append({
                    "source_type": "wiki",
                    "id": f"wiki:{page['path']}#{i}",
                    "title": page["title"],
                    "path": page["path"],
                    "evidence_class": "X" if "graveyard" in page["path"].lower() else "B",
                    "text": sec_clean,
                    "tokens": _tokenize(f"{page['title']} {page['path']} {sec_clean}"),
                })

        # 2. Knowledge graph nodes
        graph = self.get_graph(include_graveyard=True, limit_nodes=400)
        for n in graph["nodes"]:
            body = f"{n['label']} {n.get('symbol') or ''} {n['node_type']} {n['evidence_class']} {n['status']} {n['summary']}"
            docs.append({
                "source_type": "graph_node",
                "id": n["id"],
                "title": n["label"],
                "path": f"{n['node_type']}/{n.get('symbol') or 'GLOBAL'}",
                "symbol": n.get("symbol"),
                "evidence_class": n["evidence_class"],
                "status": n["status"],
                "text": n["summary"] or n["label"],
                "tokens": _tokenize(body),
            })

        if not docs:
            return []

        # BM25 statistics
        n_docs = len(docs)
        avgdl = sum(len(d["tokens"]) for d in docs) / max(1, n_docs)
        df: Counter[str] = Counter()
        for d in docs:
            for tok in set(d["tokens"]):
                df[tok] += 1

        k1, b = 1.5, 0.75
        q_set = set(q_tokens)
        results = []
        for d in docs:
            tf = Counter(d["tokens"])
            title_tokens = set(_tokenize(d["title"]))
            dl = len(d["tokens"]) or 1
            bm25 = 0.0
            exact_hits = 0
            matched = 0.0
            for qt in q_set:
                f = tf.get(qt, 0)
                if f > 0:
                    exact_hits += 1
                    matched += 1.0
                    idf = math.log(1.0 + (n_docs - df[qt] + 0.5) / (df[qt] + 0.5))
                    bm25 += idf * ((f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / avgdl)))
                    if qt in title_tokens:
                        bm25 += 0.9 * idf  # Strong boost for exact title match
                elif len(qt) >= 4:
                    # Only prefix-match longer roots (len>=4); prevents 3-char false matches
                    if any(tok.startswith(qt) or qt.startswith(tok) for tok in tf if len(tok) >= 4):
                        matched += 0.55
                        bm25 += 0.45
            if bm25 <= 0 or (exact_hits == 0 and matched < 0.5):
                continue
            coverage = matched / len(q_set)
            # Mild evidence boost ONLY after relevance & coverage dominate
            ev_bonus = 1.0 + 0.025 * max(-1, EVIDENCE_RANK.get(str(d.get("evidence_class", "C")), 0))
            final_score = bm25 * (0.35 + 0.65 * (coverage ** 1.4)) * ev_bonus
            results.append({
                "id": d["id"],
                "source_type": d["source_type"],
                "title": d["title"],
                "path": d["path"],
                "symbol": d.get("symbol"),
                "evidence_class": d.get("evidence_class", "C"),
                "status": d.get("status"),
                "score": round(final_score, 3),
                "snippet": d["text"][:360],
            })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

    # ── Live Breaking News Reaction Tracking (7/24 Zero-LLM Eye) ──────────────
    def record_live_news_sighting(
        self,
        story_id: str,
        symbol: str,
        headline: str,
        price_t0: float,
        event_type: str = "LIVE_STORY",
        source: str = "",
        relevance: int = 0,
        seen_at: Optional[str] = None,
    ) -> str:
        row_id = f"ln:{story_id}:{symbol}"
        ts = seen_at or utc_now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO live_news_tracking(
                        id, story_id, symbol, headline, event_type, source,
                        relevance, seen_at, price_t0, status, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'TRACKING', ?)
                    """,
                    (row_id, story_id, symbol, headline[:240], event_type, source, relevance, ts, float(price_t0), ts),
                )
        return row_id

    def list_live_news_tracking(self, status: Optional[str] = None, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            with self._connect() as conn:
                if status:
                    rows = conn.execute(
                        "SELECT * FROM live_news_tracking WHERE status = ? ORDER BY seen_at DESC LIMIT ?",
                        (status, limit),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM live_news_tracking ORDER BY seen_at DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
        return [dict(r) for r in rows]

    def update_live_news_returns(self, row_id: str, updates: dict[str, Any]) -> None:
        allowed = {"ret_5m_bp", "ret_15m_bp", "ret_60m_bp", "ret_240m_bp", "t50_observed_min", "status"}
        clean = {k: v for k, v in updates.items() if k in allowed}
        if not clean:
            return
        clean["updated_at"] = utc_now_iso()
        sets = ", ".join(f"{k} = ?" for k in clean)
        with self._lock:
            with self._connect() as conn:
                conn.execute(f"UPDATE live_news_tracking SET {sets} WHERE id = ?", [*clean.values(), row_id])

    # ── Antigravity-Only Event Inbox ──────────────────────────────────────────
    def enqueue_antigravity_event(
        self,
        event_kind: str,
        headline: str,
        payload: dict[str, Any],
        symbol: Optional[str] = None,
        severity: str = "info",
        event_id: Optional[str] = None,
    ) -> str:
        eid = event_id or f"ag_{uuid.uuid4().hex[:12]}"
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO antigravity_inbox(
                        id, created_at, event_kind, symbol, severity, headline, payload_json, reviewed
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        eid,
                        utc_now_iso(),
                        event_kind.upper(),
                        symbol,
                        severity,
                        headline[:240],
                        json.dumps(payload, default=str, ensure_ascii=False),
                    ),
                )
                conn.execute(
                    """
                    DELETE FROM antigravity_inbox WHERE id NOT IN (
                        SELECT id FROM antigravity_inbox ORDER BY created_at DESC LIMIT 1000
                    )
                    """
                )
        return eid

    def list_antigravity_inbox(self, unreviewed_only: bool = True, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            with self._connect() as conn:
                if unreviewed_only:
                    rows = conn.execute(
                        "SELECT * FROM antigravity_inbox WHERE reviewed = 0 ORDER BY created_at DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM antigravity_inbox ORDER BY created_at DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["reviewed"] = bool(d["reviewed"])
            d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
            out.append(d)
        return out

    def mark_antigravity_events_reviewed(self, event_ids: list[str], verdict: str) -> int:
        if not event_ids:
            return 0
        now = utc_now_iso()
        with self._lock:
            with self._connect() as conn:
                cur = conn.executemany(
                    "UPDATE antigravity_inbox SET reviewed = 1, reviewed_at = ?, antigravity_verdict = ? WHERE id = ?",
                    [(now, verdict[:500], eid) for eid in event_ids],
                )
                return cur.rowcount

    # ── Optional Supabase Mirror (Fail-Open, Batched 200/chunk) ───────────────
    def _mirror_supabase(self, table: str, rows: list[dict[str, Any]], force: bool = False) -> int:
        if (not self.enable_supabase_mirror and not force) or not rows:
            return 0
        synced = 0
        try:
            from database.supabase_client import get_supabase_client, is_db_available
            if not is_db_available():
                return 0
            client = get_supabase_client()
            if client is None:
                return 0
            for i in range(0, len(rows), 200):
                chunk = rows[i : i + 200]
                res = client.table(table).upsert(chunk, on_conflict="id")
                if isinstance(res, dict) and res.get("error"):
                    logger.warning("[second_brain] Supabase mirror error (%s): %s", table, res["error"])
                    break
                synced += len(chunk)
        except Exception as exc:
            logger.debug("[second_brain] Supabase mirror skipped (%s): %s", table, exc)
        return synced

    def sync_all_to_supabase(self) -> dict[str, int]:
        """Push the full local SQLite CORTEX v2 state into all 9 Supabase tables (FK-safe order)."""
        counts: dict[str, int] = {}
        with self._lock:
            with self._connect() as conn:
                node_rows = [dict(r) for r in conn.execute("SELECT * FROM nodes").fetchall()]
                edge_rows = [dict(r) for r in conn.execute("SELECT * FROM edges").fetchall()]
                ep_rows = [dict(r) for r in conn.execute("SELECT * FROM episodes").fetchall()]
                rx_rows = [dict(r) for r in conn.execute("SELECT * FROM news_reactions").fetchall()]
                hyp_rows = [dict(r) for r in conn.execute("SELECT * FROM hypotheses").fetchall()]
                dec_rows = [dict(r) for r in conn.execute("SELECT * FROM shadow_decisions").fetchall()]
                act_rows = [dict(r) for r in conn.execute("SELECT * FROM activity").fetchall()]
                ln_rows = [dict(r) for r in conn.execute("SELECT * FROM live_news_tracking").fetchall()]
                inb_rows = [dict(r) for r in conn.execute("SELECT * FROM antigravity_inbox").fetchall()]

        def _parse_json(val: Any, fallback: Any) -> Any:
            if isinstance(val, (dict, list)):
                return val
            try:
                return json.loads(val) if val else fallback
            except Exception:
                return fallback

        node_ids = {r["id"] for r in node_rows}
        counts["cortex_v2_nodes"] = self._mirror_supabase("cortex_v2_nodes", [
            {
                "id": r["id"], "node_type": r["node_type"], "label": r["label"], "symbol": r["symbol"],
                "evidence_class": r["evidence_class"], "status": r["status"],
                "valid_from": r["valid_from"], "valid_until": r["valid_until"],
                "metrics_json": _parse_json(r["metrics_json"], {}), "summary": r["summary"],
                "updated_at": r["updated_at"],
            }
            for r in node_rows
        ], force=True)
        counts["cortex_v2_edges"] = self._mirror_supabase("cortex_v2_edges", [
            {
                "id": r["id"], "source_id": r["source_id"], "target_id": r["target_id"],
                "relation": r["relation"], "weight": r["weight"], "evidence_class": r["evidence_class"],
                "sample_n": r["sample_n"], "avg_r": r["avg_r"], "win_rate": r["win_rate"],
                "valid_from": r["valid_from"], "valid_until": r["valid_until"],
                "metadata_json": _parse_json(r["metadata_json"], {}), "updated_at": r["updated_at"],
            }
            for r in edge_rows
            if r["source_id"] in node_ids and r["target_id"] in node_ids
        ], force=True)
        counts["cortex_v2_episodes"] = self._mirror_supabase("cortex_v2_episodes", [
            {
                "id": r["id"], "episode_ts_utc": r["episode_ts_utc"], "symbol": r["symbol"],
                "source": r["source"], "strategy_id": r["strategy_id"], "direction": r["direction"],
                "regime": r["regime"], "vix_level": r["vix_level"], "news_context": r["news_context"],
                "outcome": r["outcome"], "pnl_r": r["pnl_r"], "pnl_bp": r["pnl_bp"],
                "mfe_r": r["mfe_r"], "mae_r": r["mae_r"], "autopsy_tag": r["autopsy_tag"],
                "counterfactual_r": r["counterfactual_r"],
                "payload_json": _parse_json(r["payload_json"], {}),
                "prev_hash": r["prev_hash"], "entry_hash": r["entry_hash"],
                "created_at": r["created_at"],
            }
            for r in ep_rows
        ], force=True)
        counts["cortex_v2_news_reactions"] = self._mirror_supabase("cortex_v2_news_reactions", [
            {
                "id": r["id"], "symbol": r["symbol"], "event_type": r["event_type"],
                "vix_bucket": r["vix_bucket"], "sample_n": r["sample_n"],
                "t50_median_min": r["t50_median_min"], "t80_median_min": r["t80_median_min"],
                "vol_halflife_min": r["vol_halflife_min"], "impulse_5m_abs_bp": r["impulse_5m_abs_bp"],
                "continuation_15m_rate": r["continuation_15m_rate"],
                "continuation_60m_rate": r["continuation_60m_rate"],
                "continuation_240m_rate": r["continuation_240m_rate"],
                "drift_60m_bp": r["drift_60m_bp"], "drift_240m_bp": r["drift_240m_bp"],
                "placebo_cont_60m_rate": r["placebo_cont_60m_rate"],
                "placebo_drift_60m_bp": r["placebo_drift_60m_bp"],
                "bootstrap_p_val": r["bootstrap_p_val"], "signature": r["signature"],
                "evidence_class": r["evidence_class"],
                "details_json": _parse_json(r["details_json"], {}), "computed_at": r["computed_at"],
            }
            for r in rx_rows
        ], force=True)
        counts["cortex_v2_hypotheses"] = self._mirror_supabase("cortex_v2_hypotheses", [
            {
                "id": r["id"], "title": r["title"], "symbol": r["symbol"], "category": r["category"],
                "rule_spec": r["rule_spec"], "status": r["status"], "evidence_class": r["evidence_class"],
                "gates_passed": r["gates_passed"], "gates_total": r["gates_total"],
                "sample_n": r["sample_n"], "is_avg_r": r["is_avg_r"], "oos_avg_r": r["oos_avg_r"],
                "oos_wr": r["oos_wr"], "h1_r": r["h1_r"], "h2_r": r["h2_r"],
                "spread_stress_r": r["spread_stress_r"], "bootstrap_p_ev": r["bootstrap_p_ev"],
                "placebo_diff_r": r["placebo_diff_r"], "causality_ok": bool(r["causality_ok"]),
                "verdict_reason": r["verdict_reason"],
                "metrics_json": _parse_json(r["metrics_json"], {}), "evaluated_at": r["evaluated_at"],
            }
            for r in hyp_rows
        ], force=True)
        counts["cortex_v2_shadow_decisions"] = self._mirror_supabase("cortex_v2_shadow_decisions", [
            {
                "id": r["id"], "decided_at": r["decided_at"], "symbol": r["symbol"],
                "mode": r["mode"], "action": r["action"], "lot_multiplier": r["lot_multiplier"],
                "confidence": r["confidence"], "regime": r["regime"], "news_phase": r["news_phase"],
                "active_strategies_json": _parse_json(r["active_strategies_json"], []),
                "guardrails_json": _parse_json(r["guardrails_json"], {}),
                "reasoning": r["reasoning"], "entry_price": r["entry_price"],
                "resolved_outcome": r["resolved_outcome"], "resolved_r": r["resolved_r"],
                "bot_baseline_r": r["bot_baseline_r"], "prev_hash": r["prev_hash"],
                "decision_hash": r["decision_hash"],
            }
            for r in dec_rows
        ], force=True)
        counts["cortex_v2_activity"] = self._mirror_supabase("cortex_v2_activity", [
            {
                "id": r["id"], "event_ts": r["event_ts"], "kind": r["kind"],
                "severity": r["severity"], "symbol": r["symbol"],
                "title": r["title"], "detail": r["detail"], "audit_hash": r["audit_hash"],
            }
            for r in act_rows
        ], force=True)
        counts["cortex_v2_live_news_tracking"] = self._mirror_supabase("cortex_v2_live_news_tracking", [
            {
                "id": r["id"], "story_id": r["story_id"], "symbol": r["symbol"],
                "headline": r["headline"], "event_type": r["event_type"], "source": r["source"],
                "relevance": r["relevance"], "seen_at": r["seen_at"], "price_t0": r["price_t0"],
                "ret_5m_bp": r["ret_5m_bp"], "ret_15m_bp": r["ret_15m_bp"],
                "ret_60m_bp": r["ret_60m_bp"], "ret_240m_bp": r["ret_240m_bp"],
                "t50_observed_min": r["t50_observed_min"], "status": r["status"],
                "updated_at": r["updated_at"],
            }
            for r in ln_rows
        ], force=True)
        counts["cortex_v2_antigravity_inbox"] = self._mirror_supabase("cortex_v2_antigravity_inbox", [
            {
                "id": r["id"], "created_at": r["created_at"], "event_kind": r["event_kind"],
                "symbol": r["symbol"], "severity": r["severity"], "headline": r["headline"],
                "payload_json": _parse_json(r["payload_json"], {}),
                "reviewed": bool(r["reviewed"]), "reviewed_at": r["reviewed_at"],
                "antigravity_verdict": r["antigravity_verdict"],
            }
            for r in inb_rows
        ], force=True)
        return counts


_SINGLETON_STORE: Optional[SecondBrainStore] = None


def get_brain_store() -> SecondBrainStore:
    """Return process-wide singleton SecondBrainStore."""
    global _SINGLETON_STORE
    if _SINGLETON_STORE is None:
        _SINGLETON_STORE = SecondBrainStore()
        try:
            _SINGLETON_STORE.restore_shadow_decisions_from_supabase()
        except Exception as exc:  # fail-open
            logger.debug("[second_brain] restore on start skipped: %s", exc)
    return _SINGLETON_STORE

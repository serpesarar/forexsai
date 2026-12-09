"""FastAPI Router for CORTEX v2 — ForexSAI Institutional Second Brain (`/api/brain/*`).

AI Provider Policy: ANTIGRAVITY_ONLY (zero DeepSeek, zero Kimi, zero Claude CLI).
Mutating POST endpoints are protected by `require_admin`.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from services.admin_auth import require_admin
from services.second_brain.antigravity_bridge import (
    apply_antigravity_reflection,
    build_antigravity_review_packet,
    get_bridge_status,
)
from services.second_brain.historical_trainer import get_training_state, run_walk_forward_replay
from services.second_brain.ingestor import run_full_ingest
from services.second_brain.memory_store import get_brain_store
from services.second_brain.meta_cio import (
    evaluate_all_symbols,
    get_active_alarms,
    resolve_pending_shadow_decisions,
)
from services.second_brain.news_reaction_lab import evaluate_live_news_phase
from services.second_brain.schema import AI_BRAIN_PROVIDER, CANONICAL_SYMBOLS, utc_now_iso

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/brain", tags=["Second Brain (CORTEX v2)"])


def _ensure_bootstrapped() -> None:
    """Lazy-seed the knowledge graph on first request if SQLite is brand new."""
    store = get_brain_store()
    if store.get_graph(limit_nodes=2)["stats"]["node_count"] == 0:
        try:
            run_full_ingest(store)
        except Exception as exc:
            logger.warning("[brain_router] lazy bootstrap failed: %s", exc)


@router.get("/overview")
async def get_brain_overview():
    """Executive Second Brain overview: KPIs, graph health, training state, alarms, CIO directives."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    graph = store.get_graph(include_graveyard=True, limit_nodes=400)
    ep_stats = store.get_episode_stats()
    reactions = store.list_news_reactions()
    hypotheses = store.list_hypotheses()
    scoreboard = store.get_shadow_scoreboard()
    training = get_training_state(store)
    directives = store.get_meta("latest_cio_directives")
    if not directives:
        directives = await evaluate_all_symbols(store=store, persist=True)
    alarms = get_active_alarms(store)
    wiki_pages = store.list_wiki_pages()

    live_strats = sum(1 for n in graph["nodes"] if n["node_type"] == "strategy" and n["status"] == "LIVE")
    shadow_strats = sum(1 for n in graph["nodes"] if n["node_type"] == "strategy" and n["status"] == "SHADOW")
    graveyard_count = sum(1 for n in graph["nodes"] if n["evidence_class"] in ("X", "X*"))

    return {
        "ok": True,
        "ai_provider": AI_BRAIN_PROVIDER,
        "generated_at": utc_now_iso(),
        "kpis": {
            "total_nodes": graph["stats"]["node_count"],
            "total_edges": graph["stats"]["edge_count"],
            "live_strategies": live_strats,
            "shadow_strategies": shadow_strats,
            "graveyard_x_count": graveyard_count,
            "total_episodes": ep_stats["total_episodes"],
            "news_profiles": len(reactions),
            "rd_candidates": sum(1 for h in hypotheses if h["status"] == "CANDIDATE_SHADOW"),
            "rd_graveyard": sum(1 for h in hypotheses if h["status"] == "GRAVEYARD_X"),
            "wiki_pages": len(wiki_pages),
        },
        "training": training,
        "scoreboard": scoreboard,
        "directives": directives,
        "alarms": alarms,
        "episode_stats": ep_stats,
        "antigravity": get_bridge_status(store),
        "last_ingest": store.get_meta("last_ingest"),
    }


@router.get("/graph")
async def get_brain_graph(
    symbol: Optional[str] = Query(default="ALL"),
    node_types: Optional[str] = Query(default=None, description="Comma-separated node types"),
    include_graveyard: bool = Query(default=True),
    limit: int = Query(default=220, ge=10, le=500),
):
    """Return Temporal Knowledge Graph nodes & edges for interactive visualization."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    parsed_types = [t.strip() for t in node_types.split(",") if t.strip()] if node_types else None
    graph = store.get_graph(
        symbol=symbol,
        node_types=parsed_types,
        include_graveyard=include_graveyard,
        limit_nodes=limit,
    )
    return {"ok": True, **graph}


@router.get("/activity")
async def get_brain_activity(
    limit: int = Query(default=80, ge=1, le=300),
    kind: Optional[str] = Query(default="ALL"),
):
    """Return live brain stream (INGEST / RECALL / REFLECT / ALARM / HYPOTHESIS / TRAIN / CIO_DECISION)."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    return {"ok": True, "events": store.list_activity(limit=limit, kind=kind)}


@router.get("/news-reactions")
async def get_news_reactions(symbol: Optional[str] = Query(default="ALL")):
    """Return historical T50/T80 news reaction profiles, live breaking tracking, and live phases."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    profiles = store.list_news_reactions(symbol=symbol)
    live_phases = [evaluate_live_news_phase(sym, store=store) for sym in CANONICAL_SYMBOLS]
    live_tracked = store.list_live_news_tracking(limit=40)
    return {
        "ok": True,
        "profiles": profiles,
        "live_phases": live_phases,
        "live_tracked": live_tracked,
        "audit": store.get_meta("news_reaction_audit"),
    }


@router.get("/hypotheses")
async def get_brain_hypotheses(status: Optional[str] = Query(default=None)):
    """Return Autonomous R&D 6/6 Go-Live Gate hypothesis candidates and Class-X graveyard."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    items = store.list_hypotheses(status=status)
    return {
        "ok": True,
        "total": len(items),
        "candidates": [h for h in items if h["status"] == "CANDIDATE_SHADOW"],
        "graveyard": [h for h in items if h["status"] == "GRAVEYARD_X"],
        "items": items,
    }


@router.get("/cio")
async def get_brain_cio(
    symbol: Optional[str] = Query(default="ALL"),
    limit: int = Query(default=40, ge=1, le=200),
):
    """Return current Meta-CIO directives, SHA-256 decision log, and Shadow graduation scoreboard."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    directives = store.get_meta("latest_cio_directives")
    if not directives:
        directives = await evaluate_all_symbols(store=store, persist=True)
    return {
        "ok": True,
        "ai_provider": AI_BRAIN_PROVIDER,
        "directives": directives,
        "scoreboard": store.get_shadow_scoreboard(),
        "decisions": store.list_shadow_decisions(symbol=symbol, limit=limit),
    }


@router.get("/antigravity/inbox")
async def get_antigravity_inbox(
    unreviewed_only: bool = Query(default=True),
    limit: int = Query(default=40, ge=1, le=150),
):
    """Return structured 7/24 event inbox prepared exclusively for Antigravity review."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    if unreviewed_only:
        packet = build_antigravity_review_packet(store=store, limit=limit, write_file=False)
        return {"ok": True, **packet}
    return {
        "ok": True,
        "ai_provider": AI_BRAIN_PROVIDER,
        "events": store.list_antigravity_inbox(unreviewed_only=False, limit=limit),
    }


@router.post("/antigravity/reflect", dependencies=[Depends(require_admin)])
async def post_antigravity_reflection(payload: dict[str, Any]):
    """Commit Antigravity's structured reflection & lessons into Temporal Graph + LLM Wiki."""
    res = await asyncio.to_thread(apply_antigravity_reflection, payload, get_brain_store())
    return {"ok": True, **res}


@router.get("/wiki")
async def get_brain_wiki():
    """Return compiled Karpathy-style LLM Wiki markdown pages."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    pages = store.list_wiki_pages()
    return {"ok": True, "count": len(pages), "pages": pages}


@router.get("/wiki/search")
async def search_brain_wiki(
    q: str = Query(..., min_length=2, max_length=200),
    limit: int = Query(default=12, ge=1, le=40),
):
    """QMD-style local hybrid BM25 + token-coverage + evidence-class recall search."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    hits = store.hybrid_recall_search(q, limit=limit)
    store.log_activity(
        kind="RECALL",
        severity="info",
        title=f"Hafıza araması: '{q[:60]}' ({len(hits)} eşleşme)",
        detail=hits[0]["title"] if hits else "Eşleşme bulunamadı",
    )
    return {"ok": True, "query": q, "count": len(hits), "results": hits}


@router.get("/episodes")
async def get_brain_episodes(
    symbol: str = Query(default="NDX.INDX"),
    regime: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
):
    """Return Outcome-Weighted Memory recall for a symbol & regime."""
    await asyncio.to_thread(_ensure_bootstrapped)
    store = get_brain_store()
    return {"ok": True, **store.recall_outcome_weighted_episodes(symbol=symbol, regime=regime, limit=limit)}


@router.post("/sync", dependencies=[Depends(require_admin)])
async def trigger_brain_sync():
    """Synchronize go-live cards, KAPI_KAYIT_DEFTERI, live trades, and rebuild LLM Wiki."""
    summary = await asyncio.to_thread(run_full_ingest, get_brain_store())
    return {"ok": True, "summary": summary}


@router.post("/train-historical", dependencies=[Depends(require_admin)])
async def trigger_historical_training(
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False, description="Run synchronously (useful for scripts/tests)"),
):
    """Run Walk-Forward Historical Replay + News Reaction Speed Lab + Autonomous R&D 6/6 Gate."""
    store = get_brain_store()
    state = get_training_state(store)
    if state.get("status") == "running":
        return {"ok": True, "status": "already_running", "training": state}

    if sync:
        result = await asyncio.to_thread(run_walk_forward_replay, store)
        await evaluate_all_symbols(store=store, persist=True)
        return {"ok": True, "status": "completed", "training": result}

    def _job() -> None:
        run_walk_forward_replay(store)

    background_tasks.add_task(_job)
    return {"ok": True, "status": "started", "message": "Tarihsel walk-forward eğitim arka planda başlatıldı."}


@router.post("/evaluate-now", dependencies=[Depends(require_admin)])
async def trigger_cio_evaluation():
    """Run an immediate live Meta-CIO shadow evaluation + shadow resolution across all 4 symbols."""
    store = get_brain_store()
    resolved = await resolve_pending_shadow_decisions(store=store)
    directives = await evaluate_all_symbols(store=store, persist=True)
    return {
        "ok": True,
        "resolved_shadow_decisions": resolved,
        "directives": directives,
        "scoreboard": store.get_shadow_scoreboard(),
    }

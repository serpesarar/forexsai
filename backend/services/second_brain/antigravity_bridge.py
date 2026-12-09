"""Pure Antigravity-Only AI Bridge for CORTEX v2.

POLICY (User Decision 2026-12-09):
  - CORTEX v2 uses EXCLUSIVELY Antigravity (the user's existing Antigravity account).
  - ZERO DeepSeek, ZERO Kimi, ZERO Claude CLI calls inside CORTEX v2.
  - `claude_decider/` remains completely isolated as a separate legacy system.

How it works:
  1. The 7/24 zero-LLM spine (`live_observer.py`) captures every breaking news reaction,
     unscheduled price/volume shock, closed bot trade, and shadow drift into `antigravity_inbox`.
  2. `build_antigravity_review_packet()` compiles all unreviewed events + live CIO state
     into a structured briefing packet (`backend/data/second_brain/antigravity_inbox.json`).
  3. Antigravity (via Scheduled Automation or interactive turn) reviews the packet,
     runs 6/6 backtests on our 11.14M-bar archive, and commits structured reflections
     via `apply_antigravity_reflection()`.
  4. Optionally, when running in an environment with Antigravity's native local
     `ConversationService` (`ANTIGRAVITY_LS_ADDRESS` + `ANTIGRAVITY_CSRF_TOKEN`),
     critical alarms can trigger an event-driven Antigravity review with cooldown protection.
"""
from __future__ import annotations

import json
import logging
import os
import time
import urllib.request
from pathlib import Path
from typing import Any, Optional

from .memory_store import DEFAULT_DATA_DIR, SecondBrainStore, get_brain_store
from .schema import AI_BRAIN_PROVIDER, BrainNode, utc_now_iso

logger = logging.getLogger(__name__)

INBOX_JSON_PATH: Path = DEFAULT_DATA_DIR / "antigravity_inbox.json"
DEFAULT_WAKE_COOLDOWN_S: int = 1800  # max 1 event-triggered Antigravity conversation per 30 min

_LAST_WAKE_TS: float = 0.0


def build_antigravity_review_packet(
    store: Optional[SecondBrainStore] = None,
    limit: int = 40,
    write_file: bool = True,
) -> dict[str, Any]:
    """Assemble all unreviewed 7/24 live events into a concise briefing for Antigravity."""
    st = store or get_brain_store()
    pending = st.list_antigravity_inbox(unreviewed_only=True, limit=limit)
    live_news = st.list_live_news_tracking(limit=25)
    scoreboard = st.get_shadow_scoreboard()
    directives = st.get_meta("latest_cio_directives") or []
    ep_stats = st.get_episode_stats()

    packet = {
        "ai_provider": AI_BRAIN_PROVIDER,
        "generated_at": utc_now_iso(),
        "unreviewed_count": len(pending),
        "pending_events": pending,
        "live_news_reactions": live_news,
        "cio_directives": directives,
        "shadow_scoreboard": scoreboard,
        "episode_stats": ep_stats,
        "reflection_schema": {
            "verdict_summary": "Short Turkish summary of what was discovered",
            "reviewed_event_ids": ["list of inbox event IDs processed"],
            "lessons": [
                {
                    "id": "ag_lesson_<slug>",
                    "symbol": "NDX.INDX | GDAXI.INDX | XAUUSD | USOIL.FOREX | null",
                    "title": "Concise lesson title",
                    "evidence_class": "C | C+ | B | X",
                    "summary": "Evidence-grounded finding (never invent live rules without 6/6 gate)",
                }
            ],
            "hypothesis_ideas": ["Concrete rules to queue for 6/6 Go-Live Gate testing"],
        },
    }
    if write_file:
        INBOX_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
        INBOX_JSON_PATH.write_text(json.dumps(packet, indent=2, ensure_ascii=False), encoding="utf-8")
    return packet


def apply_antigravity_reflection(
    reflection: dict[str, Any],
    store: Optional[SecondBrainStore] = None,
) -> dict[str, Any]:
    """Persist Antigravity's verified autopsy & lessons into the Temporal Graph + LLM Wiki."""
    st = store or get_brain_store()
    summary = str(reflection.get("verdict_summary") or "Antigravity reflection completed").strip()
    reviewed_ids = [str(x) for x in (reflection.get("reviewed_event_ids") or []) if x]
    raw_lessons = reflection.get("lessons") or []

    nodes: list[BrainNode] = []
    for i, item in enumerate(raw_lessons):
        if not isinstance(item, dict):
            continue
        lid = str(item.get("id") or f"ag_lesson_{int(time.time())}_{i}")
        ev_cls = str(item.get("evidence_class") or "C").upper()
        # Safety invariant: an LLM reflection alone CANNOT self-promote to Class A/B+ live rule
        # without passing the 6/6 quantitative gate; cap unverified verbal lessons at C+.
        if ev_cls in ("A", "A-", "B+", "B"):
            ev_cls = "C+"
        nodes.append(
            BrainNode(
                id=f"lesson:{lid}" if not lid.startswith("lesson:") else lid,
                node_type="lesson",
                label=str(item.get("title") or lid)[:100],
                symbol=item.get("symbol"),
                evidence_class=ev_cls,
                status="GRAVEYARD" if ev_cls == "X" else "ACTIVE",
                valid_from=utc_now_iso()[:10],
                summary=str(item.get("summary") or "")[:400],
                metrics={"author": AI_BRAIN_PROVIDER, "requires_6_of_6_gate": True},
            )
        )

    added_nodes = st.upsert_nodes(nodes)
    marked = st.mark_antigravity_events_reviewed(reviewed_ids, summary)
    wiki = st.rebuild_wiki()
    st.log_activity(
        kind="REFLECT",
        severity="positive",
        title=f"Antigravity Otopsi Tamamlandı ({marked} olay, {added_nodes} ders)",
        detail=summary[:280],
    )
    return {
        "ai_provider": AI_BRAIN_PROVIDER,
        "events_marked_reviewed": marked,
        "lessons_added": added_nodes,
        "wiki_pages": wiki["pages_written"],
        "applied_at": utc_now_iso(),
    }


def trigger_local_antigravity_conversation(
    title: str,
    prompt_text: str,
    model: str = "flash",
    cooldown_s: int = DEFAULT_WAKE_COOLDOWN_S,
) -> dict[str, Any]:
    """Trigger a local Antigravity conversation via official ConversationService (when available).

    Strictly fail-open & cooldown-guarded so quota can NEVER be spammed.
    Uses only the local Antigravity server (`ANTIGRAVITY_LS_ADDRESS` + `ANTIGRAVITY_CSRF_TOKEN`).
    """
    global _LAST_WAKE_TS
    now = time.monotonic()
    if now - _LAST_WAKE_TS < cooldown_s:
        return {"triggered": False, "reason": "cooldown_active"}

    addr = os.getenv("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.getenv("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    project_id = os.getenv("ANTIGRAVITY_PROJECT_ID", "").strip()
    if not addr or not csrf:
        return {"triggered": False, "reason": "antigravity_ls_env_not_present"}

    body: dict[str, Any] = {
        "title": title[:120],
        "model": model,
        "tags": ["cortex-v2", "second-brain"],
        "prompt": [{"text": prompt_text}],
    }
    if project_id:
        body["projectId"] = project_id

    url = f"http://{addr}/product.v1.ConversationService/CreateConversation"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        _LAST_WAKE_TS = now
        return {"triggered": True, "conversation_id": (payload.get("conversation") or {}).get("id")}
    except Exception as exc:
        logger.debug("[antigravity_bridge] local trigger skipped: %s", exc)
        return {"triggered": False, "reason": str(exc)[:180]}


def get_bridge_status(store: Optional[SecondBrainStore] = None) -> dict[str, Any]:
    st = store or get_brain_store()
    unreviewed = st.list_antigravity_inbox(unreviewed_only=True, limit=100)
    return {
        "ai_provider": AI_BRAIN_PROVIDER,
        "external_llm_apis_used": False,
        "deepseek_enabled": False,
        "kimi_enabled": False,
        "claude_cli_used": False,
        "unreviewed_events": len(unreviewed),
        "inbox_path": str(INBOX_JSON_PATH),
        "local_ls_available": bool(os.getenv("ANTIGRAVITY_LS_ADDRESS") and os.getenv("ANTIGRAVITY_CSRF_TOKEN")),
    }

"""Phase D — 7/24 Event-Driven Live Eye & Observer for CORTEX v2 (Zero-LLM Spine).

Replaces naive fixed-interval polling with a true event-driven architecture:
  1. Subscribes directly to `services.newsfeed.engine.get_engine().subscribe()`
     -> Locks live `t0` price on every breaking story (relevance >= 60),
        tracks realized +5m/+15m/+60m/+240m market reactions automatically,
        and enqueues high-impact stories into the Antigravity Event Inbox.
  2. Registers a real-time 5m candle-close callback on `services.data_hub`
     -> Detects unscheduled price/volume shocks (>= 3.5x recent 5m ATR) the
        second a bar closes, logging them into the Antigravity Inbox.
  3. Periodic 5-minute resolver & 15-minute Meta-CIO cycle:
     -> Grades pending live news horizons (+5m/+15m/+60m/+240m)
     -> Grades pending Meta-CIO shadow decisions so the 6/6 graduation
        scoreboard progresses honestly toward 150 resolved events
     -> Syncs closed bot trades & rebuilds the living LLM Wiki

Strictly ANTIGRAVITY_ONLY: zero DeepSeek, zero Kimi, zero Claude CLI calls.
Kill-switch: CORTEX_V2_ENABLED=0
"""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Any, Optional

import numpy as np

from .ingestor import run_full_ingest
from .memory_store import SecondBrainStore, get_brain_store
from .meta_cio import evaluate_all_symbols, resolve_pending_shadow_decisions
from .schema import CANONICAL_SYMBOLS, normalize_symbol

logger = logging.getLogger(__name__)

ENABLED: bool = os.getenv("CORTEX_V2_ENABLED", "1") == "1"
RESOLVE_INTERVAL_S: int = int(os.getenv("CORTEX_V2_RESOLVE_INTERVAL_S", "300"))   # 5 min
CIO_INTERVAL_S: int = int(os.getenv("CORTEX_V2_OBSERVER_INTERVAL_S", "900"))      # 15 min
BREAKING_MIN_RELEVANCE: int = int(os.getenv("CORTEX_V2_NEWS_MIN_REL", "75"))
SHOCK_ATR_MULT: float = float(os.getenv("CORTEX_V2_SHOCK_ATR_MULT", "3.5"))

_CALLBACK_REGISTERED = False


async def _fetch_live_price(symbol: str) -> Optional[float]:
    try:
        from services.data_fetcher import fetch_latest_price
        p = await fetch_latest_price(symbol)
        return float(p) if p is not None and float(p) > 0 else None
    except Exception:
        return None


async def handle_breaking_news_event(story: dict[str, Any], store: Optional[SecondBrainStore] = None) -> int:
    """Process a single live breaking story in milliseconds: lock t0 price & enqueue for Antigravity."""
    st = store or get_brain_store()
    if story.get("seeded") or story.get("is_opinion"):
        return 0
    rel = int(story.get("relevance") or 0)
    urg = str(story.get("urgency") or "").lower()
    if rel < BREAKING_MIN_RELEVANCE and not (urg in ("breaking", "high") and rel >= 70):
        return 0

    raw_syms = story.get("symbols") or []
    syms = [normalize_symbol(s) for s in raw_syms]
    syms = [s for s in syms if s in CANONICAL_SYMBOLS]
    if not syms:
        # Macro stories (Fed/CPI/geopolitics) affect NDX & XAUUSD as primary benchmarks
        if str(story.get("event_type") or "").lower() in ("central_bank", "macro", "geopolitical", "rates"):
            syms = ["NDX.INDX", "XAUUSD"]
        else:
            return 0

    story_id = str(story.get("id") or "")
    headline = str(story.get("headline") or "")
    event_type = str(story.get("event_type") or "LIVE_STORY")
    source = str(story.get("first_source") or "")
    seen_at = str(story.get("first_seen_at") or datetime.now(timezone.utc).isoformat())

    tracked = 0
    for sym in syms:
        price_t0 = await _fetch_live_price(sym)
        if price_t0 is not None:
            st.record_live_news_sighting(
                story_id=story_id,
                symbol=sym,
                headline=headline,
                price_t0=price_t0,
                event_type=event_type,
                source=source,
                relevance=rel,
                seen_at=seen_at,
            )
            tracked += 1
        if rel >= 75 or str(story.get("urgency") or "").lower() in ("breaking", "high"):
            st.enqueue_antigravity_event(
                event_kind="BREAKING_NEWS",
                symbol=sym,
                severity="warning",
                headline=f"[{event_type}] {headline[:180]}",
                payload={
                    "story_id": story_id,
                    "source": source,
                    "relevance": rel,
                    "price_t0": price_t0,
                    "seen_at": seen_at,
                },
                event_id=f"ag_news:{story_id}:{sym}",
            )
            st.log_activity(
                kind="ALARM",
                severity="warning",
                symbol=sym,
                title=f"Canlı Haber Kilidi [{event_type}]" + (f" @ {price_t0:.2f}" if price_t0 else ""),
                detail=headline[:200],
            )
    return tracked


async def resolve_live_news_reactions(store: Optional[SecondBrainStore] = None) -> int:
    """Fill +5m / +15m / +60m / +240m realized bp returns for tracked live breaking stories."""
    st = store or get_brain_store()
    pending = st.list_live_news_tracking(status="TRACKING", limit=80)
    if not pending:
        return 0
    now = datetime.now(timezone.utc)
    updated_count = 0
    for row in pending:
        try:
            seen_dt = datetime.fromisoformat(str(row["seen_at"]).replace("Z", "+00:00"))
        except Exception:
            continue
        age_min = (now - seen_dt).total_seconds() / 60.0
        if age_min < 5.0:
            continue
        price_now = await _fetch_live_price(row["symbol"])
        if price_now is None or not row["price_t0"]:
            continue
        bp = round((price_now - float(row["price_t0"])) / float(row["price_t0"]) * 10000.0, 2)
        patch: dict[str, Any] = {}
        # Fill a horizon only near its time. Before, a late poll (restart, missed loop) wrote the
        # same 70-minute price into the +5m, +15m and +60m columns (2026-12-09 audit).
        for key, horizon in (("ret_5m_bp", 5.0), ("ret_15m_bp", 15.0), ("ret_60m_bp", 60.0)):
            if row[key] is None and horizon <= age_min <= horizon + max(8.0, horizon * 0.25):
                patch[key] = bp
        if "ret_60m_bp" in patch:
            r5 = patch.get("ret_5m_bp", row["ret_5m_bp"])
            r60 = abs(bp)
            if r5 is not None and r60 > 1.0:
                patch["t50_observed_min"] = 5.0 if abs(float(r5)) >= 0.5 * r60 else 15.0
        if row["ret_240m_bp"] is None and 240.0 <= age_min <= 300.0:
            patch["ret_240m_bp"] = bp
            patch["status"] = "RESOLVED"
        elif age_min >= 300.0:
            patch["status"] = "RESOLVED"

        if patch:
            st.update_live_news_returns(row["id"], patch)
            updated_count += 1
            if patch.get("status") == "RESOLVED":
                # Enqueue resolved live news reaction for Antigravity autopsy
                st.enqueue_antigravity_event(
                    event_kind="NEWS_REACTION_RESOLVED",
                    symbol=row["symbol"],
                    severity="info",
                    headline=(
                        f"Haber Tepkisi Çözüldü ({patch['ret_240m_bp']:+.1f}bp / 4sa): {row['headline'][:120]}"
                        if patch.get("ret_240m_bp") is not None
                        else f"Haber Tepkisi Çözüldü (4sa ölçümü kaçırıldı): {row['headline'][:120]}"
                    ),
                    payload={
                        "story_id": row["story_id"],
                        "event_type": row["event_type"],
                        "ret_5m_bp": patch.get("ret_5m_bp", row["ret_5m_bp"]),
                        "ret_15m_bp": patch.get("ret_15m_bp", row["ret_15m_bp"]),
                        "ret_60m_bp": patch.get("ret_60m_bp", row["ret_60m_bp"]),
                        "ret_240m_bp": patch.get("ret_240m_bp", row["ret_240m_bp"]),
                    },
                    event_id=f"ag_newsres:{row['story_id']}:{row['symbol']}",
                )
    return updated_count


async def on_5m_candle_close(
    symbol: str,
    timeframe: str = "5m",
    candles: Optional[list[dict[str, Any]]] = None,
) -> None:
    """Real-time 5m candle-close eye: detects >= 3.5x ATR unscheduled shocks instantaneously.
    Matches DataHub's 2-arg callback contract `cb(symbol, timeframe)` AND accepts optional pre-fetched candles.
    """
    canon = normalize_symbol(symbol)
    if canon not in CANONICAL_SYMBOLS:
        return
    if not candles:
        try:
            from services.data_fetcher import fetch_ohlc_data
            candles = await fetch_ohlc_data(canon, timeframe, limit=30)
        except Exception:
            candles = None
    if not candles or len(candles) < 25:
        return
    try:
        highs = np.array([float(c.get("high") or c.get("h") or 0) for c in candles[-25:]], dtype=np.float64)
        lows = np.array([float(c.get("low") or c.get("l") or 0) for c in candles[-25:]], dtype=np.float64)
        opens = np.array([float(c.get("open") or c.get("o") or 0) for c in candles[-25:]], dtype=np.float64)
        closes = np.array([float(c.get("close") or c.get("c") or 0) for c in candles[-25:]], dtype=np.float64)
        if np.any(closes <= 0):
            return
        prev_ranges = highs[:-1] - lows[:-1]
        base_atr = float(np.median(prev_ranges))
        last_move = float(closes[-1] - opens[-1])
        last_range = float(highs[-1] - lows[-1])
        if base_atr <= 0:
            return
        shock_ratio = last_range / base_atr
        if shock_ratio >= SHOCK_ATR_MULT:
            move_bp = round(last_move / opens[-1] * 10000.0, 1)
            bar_ts = str(candles[-1].get("timestamp") or candles[-1].get("time") or "")
            st = get_brain_store()
            st.enqueue_antigravity_event(
                event_kind="PRICE_SHOCK",
                symbol=canon,
                severity="warning",
                headline=f"{canon} 5m Şok ({shock_ratio:.1f}× ATR, {move_bp:+.1f}bp)",
                payload={
                    "timeframe": timeframe,
                    "bar_ts": bar_ts,
                    "shock_ratio": round(shock_ratio, 2),
                    "move_bp": move_bp,
                    "close": float(closes[-1]),
                },
                event_id=f"ag_shock:{canon}:{bar_ts}",
            )
            st.log_activity(
                kind="ALARM",
                severity="warning",
                symbol=canon,
                title=f"Anlık 5m Şok Tespit Edildi ({shock_ratio:.1f}× ATR, {move_bp:+.1f}bp)",
                detail="Antigravity olay gelen kutusuna eklendi (haber kaynaklı mı habersiz mi kontrol edilecek).",
            )
    except Exception as exc:
        logger.debug("[second_brain] 5m candle shock check skipped: %s", exc)


async def sync_breaking_stories_from_supabase(
    store: Optional[SecondBrainStore] = None,
    lookback_hours: int = 6,
) -> int:
    """Fail-open Supabase `news_stories` watcher so breaking Fed/CPI/macro stories written by
    Railway's NewsEngine are also tracked locally and enqueued into the Antigravity Event Inbox.
    """
    st = store or get_brain_store()
    try:
        from datetime import timedelta
        from database.supabase_client import get_supabase_client, is_db_available
        if not is_db_available():
            return 0
        client = get_supabase_client()
        if client is None:
            return 0
        since_iso = (datetime.now(timezone.utc) - timedelta(hours=lookback_hours)).isoformat()
        res = (
            client.table("news_stories")
            .select("id,headline,first_seen_at,first_source,event_type,symbols,urgency,relevance,is_opinion,seeded")
            .gte("first_seen_at", since_iso)
            .gte("relevance", BREAKING_MIN_RELEVANCE)
            .order("first_seen_at", desc=True)
            .limit(40)
            .execute()
        )
        rows = (res.get("data") if isinstance(res, dict) else getattr(res, "data", None)) or []
    except Exception as exc:
        logger.debug("[second_brain] Supabase breaking news poll skipped: %s", exc)
        return 0

    existing_ids = {r["story_id"] for r in st.list_live_news_tracking(limit=300)}
    new_tracked = 0
    for row in rows:
        sid = str(row.get("id") or "")
        if not sid or sid in existing_ids:
            continue
        new_tracked += await handle_breaking_news_event(row, store=st)
    return new_tracked


async def _newsfeed_subscriber_loop() -> None:
    """Listen continuously to NewsEngine push events (0ms latency, 0 LLM cost)."""
    await asyncio.sleep(15)
    try:
        from services.newsfeed.engine import get_engine
        engine = get_engine()
        async for ev in engine.subscribe():
            if ev.get("type") == "story" and isinstance(ev.get("story"), dict):
                await handle_breaking_news_event(ev["story"])
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.debug("[second_brain] newsfeed subscriber stopped (fail-open): %s", exc)


def _register_datahub_eye() -> None:
    global _CALLBACK_REGISTERED
    if _CALLBACK_REGISTERED:
        return
    try:
        from services.data_hub import register_candle_close_callback
        register_candle_close_callback("5m", on_5m_candle_close)
        _CALLBACK_REGISTERED = True
    except Exception as exc:
        logger.debug("[second_brain] DataHub 5m callback registration skipped: %s", exc)


async def observer_loop() -> None:
    """Main 7/24 CORTEX v2 lifespan orchestrator (Event-Driven Eye + Resolvers + Meta-CIO)."""
    if not ENABLED:
        return
    await asyncio.sleep(25)
    _register_datahub_eye()
    asyncio.create_task(_newsfeed_subscriber_loop(), name="cortex_v2:news_eye")
    logger.info("[second_brain] CORTEX v2 7/24 event-driven eye started (ANTIGRAVITY_ONLY, SHADOW)")

    tick = 0
    while True:
        try:
            store = get_brain_store()
            # Every 5 min: poll Supabase breaking news delta, check 5m shocks, resolve news & shadow decisions
            await sync_breaking_stories_from_supabase(store)
            for sym in CANONICAL_SYMBOLS:
                await on_5m_candle_close(sym, "5m")
            await resolve_live_news_reactions(store)
            await resolve_pending_shadow_decisions(store)

            # Every 15 min (3 ticks): run Meta-CIO evaluation
            if tick % 3 == 0:
                if tick % 12 == 0:
                    await asyncio.to_thread(run_full_ingest, store)
                await evaluate_all_symbols(store=store, persist=True)

            tick += 1
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("[second_brain] observer tick degraded (fail-open): %s", exc)
        await asyncio.sleep(RESOLVE_INTERVAL_S)

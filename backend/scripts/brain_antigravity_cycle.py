#!/usr/bin/env python3
"""Antigravity-Only CORTEX v2 Review Cycle CLI.

Usage:
  .venv/bin/python backend/scripts/brain_antigravity_cycle.py --prepare
  .venv/bin/python backend/scripts/brain_antigravity_cycle.py --apply path/to/reflection.json
  .venv/bin/python backend/scripts/brain_antigravity_cycle.py --status
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

try:
    from dotenv import load_dotenv
    load_dotenv(_BACKEND / ".env")
    load_dotenv(_BACKEND.parent / ".env")
except Exception:
    pass

from services.second_brain.antigravity_bridge import (
    apply_antigravity_reflection,
    build_antigravity_review_packet,
    get_bridge_status,
)
from services.second_brain.ingestor import run_full_ingest
from services.second_brain.live_observer import (
    resolve_live_news_reactions,
    sync_breaking_stories_from_supabase,
)
from services.second_brain.memory_store import get_brain_store
from services.second_brain.meta_cio import evaluate_all_symbols, resolve_pending_shadow_decisions


def main() -> None:
    parser = argparse.ArgumentParser(description="CORTEX v2 Antigravity-only cycle runner")
    parser.add_argument("--prepare", action="store_true", help="Sync data, resolve shadow trades, and export inbox packet")
    parser.add_argument("--apply", type=str, default=None, help="Apply Antigravity reflection JSON file")
    parser.add_argument("--status", action="store_true", help="Print Antigravity bridge status")
    parser.add_argument("--sync-supabase", action="store_true", help="Push full local SQLite CORTEX v2 state to all 9 Supabase tables")
    args = parser.parse_args()

    store = get_brain_store()

    if args.sync_supabase:
        res = store.sync_all_to_supabase()
        print(json.dumps({"ok": True, "synced_rows": res}, indent=2, ensure_ascii=False))
        return

    if args.apply:
        payload = json.loads(Path(args.apply).read_text(encoding="utf-8"))
        res = apply_antigravity_reflection(payload, store=store)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if args.prepare:
        run_full_ingest(store)
        asyncio.run(sync_breaking_stories_from_supabase(store))
        asyncio.run(resolve_live_news_reactions(store))
        asyncio.run(resolve_pending_shadow_decisions(store))
        asyncio.run(evaluate_all_symbols(store=store, persist=True))
        if store.enable_supabase_mirror:
            store.sync_all_to_supabase()
        packet = build_antigravity_review_packet(store=store, write_file=True)
        print(json.dumps({
            "ok": True,
            "ai_provider": packet["ai_provider"],
            "unreviewed_count": packet["unreviewed_count"],
            "live_news_tracked": len(packet["live_news_reactions"]),
            "inbox_file": str(Path(_BACKEND) / "data" / "second_brain" / "antigravity_inbox.json"),
        }, indent=2, ensure_ascii=False))
        return

    print(json.dumps(get_bridge_status(store), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

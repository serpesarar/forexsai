"""Veri bekçisi durumu ve elle tur (docs/VERI_BEKCISI.md)."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from services import veri_bekcisi as vb
from services.admin_auth import require_admin

router = APIRouter(prefix="/api/veri-bekcisi", tags=["veri-bekcisi"])


@router.get("/status")
async def status() -> Dict[str, Any]:
    """Son tur, son 200 olay, açık kutu sorunları, boşluklar, açılış testi kararları."""
    return vb.get_status()


@router.post("/run-once", dependencies=[Depends(require_admin)])
async def run_once_endpoint() -> Dict[str, Any]:
    from database.supabase_client import get_supabase_client
    db = get_supabase_client()
    if db is None:
        raise HTTPException(status_code=503, detail="Supabase yok")
    return await vb.run_once_threaded(db)

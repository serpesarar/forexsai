"""GEX duvarları + net drift gölge API — /api/gex-drift (services/gex_drift_service.py).

Okuma uçları açık (salt ölçüm); elle tetikleme yönetici ister. Yön sinyali DEĞİLDİR: GX-02 gölgede,
hüküm ≥150 olay + 6 ölçüt kartından sonra.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from services import gex_drift_service as gds
from services.admin_auth import require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/gex-drift", tags=["gex-drift"])


@router.get("/latest")
async def latest() -> Dict[str, Any]:
    """Bu süreçteki son görüntü (duvarlar, flip, drift çizgileri, strike profili)."""
    row = gds.latest()
    return {"available": bool(row), "snapshot": row or None, "note": "gölge ölçüm — yön sinyali değil"}


@router.get("/history")
async def history(ny_date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"), writer: Optional[str] = None) -> Dict[str, Any]:
    """Günün görüntüleri (drift çizgileri grafiği için)."""
    try:
        rows = gds.load_snapshots(ny_date, writer)
    except Exception as exc:
        logger.warning("[gex-drift] history hatası: %s", exc)
        raise HTTPException(status_code=503, detail="veritabanı okunamadı") from exc
    return {"ny_date": ny_date, "n": len(rows), "snapshots": rows}


@router.get("/status")
async def status() -> Dict[str, Any]:
    return gds.status()


@router.get("/report")
async def report(days: int = Query(120, ge=1, le=730)) -> Dict[str, Any]:
    """Gölge karnesi: durum (A_HOLD/BREAK/WAIT) × duvar tutma oranı, ≥150 olay hedefi."""
    try:
        return gds.report(days)
    except Exception as exc:
        logger.warning("[gex-drift] report hatası: %s", exc)
        raise HTTPException(status_code=503, detail="karne hesaplanamadı") from exc


@router.post("/run-once", dependencies=[Depends(require_admin)])
async def run_once(force: bool = False) -> Dict[str, Any]:
    try:
        return await gds.run_once(force=force)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"zincir alınamadı: {str(exc)[:200]}") from exc


@router.post("/resolve", dependencies=[Depends(require_admin)])
async def resolve(ny_date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$")) -> Dict[str, Any]:
    import asyncio
    return await asyncio.to_thread(gds.resolve_day, ny_date)

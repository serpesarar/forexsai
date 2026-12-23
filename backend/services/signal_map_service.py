"""Sinyal haritası: her saat için sistemin kaç AL, kaç SAT sinyali yazdığı.

Panel bunu son N tahminden çıkarıyordu. Hacimli sembolde (altın) son 200 tahmin yalnız bir günü kapsadığından
daha eski mumlar "nötr" görünüyordu; oysa veri çekilmemişti. Burada pencere SAAT ile seçilir, satır sayısıyla değil.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Tuple

from utils.safe_supabase import safe_get_data, safe_get_error

logger = logging.getLogger(__name__)

HOUR_S = 3600
PAGE_ROWS = 1000
MAX_ROWS = 10_000
CACHE_TTL_S = 60
_cache: Dict[Tuple[str, int], Tuple[float, Dict[str, Any]]] = {}


def bucket_hours(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, int]]:
    """Satırları UTC saatine böl. Ters-kopya (inverse) modeller bağımsız oy olmadığı için sayılmaz."""
    counts: Dict[int, Counter] = {}
    for row in rows:
        side = str(row.get("ml_direction") or "").upper()
        if side not in ("BUY", "SELL") or "inverse" in str(row.get("model_type") or ""):
            continue
        epoch = datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00")).timestamp()
        counts.setdefault(int(epoch // HOUR_S) * HOUR_S, Counter())[side] += 1
    return [{"ts": ts, "buy": c["BUY"], "sell": c["SELL"]} for ts, c in sorted(counts.items())]


def _fetch_rows(symbol: str, since: datetime) -> Tuple[List[Dict[str, Any]], bool]:
    """(satırlar, pencerenin tamamı okundu mu) — en yeniden eskiye sayfalar."""
    from database.supabase_client import get_supabase_client
    db = get_supabase_client()
    if db is None:
        raise RuntimeError("veritabanı yok")
    rows: List[Dict[str, Any]] = []
    while len(rows) < MAX_ROWS:
        result = (
            db.table("prediction_logs").select("created_at,ml_direction,model_type")
            .eq("symbol", symbol).gte("created_at", since.isoformat().replace("+00:00", "Z"))
            .order("created_at", desc=True).range(len(rows), len(rows) + PAGE_ROWS - 1).execute()
        )
        if safe_get_error(result):
            raise RuntimeError("sinyal geçmişi okunamadı")
        page = safe_get_data(result) or []
        rows.extend(page)
        if len(page) < PAGE_ROWS:
            return rows, True
    return rows, False


async def get_signal_map(symbol: str, hours: int) -> Dict[str, Any]:
    """`covered_from`: bu epoch'tan öncesi okunmadı; panel orayı "nötr" değil "bilinmiyor" göstermeli."""
    key = (symbol, hours)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_TTL_S:
        return hit[1]
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    try:
        rows, complete = await asyncio.to_thread(_fetch_rows, symbol, since)
    except Exception as exc:
        logger.warning("[signal-map] %s okunamadı: %s", symbol, exc)
        return {"available": False, "symbol": symbol, "hours": []}
    buckets = bucket_hours(rows)
    covered = int(since.timestamp()) if complete else buckets[0]["ts"] + HOUR_S
    result = {"available": True, "symbol": symbol, "covered_from": covered, "hours": buckets}
    _cache[key] = (time.monotonic(), result)
    return result

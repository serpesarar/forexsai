"""
Candle Cache Store - Persistent candle storage via Supabase
============================================================
Bridges DataHub (in-memory) ↔ Supabase (persistent).

Flow:
  1. On startup: Load historical candles from Supabase → DataHub memory
  2. On fetch:   upstream vendor API → DataHub memory → persist new candles to Supabase
  3. On restart:  Skip upstream vendor for historical data, only fetch latest delta

This reduces upstream vendor API usage by ~90% after the initial seed.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from services.daily_bars import RANK_CANONICAL, merge_daily, stamp_rank
from utils.safe_supabase import safe_get_data, safe_get_error
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Intraday interval (seconds) per timeframe — used to reject bucket-misaligned
# bars (tick snapshots with arbitrary second offsets) at the persistence
# boundary so pollution can't round-trip through Supabase (2026-07-08 fix).
_TF_INTERVAL_S: Dict[str, int] = {
    "1m": 60, "5m": 300, "15m": 900, "20m": 1200,
    "30m": 1800, "1h": 3600, "4h": 14400,
}


def _is_aligned_epoch(epoch_s: float, timeframe: str) -> bool:
    """True if the epoch sits on the timeframe's clock-bucket boundary.

    Non-intraday timeframes (eod) always pass.
    """
    interval = _TF_INTERVAL_S.get(timeframe)
    if not interval:
        return True
    return int(epoch_s) % interval == 0


#: Saat kayması koruması (2026-08-12). Bir barın damgası onun AÇILIŞ zamanıdır;
#: dolayısıyla geçerli hiçbir bar "şimdi"nin ilerisinde olamaz (koşan bar dahil).
#: MT5'in `copy_rates` `time` alanı BROKER SUNUCU saatindedir (UTC+2/+3); UTC
#: sanılıp yazıldığında barlar 2-3 saat İLERİ damgalanır — yani bu kapıdan
#: geçemez. Kayma sınıfındaki hataların TAMAMI burada durur, kaynağı ne olursa
#: olsun (endpoint, toplu doldurma, DataHub köprüsü).
#: Geçmiş vaka: 2026-05 toplu 1m doldurması (bar aralığı 02-11 → 05-07) 3 saat
#: kaymış yazıldı; fakeout dedektörünün eğitim etiketlerinin ~yarısı bozuldu.
_FUTURE_TOLERANCE_S = 90        # saat senkron payı


def _is_future_epoch(epoch_s: float, now_s: float) -> bool:
    return epoch_s > now_s + _FUTURE_TOLERANCE_S


#: Yabancı seri koruması (2026-11-04). Broker fiyatları en fazla 3 ondalıktır; Yahoo
#: float32 barları 29290.773438 gibi gelir. Gün-içi tabloda böyle satır, yazan yol
#: ne olursa olsun reddedilir.
_MAX_BROKER_DECIMALS_SCALE = 1000
_FOREIGN_PRICE_TOLERANCE = 1e-6
_EOD_TIMEFRAME = "eod"


def _is_foreign_price(candle: Dict, timeframe: str) -> bool:
    if timeframe == _EOD_TIMEFRAME:
        return False
    scaled = float(candle.get("close") or 0) * _MAX_BROKER_DECIMALS_SCALE
    return abs(scaled - round(scaled)) > _FOREIGN_PRICE_TOLERANCE


def _get_db():
    """Get Supabase client, returns None if unavailable."""
    try:
        from database.supabase_client import get_supabase_client
        return get_supabase_client()
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════
# PERSIST: Save candles from DataHub → Supabase
# ═══════════════════════════════════════════════════════════════

#: candle_cache.source kolonu var mı (migration 20261104_candle_cache_source.sql)?
#: Yoksa yazımlar kolonsuz sürer; ilk doğrulamadan sonra süreç boyunca önbellekte.
_source_column_known: Optional[bool] = None


def _source_column_available(db) -> bool:
    global _source_column_known
    if _source_column_known is None:
        result = db.table("candle_cache").select("source").limit(1).execute()
        _source_column_known = not safe_get_error(result)
        if not _source_column_known:
            logger.warning("candle_cache.source kolonu yok; migration 20261104 uygulanınca devreye girer")
    return _source_column_known


def persist_candles(symbol: str, timeframe: str, candles: List[Dict], source: str) -> int:
    """
    Save candles to Supabase. Uses upsert to avoid duplicates.
    `source` kolon varsa candle_cache.source'a yazılır; fetched_at her yazımda güncellenir.
    Returns number of candles persisted.
    """
    db = _get_db()
    if not db or not candles:
        return 0

    rows = []
    skipped_misaligned = 0
    skipped_future = 0
    skipped_foreign = 0
    now = datetime.now(timezone.utc)
    now_s = now.timestamp()
    fetched_at = now.isoformat()
    for c in candles:
        if _is_foreign_price(c, timeframe):
            skipped_foreign += 1
            continue
        # Determine candle time from either timestamp (ms) or date string
        candle_time = None
        if c.get("timestamp") and c["timestamp"] > 0:
            epoch_s = c["timestamp"] / 1000
            if not _is_aligned_epoch(epoch_s, timeframe):
                skipped_misaligned += 1
                continue  # tick artifact — never persist
            if timeframe == _EOD_TIMEFRAME and stamp_rank(int(c["timestamp"])) != RANK_CANONICAL:
                continue  # koşan günlük bar: her tur yeni damga → tabloda mükerrer gün
            if _is_future_epoch(epoch_s, now_s):
                skipped_future += 1
                continue  # saat kayması — asla yazma (bkz. _is_future_epoch)
            candle_time = datetime.fromtimestamp(
                epoch_s, tz=timezone.utc
            ).isoformat()
        elif c.get("date"):
            date_str = c["date"]
            # Handle both "2025-01-15" and "2025-01-15 09:30:00" formats
            if "T" not in date_str and " " not in date_str:
                date_str += "T00:00:00+00:00"
            candle_time = date_str

        if not candle_time:
            continue

        rows.append({
            "symbol": symbol,
            "timeframe": timeframe,
            "candle_time": candle_time,
            "open": c.get("open", 0),
            "high": c.get("high", 0),
            "low": c.get("low", 0),
            "close": c.get("close", 0),
            "volume": c.get("volume", 0),
            "fetched_at": fetched_at,
        })

    if skipped_foreign:
        logger.error(
            "persist_candles: %s/%s — %d bar yabancı seri izi taşıyor (>3 ondalık, kaynak=%s), "
            "yazılmadı. Bkz. candle_cache_karisik_besleme_2026-11-04.md",
            symbol, timeframe, skipped_foreign, source,
        )

    if not rows:
        return 0

    if _source_column_available(db):
        for row in rows:
            row["source"] = source

    # Batch upsert in chunks of 500 to avoid payload limits
    persisted = 0
    CHUNK = 500
    for i in range(0, len(rows), CHUNK):
        chunk = rows[i:i + CHUNK]
        result = db.table("candle_cache").upsert(
            chunk, on_conflict="symbol,timeframe,candle_time"
        )
        if safe_get_error(result):
            logger.error(f"Persist candles error ({symbol}/{timeframe}): {result['error']}")
        else:
            persisted += len(chunk)

    # Update metadata
    if persisted > 0:
        _update_meta(db, symbol, timeframe, rows)

    if skipped_future:
        # WARNING seviyesi bilinçli: bu sessizce yutulursa kayma tekrar eder.
        logger.warning(
            "persist_candles: %s/%s — %d bar GELECEK damgalı, yazılmadı. "
            "Muhtemel sebep: MT5 sunucu saati (UTC+2/+3) UTC sanılıyor; "
            "yazan tarafta broker offset'i ölçülüp çıkarılmalı "
            "(bkz. backend/research/candle_time_audit.py).",
            symbol, timeframe, skipped_future,
        )

    if skipped_misaligned:
        logger.debug(
            "[CandleCache] Skipped %d misaligned (tick-artifact) candles for %s/%s",
            skipped_misaligned, symbol, timeframe,
        )
    logger.info(f"[CandleCache] Persisted {persisted}/{len(candles)} candles for {symbol}/{timeframe}")
    return persisted


def _update_meta(db, symbol: str, timeframe: str, rows: List[Dict]):
    """Update candle_cache_meta with latest info."""
    try:
        # Find the latest candle time
        latest = max(r["candle_time"] for r in rows)
        db.table("candle_cache_meta").upsert({
            "symbol": symbol,
            "timeframe": timeframe,
            "last_candle_time": latest,
            "candle_count": len(rows),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }, on_conflict="symbol,timeframe")
    except Exception as e:
        logger.debug(f"Meta update failed: {e}")


# ═══════════════════════════════════════════════════════════════
# LOAD: Read candles from Supabase → DataHub
# ═══════════════════════════════════════════════════════════════

_PAGE_ROWS = 1000               # PostgREST tek yanıtta en çok bu kadar satır döner
_DAILY_ROWS_PER_DAY = 3         # eski mükerrer satırlar (broker + Yahoo + koşan bar) için pay


def _row_to_candle(row: Dict, timeframe: str) -> Optional[Dict]:
    """Supabase satırı → DataHub mumu; hizasız (tik kalıntısı) veya gelecek damgalı satır elenir."""
    ct = row["candle_time"]
    try:
        ts = int(datetime.fromisoformat(ct.replace("Z", "+00:00")).timestamp() * 1000)
    except (AttributeError, ValueError):
        ts = 0
    if ts and not _is_aligned_epoch(ts / 1000, timeframe):
        return None
    # Eski sürümlerin broker saatiyle (UTC+2/+3) yazdığı satırlar saatlerce ileridedir
    if ts and ts / 1000 > datetime.now(timezone.utc).timestamp() + _TF_INTERVAL_S.get(timeframe, 60):
        return None
    return {"timestamp": ts, "date": ct,
            **{k: float(row[k]) for k in ("open", "high", "low", "close", "volume")}}


def _fetch_page(db, symbol: str, timeframe: str, start: int, count: int) -> List[Dict]:
    """En yeniden eskiye `start`. satırdan itibaren `count` satır. Okuma hatası istisna fırlatır."""
    result = (
        db.table("candle_cache")
        .select("candle_time,open,high,low,close,volume")
        .eq("symbol", symbol)
        .eq("timeframe", timeframe)
        .order("candle_time", desc=True)
        .range(start, start + count - 1)
        .execute()
    )
    if safe_get_error(result):
        raise RuntimeError(f"candle_cache read failed: {symbol}/{timeframe} @{start}")
    return safe_get_data(result) or []


def load_history(symbol: str, timeframe: str, bars: int, workers: int = 4) -> List[Dict]:
    """Son `bars` satır (sayfalı, eski→yeni). Sayfa hatası istisna fırlatır: delikli geçmiş dönmez."""
    db = _get_db()
    if not db:
        return []
    starts = range(0, bars, _PAGE_ROWS)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pages = list(pool.map(
            lambda s: _fetch_page(db, symbol, timeframe, s, min(_PAGE_ROWS, bars - s)), starts))
    # Sayfalar okunurken yeni bar yazılırsa sınırdaki satır iki kez gelir → zaman damgasıyla tekilleşir
    unique = {row["candle_time"]: row for page in pages for row in page}
    candles = [c for c in (_row_to_candle(r, timeframe) for r in unique.values()) if c]
    return sorted(candles, key=lambda c: c["timestamp"])


def load_candles(symbol: str, timeframe: str, limit: int = 500) -> List[Dict]:
    """
    Load cached candles from Supabase.
    Returns candles in DataHub format (sorted by time ascending).
    """
    db = _get_db()
    if not db:
        return []
    try:
        rows = _fetch_page(db, symbol, timeframe, 0, limit)
        candles = [c for c in (_row_to_candle(r, timeframe) for r in reversed(rows)) if c]
        logger.info(f"[CandleCache] Loaded {len(candles)} cached candles for {symbol}/{timeframe}")
        return candles
    except Exception as e:
        logger.error(f"Load candles error ({symbol}/{timeframe}): {e}")
        return []


def load_daily_candles(symbol: str, limit: int) -> List[Dict]:
    """Son `limit` İŞLEM GÜNÜ, gün başına tek bar (tablodaki mükerrerler okurken elenir)."""
    try:
        rows = load_history(symbol, _EOD_TIMEFRAME, limit * _DAILY_ROWS_PER_DAY)
    except Exception as e:
        logger.error(f"Load daily candles error ({symbol}): {e}")
        return []
    return merge_daily(rows, limit=limit)


def get_last_candle_time(symbol: str, timeframe: str) -> Optional[str]:
    """Get the timestamp of the most recent cached candle for a symbol/timeframe."""
    db = _get_db()
    if not db:
        return None

    try:
        result = (
            db.table("candle_cache_meta")
            .select("last_candle_time")
            .eq("symbol", symbol)
            .eq("timeframe", timeframe)
            .limit(1)
            .execute()
        )
        if safe_get_data(result) and len(result["data"]) > 0:
            return result["data"][0].get("last_candle_time")
    except Exception as e:
        logger.debug(f"Get last candle time error: {e}")
    return None


def purge_stale_candles(symbol: Optional[str] = None, max_age_hours: float = 96) -> Dict:
    """Delete cached candles older than `max_age_hours`.

    If `symbol` is None, purges ALL tracked symbols.
    Returns a dict with per-symbol/timeframe counts of deleted rows.
    """
    from datetime import timedelta
    db = _get_db()
    if not db:
        return {"available": False, "deleted": {}}

    cutoff_dt = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
    cutoff_iso = cutoff_dt.isoformat()

    deleted: Dict = {}
    try:
        query = db.table("candle_cache").delete().lt("candle_time", cutoff_iso)
        if symbol:
            query = query.eq("symbol", symbol)
        result = query.execute()
        deleted["rows_deleted"] = len(result.data) if result.data else 0
        deleted["cutoff"] = cutoff_iso
        if symbol:
            deleted["symbol"] = symbol
        logger.info(
            "[CandleCache] Purged stale candles (symbol=%s, max_age_hours=%.1f, cutoff=%s, rows=%s)",
            symbol or "ALL", max_age_hours, cutoff_iso, deleted["rows_deleted"],
        )
    except Exception as e:
        logger.error(f"purge_stale_candles error: {e}")
        deleted["error"] = str(e)

    return {"available": True, "deleted": deleted}


def get_cache_stats() -> Dict:
    """Get cache statistics for monitoring."""
    db = _get_db()
    if not db:
        return {"available": False}

    try:
        result = db.table("candle_cache_meta").select("*").execute()
        if safe_get_data(result):
            stats = {}
            for row in result["data"]:
                key = f"{row['symbol']}/{row['timeframe']}"
                stats[key] = {
                    "count": row.get("candle_count", 0),
                    "last_candle": row.get("last_candle_time"),
                    "updated": row.get("updated_at"),
                }
            return {"available": True, "entries": stats}
    except Exception as e:
        logger.debug(f"Cache stats error: {e}")
    return {"available": True, "entries": {}}

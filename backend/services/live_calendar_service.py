"""Gerçek ekonomik takvim — ForexFactory'nin herkese açık haftalık dışa aktarımı.

Eski `economic_calendar_service` olay saatlerini sabit kurallardan üretiyordu (ör. NFP'yi
"ayın ilk cuması 13:30 UTC" sayar, tatili ve yaz saatini bilmezdi). Bu servis
yayımlanan takvimi okur; veri alınamazsa olay UYDURMAZ, `available=False` döner.
2026-12-22'den beri sinyal tarafı da (takvim kapısı, ML olay günü etiketi, sinyal
snapshot'ı, AI Panel) bu kaynağı kullanır; `available=False` iken hepsi etkisizdir.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

FEED_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
SOURCE_NAME = "ForexFactory"
REQUEST_TIMEOUT_S = 15.0
CACHE_TTL = timedelta(hours=1)          # kaynak sık sorgulanmayı istemiyor
RETRY_AFTER_ERROR = timedelta(minutes=5)
MAX_STALE = timedelta(hours=24)         # bundan eski kopya gösterilmez

ALL_SYMBOLS = ["NDX.INDX", "GDAXI.INDX", "XAUUSD", "USOIL.FOREX"]
CURRENCY_SYMBOLS: Dict[str, List[str]] = {
    "USD": ALL_SYMBOLS,
    "EUR": ["GDAXI.INDX"],
    "ALL": ["USOIL.FOREX"],             # OPEC toplantıları "All" etiketiyle gelir
}
OIL_ONLY_MARKERS = ("crude oil", "opec", "natural gas")
# Kaynak EIA ham petrol stoklarını "Low" etiketler; petrol için yüksek etkili sayılır
# (takvim kapısının ve decider'ın önceden beri uyguladığı politika; saat kaynaktan gelir).
HIGH_IMPACT_OVERRIDES = ("crude oil inventories",)

_cache: Dict[str, Any] = {"events": None, "fetched_at": None, "last_try": None}
_lock = asyncio.Lock()


def _affected_symbols(title: str, currency: str) -> List[str]:
    if any(marker in title.lower() for marker in OIL_ONLY_MARKERS):
        return ["USOIL.FOREX"]
    return list(CURRENCY_SYMBOLS.get(currency.upper(), []))


def effective_impact(event: Dict[str, Any]) -> str:
    """Olayın sistemde kullanılan etki düzeyi: high | medium | low | holiday."""
    if event["title"].lower() in HIGH_IMPACT_OVERRIDES:
        return "high"
    return str(event["impact"]).lower()


def parse_events(rows: Any) -> List[Dict[str, Any]]:
    """Ham satırları UTC zamanlı olaylara çevirir; bozuk satırı atlar."""
    events: List[Dict[str, Any]] = []
    for row in rows if isinstance(rows, list) else []:
        try:
            title = str(row["title"]).strip()
            currency = str(row["country"]).strip().upper()
            when = datetime.fromisoformat(str(row["date"]))
            if when.tzinfo is None or not title:
                raise ValueError("saat dilimi veya başlık yok")
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("Takvim satırı atlandı: %s", exc)
            continue
        utc = when.astimezone(timezone.utc)
        events.append({
            "id": f"{currency}-{utc:%Y%m%dT%H%M}-{title}".replace(" ", "_"),
            "title": title,
            "currency": currency,
            "timestamp": utc.isoformat(),
            "impact": str(row.get("impact") or "Low"),
            "forecast": row.get("forecast") or None,
            "previous": row.get("previous") or None,
            "affected_symbols": _affected_symbols(title, currency),
        })
    return sorted(events, key=lambda e: e["timestamp"])


async def _download() -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_S, follow_redirects=True) as client:
        response = await client.get(FEED_URL)
        response.raise_for_status()
        events = parse_events(response.json())
    if not events:
        raise ValueError("takvim boş döndü")
    return events


async def _refresh_if_needed(now: datetime) -> None:
    async with _lock:
        fetched, last_try = _cache["fetched_at"], _cache["last_try"]
        if fetched and now - fetched < CACHE_TTL:
            return
        if last_try and now - last_try < RETRY_AFTER_ERROR:
            return
        _cache["last_try"] = now
        try:
            _cache["events"] = await _download()
            _cache["fetched_at"] = now
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Ekonomik takvim alınamadı: %s", exc)


async def get_live_calendar(symbol: Optional[str] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Bu haftanın gerçek olayları; `symbol` verilirse yalnız onu etkileyenler."""
    now = now or datetime.now(timezone.utc)
    await _refresh_if_needed(now)
    fetched = _cache["fetched_at"]
    if not fetched or now - fetched > MAX_STALE:
        return {"available": False, "source": SOURCE_NAME, "fetched_at": None, "events": []}
    events = _cache["events"]
    if symbol:
        events = [e for e in events if symbol in e["affected_symbols"]]
    return {
        "available": True,
        "source": SOURCE_NAME,
        "fetched_at": fetched.isoformat(),
        "events": events,
    }


async def high_impact_events_near(symbol: str, minutes: int, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """`symbol`ü etkileyen, şimdiden en çok ±`minutes` uzaktaki yüksek etkili olaylar."""
    now = now or datetime.now(timezone.utc)
    window = timedelta(minutes=minutes)
    calendar = await get_live_calendar(symbol, now)
    return [e for e in calendar["events"]
            if effective_impact(e) == "high" and abs(datetime.fromisoformat(e["timestamp"]) - now) <= window]

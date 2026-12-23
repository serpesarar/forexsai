"""
Economic Calendar & Earnings Service
=====================================
Yayımlanan gerçek takvimin (`live_calendar_service`) eski arayüzle sunumu.

2026-12-22'ye kadar olaylar haftanın gününden türetiliyordu (ör. her Salı
"Durable Goods", her ayın ilk iş günü "ISM"). Artık hiçbir olay üretilmez:
kaynak yoksa liste boş, `is_available()` False döner.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from services.live_calendar_service import effective_impact, get_live_calendar

_NY = ZoneInfo("America/New_York")
_SHORT_NAMES = {"NDX.INDX": "NDX", "GDAXI.INDX": "DAX", "XAUUSD": "XAUUSD", "USOIL.FOREX": "USOIL"}


@dataclass
class EconomicEvent:
    id: str
    timestamp: datetime
    currency: str  # USD, EUR, GBP, etc.
    event_name: str
    impact: str  # high, medium, low, holiday
    actual: Optional[str]
    forecast: Optional[str]
    previous: Optional[str]
    affected_symbols: List[str]
    is_earnings: bool = False
    company: Optional[str] = None


def _to_event(row: Dict[str, Any]) -> EconomicEvent:
    return EconomicEvent(
        id=row["id"],
        timestamp=datetime.fromisoformat(row["timestamp"]),
        currency=row["currency"],
        event_name=row["title"],
        impact=effective_impact(row),
        actual=None,  # kaynak gerçekleşen değeri vermiyor
        forecast=row["forecast"],
        previous=row["previous"],
        affected_symbols=[_SHORT_NAMES.get(s, s) for s in row["affected_symbols"]],
    )


class EconomicCalendarService:
    """Bugünün (New York günü) gerçek ekonomik olayları."""

    async def is_available(self) -> bool:
        """Takvim kaynağı şu an kullanılabilir mi (boş gün ile kesintiyi ayırır)."""
        return bool((await get_live_calendar())["available"])

    async def fetch_today_events(self) -> List[EconomicEvent]:
        """Bugünün olayları; kaynak yoksa boş liste."""
        today = datetime.now(_NY).date()
        events = [_to_event(row) for row in (await get_live_calendar())["events"]]
        return [e for e in events if e.timestamp.astimezone(_NY).date() == today]

    async def fetch_earnings_today(self) -> List[EconomicEvent]:
        """Bilanço kaynağı bağlı değil; uydurma veri yerine boş liste."""
        return []

    async def get_events_for_symbol(self, symbol: str, hours_back: int = 24) -> List[EconomicEvent]:
        """Sembolü etkileyen bugünkü orta/yüksek etkili olaylar, en yenisi önce."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        events = [e for e in await self.fetch_today_events()
                  if symbol in e.affected_symbols and e.timestamp >= cutoff
                  and e.impact in ("high", "medium")]
        return sorted(events, key=lambda e: e.timestamp, reverse=True)


# Singleton
_calendar_service: Optional[EconomicCalendarService] = None

def get_calendar_service() -> EconomicCalendarService:
    """Get or create economic calendar service singleton"""
    global _calendar_service
    if _calendar_service is None:
        _calendar_service = EconomicCalendarService()
    return _calendar_service


# News integration helper
async def enrich_news_with_economic_context(news_item: Dict) -> Dict:
    """
    Enrich news item with economic calendar context.
    If news matches an economic event, mark it as high impact.
    """
    calendar = get_calendar_service()
    events = await calendar.fetch_today_events()
    
    news_title = news_item.get("title", "").lower()
    news_time = news_item.get("published_at") or news_item.get("timestamp")
    
    if news_time:
        if isinstance(news_time, str):
            news_time = datetime.fromisoformat(news_time.replace("Z", "+00:00"))
        elif isinstance(news_time, datetime) and news_time.tzinfo is None:
            news_time = news_time.replace(tzinfo=timezone.utc)
        
        # Check if news is near any economic event
        for event in events:
            time_diff = abs((news_time - event.timestamp).total_seconds())
            
            # If news is within 30 minutes of economic event
            if time_diff < 1800:
                # Check if event keywords match
                event_keywords = event.event_name.lower().split()
                if any(kw in news_title for kw in event_keywords):
                    news_item["economic_event"] = {
                        "name": event.event_name,
                        "impact": event.impact,
                        "affected_symbols": event.affected_symbols
                    }
                    news_item["urgency"] = "high"
                    break
    
    return news_item

"""Gerçek ekonomik takvim: ayrıştırma, önbellek ve 'uydurma yok' davranışı."""
import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from services import live_calendar_service as svc

ROWS = [
    {"title": "Unemployment Claims", "country": "USD", "date": "2026-12-24T08:30:00-05:00", "impact": "High", "forecast": "221K", "previous": "219K"},
    {"title": "Crude Oil Inventories", "country": "USD", "date": "2026-12-23T10:30:00-05:00", "impact": "Low", "forecast": "", "previous": "-1.2M"},
    {"title": "German ifo", "country": "EUR", "date": "2026-12-22T04:00:00-05:00", "impact": "Medium", "forecast": "", "previous": ""},
    {"title": "Bozuk", "country": "USD", "date": "yarın"},
]
NOW = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def clean_cache():
    svc._cache.update(events=None, fetched_at=None, last_try=None)
    yield
    svc._cache.update(events=None, fetched_at=None, last_try=None)


def test_parse_converts_to_utc_and_skips_broken_rows():
    events = svc.parse_events(ROWS)
    assert [e["title"] for e in events] == ["German ifo", "Crude Oil Inventories", "Unemployment Claims"]
    assert events[1]["timestamp"] == "2026-12-23T15:30:00+00:00"
    assert events[1]["affected_symbols"] == ["USOIL.FOREX"]
    assert events[1]["forecast"] is None
    assert events[0]["affected_symbols"] == ["GDAXI.INDX"]


def test_failure_returns_unavailable_and_backs_off(monkeypatch):
    calls = []

    async def boom():
        calls.append(1)
        raise httpx.ConnectError("yok")

    monkeypatch.setattr(svc, "_download", boom)
    for _ in range(3):
        result = asyncio.run(svc.get_live_calendar(now=NOW))
        assert result["available"] is False and result["events"] == []
    assert len(calls) == 1


def test_cache_symbol_filter_and_stale_limit(monkeypatch):
    async def ok():
        return svc.parse_events(ROWS)

    async def boom():
        raise ValueError("bozuk")

    monkeypatch.setattr(svc, "_download", ok)
    ndx = asyncio.run(svc.get_live_calendar("NDX.INDX", now=NOW))
    assert [e["title"] for e in ndx["events"]] == ["Unemployment Claims"]
    monkeypatch.setattr(svc, "_download", boom)
    assert asyncio.run(svc.get_live_calendar(now=NOW + timedelta(hours=3)))["available"] is True
    assert asyncio.run(svc.get_live_calendar(now=NOW + timedelta(hours=30)))["available"] is False

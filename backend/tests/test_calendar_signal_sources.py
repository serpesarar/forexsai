"""Sinyal tarafındaki takvim tüketicileri yalnız yayımlanmış takvimi kullanır."""
import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from routers.news_correlation import get_economic_events
from services import live_calendar_service as live
from services import mtf_analysis_service as mtf
from services import signal_gates
from services.economic_calendar_service import get_calendar_service


def _row(title, when, country="USD", impact="High"):
    return {"title": title, "country": country, "date": when.isoformat(), "impact": impact,
            "forecast": "", "previous": ""}


def _serve(monkeypatch, rows):
    async def ok():
        return live.parse_events(rows)
    monkeypatch.setattr(live, "_download", ok)


@pytest.fixture(autouse=True)
def clean_cache(monkeypatch):
    monkeypatch.delenv("CALENDAR_GATE_ENABLED", raising=False)
    monkeypatch.delenv("CALENDAR_GATE_MINUTES", raising=False)
    live._cache.update(events=None, fetched_at=None, last_try=None)
    yield
    live._cache.update(events=None, fetched_at=None, last_try=None)


def _in(minutes):
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def _allowed(symbol):
    return asyncio.run(signal_gates.calendar_gate(symbol))[0]


@pytest.mark.parametrize("offset,allowed", [(20, False), (-20, False), (45, True), (-45, True)])
def test_gate_blocks_both_sides_of_real_event(monkeypatch, offset, allowed):
    _serve(monkeypatch, [_row("CPI m/m", _in(offset))])
    for symbol in ("XAUUSD", "XAUUSD.FOREX", "NDX.INDX", "GDAXI.INDX", "USOIL.FOREX", "NDX"):
        assert _allowed(symbol) is allowed


def test_gate_scope_by_currency_impact_and_oil(monkeypatch):
    _serve(monkeypatch, [_row("German Flash PMI", _in(5), "EUR"), _row("Housing Starts", _in(5), impact="Low")])
    assert not _allowed("GDAXI.INDX") and _allowed("NDX.INDX") and _allowed("XAUUSD")
    live._cache.update(events=None, fetched_at=None, last_try=None)
    _serve(monkeypatch, [_row("Crude Oil Inventories", _in(5), impact="Low")])
    assert not _allowed("USOIL.FOREX") and _allowed("XAUUSD")


def test_everything_is_inert_without_calendar(monkeypatch):
    async def boom():
        raise httpx.ConnectError("yok")
    monkeypatch.setattr(live, "_download", boom)
    assert _allowed("XAUUSD")
    assert asyncio.run(get_calendar_service().fetch_today_events()) == []
    assert asyncio.run(get_calendar_service().is_available()) is False
    assert asyncio.run(mtf._fetch_high_impact_event()) is None
    data = asyncio.run(get_economic_events("XAUUSD"))["data"]
    assert data["available"] is False and data["events"] == []


def test_economic_events_endpoint_returns_only_published_events(monkeypatch):
    _serve(monkeypatch, [_row("CPI m/m", _in(60)), _row("ISM", _in(-60)), _row("Final GDP", _in(60 * 30))])
    events = asyncio.run(get_economic_events("NDX"))["data"]["events"]
    assert [(e["event"], e["impact"]) for e in events] == [("CPI m/m", "high")]


@pytest.mark.parametrize("day,label", [
    ("2026-12-04", "NFP_DAY"),
    ("2026-12-09", "FOMC_POTENTIAL"),   # eski kural 16 Aralık diyordu
    ("2026-12-08", "CPI_WEEK"),
    ("2026-12-10", "CPI_WEEK"),
    ("2026-12-11", None),               # CPI geçti
    ("2026-12-16", None),
])
def test_ml_event_label_follows_published_dates(day, label):
    events = live.parse_events([
        _row("Non-Farm Employment Change", datetime(2026, 12, 4, 13, 30, tzinfo=timezone.utc)),
        _row("ADP Non-Farm Employment Change", datetime(2026, 12, 2, 13, 15, tzinfo=timezone.utc)),
        _row("Federal Funds Rate", datetime(2026, 12, 9, 19, tzinfo=timezone.utc)),
        _row("CPI y/y", datetime(2026, 12, 10, 13, 30, tzinfo=timezone.utc)),
        _row("CPI y/y", datetime(2026, 12, 16, 7, tzinfo=timezone.utc), "GBP"),
    ])
    now = datetime.fromisoformat(f"{day}T15:00:00+00:00")
    assert mtf._check_high_impact_event(events, now) == label

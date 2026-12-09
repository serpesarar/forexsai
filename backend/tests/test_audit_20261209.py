"""Regression tests for the 2026-12-09 audit fixes (Aether, calendar, patterns, verifier)."""
from __future__ import annotations

from datetime import datetime, timezone
from unittest import mock

import services.economic_calendar_service as ec
from routers.aether_studio_router import _previous_daily_close
from services.aether_symbol_registry import resolve_symbol_profile
from services.harmonic_pattern_service import _classic_tolerance_scale

DAY = 86_400_000


def test_previous_daily_close_skips_the_unfinished_day() -> None:
    base = 20_700 * DAY  # a real 2026 epoch in ms
    now = base + 10 * DAY + 3_600_000  # one hour into day 10
    daily = [{"timestamp": base + d * DAY, "close": float(d)} for d in (7, 8, 9, 10)]
    assert _previous_daily_close(daily, now) == 9.0  # day 10 is still open


def test_topic_aliases_no_longer_hijack_symbols() -> None:
    assert resolve_symbol_profile("OIL").symbol == "USOIL.FOREX"
    assert resolve_symbol_profile("GBPJPY").symbol == "GBPJPY"
    assert resolve_symbol_profile("FED").symbol != "EURUSD"


def _events_on(iso: str) -> list:
    fake = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc)

    class _FD(datetime):
        @classmethod
        def now(cls, tz=None):  # noqa: D401
            return fake

    with mock.patch.object(ec, "datetime", _FD):
        return ec.EconomicCalendarService()._generate_today_events()


def test_calendar_uses_dated_events_and_dst() -> None:
    fomc = [e for e in _events_on("2026-12-09T12:00:00") if e.event_name.startswith("FOMC")]
    assert fomc and fomc[0].timestamp.strftime("%H:%M") == "19:00"
    plain_friday = [e for e in _events_on("2026-12-11T12:00:00") if e.impact == "high"]
    assert plain_friday == []  # no fake weekly "ISM" event any more
    eia_summer = [e for e in _events_on("2026-07-08T12:00:00") if e.event_name.startswith("EIA")][0]
    eia_winter = [e for e in _events_on("2026-12-09T12:00:00") if e.event_name.startswith("EIA")][0]
    assert eia_summer.timestamp.hour == 14 and eia_winter.timestamp.hour == 15


def _bars(step_pct: float, n: int = 20) -> list:
    out, px = [], 100.0
    for _ in range(n):
        out.append({"open": px, "high": px * (1 + step_pct), "low": px * (1 - step_pct), "close": px})
    return out


def test_classic_tolerance_scales_with_volatility() -> None:
    assert _classic_tolerance_scale(_bars(0.005)) == 1.0      # index-like: unchanged
    assert _classic_tolerance_scale(_bars(0.0004)) < 0.3      # FX-like: much tighter

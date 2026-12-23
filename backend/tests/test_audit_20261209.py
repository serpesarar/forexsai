"""Regression tests for the 2026-12-09 audit fixes (Aether, calendar, patterns, verifier)."""
from __future__ import annotations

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


def _bars(step_pct: float, n: int = 20) -> list:
    out, px = [], 100.0
    for _ in range(n):
        out.append({"open": px, "high": px * (1 + step_pct), "low": px * (1 - step_pct), "close": px})
    return out


def test_classic_tolerance_scales_with_volatility() -> None:
    assert _classic_tolerance_scale(_bars(0.005)) == 1.0      # index-like: unchanged
    assert _classic_tolerance_scale(_bars(0.0004)) < 0.3      # FX-like: much tighter

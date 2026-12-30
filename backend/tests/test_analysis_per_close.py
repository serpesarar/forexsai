"""Grafik analizleri mum kapanışı başına bir kez hesaplanır."""
import asyncio
import json
import time

import pytest

from routers import aether_studio_router as r


def _candles(tf, n=120, open_last=False):
    tf_ms = r._TF_MS[tf]
    end = int(time.time() * 1000) // tf_ms * tf_ms - (0 if open_last else tf_ms)
    out = []
    for i in range(n):
        o = 2000 + (i * 7 % 23) + i * 0.3
        out.append({"timestamp": end - (n - 1 - i) * tf_ms, "open": o, "high": o + 6, "low": o - 5,
                    "close": o + (3 if i % 3 else -4), "volume": 100 + i})
    return out


@pytest.fixture
def studio(monkeypatch):
    state = {"candles": [], "runs": 0, "seen": None}
    real = r._run_smc_and_sr_on_candles

    def counted(candles, *a):
        state["runs"] += 1
        state["seen"] = candles
        return real(candles, *a)

    async def candles(*_a):
        return [dict(c) for c in state["candles"]]

    async def nothing(*_a):
        return None

    async def empty(*_a):
        return []

    async def fakeout(*_a):
        return {}

    monkeypatch.setattr(r, "_run_smc_and_sr_on_candles", counted)
    monkeypatch.setattr(r, "_fetch_live_candles", candles)
    monkeypatch.setattr(r, "_fetch_gex", nothing)
    monkeypatch.setattr(r, "_run_time_machine", nothing)
    monkeypatch.setattr(r, "_fetch_news_items", empty)
    monkeypatch.setattr(r, "_fetch_fakeout", fakeout)
    r._ANALYSIS_CACHE.clear()
    yield state
    r._ANALYSIS_CACHE.clear()


def _get(tf="1h", limit=200):
    return asyncio.run(r.get_aether_bundle("XAUUSD", timeframe=tf, limit=limit))


def test_same_candles_compute_once_with_same_answer(studio):
    studio["candles"] = _candles("1h")
    first = json.dumps({**_get(), "generated_at": 0}, default=str)
    for _ in range(3):
        assert json.dumps({**_get(), "generated_at": 0}, default=str) == first
    assert studio["runs"] == 1


def test_new_candle_or_correction_recomputes(studio):
    bars = _candles("1h", 121)
    studio["candles"] = bars[:-1]
    _get()
    studio["candles"] = bars
    _get()
    assert studio["runs"] == 2
    bars[50]["high"] += 1
    _get()
    assert studio["runs"] == 3


def test_open_daily_candle_is_shown_but_not_analysed(studio):
    studio["candles"] = _candles("1d", open_last=True)
    _get("1d")
    studio["candles"][-1]["close"] += 2
    out = _get("1d")
    assert studio["runs"] == 1
    assert len(out["candles"]) == 120 and len(studio["seen"]) == 119


def test_cache_stays_small(studio):
    bars = _candles("1h", 30)
    for i in range(r._ANALYSIS_CACHE_MAX + 20):
        r._per_close(("X", i), bars, lambda: i)
    assert len(r._ANALYSIS_CACHE) == r._ANALYSIS_CACHE_MAX

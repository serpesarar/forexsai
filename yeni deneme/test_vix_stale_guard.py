"""VA-06: VIXREG bayat VIX koruması (MT5 gerekmez — sahte modül).
Çalıştır: cd 'yeni deneme' && python3 -m pytest -q test_vix_stale_guard.py"""
import sys
import time
import types
from datetime import datetime, timedelta, timezone

fake = types.ModuleType("MetaTrader5")
for k, v in {"ORDER_TYPE_BUY": 0, "ORDER_TYPE_SELL": 1, "ORDER_TYPE_BUY_LIMIT": 2, "ORDER_TYPE_SELL_LIMIT": 3,
             "DEAL_ENTRY_OUT": 1, "DEAL_ENTRY_OUT_BY": 3, "TIMEFRAME_M1": 1, "TIMEFRAME_M5": 5,
             "TIMEFRAME_M15": 15, "TIMEFRAME_M30": 30, "TIMEFRAME_H1": 16385, "TIMEFRAME_H4": 16388,
             "TIMEFRAME_D1": 16408}.items():
    setattr(fake, k, v)
sys.modules.setdefault("MetaTrader5", fake)

import forexsai_demo_bot as bot  # noqa: E402


class Resp:
    status_code = 200

    def __init__(self, gauge):
        self._g = gauge

    def json(self):
        return {"gauges": [{"key": "dxy", "value": 99.0}, self._g]}


def _fresh(monkeypatch, gauge):
    bot._vix_cache.update(t=0.0, v=None, as_of=None, src=None)
    bot._vix_stale_log.update(t=0.0, unknown_logged=False)
    monkeypatch.setattr(bot.requests, "get", lambda *a, **k: Resp(gauge))
    return bot.get_vix()


def _iso(minutes_ago):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


def test_fresh_value_passes(monkeypatch):
    assert _fresh(monkeypatch, {"key": "vix", "value": 18.3, "as_of": _iso(3), "source": "yfinance_1m"}) == 18.3
    assert 2.5 < bot.get_vix_age_min() < 3.5
    assert bot._vix_stale_blocks() is False


def test_stale_value_blocks(monkeypatch):
    _fresh(monkeypatch, {"key": "vix", "value": 18.2, "as_of": _iso(55), "source": "yfinance_refresh"})
    assert bot._vix_stale_blocks() is True


def test_age_grows_while_cached(monkeypatch):
    _fresh(monkeypatch, {"key": "vix", "value": 18.2, "as_of": _iso(15), "source": "yfinance_1m"})
    assert bot._vix_stale_blocks() is False
    real = time.time
    monkeypatch.setattr(bot.time, "time", lambda: real() + 10 * 60)    # önbellek 10 dk sonra hâlâ aynı değer
    assert bot._vix_stale_blocks() is True


def test_missing_as_of_is_fail_open(monkeypatch):
    _fresh(monkeypatch, {"key": "vix", "value": 18.2})           # eski backend: künye yok
    assert bot.get_vix_age_min() is None
    assert bot._vix_stale_blocks() is False


def test_guard_can_be_disabled(monkeypatch):
    _fresh(monkeypatch, {"key": "vix", "value": 18.2, "as_of": _iso(90), "source": "yfinance_refresh"})
    monkeypatch.setattr(bot.config, "VIX_STALE_GUARD", False, raising=False)
    assert bot._vix_stale_blocks() is False


def test_check_vix_regime_skips_on_stale(monkeypatch):
    _fresh(monkeypatch, {"key": "vix", "value": 17.0, "as_of": _iso(90), "source": "yfinance_refresh"})
    monkeypatch.setattr(bot, "resolve_symbol", lambda s: "NAS100")
    called = []
    monkeypatch.setattr(bot, "open_count", lambda *a, **k: called.append("open_count") or 0)
    bot.check_vix_regime()
    assert called == []                    # yön seçimine hiç gelinmedi

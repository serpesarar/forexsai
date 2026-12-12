"""VA-07: decider VIX'i backend spot tahmininden okur; ham Pepperstone vadeli değerine düşmez."""
import sys
import time
import types
from datetime import datetime, timedelta, timezone

sys.modules.setdefault("MetaTrader5", types.ModuleType("MetaTrader5"))
import run_decider as rd  # noqa: E402


class _Resp:
    status_code = 200

    def __init__(self, gauge):
        self._g = gauge

    def json(self):
        return {"gauges": [{"key": "dxy", "value": 99}, self._g]}


def _iso(min_ago):
    return (datetime.now(timezone.utc) - timedelta(minutes=min_ago)).isoformat()


def _fetch(monkeypatch, gauge=None, exc=None):
    import requests
    rd._vix_cache.update(t=0.0, v=None, src="none")

    def fake_get(*a, **k):
        if exc:
            raise exc
        return _Resp(gauge)
    monkeypatch.setattr(requests, "get", fake_get)
    return rd.fetch_vix()


def test_nowcast_source(monkeypatch):
    v, src = _fetch(monkeypatch, {"key": "vix", "value": 18.7, "as_of": _iso(1), "source": "nowcast_pep_yahoo"})
    assert (v, src) == (18.7, "spot_nowcast")


def test_yahoo_source(monkeypatch):
    v, src = _fetch(monkeypatch, {"key": "vix", "value": 18.1, "as_of": _iso(2), "source": "yfinance_1m"})
    assert (v, src) == (18.1, "spot_yahoo")


def test_stale_backend_gives_none(monkeypatch):
    assert _fetch(monkeypatch, {"key": "vix", "value": 18.1, "as_of": _iso(45), "source": "yfinance_1m"}) == (None, "none")


def test_missing_as_of_gives_none(monkeypatch):
    assert _fetch(monkeypatch, {"key": "vix", "value": 18.1}) == (None, "none")


def test_backend_error_gives_none(monkeypatch):
    assert _fetch(monkeypatch, exc=ConnectionError("x")) == (None, "none")


def test_cache_avoids_second_call(monkeypatch):
    _fetch(monkeypatch, {"key": "vix", "value": 18.7, "as_of": _iso(1), "source": "nowcast_pep_yahoo"})
    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("tekrar çağrıldı")))
    assert rd.fetch_vix() == (18.7, "spot_nowcast")


def test_regime_live_flag_skips_rth_gate():
    off = datetime(2026, 12, 12, 6, 0, tzinfo=timezone.utc)        # Cumartesi → RTH dışı
    from gates import vix_regime
    assert vix_regime(17.0, off, live_24h=True)[1] == "calm"
    assert vix_regime(17.0, off, live_24h=False)[1] == "stale_offhours"

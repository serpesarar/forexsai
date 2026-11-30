"""MT5 kaydedici beslemesi — saf dönüşümler + DataHub öncelik/sahiplik kuralları.

Vaka: 2026-09-03'ten beri hybrid mod USOIL'de Yahoo CL=F kullanıyordu (broker
SpotCrude'dan 0,1–4,7$ farklı). Besleme broker barlarını `mt5_recorder` kaynağıyla alır.
"""
import asyncio
import time

import pytest

from services import data_hub as hub
from services import mt5_recorder_feed as feed


def test_row_to_candle_utc_ms():
    c = feed.row_to_candle({"candle_time": "2026-09-28T12:10:00+00:00", "open": 98.67,
                            "high": 98.756, "low": 98.603, "close": 98.719, "volume": 120})
    assert c["timestamp"] == 1790597400000 and c["close"] == 98.719


def test_row_to_candle_bozuk_satir():
    assert feed.row_to_candle({"candle_time": None}) is None
    assert feed.row_to_candle({"candle_time": "2026-09-28T12:10:00+00:00"}) is None


def test_latest_price_taze_ve_bayat():
    now = 1790683800 + 60 + 30
    bars = [{"timestamp": 1790683740000, "close": 1.0}, {"timestamp": 1790683800000, "close": 2.0}]
    assert feed.latest_price(bars, now) == (2.0, 1790683860)
    assert feed.latest_price(bars, now + feed.MAX_PRICE_AGE_SEC + 5) is None
    assert feed.latest_price([], now) is None


def test_varsayilan_kapsam_dort_sembol(monkeypatch):
    monkeypatch.delenv("MT5_RECORDER_FEED_EXCLUDE", raising=False)
    assert set(feed.feed_symbols()) == set(hub.TRACKED_SYMBOLS)


def test_eski_env_kapsami_daraltamaz(monkeypatch):
    monkeypatch.delenv("MT5_RECORDER_FEED_EXCLUDE", raising=False)
    monkeypatch.setenv("MT5_RECORDER_FEED_SYMBOLS", "USOIL.FOREX")
    assert set(feed.feed_symbols()) == set(hub.TRACKED_SYMBOLS)


def test_exclude_sembol_cikarir(monkeypatch):
    monkeypatch.setenv("MT5_RECORDER_FEED_EXCLUDE", "XAUUSD, GDAXI.INDX")
    assert feed.feed_symbols() == ["NDX.INDX", "USOIL.FOREX"]


def test_mt5_fiyati_yahoo_zaman_damgasini_ezer():
    sym = "USOIL.FOREX"
    now = time.time()
    hub._prices[sym] = {"price": 91.02, "timestamp": now, "source": "upstream_poll"}
    ok = asyncio.run(hub.ingest_live_price(sym, 94.6, timestamp=now - 90,
                                           source=hub.MT5_RECORDER_SOURCE))
    assert ok and hub._prices[sym]["price"] == 94.6
    assert hub._mt5_price_is_fresh(sym)            # 90 sn < 300 sn kaydedici penceresi


def test_yahoo_mt5_fiyatini_ezmez_sirasi_korunur():
    sym = "USOIL.FOREX"
    now = time.time()
    hub._prices[sym] = {"price": 94.6, "timestamp": now, "source": hub.MT5_RECORDER_SOURCE}
    ok = asyncio.run(hub.ingest_live_price(sym, 91.0, timestamp=now - 60, source="mt5_redis"))
    assert not ok                                  # MT5→MT5: eski damga yine reddedilir


def test_sahiplik_besleme_calismiyorsa_yok(monkeypatch):
    monkeypatch.setitem(feed._state, "running", False)
    assert hub.recorder_feed_owns("USOIL.FOREX") is False


def test_sahiplik_ilk_yuklemeden_sonra(monkeypatch):
    monkeypatch.setitem(feed._state, "running", True)
    monkeypatch.setitem(feed._state, "symbols", {"USOIL.FOREX": {"seeded": True}})
    assert hub.recorder_feed_owns("USOIL.FOREX") is True
    assert hub.recorder_feed_owns("USOIL") is True          # takma ad
    assert hub.recorder_feed_owns("NDX.INDX") is False


def test_replace_candles_yahoo_gecmisini_siler():
    sym = "USOIL.FOREX"
    hub._candles_5m[sym] = {"candles": [{"timestamp": 1790000000000, "open": 90, "high": 90,
                                         "low": 90, "close": 90, "volume": 0}],
                            "timestamp": 0, "source": "upstream_poll"}
    base = 1790683800000
    bars = [{"timestamp": base + i * 300_000, "open": 98.0, "high": 98.2, "low": 97.9,
             "close": 98.1, "volume": 1} for i in range(3)]
    n = hub.replace_candles(sym, "5m", bars, hub.MT5_RECORDER_SOURCE)
    st = hub._candles_5m[sym]
    assert n == 3 and len(st["candles"]) == 3 and st["source"] == hub.MT5_RECORDER_SOURCE
    assert all(c["close"] == 98.1 for c in st["candles"])
    assert hub._mt5_candles_are_fresh(sym, "5m")


def test_bos_okumada_sahiplik_alinmaz(monkeypatch):
    """RLS yüzünden boş okuma → seeded False, Yahoo yedeği kapanmaz (2026-09-30 olayı)."""
    class EmptyDB:
        def table(self, *_):
            return self
        def select(self, *_):
            return self
        def eq(self, *_):
            return self
        def gte(self, *_):
            return self
        def order(self, *_, **__):
            return self
        def range(self, *_):
            return self
        def execute(self):
            class R:
                data = []
            return R()
    monkeypatch.setitem(feed._state, "symbols", {})
    monkeypatch.setitem(feed._state, "running", True)
    asyncio.run(feed._cycle(EmptyDB()))
    assert feed._state["symbols"]["USOIL.FOREX"]["seeded"] is False
    assert hub.recorder_feed_owns("USOIL.FOREX") is False


@pytest.mark.parametrize('response_kind', ['dict', 'object'])
def test_recorder_reads_existing_rest_and_sdk_response_formats(response_kind):
    """The production REST client returns dictionaries, not SDK objects."""
    from types import SimpleNamespace
    row = {'candle_time': '2026-09-28T12:10:00+00:00', 'open': 98, 'high': 99,
           'low': 97, 'close': 98.5, 'volume': 1}

    class DB:
        def table(self, *a): return self
        def select(self, *a): return self
        def eq(self, *a): return self
        def order(self, *a, **kw): return self
        def range(self, *a): return self
        def execute(self):
            return {'data': [row]} if response_kind == 'dict' else SimpleNamespace(data=[row])

    bars = feed._fetch(DB(), 'USOIL.FOREX', '1m', None, 10)
    assert len(bars) == 1 and bars[0]['close'] == 98.5


def test_database_error_cannot_masquerade_as_empty_recorder_data():
    class DB:
        def table(self, *a): return self
        def select(self, *a): return self
        def eq(self, *a): return self
        def order(self, *a, **kw): return self
        def range(self, *a): return self
        def execute(self): return {'data': [], 'error': 'permission denied'}
    with pytest.raises(RuntimeError, match='database read failed'):
        feed._fetch(DB(), 'USOIL.FOREX', '1m', None, 10)


def test_yukleme_sirasinda_sahiplik_ve_gec_yahoo_reddi(monkeypatch):
    sym = "GDAXI.INDX"
    monkeypatch.setitem(feed._state, "running", True)
    monkeypatch.setitem(feed._state, "symbols", {sym: {"seeded": False, "seeding": True}})
    assert hub.recorder_feed_owns(sym) is True
    broker = [{"timestamp": 1793700000000, "open": 24000.0, "high": 24001.0, "low": 23999.0,
               "close": 24000.5, "volume": 10}]
    assert hub.replace_candles(sym, "1m", broker, hub.MT5_RECORDER_SOURCE)
    late = [{"timestamp": 1793700060000, "open": 23980.0, "high": 23981.0, "low": 23979.0,
             "close": 23980.5, "volume": 2000000}]
    assert asyncio.run(hub.ingest_candles(sym, "1m", late, source="dynamic_fallback")) == 0
    assert [c["close"] for c in hub.get_candles(sym, "1m", 10)] == [24000.5]


def test_drop_future_bars_never_become_latest():
    """2026-11-30: kaydedici +11 saat ileri damgalı bar yazdı; besleme fiyatı Pazar 23:55'te dondurdu."""
    import time as _t
    from services.mt5_recorder_feed import drop_future, latest_price
    now = _t.time()
    real = {"timestamp": int((now - 120) * 1000), "open": 1, "high": 1, "low": 1, "close": 100.0, "volume": 1}
    fut = {"timestamp": int((now + 7 * 3600) * 1000), "open": 1, "high": 1, "low": 1, "close": 999.0, "volume": 1}
    kept = drop_future([real, fut], now)
    assert kept == [real]
    assert latest_price(kept, now)[0] == 100.0


def test_future_last_ts_triggers_full_reseed(monkeypatch):
    """Bellekteki last_ts gelecekteyse hub serisi ekleme değil replace ile yeniden kurulur (2026-11-30 inceleme)."""
    import time as _t
    now_ms = int(_t.time() * 1000)
    good = [{"timestamp": now_ms - 120_000, "open": 1, "high": 1, "low": 1, "close": 5.0, "volume": 1}]
    calls = []
    monkeypatch.setattr(feed, "feed_symbols", lambda: ["NDX.INDX"])
    monkeypatch.setattr(feed, "_fetch", lambda db, s, tf, since, n: good)
    monkeypatch.setattr(hub, "replace_candles", lambda s, tf, c, src: calls.append(("replace", tf)) or len(c))

    async def _ingest(s, tf, c, source=None):
        calls.append(("ingest", tf)); return len(c)

    async def _price(*a, **k):
        return None
    monkeypatch.setattr(hub, "ingest_candles", _ingest)
    monkeypatch.setattr(hub, "ingest_live_price", _price)
    st = {"seeded": True, "last_ts": {tf: now_ms + 7 * 3600_000 for tf in feed.TF_MS}, "bars": {}}
    monkeypatch.setitem(feed._state, "symbols", {"NDX.INDX": st})
    asyncio.run(feed._cycle(object()))
    assert ("replace", "1m") in calls and not any(k == "ingest" for k, _ in calls)

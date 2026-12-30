"""Anlık gösterim fiyatı: yalnız yayınlanır, DataHub'a yazılmaz. Oluşan mum 1 dakikalıklardan kurulur."""
import asyncio
import time

from routers import aether_studio_router as aether
from services import data_hub, mt5_redis_client as feed
from services.ws_manager import manager


def test_quote_is_broadcast_only(monkeypatch):
    sent = []

    async def broadcast(symbol, data):
        sent.append((symbol, data["type"], data["price"]))

    async def forbidden(*args, **kwargs):
        raise AssertionError("gösterim fiyatı DataHub'a girmemeli")

    monkeypatch.setattr(manager, "broadcast", broadcast)
    monkeypatch.setattr(data_hub, "ingest_live_price", forbidden)
    monkeypatch.setattr(data_hub, "get_price", lambda s: 100.0)
    monkeypatch.setattr(feed, "_quote_sent", {})
    asyncio.run(feed._handle_quote({"q": {"XAUUSD": 101, "NDX.INDX": 150, "BTCUSD": 100, "GDAXI.INDX": "x"}}))
    asyncio.run(feed._handle_quote({"q": {"XAUUSD": 102}}))      # 0,2 sn dolmadan
    asyncio.run(feed._handle_quote({"bozuk": 1}))
    assert sent == [("XAUUSD", "quote", 101.0)]


def _minute(ts, o, h, l, c):
    return {"timestamp": ts, "open": o, "high": h, "low": l, "close": c, "volume": 1}


def test_forming_bar_from_minutes(monkeypatch):
    hour = 3_600_000
    now = int(time.time() * 1000)
    last = now // hour * hour - hour                               # son kapanmış saatlik mum
    start = last + hour
    monkeypatch.setattr(data_hub, "get_candles", lambda *a, **k: [
        _minute(start - 60_000, 1, 99, 0.1, 1), _minute(start, 10, 12, 9, 11), _minute(start + 60_000, 11, 15, 8, 14)])
    bars = aether._forming_bars("XAUUSD", "1h", [{"timestamp": last}])
    assert bars == [{"timestamp": start, "open": 10, "high": 15, "low": 8, "close": 14, "volume": 2,
                     "through": start + 120_000}]
    assert aether._forming_bars("XAUUSD", "1h", []) == []

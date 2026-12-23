"""/api/prices kaynak yokken fiyat uydurmamalı (2026-12-23: USOIL 84,2 iken 97,55 gösteriyordu)."""
import asyncio

from routers import prices


def test_missing_price_is_unavailable(monkeypatch):
    monkeypatch.setattr("services.data_hub.get_price", lambda _s: None)
    data = asyncio.run(prices.get_live_prices())["data"]
    assert all(v["available"] is False and v["price"] is None for v in data.values())
    assert asyncio.run(prices.get_symbol_price("USOIL"))["success"] is False


def test_usoil_uses_mt5_symbol(monkeypatch):
    monkeypatch.setattr("services.data_hub.get_price", lambda s: 84.2 if s == "USOIL.FOREX" else None)
    data = asyncio.run(prices.get_live_prices())["data"]
    assert data["USOIL"]["price"] == 84.2 and data["USOIL"]["available"]

"""
Live Prices Router
Panel fiyatları: DataHub (MT5 kaydedicisi) + VIX/DXY için makro göstergeler.
Kaynak yoksa `available: false` döner; hiçbir fiyat uydurulmaz.
"""
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/prices", tags=["prices"])

BACKEND_SYMBOLS: Dict[str, str] = {
    "XAUUSD": "XAUUSD",
    "NDX": "NDX.INDX",
    "DAX": "GDAXI.INDX",
    "USOIL": "USOIL.FOREX",
    "VIX": "VIX.INDX",
    "DXY": "DXY.INDX",
}


def _hub_price(symbol: str) -> Optional[float]:
    """DataHub'daki son gerçek fiyat; yoksa None."""
    try:
        from services.data_hub import get_price

        price = get_price(BACKEND_SYMBOLS.get(symbol, symbol))
        return float(price) if price and float(price) > 0 else None
    except Exception as exc:  # fiyat yoksa uydurmak yerine "yok" denir
        logger.warning("[Prices] %s okunamadı: %s", symbol, exc)
        return None


def _entry(symbol: str) -> Dict[str, Any]:
    price = _hub_price(symbol)
    # `change` alanları kaynağı olmadığı için None; istemci MT5 mumlarından hesaplar.
    return {"price": price, "change": None, "changePercent": None, "available": price is not None}


@router.get("")
async def get_live_prices() -> Dict[str, Any]:
    """Get current prices for all tracked symbols"""
    prices = {symbol: _entry(symbol) for symbol in BACKEND_SYMBOLS}
    return {"success": True, "data": prices, "source": "datahub", "count": len(prices)}


@router.get("/{symbol}")
async def get_symbol_price(symbol: str) -> Dict[str, Any]:
    """Get current price for a specific symbol"""
    price = _hub_price(symbol.upper())
    if price is None:
        return {"success": False, "symbol": symbol, "price": None, "error": "price_unavailable"}
    return {
        "success": True,
        "symbol": symbol,
        "price": price,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

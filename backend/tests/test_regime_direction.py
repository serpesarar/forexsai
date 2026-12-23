"""RJ-01: güçlü trend etiketi swing yapısı ile +DI/−DI uyuşmadan verilmez."""
import numpy as np
import pytest

from services import market_regime_service as mrs


@pytest.mark.parametrize("adx,atr,struct,ath,pdi,mdi,expected", [
    (35, 1.2, "bullish", False, 30, 10, ("STRONG_TREND_UP", False)),
    (35, 1.2, "bearish", False, 10, 30, ("STRONG_TREND_DOWN", False)),
    (35, 1.2, "bearish", False, 30, 10, ("TRANSITION", True)),   # DAX vakası: yükselirken "düşüş"
    (35, 1.2, "bullish", False, 10, 30, ("TRANSITION", True)),
    (24, 1.2, "neutral", True, 30, 10, ("STRONG_TREND_UP", False)),
    (24, 1.2, "neutral", True, 10, 30, ("TRANSITION", True)),    # tepe istisnası da uyum ister
    (15, 0.8, "bearish", False, 30, 10, ("RANGING", False)),
    (25, 1.2, "bearish", False, 30, 10, ("TRANSITION", False)),
])
def test_decide_regime(adx, atr, struct, ath, pdi, mdi, expected):
    assert mrs._decide_regime(adx, atr, struct, ath, pdi, mdi) == expected


def test_switch_restores_old_label():
    assert mrs._decide_regime(35, 1.2, "bearish", False, 30, 10, False) == ("STRONG_TREND_DOWN", True)


@pytest.mark.parametrize("sign", [1, -1])
def test_di_follows_price(sign):
    c = 100 + sign * np.arange(60) * 0.5
    adx, pdi, mdi = mrs._calculate_adx_di(c + 1, c - 1, c)
    assert adx > 30 and np.sign(pdi - mdi) == sign
    assert mrs._calculate_adx(c + 1, c - 1, c) == adx


def test_conflict_leaves_both_directions_open():
    r = mrs._build_regime_result("TRANSITION", 35, 1.2, "bearish", False, 110, 100, "xetra", "GDAXI.INDX")
    assert mrs.filter_signal_by_regime("BUY", r)[0] == "BUY"
    assert mrs.filter_signal_by_regime("SELL", r)[0] == "SELL"


@pytest.mark.asyncio
async def test_detect_regime_end_to_end(monkeypatch):
    from services import data_fetcher, market_data_service
    c = 100 + np.arange(100) * 0.5
    bars = [dict(open=x, high=x + 1, low=x - 1, close=x, volume=1) for x in c]

    async def ohlcv(*_a, **_k): return bars
    async def eod(*_a, **_k): return [dict(high=1000.0)] * 70
    async def price(*_a, **_k): return float(c[-1])
    monkeypatch.setattr(market_data_service, "get_ohlcv_data", ohlcv)
    monkeypatch.setattr(data_fetcher, "fetch_eod_candles", eod)
    monkeypatch.setattr(data_fetcher, "fetch_latest_price", price)
    monkeypatch.setattr(mrs, "_detect_swing_structure", lambda *_a, **_k: "bearish")
    monkeypatch.setattr(mrs, "_regime_cache", {})
    info = await mrs.get_regime_info("GDAXI.INDX")
    assert info["regime"] == "TRANSITION" and info["details"]["direction_conflict"] is True
    assert {"BUY", "SELL"} <= set(info["allowed_directions"])

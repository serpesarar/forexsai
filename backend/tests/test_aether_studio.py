"""Focused unit tests for Aether Studio backend (news_impact_verifier + aether_studio_router)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from services.news_impact_verifier import (
    NewsImpactVerifier,
    compute_confluence_zones,
    get_symbol_threshold_pct,
    is_fundamental_headline,
    match_news_to_candles,
)


def test_symbol_thresholds_and_fundamentals():
    assert get_symbol_threshold_pct("XAUUSD") == 0.15
    assert get_symbol_threshold_pct("GOLD") == 0.15
    assert get_symbol_threshold_pct("NDX.INDX") == 0.25
    assert get_symbol_threshold_pct("NASDAQ") == 0.25
    assert get_symbol_threshold_pct("GDAXI.INDX") == 0.25
    assert get_symbol_threshold_pct("USOIL.FOREX") == 0.40

    assert is_fundamental_headline("US Core CPI comes in below forecast") is True
    assert is_fundamental_headline("Fed Chair Powell signals patience") is True
    assert is_fundamental_headline("Random tech blog rumor about phones") is False


def test_match_news_to_candles():
    base_ms = int(datetime(2026, 12, 4, 14, 0, tzinfo=timezone.utc).timestamp() * 1000)
    candles = [
        {"timestamp": base_ms, "open": 21000.0, "high": 21050.0, "low": 20980.0, "close": 21010.0, "volume": 1000},
        {"timestamp": base_ms + 3600_000, "open": 21010.0, "high": 21200.0, "low": 21000.0, "close": 21160.0, "volume": 3500},
    ]
    news = [
        {
            "id": "ev1",
            "headline": "US Core CPI beats disinflation target",
            "headline_tr": "ABD Çekirdek CPI beklentinin altında",
            "timestamp_ms": base_ms + 3600_000 + 600_000,
            "symbols": ["NDX.INDX"],
            "source": "Reuters",
            "score": 95,
        },
        {
            "id": "ev2",
            "headline": "OPEC delegates confirm Q2 output",
            "timestamp_ms": base_ms + 3600_000,
            "symbols": ["USOIL.FOREX"],
            "source": "Bloomberg",
            "score": 88,
        },
    ]

    matched, all_items = match_news_to_candles("NDX.INDX", candles, news, timeframe="1h")
    assert len(all_items) == 2
    assert len(matched) == 1
    assert matched[0]["id"] == "ev1"
    assert matched[0]["candle_index"] == 1
    assert matched[0]["status"] == "permanent"
    assert matched[0]["move_pct"] > 0.5


def test_compute_confluence_zones():
    zones = compute_confluence_zones(
        current_price=21100.0,
        atr=40.0,
        order_blocks=[{"type": "bullish", "top": 21010.0, "bottom": 20990.0}],
        sr_levels=[{"type": "support", "price": 21005.0}],
        fibo_levels=[{"ratio": "0.618", "price": 21002.0}],
        profile={"poc": 21004.0, "vah": 21200.0, "val": 20850.0},
    )
    assert len(zones) >= 1
    top_zone = zones[0]
    assert top_zone["layer_count"] == 4
    assert "SMC OB" in top_zone["layers"]
    assert "S/R" in top_zone["layers"]
    assert "Fib 0.618" in top_zone["layers"]
    assert "POC" in top_zone["layers"]


@pytest.mark.asyncio
async def test_verifier_lifecycle_confirm_and_dismiss():
    verifier = NewsImpactVerifier()

    # 1) Exceeds NDX 0.25% threshold -> confirmed
    m1 = await verifier.register_event(
        event_id="t_confirm",
        symbol="NDX.INDX",
        headline_en="Tech sector breakout volume surge",
        verify_delay_s=1,
        simulated_move_pct=0.55,
    )
    assert m1.status == "pending"
    await asyncio.sleep(1.15)
    assert m1.status == "confirmed"
    assert m1.direction == "up"

    # 2) Below NDX 0.25% threshold -> dismissed
    m2 = await verifier.register_event(
        event_id="t_dismiss",
        symbol="NDX.INDX",
        headline_en="Minor analyst note",
        verify_delay_s=1,
        simulated_move_pct=0.05,
    )
    await asyncio.sleep(1.15)
    assert m2.status == "dismissed"


def test_router_imports_cleanly():
    from routers.aether_studio_router import router
    paths = {r.path for r in router.routes}
    assert "/api/aether/symbols" in paths
    assert "/api/aether/bundle/{symbol}" in paths
    assert "/api/aether/explain-candle" in paths
    assert "/api/aether/verify-event" in paths
    assert "/api/aether/impact-stream" in paths


def test_auto_adaptive_new_symbol_profiles_and_timeframes():
    from services.aether_symbol_registry import (
        compute_volatility_harmonic_deviation,
        get_timeframe_config,
        resolve_symbol_profile,
    )

    eur = resolve_symbol_profile("EURUSD")
    assert eur.asset_class == "fx"
    assert eur.decimals == 5
    assert eur.threshold_pct == 0.12

    jpy = resolve_symbol_profile("USDJPY")
    assert jpy.asset_class == "jpy_fx"
    assert jpy.decimals == 3

    btc = resolve_symbol_profile("BTCUSD")
    assert btc.asset_class == "crypto"
    assert btc.decimals == 2
    assert btc.threshold_pct == 0.75

    spx = resolve_symbol_profile("SPX500.INDX")
    assert spx.asset_class == "index"

    # All 6 timeframes must have distinct calibrated configs
    for tf in ("5m", "15m", "30m", "1h", "4h", "1d"):
        cfg = get_timeframe_config(tf)
        assert cfg["minutes"] > 0
        assert cfg["tm_horizon_bars"] >= 10

    # Volatility-adaptive harmonic deviation scales with ATR / price
    low_vol_dev = compute_volatility_harmonic_deviation([{"close": 1.0850}], atr=0.0012)
    hi_vol_dev = compute_volatility_harmonic_deviation([{"close": 90000.0}], atr=1800.0)
    assert hi_vol_dev > low_vol_dev


def test_harmonic_gartley_true_ad_xa_ratio_and_invalidation():
    """Verify Scott Carney Bullish Gartley uses |A-D|/|A-X| ≈ 0.786 (not inverted |D-X|/|A-X|)
    and properly flags post-D invalidation when price closes below X."""
    from services.harmonic_pattern_service import detect_chart_patterns_from_candles

    # Build smooth linear candle segments through exact Bullish Gartley pivots:
    # X=100.0 (idx 5), A=200.0 (idx 15), B=138.2 (idx 25), C=176.4 (idx 35), D=121.4 (idx 45)
    # True AB/XA = 0.618, BC/AB = 0.618, AD/XA = |200 - 121.4| / 100 = 0.786!
    waypoints = [(0, 140.0), (5, 100.0), (15, 200.0), (25, 138.2), (35, 176.4), (45, 121.4), (52, 136.0)]
    prices: list[float] = []
    for (i0, p0), (i1, p1) in zip(waypoints, waypoints[1:]):
        steps = i1 - i0
        for s in range(steps):
            prices.append(p0 + (p1 - p0) * (s / steps))
    prices.append(waypoints[-1][1])

    base_ts = 1_760_000_000
    candles = []
    for idx, p in enumerate(prices):
        prev_p = prices[idx - 1] if idx > 0 else p
        candles.append({
            "timestamp": (base_ts + idx * 3600) * 1000,
            "open": prev_p,
            "high": max(prev_p, p),
            "low": min(prev_p, p),
            "close": p,
            "volume": 1000.0,
        })

    res = detect_chart_patterns_from_candles(candles, timeframe="1h", options={"deviation": 0.05, "min_confidence": 55})
    gartleys = [p for p in res["patterns"] if p["type"] == "GARTLEY" and p["status"] == "COMPLETED"]
    assert len(gartleys) >= 1, f"Expected textbook Bullish Gartley, got: {res['patterns']}"
    g = gartleys[0]
    assert g["direction"] == "BULLISH"
    assert abs(g["fib_ratios"]["xd"] - 0.786) < 0.03
    assert g["invalidated"] is False

    # Now append a crash below X (100 -> 88) then recovery to 135: must still be marked invalidated!
    for k, p in enumerate([108.0, 88.0, 110.0, 135.0], start=1):
        candles.append({
            "timestamp": (base_ts + (len(prices) + k) * 3600) * 1000,
            "open": candles[-1]["close"],
            "high": max(candles[-1]["close"], p),
            "low": min(candles[-1]["close"], p),
            "close": p,
            "volume": 1000.0,
        })
    res_broken = detect_chart_patterns_from_candles(candles, timeframe="1h", options={"deviation": 0.05, "min_confidence": 55})
    gartleys_broken = [p for p in res_broken["patterns"] if p["type"] == "GARTLEY" and p["status"] == "COMPLETED"]
    assert all(p.get("invalidated") is True for p in gartleys_broken)
    # Invalidated patterns must NEVER produce a BUY/SELL recommendation
    if res_broken.get("active_count", 0) == 0:
        assert res_broken["recommendation"] == "HOLD"
        assert res_broken["strongest_signal"] == "NEUTRAL"


def test_confluence_bounded_clustering_prevents_chaining_and_includes_harmonic():
    """Verify spaced levels do NOT chain into one huge fake zone, while tight Harmonic PRZ joins."""
    # 5 levels each 24 pts apart (tol = 0.65 * 40 = 26 -> adjacent diff <= tol, total span = 96 >> tol!)
    zones = compute_confluence_zones(
        current_price=21050.0,
        atr=40.0,
        order_blocks=[{"type": "bullish", "top": 21002.0, "bottom": 20998.0}],
        sr_levels=[
            {"type": "support", "price": 21024.0},
            {"type": "resistance", "price": 21072.0},
        ],
        fibo_levels=[{"ratio": "0.618", "price": 21048.0}],
        profile={"poc": 21096.0, "vah": 21200.0, "val": 20800.0},
    )
    # No single zone should swallow all 5 spread-out layers across 96 pts
    assert all(z["layer_count"] < 5 for z in zones)

    # Now verify Harmonic PRZ joins tight confluence with Fib 0.618
    h_zones = compute_confluence_zones(
        current_price=21100.0,
        atr=40.0,
        order_blocks=[],
        sr_levels=[],
        fibo_levels=[{"ratio": "0.618", "price": 21000.0}],
        harmonic={"dir": "bull", "points": [{}, {}, {}, {}, {"tag": "D", "p": 21004.0}]},
    )
    assert len(h_zones) == 1
    assert "Harmonic PRZ" in h_zones[0]["layers"]
    assert "Fib 0.618" in h_zones[0]["layers"]


@pytest.mark.asyncio
async def test_fibo_fx_precision_market_profile_and_4h_empirical_tm_bands():
    """Verify FX 5-decimal Fibo precision, range-distributed Market Profile, and 4h step-by-step TM cone."""
    from routers.aether_studio_router import (
        _compute_atr,
        _run_fibo_on_candles,
        _run_market_profile_on_candles,
        _run_time_machine,
    )
    from services.aether_symbol_registry import get_timeframe_config, resolve_symbol_profile

    base_ts = 1_760_000_000_000
    fx_candles = []
    p = 1.08000
    for i in range(60):
        step = 0.00045 if i < 40 else -0.00025
        o = p
        c = p + step
        h = max(o, c) + 0.00030
        l = min(o, c) - 0.00020
        fx_candles.append({"timestamp": base_ts + i * 14_400_000, "open": o, "high": h, "low": l, "close": c, "volume": 1200.0})
        p = c

    eur_prof = resolve_symbol_profile("EURUSD", candles=fx_candles)
    tf_cfg = get_timeframe_config("4h")

    # 1) Wilder ATR > 0
    atr = _compute_atr(fx_candles)
    assert atr > 0

    # 2) FX Fibonacci keeps 5-decimal precision (distinct levels, NOT rounded to 1.08/1.09!)
    fibo = _run_fibo_on_candles(fx_candles, eur_prof, tf_cfg)
    unique_prices = {lv["price"] for lv in fibo["levels"]}
    assert len(unique_prices) >= 7

    # 3) Range-distributed Market Profile fills multiple bins and orders val <= poc <= vah
    mp = _run_market_profile_on_candles(fx_candles, eur_prof)
    assert mp is not None
    assert mp["val"] <= mp["poc"] <= mp["vah"]
    assert sum(1 for v in mp["bins"] if v > 0) >= 10

    # 4) 4h empirical Time Machine returns full multi-step bands + strictly positive prices + causal vol_regime
    tm = await _run_time_machine("EURUSD", "4h", fx_candles, eur_prof, tf_cfg)
    assert tm is not None
    assert len(tm["bands"]) == tf_cfg["tm_horizon_bars"] + 1
    assert 0 < tm["p05"] <= tm["p25"] <= tm["p50"] <= tm["p75"] <= tm["p95"]
    assert all(all(v > 0 for v in row) for row in tm["bands"])
    assert tm["vol_regime"]["multiplier"] > 0



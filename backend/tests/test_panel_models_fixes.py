"""Regression & correctness tests for panel prediction model bug fixes.

Covers:
  1. EMEL double-negative sign inversion fix (bearish status='fail' + fdir='down' -> -weight, not +weight).
  2. Pulse 3 signed MTF score fusion (opposing timeframes cancel instead of inflating score).
  3. Pulse 1/2/3 logging gate (never log HOLD; CONFIRM-only by default, toggleable via env).
  4. MetaBrain TechnicalSnapshot HOLD guard (never evaluates HOLD as SELL).
  5. MetaBrain honest current_combo Toxic Confluence Gate (blocks toxic current_combo even when another
     unrelated best_combo has high historical WR) + de-correlated family voting.
  6. SMC OrderBlock & FVG mitigation across all subsequent historical bars (kills ghost zones).
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

backend_dir = Path(__file__).parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))


def test_emel_directional_contribution_fixes_double_negative_sign_inversion():
    from routers.emel_pulse import _compute_emel_directional_contribution

    # Bearish EMA stack & bearish momentum emit status='fail' + fdir='down'.
    # Must produce NEGATIVE score (-weight), NOT +weight!
    assert _compute_emel_directional_contribution("fail", "down", 25) == -25.0
    assert _compute_emel_directional_contribution("fail", "down", 20) == -20.0

    # Bullish EMA stack & bullish momentum emit status='pass' + fdir='up'.
    assert _compute_emel_directional_contribution("pass", "up", 25) == 25.0
    assert _compute_emel_directional_contribution("pass", "down", 15) == -15.0

    # Warning / neutral states must contribute 0.0
    assert _compute_emel_directional_contribution("warning", "down", 25) == 0.0
    assert _compute_emel_directional_contribution("fail", "neutral", 25) == 0.0


def test_pulse3_signed_mtf_score_penalizes_conflicting_timeframes():
    from routers.emel_pulse import _compute_pulse3_signed_score

    # Crashing 5m (-25) vs bullish 1H (+35) & 4H (+40) -> net +50 (NOT 100!)
    signed_conflict, mag_conflict = _compute_pulse3_signed_score(
        {"score": 50, "trend": "down"},
        {"score": 30, "trend": "up"},
        {"score": 20, "trend": "up"},
        w5=25.0,
        w1h=35.0,
        w4h=40.0,
    )
    assert signed_conflict == pytest.approx(50.0)
    assert mag_conflict == pytest.approx(50.0)

    # All 3 aligned bearish -> signed -100, magnitude 100
    signed_bear, mag_bear = _compute_pulse3_signed_score(
        {"score": 50, "trend": "down"},
        {"score": 30, "trend": "down"},
        {"score": 20, "trend": "down"},
        w5=25.0,
        w1h=35.0,
        w4h=40.0,
    )
    assert signed_bear == pytest.approx(-100.0)
    assert mag_bear == pytest.approx(100.0)


def test_pulse_logging_gate_blocks_hold_and_respects_env(monkeypatch):
    from routers.emel_pulse import _pulse_should_log_signal

    monkeypatch.delenv("PULSE_LOG_CONFIRM_ONLY", raising=False)
    assert _pulse_should_log_signal("CONFIRM") is True
    assert _pulse_should_log_signal("SCOUT") is False
    assert _pulse_should_log_signal("HOLD") is False

    monkeypatch.setenv("PULSE_LOG_CONFIRM_ONLY", "0")
    assert _pulse_should_log_signal("SCOUT") is True
    assert _pulse_should_log_signal("HOLD") is False  # HOLD is NEVER logged


def test_metabrain_technical_snapshot_does_not_evaluate_hold_as_sell():
    from services.meta_analysis_engine import TechnicalSnapshot

    snap = TechnicalSnapshot(
        price=100.0,
        ema_20=95.0,
        ema_50=105.0,
        ema_200=115.0,
        rsi_14=42.0,
        macd_value=-1.5,
        macd_signal=-0.5,
        adx=30.0,
        atr_14=2.0,
        volume_ratio=1.5,
        bb_upper=110.0,
        bb_lower=90.0,
        bb_middle=100.0,
    )
    # In a bearish market, SELL passes most checks, but HOLD must NOT be evaluated as SELL!
    sell_passed = sum(1 for c in snap.get_conditions("SELL") if c.passed)
    hold_conds = snap.get_conditions("HOLD")
    assert sell_passed >= 5
    assert all(not c.passed for c in hold_conds)


@pytest.mark.asyncio
async def test_metabrain_blocks_toxic_current_combo_without_substituting_best_combo():
    from services.meta_analysis_engine import (
        CombinationInfo,
        MetaAnalysisEngine,
        ModelSignal,
        TechnicalSnapshot,
    )

    engine = MetaAnalysisEngine()
    # Two families (scalp + ml_hybrid) fire BUY: current_combo = "ml+pulse1"
    signals = [
        ModelSignal(model_id="ml", direction="BUY", confidence=72.0, is_available=True),
        ModelSignal(model_id="pulse1", direction="BUY", confidence=68.0, is_available=True),
    ]
    # Suppose an UNRELATED combo "emel+ml" has 75% WR, while the CURRENT firing combo "ml+pulse1" is toxic (25% WR)
    combos = [
        CombinationInfo(combo_key="emel+ml", symbol="NDX.INDX", regime="RANGING", win_rate=0.75, profit_factor=2.1, total_signals=20),
        CombinationInfo(combo_key="ml+pulse1", symbol="NDX.INDX", regime="RANGING", win_rate=0.25, profit_factor=0.4, total_signals=12),
    ]

    from services.meta_analysis_engine import _meta_cache
    _meta_cache.clear()
    with patch.object(engine, "collect_signals", AsyncMock(return_value=signals)), \
         patch.object(engine, "get_best_combinations", AsyncMock(return_value=combos)), \
         patch.object(engine, "get_technical_snapshot", AsyncMock(return_value=TechnicalSnapshot(price=100.0, atr_14=2.0))), \
         patch("services.market_regime_service.detect_regime", AsyncMock(return_value={"regime": "RANGING"})):
        result = await engine.generate_meta_signal("NDX.INDX")

    assert result is not None
    assert result.direction == "HOLD"
    assert result.source_combo == "ml+pulse1"


@pytest.mark.asyncio
async def test_metabrain_family_voting_prevents_pulse_triple_voting():
    from services.meta_analysis_engine import (
        MetaAnalysisEngine,
        ModelSignal,
        TechnicalSnapshot,
    )

    engine = MetaAnalysisEngine()
    # Pulse1 & Pulse3 (1 correlated family: scalp) lean SELL at moderate conf (50 < 55 abstain threshold);
    # EMEL (structural) + SMC (smc) are 2 independent families voting BUY.
    # Family voting gives BUY 2/3 (0.67) instead of letting correlated Pulse models tie/outvote!
    signals = [
        ModelSignal(model_id="pulse1", direction="SELL", confidence=50.0, is_available=True),
        ModelSignal(model_id="pulse3", direction="SELL", confidence=50.0, is_available=True),
        ModelSignal(model_id="emel", direction="BUY", confidence=78.0, is_available=True),
        ModelSignal(model_id="smc", direction="BUY", confidence=75.0, is_available=True),
    ]
    tech = TechnicalSnapshot(
        price=102.0,
        ema_20=101.0,
        ema_50=99.0,
        ema_200=95.0,
        rsi_14=58.0,
        macd_value=1.2,
        macd_signal=0.4,
        adx=28.0,
        atr_14=2.0,
        volume_ratio=1.4,
        bb_upper=106.0,
        bb_lower=94.0,
        bb_middle=100.0,
    )
    from services.meta_analysis_engine import CombinationInfo, _meta_cache
    _meta_cache.clear()
    combos = [
        CombinationInfo(combo_key="emel+smc", symbol="GDAXI.INDX", regime="STRONG_TREND_UP", win_rate=0.62, profit_factor=1.6, total_signals=15),
    ]
    with patch.object(engine, "collect_signals", AsyncMock(return_value=signals)), \
         patch.object(engine, "get_best_combinations", AsyncMock(return_value=combos)), \
         patch.object(engine, "get_technical_snapshot", AsyncMock(return_value=tech)), \
         patch("services.market_regime_service.detect_regime", AsyncMock(return_value={"regime": "STRONG_TREND_UP"})), \
         patch("services.signal_gates.apply_signal_gates", AsyncMock(side_effect=lambda s, d, m, **kw: (d, []))):
        result = await engine.generate_meta_signal("GDAXI.INDX")

    assert result is not None
    assert result.direction == "BUY"
    assert result.source_combo == "emel+smc"
    assert result.agreement_ratio == pytest.approx(0.67, abs=0.02)


def test_smc_order_block_and_fvg_mitigation_checks_intermediate_bars():
    from order_block_detector_v2 import Candle, FVGDetector, OrderBlockDetector

    # Construct 25 hourly candles:
    # - Bars 0..9: steady around 100 (ATR ~ 1.0)
    # - Bar 10: bearish OB candle (open=100.5, close=99.5, low=99.0, high=101.0)
    # - Bar 11: huge bullish displacement (open=99.5, close=104.0, low=99.5, high=104.2) -> creates OB at [99.0, 101.0]
    # - Bar 12: gap up creating bullish FVG (low=103.0 > bar10.high=101.0)
    # - Bar 16: deep crash CLOSE below 99.0 (close=97.0, low=96.5) -> MITIGATES OB AND FILLS FVG!
    # - Bars 17..24: recover back up to 105.0 (last candle is ABOVE old OB and FVG!)
    candles = []
    for idx in range(25):
        ts = 1700000000 + idx * 3600
        if idx < 10:
            candles.append(Candle(ts, 100.0, 100.6, 99.4, 100.2, 100.0))
        elif idx == 10:
            candles.append(Candle(ts, 100.5, 101.0, 99.0, 99.5, 120.0))
        elif idx == 11:
            candles.append(Candle(ts, 99.5, 104.2, 99.5, 104.0, 250.0))
        elif idx == 12:
            candles.append(Candle(ts, 103.5, 105.0, 103.0, 104.8, 180.0))
        elif idx == 16:
            # Crash straight through OB low (99.0) and FVG low (101.0)
            candles.append(Candle(ts, 102.0, 102.2, 96.5, 97.0, 300.0))
        else:
            candles.append(Candle(ts, 104.0, 105.5, 103.8, 105.0, 100.0))

    obs = OrderBlockDetector.detect(candles, swings=[], min_displacement_atr=1.0)
    # OB at index 10 was broken on bar 16 -> MUST be mitigated & excluded (NOT resurrected!)
    assert all(ob.index != 10 for ob in obs)

    fvgs = FVGDetector.detect(candles)
    fvg_12 = [f for f in fvgs if f.index == 12 and f.direction == "bullish"]
    assert fvg_12, "Expected bullish FVG at index 12"
    assert fvg_12[0].filled is True
    assert fvg_12[0].fill_percentage == 100.0


def test_kaufman_er_distinguishes_trend_from_chop():
    from routers.emel_pulse import _calc_kaufman_er

    trend = [100.0 + i for i in range(11)]
    chop = [100.0 + (1.0 if i % 2 else 0.0) for i in range(11)]
    assert _calc_kaufman_er(trend, period=10) == pytest.approx(1.0)
    assert _calc_kaufman_er(chop, period=10) == pytest.approx(0.0)


@pytest.mark.asyncio
async def test_metabrain_blocks_single_correlated_family_solo_signal():
    from services.meta_analysis_engine import (
        MetaAnalysisEngine,
        ModelSignal,
        TechnicalSnapshot,
        _meta_cache,
    )

    engine = MetaAnalysisEngine()
    # pulse1 + pulse3 belong to the SAME 'scalp' family -> winning_families == 1 < 2 -> HOLD!
    signals = [
        ModelSignal(model_id="pulse1", direction="BUY", confidence=80.0, is_available=True),
        ModelSignal(model_id="pulse3", direction="BUY", confidence=82.0, is_available=True),
    ]
    tech = TechnicalSnapshot(
        price=102.0, ema_20=101.0, ema_50=99.0, ema_200=95.0,
        rsi_14=58.0, macd_value=1.2, macd_signal=0.4, adx=28.0, atr_14=2.0, volume_ratio=1.4,
    )
    _meta_cache.clear()
    with patch.object(engine, "collect_signals", AsyncMock(return_value=signals)), \
         patch.object(engine, "get_best_combinations", AsyncMock(return_value=[])), \
         patch.object(engine, "get_technical_snapshot", AsyncMock(return_value=tech)), \
         patch("services.market_regime_service.detect_regime", AsyncMock(return_value={"regime": "STRONG_TREND_UP"})):
        result = await engine.generate_meta_signal("NDX.INDX")

    assert result is not None
    assert result.direction == "HOLD"


@pytest.mark.asyncio
async def test_smc_v3_volume_confirmed_bos_continuation_triggers_buy():
    from order_block_detector_v2 import Candle
    from services.order_block_service import OrderBlockService

    svc = OrderBlockService(ttl_seconds=0)
    # 55 ascending candles establishing bullish EMA10 > EMA30 + final volume-confirmed 20-bar breakout
    candles = []
    for i in range(54):
        base = 100.0 + i * 0.2
        candles.append(Candle(1700000000 + i * 900, base, base + 0.5, base - 0.3, base + 0.1, 100.0))
    # Bar 54: decisive breakout above prior 20-bar high with strong body (>=0.40) and volume >= 1.2x
    prev_hi = max(c.high for c in candles[-20:])
    candles.append(Candle(1700000000 + 54 * 900, prev_hi - 0.2, prev_hi + 2.0, prev_hi - 0.3, prev_hi + 1.8, 180.0))

    structure = {"trend": "bullish", "choch_list": [], "fvg_list": []}
    res = await svc._combine_signals(
        structure=structure,
        order_blocks=[],
        current_price=candles[-1].close,
        candles=candles,
    )
    assert res["action"] == "BUY"
    assert any("BOS continuation" in r for r in res["reasons"])


def test_prediction_logger_flip_hysteresis_and_profit_flip_classification():
    from datetime import datetime, timedelta, timezone
    from unittest.mock import MagicMock
    from services.prediction_logger import _close_existing_signal

    # Case 1: Active signal opened 3 minutes ago (< 15m min hold) -> flip MUST be refused!
    young_ts = (datetime.now(timezone.utc) - timedelta(minutes=3)).isoformat()
    mock_client = MagicMock()
    mock_table = mock_client.table.return_value
    mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = {
        "data": [{
            "factors": {},
            "targets_hit": {},
            "created_at": young_ts,
            "ml_entry_price": 100.0,
            "ml_direction": "BUY",
            "timeframe": "5m",
        }]
    }
    closed = _close_existing_signal(mock_client, "sig-young-1234", "SELL", 99.5, reason="direction_flip")
    assert closed is False
    mock_table.eq.return_value.update.assert_not_called()

    # Case 2: Active signal opened 45 minutes ago (>= 15m) and currently IN PROFIT -> status='expired', NOT 'stopped'!
    old_ts = (datetime.now(timezone.utc) - timedelta(minutes=45)).isoformat()
    mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = {
        "data": [{
            "factors": {},
            "targets_hit": {},
            "created_at": old_ts,
            "ml_entry_price": 100.0,
            "ml_direction": "BUY",
            "timeframe": "5m",
        }]
    }
    mock_table.eq.return_value.update.return_value = {"data": [{"id": "sig-old-1234"}]}
    closed_profit = _close_existing_signal(mock_client, "sig-old-1234", "SELL", 105.0, reason="direction_flip")
    assert closed_profit is True
    update_payload = mock_table.eq.return_value.update.call_args[0][0]
    assert update_payload["status"] == "expired"
    assert update_payload["resolution_reason"] == "direction_flip_profit"


def test_target_config_gdaxi_buy_no_longer_uses_toxic_81_3_sl():
    from services.target_config import calculate_stoploss_price

    sl = calculate_stoploss_price(20000.0, "BUY", "GDAXI.INDX")
    assert sl == pytest.approx(19950.0)

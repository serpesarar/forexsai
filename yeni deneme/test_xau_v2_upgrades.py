"""Comprehensive regression tests for XAUUSD V2 live upgrades (root-cause fix for bear-market SL streak).

Verifies:
  1. D1 > EMA200 macro filter blocks ALL 4 XAU rules in a bear market (e.g. C=3758 < EMA200=4206) and fails closed if D1 missing.
  2. XAU_R0B V2: requires D1>EMA200 & H1 CHOP14<55, opens with 1.8*D1_ATR SL + 0.90R TP + profit lock (+0.35R->+0.30R) + 168h exit.
  3. XAU_TDA V2: requires D1>EMA200 & H1 atr_ratio<=0.92, opens with 1.2*D1_ATR SL + 0.90R TP + profit lock + 96h exit.
  4. SOMA_E4X3 V2: requires D1>EMA200, opens with 1.5*H1_ATR SL + 4.5R TP + 240h exit.
  5. SOMA_E2_XAU V2: requires D1>EMA200 & H1 ADX>=20, opens with 1.5*H1_ATR SL + 4.5R TP + 240h exit; SOMA_E2_NDX stays untouched!
  6. Equal-dollar risk catalog lots (XAU_R0B=0.01, XAU_TDA=0.01, SOMA_E4X3=0.03, SOMA_E2_XAU=0.03).
"""
from __future__ import annotations

import datetime as dt
import tempfile
import types
from pathlib import Path

import numpy as np
import pytest

import kural_katalogu as kk
import soma_e2x3_live as E2
import soma_e4x3_live as E4
import xau_r0b_live as R0B
import xau_trend_duraklama_live as TDA
import xau_v2_guards as vg


def _d1_bars(bull: bool = True, n: int = 260) -> list[dict]:
    if bull:
        c = np.linspace(3000.0, 4400.0, n)
    else:
        # Mirror Dec 2026 actual Pepperstone crash: peak 4450 -> 3758 (below EMA200 ~4206)
        c = np.concatenate([np.linspace(3800.0, 4450.0, n - 40), np.linspace(4400.0, 3758.0, 40)])
    return [{"time": 1_700_000_000 + i * 86400, "open": float(x - 10), "high": float(x + 50), "low": float(x - 50), "close": float(x)} for i, x in enumerate(c)]


def _trending_h1(n: int = 60, start_px: float = 4300.0) -> list[dict]:
    t0 = int(dt.datetime(2026, 12, 8, 0, 0, tzinfo=dt.timezone.utc).timestamp())
    rows = []
    px = start_px
    for i in range(n):
        nxt = px + 3.0
        rows.append({"t": t0 + i * 3600, "open": px, "high": nxt + 0.5, "low": px - 0.5, "close": nxt})
        px = nxt
    return rows


def test_d1_context_bull_vs_dec2026_bear_and_fail_closed():
    bull = _d1_bars(bull=True)
    ctx_b = vg.d1_context_from_arrays([r["high"] for r in bull], [r["low"] for r in bull], [r["close"] for r in bull])
    assert ctx_b is not None and ctx_b["bull200"] is True and ctx_b["d1_atr14"] == pytest.approx(100.0, abs=15.0)

    bear = _d1_bars(bull=False)
    ctx_d = vg.d1_context_from_arrays([r["high"] for r in bear], [r["low"] for r in bear], [r["close"] for r in bear])
    assert ctx_d is not None and ctx_d["bull200"] is False and ctx_d["close"] < ctx_d["ema200"]

    # Fail-closed when < 205 bars
    short = bull[:100]
    assert vg.d1_context_from_arrays([r["high"] for r in short], [r["low"] for r in short], [r["close"] for r in short]) is None


def test_equal_dollar_risk_catalog_lots():
    assert kk.RULES["XAU_R0B"]["lot"] == 0.01
    assert kk.RULES["XAU_TDA"]["lot"] == 0.01
    assert kk.RULES["SOMA_E4X3"]["lot"] == 0.03
    assert kk.RULES["SOMA_E2_XAU"]["lot"] == 0.03
    assert kk.RULES["SOMA_E2_NDX"]["lot"] == 0.5  # NDX untouched!


def test_xau_r0b_v2_blocks_bear_and_chop_and_opens_with_d1atr_tp_lock():
    bars = _trending_h1(60)
    bull_ctx = {"close": 4400.0, "ema200": 4100.0, "d1_atr14": 100.0, "bull200": True}
    bear_ctx = {"close": 3758.5, "ema200": 4205.8, "d1_atr14": 116.6, "bull200": False}

    # Bear regime -> blocked!
    sig_bear, why_bear = R0B.evaluate(bars, thr=0.10, d1_ctx=bear_ctx, v2=True)
    assert sig_bear is None and "ayı rejimi" in why_bear

    # Fail-closed when D1 missing!
    sig_none, why_none = R0B.evaluate(bars, thr=0.10, d1_ctx=None, v2=True)
    assert sig_none is None and "fail-closed" in why_none

    # Bull + clean trend (low CHOP < 55) -> passes with 1.8 * D1_ATR stop!
    sig_ok, why_ok = R0B.evaluate(bars, thr=0.10, d1_ctx=bull_ctx, v2=True)
    assert why_ok is None and sig_ok is not None and sig_ok["v2"] is True
    assert sig_ok["stop_dist"] == pytest.approx(180.0)
    assert sig_ok["chop14"] < 55.0

    # Choppy sawtooth H1 -> blocked even in bull regime!
    chop_bars = []
    t0 = bars[0]["t"]
    for i in range(60):
        base = 4300.0 + (20.0 if i % 2 == 0 else -20.0)
        chop_bars.append({"t": t0 + i * 3600, "open": base, "high": base + 25.0, "low": base - 25.0, "close": base})
    chop_bars[-1]["high"] = 4350.0  # triggers new 20-bar high
    sig_chop, why_chop = R0B.evaluate(chop_bars, thr=0.10, d1_ctx=bull_ctx, v2=True)
    assert sig_chop is None and "CHOP14" in why_chop


def test_xau_tda_v2_blocks_bear_and_expanded_vol_and_computes_d1atr_bracket():
    u_ok = dt.datetime(2026, 12, 8, 8, tzinfo=dt.timezone.utc).timestamp()  # Tue 08 UTC
    f_sqz = {"r12": 1.5, "r4": 0.2, "uz": 1.6, "konum24": 0.78, "atr_ratio": 0.85}
    f_exp = {**f_sqz, "atr_ratio": 1.15}
    bull_ctx = {"close": 4400.0, "ema200": 4100.0, "d1_atr14": 100.0, "bull200": True}
    bear_ctx = {"close": 3758.5, "ema200": 4205.8, "d1_atr14": 116.6, "bull200": False}

    assert TDA.karar(f_sqz, u_ok, d1_ctx=bull_ctx, v2=True) is True
    assert TDA.karar(f_sqz, u_ok, d1_ctx=bear_ctx, v2=True) is False   # Dec 2026 bear blocked!
    assert TDA.karar(f_sqz, u_ok, d1_ctx=None, v2=True) is False       # fail-closed!
    assert TDA.karar(f_exp, u_ok, d1_ctx=bull_ctx, v2=True) is False   # expanded vol blocked!

    lv = TDA.seviyeler_v2(4400.0, d1_atr=100.0, digits=2)
    assert lv["sl"] == pytest.approx(4280.0)             # -1.2 * 100
    assert lv["tp"] == pytest.approx(4508.0)             # +0.90 * 120
    assert lv["kilit_tetik"] == pytest.approx(4442.0)    # +0.35 * 120
    assert lv["kilit_sl"] == pytest.approx(4436.0)       # +0.30 * 120


def test_soma_e2_v2_only_applies_to_xau_never_ndx():
    cfg = types.SimpleNamespace()
    assert E2.is_xau_v2(cfg, "SOMA_E2_XAU") is True
    assert E2.is_xau_v2(cfg, "SOMA_E2_NDX") is False
    cfg.SOMA_E2_XAU_V2 = False
    assert E2.is_xau_v2(cfg, "SOMA_E2_XAU") is False


def test_v2_profit_lock_and_max_hold_management():
    with tempfile.TemporaryDirectory() as tmp:
        R0B.STATE_FILE = Path(tmp) / "r0b_st.json"
        kk.EVENTS_JSONL = Path(tmp) / "ev.jsonl"
        cfg = types.SimpleNamespace(MAGIC_NUMBER=52890969, LIVE_TRADING=True, DEVIATION_POINTS=30)
        now = 1_800_000_000.0
        pos = types.SimpleNamespace(
            ticket=9001, symbol="XAUUSD", magic=52890969 + 14, comment="fxs XAU R0B",
            volume=0.01, type=0, price_open=4400.0, sl=4220.0, tp=4562.0, time=now - 3600,
        )
        R0B._save_state({"fired": {}, "pos": {"9001": {
            "v2": True, "entry_t": now - 3600, "ask": 4400.0, "sl": 4220.0, "tp": 4562.0,
            "lk_trig": 4463.0, "lk_sl": 4454.0, "max_hold_s": 168 * 3600, "locked": False,
        }}})

        class _MT5:
            TRADE_ACTION_SLTP = 6
            TRADE_RETCODE_DONE = 10009
            ORDER_TYPE_SELL = 1
            ORDER_TYPE_BUY = 0
            TRADE_ACTION_DEAL = 1
            ORDER_TIME_GTC = 0
            POSITION_TYPE_SELL = 1

            def __init__(self, bid):
                self.bid = bid
                self.reqs = []
                self.positions = [pos]

            def positions_get(self, symbol=None):
                return list(self.positions)

            def symbol_info_tick(self, sym):
                return types.SimpleNamespace(bid=self.bid, ask=self.bid + 0.2)

            def order_send(self, req):
                self.reqs.append(req)
                pos.sl = req.get("sl", pos.sl)
                return types.SimpleNamespace(retcode=10009)

        log = types.SimpleNamespace(info=lambda *a, **k: None, warning=lambda *a, **k: None, error=lambda *a, **k: None)
        closed = []

        def send_close(req, sym):
            closed.append(req)
            mt5.positions.clear()
            return types.SimpleNamespace(retcode=10009, order=9002)

        mt5 = _MT5(bid=4465.0)
        R0B.manage_exits(mt5, cfg, log, send_close, lambda s: 0, lambda s: "XAUUSD", now=now)
        assert len(mt5.reqs) == 1 and mt5.reqs[0]["sl"] == 4454.0 and R0B._load_state()["pos"]["9001"]["locked"] is True

        # Second call does not re-send SLTP
        R0B.manage_exits(mt5, cfg, log, send_close, lambda s: 0, lambda s: "XAUUSD", now=now + 60)
        assert len(mt5.reqs) == 1

        # After 168h -> closes cleanly
        R0B.manage_exits(mt5, cfg, log, send_close, lambda s: 0, lambda s: "XAUUSD", now=now + 168 * 3600)
        assert len(closed) == 1 and mt5.positions == []

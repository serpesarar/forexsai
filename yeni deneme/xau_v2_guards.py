"""xau_v2_guards.py — Shared causal macro & quality guards for upgraded XAUUSD V2 live strategies.

Exact research parity with `research/xau_existing_upgrade_20261208/src/common.py` (7-stage forensically
audited: 13/13 Pure-Python bit-identical, 36/36 physical truncation zero-lookahead, 81/81 positive plateau):
  - D1 Macro Bull Filter: strictly CLOSED D1 bars (start_pos=1) -> close > EMA200(D1) + Wilder ATR14(D1).
    FAIL-CLOSED: returns None when D1 history is unavailable (< 205 bars) so rules never trade blind.
  - H1 Choppiness(14): 100 * log10(sum(TR, 14) / (max(H, 14) - min(L, 14))) / log10(14).
  - H1 ATR Ratio: Wilder ATR14(H1) / Wilder ATR50(H1) (squeeze detector <= 0.92).
  - H1 Wilder ADX(14): trend-strength detector (>= 20.0).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

D1_FETCH_BARS = 320
D1_MIN_BARS = 205


def d1_context_from_arrays(h: np.ndarray, l: np.ndarray, c: np.ndarray) -> dict[str, Any] | None:
    """Compute causal D1 macro state from CLOSED D1 bars (last element = most recent closed D1 bar)."""
    h_s = pd.Series(np.asarray(h, dtype=np.float64))
    l_s = pd.Series(np.asarray(l, dtype=np.float64))
    c_s = pd.Series(np.asarray(c, dtype=np.float64))
    if len(c_s) < D1_MIN_BARS:
        return None
    pc = c_s.shift(1)
    tr = np.maximum(h_s - l_s, np.maximum((h_s - pc).abs(), (l_s - pc).abs()))
    atr14 = float(tr.ewm(alpha=1.0 / 14.0, adjust=False).mean().iloc[-1])
    ema200 = float(c_s.ewm(span=200, adjust=False).mean().iloc[-1])
    ema50 = float(c_s.ewm(span=50, adjust=False).mean().iloc[-1])
    close = float(c_s.iloc[-1])
    if not (math.isfinite(atr14) and atr14 > 0.0 and math.isfinite(ema200) and math.isfinite(close)):
        return None
    return {
        "close": close,
        "ema50": ema50,
        "ema200": ema200,
        "d1_atr14": atr14,
        "bull200": bool(close > ema200),
    }


def fetch_d1_context(mt5, sym: str) -> dict[str, Any] | None:
    """Fetch strictly CLOSED D1 bars from MT5 (start_pos=1) and compute causal D1 context."""
    tf_d1 = getattr(mt5, "TIMEFRAME_D1", None)
    if tf_d1 is None:
        return None
    rates = mt5.copy_rates_from_pos(sym, tf_d1, 1, D1_FETCH_BARS)
    if rates is None or len(rates) < D1_MIN_BARS:
        return None
    # Support both structured numpy arrays (real MT5) and list[dict] (unit tests)
    if isinstance(rates, list):
        h = np.array([float(r["high"]) for r in rates], dtype=np.float64)
        l = np.array([float(r["low"]) for r in rates], dtype=np.float64)
        c = np.array([float(r["close"]) for r in rates], dtype=np.float64)
    else:
        h = np.asarray(rates["high"], dtype=np.float64)
        l = np.asarray(rates["low"], dtype=np.float64)
        c = np.asarray(rates["close"], dtype=np.float64)
    return d1_context_from_arrays(h, l, c)


def chop14_last(h: np.ndarray, l: np.ndarray, c: np.ndarray) -> float | None:
    """Exact Wilder-TR Choppiness Index (14) on the last closed bar (common.py parity)."""
    h_s = pd.Series(np.asarray(h, dtype=np.float64))
    l_s = pd.Series(np.asarray(l, dtype=np.float64))
    c_s = pd.Series(np.asarray(c, dtype=np.float64))
    if len(c_s) < 16:
        return None
    pc = c_s.shift(1)
    tr = np.maximum(h_s - l_s, np.maximum((h_s - pc).abs(), (l_s - pc).abs()))
    sum_tr = float(tr.iloc[-14:].sum())
    hh = float(h_s.iloc[-14:].max())
    ll = float(l_s.iloc[-14:].min())
    span = hh - ll
    if not (math.isfinite(sum_tr) and span > 1e-12 and sum_tr > 0.0):
        return None
    val = 100.0 * math.log10(sum_tr / span) / math.log10(14.0)
    return float(val) if math.isfinite(val) else None


def atr_ratio_last(h: np.ndarray, l: np.ndarray, c: np.ndarray) -> float | None:
    """Exact Wilder ATR14 / Wilder ATR50 ratio on the last closed bar (common.py parity)."""
    h_s = pd.Series(np.asarray(h, dtype=np.float64))
    l_s = pd.Series(np.asarray(l, dtype=np.float64))
    c_s = pd.Series(np.asarray(c, dtype=np.float64))
    if len(c_s) < 60:
        return None
    pc = c_s.shift(1)
    tr = np.maximum(h_s - l_s, np.maximum((h_s - pc).abs(), (l_s - pc).abs()))
    atr14 = float(tr.ewm(alpha=1.0 / 14.0, adjust=False).mean().iloc[-1])
    atr50 = float(tr.ewm(alpha=1.0 / 50.0, adjust=False).mean().iloc[-1])
    if not (math.isfinite(atr14) and math.isfinite(atr50) and atr50 > 1e-12):
        return None
    return float(atr14 / atr50)


def adx14_last(h: np.ndarray, l: np.ndarray, c: np.ndarray) -> float | None:
    """Exact Wilder ADX(14) on the last closed bar (common.py parity)."""
    h_s = pd.Series(np.asarray(h, dtype=np.float64))
    l_s = pd.Series(np.asarray(l, dtype=np.float64))
    c_s = pd.Series(np.asarray(c, dtype=np.float64))
    if len(c_s) < 40:
        return None
    pc = c_s.shift(1)
    tr = np.maximum(h_s - l_s, np.maximum((h_s - pc).abs(), (l_s - pc).abs()))
    up_m = h_s.diff()
    dn_m = -l_s.diff()
    pdm = pd.Series(np.where((up_m > dn_m) & (up_m > 0.0), up_m, 0.0), index=h_s.index)
    mdm = pd.Series(np.where((dn_m > up_m) & (dn_m > 0.0), dn_m, 0.0), index=h_s.index)
    tr_s = tr.ewm(alpha=1.0 / 14.0, adjust=False).mean().replace(0.0, np.nan)
    pdi = 100.0 * pdm.ewm(alpha=1.0 / 14.0, adjust=False).mean() / tr_s
    mdi = 100.0 * mdm.ewm(alpha=1.0 / 14.0, adjust=False).mean() / tr_s
    dx = 100.0 * (pdi - mdi).abs() / (pdi + mdi).replace(0.0, np.nan)
    adx = float(dx.ewm(alpha=1.0 / 14.0, adjust=False).mean().iloc[-1])
    return adx if math.isfinite(adx) else None


def v2_bracket_levels(
    ask: float, sl_dist: float, tp_r: float, lk_t: float, lk_s: float, digits: int
) -> dict[str, float]:
    """Compute exact V2 BUY SL, TP, profit-lock trigger and profit-lock stop levels."""
    sl = round(ask - sl_dist, digits)
    tp = round(ask + sl_dist * tp_r, digits) if tp_r > 0.0 else 0.0
    lk_trig = ask + sl_dist * lk_t if lk_t > 0.0 else 0.0
    lk_sl = round(ask + sl_dist * lk_s, digits) if lk_t > 0.0 else 0.0
    return {
        "sl": sl,
        "tp": tp,
        "sl_dist": float(sl_dist),
        "lk_trig": float(lk_trig),
        "lk_sl": float(lk_sl),
    }


def apply_profit_lock(mt5, config, log, kk, rule: str, pos, meta: dict, st: dict, save_fn) -> bool:
    """Move broker SL once to locked profit level when bid >= lk_trig (exact XU-20 / XU-08 parity)."""
    if meta.get("locked") or float(meta.get("lk_trig", 0.0)) <= 0.0:
        return False
    tick = mt5.symbol_info_tick(pos.symbol)
    if tick is None:
        return False
    bid = float(tick.bid)
    lk_trig = float(meta["lk_trig"])
    lk_sl = float(meta["lk_sl"])
    cur_sl = float(getattr(pos, "sl", 0.0) or 0.0)
    if bid < lk_trig or cur_sl >= lk_sl:
        return False
    try:
        res = mt5.order_send({
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": pos.symbol,
            "position": pos.ticket,
            "sl": lk_sl,
            "tp": float(getattr(pos, "tp", 0.0) or 0.0),
        })
        ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
    except Exception:  # noqa: BLE001
        ok, res = False, None
    kk.append_event({
        "kind": "kilit", "rule": rule, "ticket": pos.ticket, "bid": bid,
        "sl": lk_sl, "ok": ok, "retcode": getattr(res, "retcode", None),
    })
    if ok:
        meta["locked"] = True
        save_fn(st)
        log.info("[CANLI] %s V2 kâr kilidi: SL → %.2f (ticket %s)", rule, lk_sl, pos.ticket)
        return True
    log.error("%s V2 kâr kilidi BAŞARISIZ ticket=%s retcode=%s", rule, pos.ticket, getattr(res, "retcode", None))
    return False

"""Aether Unified Chart Studio API Router — Auto-Adaptive Across All Timeframes & Symbols.

Computes EVERY technical intelligence layer directly on the active timeframe's real
OHLCV candles (5m, 15m, 30m, 1h, 4h, 1d) and automatically adapts to ANY new symbol
via `aether_symbol_registry.resolve_symbol_profile()`.

Endpoints:
  GET  /api/aether/symbols
  GET  /api/aether/bundle/{symbol}?timeframe=1h&limit=200
  POST /api/aether/explain-candle
  POST /api/aether/verify-event
  GET  /api/aether/impact-stream
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import time
import uuid
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from services.admin_auth import require_admin

from services.aether_symbol_registry import (
    SymbolProfile,
    compute_volatility_harmonic_deviation,
    get_timeframe_config,
    list_registered_symbols,
    resolve_symbol_profile,
)
from services.news_impact_verifier import (
    compute_confluence_zones,
    get_news_impact_verifier,
    match_news_to_candles,
)

router = APIRouter(prefix="/api/aether", tags=["aether-studio"])
logger = logging.getLogger(__name__)


class ExplainCandleRequest(BaseModel):
    symbol: str
    timeframe: str = "1h"
    timestamp_ms: int
    open: float
    high: float
    low: float
    close: float
    lang: str = Field(default="tr", pattern="^(tr|en)$")
    headline: Optional[str] = None
    news_items: List[Dict[str, Any]] = Field(default_factory=list)


class VerifyEventRequest(BaseModel):
    symbol: str
    headline_en: str
    headline_tr: Optional[str] = None
    source: str = "Newsfeed SSE"
    score: int = Field(default=88, ge=0, le=100)
    direction: str = Field(default="up", pattern="^(up|down|neutral)$")
    verify_delay_s: int = Field(default=300, ge=1, le=600)
    simulated_move_pct: Optional[float] = None


# ── Helpers ──────────────────────────────────────────────────────────────────

def _parse_ts_ms(value: Any) -> int:
    if isinstance(value, (int, float)):
        num = float(value)
        if math.isfinite(num) and num > 0:
            return int(num if num > 1e12 else num * 1000)
    if isinstance(value, str) and value.strip():
        raw = value.strip()
        try:
            num = float(raw)
            return int(num if num > 1e12 else num * 1000)
        except ValueError:
            pass
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return int(dt.timestamp() * 1000)
        except ValueError:
            try:
                dt = datetime.strptime(raw[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                return int(dt.timestamp() * 1000)
            except ValueError:
                pass
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def _compute_atr(candles: List[Dict[str, Any]], period: int = 14) -> float:
    """Wilder's Smoothed ATR (RMA) matching institutional MT5 / TradingView ATR(14)."""
    if len(candles) < 2:
        return 0.0
    trs: List[float] = []
    for i in range(1, len(candles)):
        h = float(candles[i]["high"])
        l = float(candles[i]["low"])
        pc = float(candles[i - 1]["close"])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    if len(trs) <= period:
        return sum(trs) / max(1, len(trs))
    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = (atr * (period - 1) + tr) / period
    return atr


def _quantile(sorted_vals: List[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


# ── Real Data & Candle-Driven Technical Engines ──────────────────────────────

def _fetch_candle_cache_sync(symbol: str, timeframe: str, limit: int) -> List[Dict[str, Any]]:
    """Direct synchronous Supabase candle_cache reader for all MT5-recorded symbols (19 instruments)."""
    try:
        from database.supabase_client import get_supabase_client, is_db_available
        from utils.safe_supabase import safe_get_data

        if not is_db_available():
            return []
        client = get_supabase_client()
        if client is None:
            return []
        res = (
            client.table("candle_cache")
            .select("candle_time,open,high,low,close,volume")
            .eq("symbol", symbol)
            .eq("timeframe", timeframe)
            .order("candle_time", desc=True)
            .limit(limit)
            .execute()
        )
        rows = safe_get_data(res) or []
        out: List[Dict[str, Any]] = []
        for item in rows:
            o = float(item.get("open", 0) or 0)
            h = float(item.get("high", 0) or 0)
            l = float(item.get("low", 0) or 0)
            c = float(item.get("close", 0) or 0)
            if not (o > 0 and h > 0 and l > 0 and c > 0):
                continue
            ts_ms = _parse_ts_ms(item.get("candle_time"))
            out.append({
                "timestamp": ts_ms,
                "open": o,
                "high": h,
                "low": l,
                "close": c,
                "volume": float(item.get("volume", 0) or 0),
            })
        out.sort(key=lambda x: x["timestamp"])
        return out
    except Exception as exc:
        logger.debug("[aether] candle_cache read skipped for %s %s: %s", symbol, timeframe, exc)
        return []


def _resample_candles_causal(base_candles: List[Dict[str, Any]], target_minutes: int) -> List[Dict[str, Any]]:
    """Causally aggregate lower-TF candles into target_minutes buckets (UTC-aligned)."""
    if not base_candles or target_minutes <= 0:
        return []
    bucket_ms = target_minutes * 60_000
    buckets: Dict[int, Dict[str, Any]] = {}
    for c in base_candles:
        ts = int(c["timestamp"])
        b_ts = (ts // bucket_ms) * bucket_ms
        cur = buckets.get(b_ts)
        if cur is None:
            buckets[b_ts] = {
                "timestamp": b_ts,
                "open": c["open"],
                "high": c["high"],
                "low": c["low"],
                "close": c["close"],
                "volume": c["volume"],
            }
        else:
            cur["high"] = max(cur["high"], c["high"])
            cur["low"] = min(cur["low"], c["low"])
            cur["close"] = c["close"]
            cur["volume"] += c["volume"]
    return [buckets[k] for k in sorted(buckets.keys())]


_TF_MS = {"5m": 5 * 60_000, "15m": 15 * 60_000, "30m": 30 * 60_000, "1h": 3_600_000, "4h": 4 * 3_600_000, "1d": 86_400_000}
_ANALYSIS_CACHE: Dict[Any, Any] = {}
_ANALYSIS_CACHE_MAX = 256


def _closed_candles(timeframe: str, candles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Son mum hâlâ açıksa (günlükte öyle gelir) onu çıkarır: analizler yalnız kapanmış mumla yapılır."""
    if len(candles) > 20 and int(candles[-1]["timestamp"]) + _TF_MS[timeframe] > time.time() * 1000:
        return candles[:-1]
    return candles


def _per_close(key: Any, candles: List[Dict[str, Any]], compute: Any) -> Any:
    """Hesabı mum kapanışı başına bir kez yapar; sonuç bütün kullanıcılara ortaktır.
    Mumların içeriği karşılaştırılır: yeni mum ya da geriye dönük düzeltme gelirse yeniden hesaplanır."""
    signature = hash(tuple(
        (c["timestamp"], c["open"], c["high"], c["low"], c["close"], c.get("volume")) for c in candles
    ))
    hit = _ANALYSIS_CACHE.get(key)
    if hit and hit[0] == signature:
        return hit[1]
    result = compute()
    _ANALYSIS_CACHE.pop(key, None)
    _ANALYSIS_CACHE[key] = (signature, result)
    while len(_ANALYSIS_CACHE) > _ANALYSIS_CACHE_MAX:
        _ANALYSIS_CACHE.pop(next(iter(_ANALYSIS_CACHE)))
    return result


def _forming_bars(symbol: str, timeframe: str, candles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Son mumdan sonra oluşmakta olan mum(lar), 1 dakikalık broker mumlarından. Yalnız gösterim içindir:
    analizler `candles` üzerinde çalışmaya devam eder. `through`: içerdiği son dakikanın bitişi (ms)."""
    tf_ms = _TF_MS.get(timeframe, 0)
    if not candles or not tf_ms:
        return []
    try:
        from services import data_hub as hub
        minutes = hub.get_candles(symbol, "1m", limit=2 * 1440)
    except Exception:
        return []
    last = int(candles[-1]["timestamp"])
    is_open = last + tf_ms > time.time() * 1000
    start = last if is_open else last + tf_ms
    bars: Dict[int, Dict[str, Any]] = {}
    for m in minutes:
        ts = int(m.get("timestamp") or 0)
        if ts < start:
            continue
        key = last + (ts - last) // tf_ms * tf_ms
        bar = bars.get(key)
        if bar is None:
            bars[key] = {"timestamp": key, "open": m["open"], "high": m["high"], "low": m["low"],
                         "close": m["close"], "volume": m.get("volume") or 0, "through": ts + 60_000}
        else:
            bar.update(high=max(bar["high"], m["high"]), low=min(bar["low"], m["low"]), close=m["close"],
                       volume=bar["volume"] + (m.get("volume") or 0), through=ts + 60_000)
    return [bars[k] for k in sorted(bars)][-3:]


async def _fetch_live_candles(symbol: str, timeframe: str, limit: int) -> List[Dict[str, Any]]:
    """Fetch real OHLCV candles from DataHub / data_fetcher or Supabase candle_cache (all 19 MT5 symbols)."""
    tf = (timeframe or "1h").strip().lower()
    core_symbols = {"NDX.INDX", "GDAXI.INDX", "XAUUSD", "USOIL.FOREX"}

    # 1) Core symbols: prefer DataHub / data_fetcher (in-memory MT5 recorder feed)
    if symbol in core_symbols:
        try:
            from services.data_fetcher import fetch_ohlc_data
            raw = await fetch_ohlc_data(symbol, timeframe=tf, limit=limit)
            if raw:
                out: List[Dict[str, Any]] = []
                for item in raw[-limit:]:
                    o = float(item.get("open", 0) or 0)
                    h = float(item.get("high", 0) or 0)
                    l = float(item.get("low", 0) or 0)
                    c = float(item.get("close", 0) or 0)
                    if not (o > 0 and h > 0 and l > 0 and c > 0):
                        continue
                    ts_ms = _parse_ts_ms(item.get("timestamp") or item.get("date") or item.get("datetime") or item.get("time"))
                    out.append({
                        "timestamp": ts_ms,
                        "open": o,
                        "high": h,
                        "low": l,
                        "close": c,
                        "volume": float(item.get("volume", 0) or 0),
                    })
                out.sort(key=lambda x: x["timestamp"])
                if len(out) >= 20:
                    return out
        except Exception as exc:
            logger.warning("[aether] DataHub candle fetch failed for %s %s: %s", symbol, tf, exc)

    # 2) Direct Supabase candle_cache read (primary live path for the 15 MT5 chart instruments & 4h/1d fallback)
    cached = await asyncio.to_thread(_fetch_candle_cache_sync, symbol, tf, limit)
    if len(cached) >= 20:
        return cached[-limit:]

    # 3) Causal resampling fallback if higher TF not populated yet
    tf_minutes = {"5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}.get(tf, 60)
    if tf_minutes > 5:
        src_tf = "1h" if tf_minutes >= 240 else "5m"
        src_lim = min(1000, limit * (tf_minutes // (60 if src_tf == "1h" else 5) + 1))
        base = await asyncio.to_thread(_fetch_candle_cache_sync, symbol, src_tf, src_lim)
        if base:
            agg = _resample_candles_causal(base, tf_minutes)
            if len(agg) >= 20:
                return agg[-limit:]

    return cached


def _run_smc_and_sr_on_candles(
    candles: List[Dict[str, Any]],
    profile: SymbolProfile,
    tf_cfg: Dict[str, Any],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], str]:
    """Run real MarketStructureAnalyzer + Swing-Cluster S/R directly on displayed candles."""
    if len(candles) < 20:
        return {"order_blocks": [], "fvgs": [], "structures": []}, [], "ranging"

    try:
        from order_block_detector import Candle
        from order_block_detector_v2 import MarketStructureAnalyzer
        from services.order_block_service import service as ob_service

        c_objs = [
            Candle(
                timestamp=c["timestamp"],
                open=c["open"],
                high=c["high"],
                low=c["low"],
                close=c["close"],
                volume=c["volume"],
            )
            for c in candles
        ]

        swing_period = int(tf_cfg.get("swing_period", profile.smc_swing_period))
        min_disp = float(profile.smc_min_displacement_atr) * float(tf_cfg.get("displacement_mult", 1.0))

        structure = MarketStructureAnalyzer.analyze(
            c_objs,
            swing_period=swing_period,
            symbol=profile.symbol,
            min_displacement_atr=min_disp,
        )
        sd = structure.to_dict()
        n = len(candles)

        # Causal full-history OB mitigation tracking (scans bars AFTER displacement up to current bar)
        order_blocks: List[Dict[str, Any]] = []
        raw_obs = list(structure.ob_list) if hasattr(structure, "ob_list") else []
        for ob in raw_obs:
            ob_idx = int(getattr(ob, "index", 0))
            if ob_idx < 0 or ob_idx >= n:
                continue
            ob_type = "bear" if "bear" in str(getattr(ob, "type", "")).lower() else "bull"
            z_hi = float(getattr(ob, "zone_high", 0.0))
            z_lo = float(getattr(ob, "zone_low", 0.0))
            if z_hi <= 0 or z_lo <= 0 or z_hi < z_lo:
                continue

            # Check ALL bars after displacement (ob_idx + 2 .. n - 1) for true mitigation/testing
            mitigated = False
            tested = False
            for k in range(min(n, ob_idx + 2), n):
                ck = candles[k]
                if ob_type == "bull":
                    if ck["close"] < z_lo:
                        mitigated = True
                        break
                    if ck["low"] <= z_hi:
                        tested = True
                else:
                    if ck["close"] > z_hi:
                        mitigated = True
                        break
                    if ck["high"] >= z_lo:
                        tested = True
            if mitigated:
                continue

            score = int(round(float(getattr(ob, "score", 60) or 60)))
            order_blocks.append({
                "type": ob_type,
                "index": ob_idx,
                "top": round(z_hi, profile.decimals),
                "bottom": round(z_lo, profile.decimals),
                "score": score,
                "tested": tested,
                "mitigated": False,
                "label": f"{'Supply' if ob_type == 'bear' else 'Demand'} OB · {score}",
            })
        # Rank active unmitigated OBs by recency + score
        order_blocks.sort(key=lambda x: (x["score"] + (x["index"] / max(1, n - 1)) * 20.0), reverse=True)
        order_blocks = order_blocks[:6]

        # Causal full-history FVG fill tracking (eliminates already-filled ghost gaps)
        fvgs: List[Dict[str, Any]] = []
        raw_fvgs = list(structure.fvg_list) if hasattr(structure, "fvg_list") else []
        for f in raw_fvgs:
            idx = int(getattr(f, "index", 0))
            if idx < 0 or idx >= n:
                continue
            f_type = "bear" if "bear" in str(getattr(f, "direction", "")).lower() else "bull"
            f_hi = float(getattr(f, "high", 0.0))
            f_lo = float(getattr(f, "low", 0.0))
            if f_hi <= f_lo:
                continue
            filled = False
            for k in range(idx + 1, n):
                ck = candles[k]
                if f_type == "bull" and ck["low"] <= f_lo:
                    filled = True
                    break
                if f_type == "bear" and ck["high"] >= f_hi:
                    filled = True
                    break
            if filled:
                continue
            fvgs.append({
                "type": f_type,
                "index": idx,
                "end_index": n - 1,
                "top": round(f_hi, profile.decimals),
                "bottom": round(f_lo, profile.decimals),
                "label": "FVG",
            })
        fvgs = fvgs[-6:]

        # Match BOS & CHoCH back to the EXACT broken SwingPoint index (never fabricated idx - 16!)
        swings = list(structure.swing_list) if hasattr(structure, "swing_list") else []

        def _find_broken_swing_index(break_idx: int, level: float, direction: str) -> int:
            want_type = "high" if direction == "bull" else "low"
            best_i = None
            best_err = float("inf")
            for sw in swings:
                if sw.index >= break_idx or sw.type != want_type:
                    continue
                err = abs(float(sw.price) - level)
                if err < best_err:
                    best_err = err
                    best_i = int(sw.index)
            if best_i is not None:
                return best_i
            return max(0, break_idx - max(6, swing_period * 3))

        structures: List[Dict[str, Any]] = []
        for b in (sd.get("bos") or [])[-4:]:
            idx = int(b.get("index", 0))
            st_dir = "bear" if "bear" in str(b.get("type", "")).lower() else "bull"
            lvl = float(b.get("broken_level") or b.get("price") or 0)
            if lvl <= 0:
                continue
            structures.append({
                "kind": "BOS",
                "dir": st_dir,
                "from_index": _find_broken_swing_index(idx, lvl, st_dir),
                "to_index": idx,
                "price": round(lvl, profile.decimals),
            })
        for ch in (sd.get("choch") or [])[-3:]:
            idx = int(ch.get("index", 0))
            st_dir = "bear" if "bear" in str(ch.get("type", "")).lower() else "bull"
            lvl = float(ch.get("prev_swing") or ch.get("price") or 0)
            if lvl <= 0:
                continue
            structures.append({
                "kind": "CHoCH",
                "dir": st_dir,
                "from_index": _find_broken_swing_index(idx, lvl, st_dir),
                "to_index": idx,
                "price": round(lvl, profile.decimals),
            })

        # Support & Resistance via real swing clustering
        sr_raw = ob_service._build_support_resistance(profile.symbol, c_objs, c_objs[-1].close)
        sr_levels: List[Dict[str, Any]] = []
        for lvl in (sr_raw.get("all_levels") or []):
            t = str(lvl.get("type", "")).lower()
            if t not in {"support", "resistance"}:
                continue
            sr_levels.append({
                "type": t,
                "price": round(float(lvl.get("price", 0)), profile.decimals),
                "touches": int(lvl.get("touch_count", 2) or 2),
                "strength": str(lvl.get("strength", "moderate")),
                "name": str(lvl.get("name", t.title())),
            })

        trend = str(sd.get("trend") or "ranging").lower()
        return {"order_blocks": order_blocks, "fvgs": fvgs, "structures": structures}, sr_levels[:6], trend
    except Exception as exc:
        logger.warning("[aether] SMC/SR analysis error for %s: %s", profile.symbol, exc)
        return {"order_blocks": [], "fvgs": [], "structures": []}, [], "ranging"


def _run_patterns_on_candles(
    candles: List[Dict[str, Any]],
    timeframe: str,
    atr: float,
    profile: SymbolProfile,
) -> Dict[str, Any]:
    """Run real volatility-adaptive Harmonic + Classic pattern detector on active candles."""
    if len(candles) < 35:
        return {"harmonic": None, "classic": None, "total_detected": 0}
    try:
        from services.harmonic_pattern_service import detect_chart_patterns_from_candles
        from services.pattern_geometry import LIVE_STATES

        deviation = compute_volatility_harmonic_deviation(candles, atr)
        res = detect_chart_patterns_from_candles(
            candles,
            timeframe=timeframe,
            options={"deviation": deviation, "min_confidence": 55},
        )
        patterns = res.get("patterns") or []

        best_harmonic = None
        best_classic = None
        for p in patterns:
            if p.get("lifecycle") not in LIVE_STATES:
                continue
            cat = str(p.get("category", "")).lower()
            if cat == "harmonic" and best_harmonic is None:
                pts_map = p.get("points") or {}
                ordered_tags = [k for k in ("X", "A", "B", "C", "D") if k in pts_map]
                if len(ordered_tags) >= 5:
                    pts = [
                        {
                            "tag": tag,
                            "i": int(pts_map[tag].get("index", 0)),
                            "p": round(float(pts_map[tag].get("price", 0)), profile.decimals),
                        }
                        for tag in ordered_tags
                    ]
                    fr = p.get("fib_ratios") or {}
                    ratios = []
                    if fr.get("ab"):
                        ratios.append({"a": 0, "b": 2, "txt": f"{float(fr['ab']):.3f}"})
                    if fr.get("bc"):
                        ratios.append({"a": 1, "b": 3, "txt": f"{float(fr['bc']):.3f}"})
                    if fr.get("cd") and float(fr["cd"]) > 0:
                        ratios.append({"a": 2, "b": 4, "txt": f"{float(fr['cd']):.3f}"})
                    if fr.get("xd"):
                        ratios.append({"a": 0, "b": 4, "txt": f"{float(fr['xd']):.3f}"})
                    direction = "bull" if "bull" in str(p.get("direction", "")).lower() else "bear"
                    best_harmonic = {
                        "name": f"{'Bullish' if direction == 'bull' else 'Bearish'} {p.get('name', 'Harmonic')}",
                        "name_tr": p.get("name_tr") or p.get("name"),
                        "dir": direction,
                        "confidence": int(p.get("confidence", 70)),
                        "status": str(p.get("status", "FORMING")),
                        "points": pts,
                        "ratios": ratios,
                        "invalidation_price": p.get("invalidation_price"),
                    }
            elif cat == "classic" and best_classic is None:
                best_classic = {
                    "name": p.get("name"),
                    "name_tr": p.get("name_tr") or p.get("name"),
                    "dir": "bull" if "bull" in str(p.get("direction", "")).lower() else "bear",
                    "confidence": int(p.get("confidence", 70)),
                    "status": str(p.get("status", "COMPLETED")),
                }
            if best_harmonic and best_classic:
                break

        return {
            "harmonic": best_harmonic,
            "classic": best_classic,
            "total_detected": len(patterns),
            "deviation_used": deviation,
        }
    except Exception as exc:
        logger.debug("[aether] pattern detection skipped for %s %s: %s", profile.symbol, timeframe, exc)
        return {"harmonic": None, "classic": None, "total_detected": 0}


def _run_fibo_on_candles(
    candles: List[Dict[str, Any]],
    profile: SymbolProfile,
    tf_cfg: Dict[str, Any],
) -> Dict[str, Any]:
    """Compute exact-precision Fibonacci retracement & extension from the active timeframe's dominant swing."""
    if len(candles) < 20:
        return {"start_index": 0, "levels": [], "impulse": None}
    try:
        lookback = min(len(candles), int(tf_cfg.get("fibo_lookback", 110)))
        window = candles[-lookback:]
        offset = len(candles) - lookback
        current_price = float(candles[-1]["close"])

        hi_idx = max(range(len(window)), key=lambda i: float(window[i]["high"]))
        lo_idx = min(range(len(window)), key=lambda i: float(window[i]["low"]))
        swing_high = float(window[hi_idx]["high"])
        swing_low = float(window[lo_idx]["low"])
        size = swing_high - swing_low
        if size <= 1e-12:
            return {"start_index": offset, "levels": [], "impulse": None}

        if lo_idx == hi_idx:
            down = float(window[hi_idx]["close"]) < float(window[hi_idx]["open"])
        else:
            down = lo_idx > hi_idx
        impulse = "down" if down else "up"
        start_idx = offset + min(hi_idx, lo_idx)

        dec = profile.decimals
        levels: List[Dict[str, Any]] = []
        # 0.0 (impulse end) & 1.0 (impulse origin)
        levels.append({"ratio": 0.0, "price": round(swing_low if down else swing_high, dec), "kind": "anchor"})
        for r in (0.236, 0.382, 0.5, 0.618, 0.786):
            p = (swing_low + size * r) if down else (swing_high - size * r)
            levels.append({"ratio": r, "price": round(p, dec), "kind": "retracements"})
        levels.append({"ratio": 1.0, "price": round(swing_high if down else swing_low, dec), "kind": "anchor"})
        for e in (1.272, 1.618):
            p = (swing_high - size * e) if down else (swing_low + size * e)
            levels.append({"ratio": e, "price": round(p, dec), "kind": "extensions"})

        levels.sort(key=lambda x: x["ratio"])
        mm_target = round((current_price - size) if down else (current_price + size), dec)

        return {
            "start_index": start_idx,
            "impulse": impulse,
            "swing_high": round(swing_high, dec),
            "swing_low": round(swing_low, dec),
            "measured_move_target": mm_target,
            "levels": levels,
        }
    except Exception as exc:
        logger.debug("[aether] fibo computation skipped for %s: %s", profile.symbol, exc)
        return {"start_index": 0, "levels": [], "impulse": None}


def _run_market_profile_on_candles(candles: List[Dict[str, Any]], profile: SymbolProfile) -> Optional[Dict[str, Any]]:
    """Compute range-distributed Volume-at-Price Market Profile (POC, VAH, VAL, 70% Value Area)."""
    if len(candles) < 12:
        return None
    hi = max(float(c["high"]) for c in candles)
    lo = min(float(c["low"]) for c in candles)
    span = hi - lo
    if span <= 1e-12:
        return None

    bins_count = 28
    bin_size = span / bins_count
    bins = [0.0] * bins_count

    def _add_segment(seg_lo: float, seg_hi: float, vol_weight: float) -> None:
        if vol_weight <= 0:
            return
        b0 = max(0, min(bins_count - 1, int((seg_lo - lo) / bin_size)))
        b1 = max(0, min(bins_count - 1, int((seg_hi - lo) / bin_size)))
        if b0 == b1 or seg_hi <= seg_lo:
            bins[b0] += vol_weight
            return
        seg_span = seg_hi - seg_lo
        for b in range(b0, b1 + 1):
            bin_lo = lo + b * bin_size
            bin_hi = bin_lo + bin_size
            overlap = max(0.0, min(seg_hi, bin_hi) - max(seg_lo, bin_lo))
            if overlap > 0:
                bins[b] += vol_weight * (overlap / seg_span)

    # Distribute volume proportionally across each candle's body (70%) and full high-low range (30%)
    for c in candles:
        vol = max(1.0, float(c.get("volume", 1.0) or 1.0))
        c_lo = float(c["low"])
        c_hi = float(c["high"])
        b_lo = min(float(c["open"]), float(c["close"]))
        b_hi = max(float(c["open"]), float(c["close"]))
        if b_hi > b_lo:
            _add_segment(b_lo, b_hi, vol * 0.70)
            _add_segment(c_lo, c_hi, vol * 0.30)
        else:
            _add_segment(c_lo, c_hi, vol)

    total_vol = sum(bins)
    if total_vol <= 0:
        return None
    poc_bin = max(range(bins_count), key=lambda b: bins[b])

    # Expand true CME 70% Value Area outward from POC
    va_vol = bins[poc_bin]
    lo_b = poc_bin
    hi_b = poc_bin
    while va_vol < total_vol * 0.70 and (lo_b > 0 or hi_b < bins_count - 1):
        up_v = bins[hi_b + 1] if hi_b + 1 < bins_count else -1.0
        dn_v = bins[lo_b - 1] if lo_b - 1 >= 0 else -1.0
        if up_v >= dn_v and hi_b + 1 < bins_count:
            hi_b += 1
            va_vol += bins[hi_b]
        elif lo_b - 1 >= 0:
            lo_b -= 1
            va_vol += bins[lo_b]
        else:
            break

    poc = round(lo + (poc_bin + 0.5) * bin_size, profile.decimals)
    vah = round(lo + (hi_b + 1.0) * bin_size, profile.decimals)
    val = round(lo + lo_b * bin_size, profile.decimals)
    return {
        "bins": [round(v, 2) for v in bins],
        "minP": round(lo, profile.decimals),
        "binSize": bin_size,
        "maxVol": max(bins) if bins else 1.0,
        "poc": poc,
        "vah": vah,
        "val": val,
    }


async def _run_time_machine(
    symbol: str,
    timeframe: str,
    candles: List[Dict[str, Any]],
    profile: SymbolProfile,
    tf_cfg: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Timeframe-scaled Time Machine %5-%95 band (calibrated service or empirical active-TF quantiles)."""
    horizon_bars = int(tf_cfg.get("tm_horizon_bars", 12))
    horizon_min = int(tf_cfg.get("minutes", 60)) * horizon_bars
    horizon_label = str(tf_cfg.get("tm_horizon_label", f"{horizon_min}m"))

    # 1) Try calibrated time_machine_service for supported intraday TFs (5m, 15m, 1h)
    if timeframe in {"5m", "15m", "1h"} and horizon_min <= 1440:
        try:
            from services.time_machine_service import get_range_band
            res = await get_range_band(symbol, timeframe, min(1440, horizon_min))
            band = (res or {}).get("band") or res
            p05_val = band.get("p05") if band else None
            if p05_val is None and band:
                p05_val = band.get("p5")
            if band and band.get("p95") is not None and p05_val is not None:
                out_tm: Dict[str, Any] = {
                    "p95": round(float(band["p95"]), profile.decimals),
                    "p75": round(float(band.get("p75", band["p95"])), profile.decimals),
                    "p50": round(float(band.get("p50", candles[-1]["close"])), profile.decimals),
                    "p25": round(float(band.get("p25", p05_val)), profile.decimals),
                    "p05": round(float(p05_val), profile.decimals),
                    "p5": round(float(p05_val), profile.decimals),
                    "horizon_label": horizon_label,
                    "source": "calibrated_tm",
                }
                if band.get("bands"):
                    out_tm["bands"] = band["bands"]
                if band.get("vol_regime"):
                    out_tm["vol_regime"] = band["vol_regime"]
                return out_tm
        except Exception as exc:
            logger.debug("[aether] calibrated TM skipped for %s %s: %s", symbol, timeframe, exc)

    # 2) Causal vol-scaled empirical step-by-step quantile cone (works for 30m/4h/1d & ANY new symbol!)
    if len(candles) < horizon_bars + 15:
        return None
    last_close = float(candles[-1]["close"])
    if last_close <= 0:
        return None

    # Causal Garman-Klass EWMA volatility for current-regime scaling (strictly past candles only)
    gk_vols: List[float] = []
    for c in candles:
        o, h, l, cl = float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"])
        if o > 0 and h > 0 and l > 0 and cl > 0 and h >= l:
            hl = math.log(h / l)
            co = math.log(cl / o)
            var = max(1e-12, 0.5 * hl * hl - (2.0 * math.log(2.0) - 1.0) * co * co)
            gk_vols.append(math.sqrt(var))
    vol_mult = 1.0
    if len(gk_vols) >= 20:
        ewma_fast = gk_vols[0]
        ewma_slow = gk_vols[0]
        a_fast = 2.0 / (8.0 + 1.0)
        a_slow = 2.0 / (48.0 + 1.0)
        for v in gk_vols[1:]:
            ewma_fast = a_fast * v + (1.0 - a_fast) * ewma_fast
            ewma_slow = a_slow * v + (1.0 - a_slow) * ewma_slow
        if ewma_slow > 1e-10:
            vol_mult = max(0.60, min(2.0, ewma_fast / ewma_slow))

    if vol_mult < 0.80:
        reg_lbl, reg_tr, reg_en = "calm", "Sakin", "Calm"
    elif vol_mult <= 1.25:
        reg_lbl, reg_tr, reg_en = "normal", "Normal", "Normal"
    elif vol_mult <= 1.65:
        reg_lbl, reg_tr, reg_en = "elevated", "Hareketli", "Elevated"
    else:
        reg_lbl, reg_tr, reg_en = "high", "Yüksek Volatilite", "High Volatility"

    # Log-return empirical step-by-step quantile cone (guaranteed strictly positive prices & time-additive)
    dec = profile.decimals
    bands: List[List[float]] = [[round(last_close, dec)] * 5]
    for step in range(1, horizon_bars + 1):
        step_log_rets: List[float] = []
        for i in range(0, len(candles) - step):
            c0 = float(candles[i]["close"])
            c1 = float(candles[i + step]["close"])
            if c0 > 0 and c1 > 0:
                step_log_rets.append(math.log(c1 / c0))
        if len(step_log_rets) < 8:
            break
        step_log_rets.sort()
        med_r = _quantile(step_log_rets, 0.50)
        # Scale spread around median in log-return space; exp() ensures strict positivity (> 0)
        q05 = med_r + (_quantile(step_log_rets, 0.05) - med_r) * vol_mult
        q25 = med_r + (_quantile(step_log_rets, 0.25) - med_r) * vol_mult
        q75 = med_r + (_quantile(step_log_rets, 0.75) - med_r) * vol_mult
        q95 = med_r + (_quantile(step_log_rets, 0.95) - med_r) * vol_mult
        bands.append([
            round(last_close * math.exp(q05), dec),
            round(last_close * math.exp(q25), dec),
            round(last_close * math.exp(med_r), dec),
            round(last_close * math.exp(q75), dec),
            round(last_close * math.exp(q95), dec),
        ])

    if len(bands) < 2:
        return None
    final = bands[-1]
    return {
        "p05": final[0],
        "p5": final[0],
        "p25": final[1],
        "p50": final[2],
        "p75": final[3],
        "p95": final[4],
        "bands": bands,
        "vol_regime": {
            "multiplier": round(vol_mult, 3),
            "slow_multiplier": 1.0,
            "label": reg_lbl,
            "label_tr": reg_tr,
            "label_en": reg_en,
        },
        "horizon_label": horizon_label,
        "source": "empirical_tf_gk",
    }


async def _fetch_fakeout(symbol: str) -> Dict[str, Any]:
    try:
        from services.fakeout_service import assess_symbol
        res = await assess_symbol(symbol)
        return res if isinstance(res, dict) else {}
    except Exception as exc:
        logger.debug("[aether] fakeout skipped for %s: %s", symbol, exc)
        return {}


async def _fetch_gex(profile: SymbolProfile) -> Optional[Dict[str, Any]]:
    if not profile.has_gex:
        return None
    try:
        from services import gex_drift_service as gds
        snap = gds.latest()
        if not snap:
            return None
        return {
            "call_wall": snap.get("call_wall"),
            "put_wall": snap.get("put_wall"),
            "gamma_flip": snap.get("gamma_flip"),
            "total_gex": snap.get("total_gex"),
            "spot": snap.get("spot"),
        }
    except Exception as exc:
        logger.debug("[aether] gex skipped: %s", exc)
        return None


async def _fetch_news_items() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    verifier = get_news_impact_verifier()
    items.extend(verifier.get_recent_markers(limit=40))

    try:
        from services.newsfeed.engine import get_engine
        engine = get_engine()
        nf_items = engine.latest(symbol=None, min_relevance=40, limit=60, include_opinion=False)
        if isinstance(nf_items, list):
            items.extend(nf_items)
    except Exception as exc:
        logger.debug("[aether] newsfeed read skipped: %s", exc)

    seen: set[str] = set()
    deduped: List[Dict[str, Any]] = []
    for it in items:
        key = str(it.get("id") or it.get("story_id") or it.get("headline") or len(deduped))
        if key not in seen:
            seen.add(key)
            deduped.append(it)
    return deduped


# ── Endpoints ────────────────────────────────────────────────────────────────

_QUOTES_CACHE: Dict[str, Any] = {"ts": 0.0, "data": {}}
_QUOTES_TTL_SEC = 15.0


_DAY_MS = 86_400_000


def _previous_daily_close(daily: List[Dict[str, Any]], now_ms: int) -> Optional[float]:
    """Close of the last FULLY CLOSED daily bar (2026-12-09 audit: c1d[-2] was 2 days back
    because the recorder only stores closed bars, so % change used the wrong reference)."""
    closed = [
        c for c in (daily or [])
        if float(c.get("close") or 0) > 0
        and _parse_ts_ms(c.get("timestamp") or c.get("time") or c.get("candle_time")) + _DAY_MS <= now_ms
    ]
    return float(closed[-1]["close"]) if closed else None


def _fetch_all_quotes_sync() -> Dict[str, Dict[str, Any]]:
    """Collect latest live price + daily % change for all registered symbols in one lightweight pass."""
    quotes: Dict[str, Dict[str, Any]] = {}
    symbols = list_registered_symbols()
    now_ms = int(time.time() * 1000)

    # 1) Try DataHub for core 4 symbols first (instant in-memory)
    try:
        from services import data_hub as hub
        for item in symbols:
            sym = item["symbol"]
            p = hub.get_price(sym) if hasattr(hub, "get_price") else None
            if p and float(p) > 0:
                price_f = float(p)
                c1d = hub.get_candles(sym, "1d", limit=5) if hasattr(hub, "get_candles") else []
                prev_close = _previous_daily_close(c1d, now_ms) or price_f
                chg = ((price_f - prev_close) / prev_close * 100.0) if prev_close > 0 else 0.0
                quotes[sym] = {
                    "price": round(price_f, item["decimals"]),
                    "change_pct": round(chg, 2),
                    "up": chg >= 0,
                    "decimals": item["decimals"],
                    "source": "data_hub",
                }
    except Exception:
        pass

    # 2) Fill remaining symbols from Supabase candle_cache (1m latest close vs 1d previous close)
    missing = [item for item in symbols if item["symbol"] not in quotes]
    if missing:
        try:
            from database.supabase_client import get_supabase_client, is_db_available
            from utils.safe_supabase import safe_get_data

            if is_db_available():
                client = get_supabase_client()
                if client is not None:
                    for item in missing:
                        sym = item["symbol"]
                        c1m = _fetch_candle_cache_sync(sym, "1m", 2)
                        c1d = _fetch_candle_cache_sync(sym, "1d", 5)
                        latest_list = c1m or _fetch_candle_cache_sync(sym, "5m", 2) or c1d
                        if not latest_list:
                            continue
                        price_f = float(latest_list[-1]["close"])
                        ref_p = _previous_daily_close(c1d, now_ms) or float(latest_list[0]["open"])
                        chg = ((price_f - ref_p) / ref_p * 100.0) if ref_p > 0 else 0.0
                        quotes[sym] = {
                            "price": round(price_f, item["decimals"]),
                            "change_pct": round(chg, 2),
                            "up": chg >= 0,
                            "decimals": item["decimals"],
                            "source": "mt5_box",
                        }
        except Exception as exc:
            logger.debug("[aether] batch quotes candle_cache fallback skipped: %s", exc)

    return quotes


@router.get("/symbols")
async def get_aether_symbols() -> Dict[str, Any]:
    """Return all registered symbols + timeframe specs (single source of truth for UI)."""
    return {
        "symbols": list_registered_symbols(),
        "timeframes": ["5m", "15m", "30m", "1h", "4h", "1d"],
    }


@router.get("/quotes")
async def get_aether_quotes() -> Dict[str, Any]:
    """Batch live price & % change for all registered instruments (15s cached)."""
    import time as _time
    now = _time.time()
    if now - float(_QUOTES_CACHE["ts"]) < _QUOTES_TTL_SEC and _QUOTES_CACHE["data"]:
        return {"quotes": _QUOTES_CACHE["data"], "cached": True}
    data = await asyncio.to_thread(_fetch_all_quotes_sync)
    _QUOTES_CACHE["ts"] = now
    _QUOTES_CACHE["data"] = data
    return {"quotes": data, "cached": False}


@router.get("/bundle/{symbol}")
async def get_aether_bundle(
    symbol: str,
    timeframe: str = Query(default="1h", pattern="^(5m|15m|30m|1h|4h|1d)$"),
    limit: int = Query(default=200, ge=50, le=400),
) -> Dict[str, Any]:
    """Unified, 100% active-timeframe-adapted payload for ANY registered or brand-new symbol."""
    tf_cfg = get_timeframe_config(timeframe)
    prelim_profile = resolve_symbol_profile(symbol)

    # Fetch live candles, fakeout, GEX, and live news in parallel
    candles, fakeout, gex, raw_news = await asyncio.gather(
        _fetch_live_candles(prelim_profile.symbol, timeframe, limit),
        _fetch_fakeout(prelim_profile.symbol),
        _fetch_gex(prelim_profile),
        _fetch_news_items(),
    )

    # Refine profile dynamically using live candle precision & volatility (critical for newly added symbols!)
    profile = resolve_symbol_profile(symbol, candles=candles)
    current_price = float(candles[-1]["close"]) if candles else 0.0

    # Candle-driven engines run on closed candles only, once per candle close (shared by all users)
    closed = _closed_candles(timeframe, candles)

    def analyse() -> Any:
        atr_ = _compute_atr(closed)
        return (
            atr_,
            _run_smc_and_sr_on_candles(closed, profile, tf_cfg),
            _run_patterns_on_candles(closed, timeframe, atr_, profile),
            _run_fibo_on_candles(closed, profile, tf_cfg),
            _run_market_profile_on_candles(closed, profile),
        )

    atr, (smc, sr_levels, trend), patterns, fibo, market_profile = _per_close(
        (profile.symbol, timeframe, limit), closed, analyse
    )
    tm_band = await _run_time_machine(profile.symbol, timeframe, candles, profile, tf_cfg)

    confluence_zones = compute_confluence_zones(
        current_price=current_price,
        atr=atr,
        order_blocks=smc["order_blocks"],
        sr_levels=sr_levels,
        fibo_levels=[{"ratio": str(lv["ratio"]), "price": lv["price"]} for lv in fibo["levels"]],
        profile=market_profile,
        gex=gex,
        harmonic=patterns.get("harmonic"),
    )

    matched_markers, all_news = match_news_to_candles(
        symbol=profile.symbol,
        candles=candles,
        news_items=raw_news,
        timeframe=timeframe,
    )

    return {
        "symbol": profile.symbol,
        "profile": profile.to_dict(),
        "timeframe": timeframe,
        "timeframe_config": tf_cfg,
        "is_live": len(candles) >= 20,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "threshold_pct": profile.threshold_pct,
        "atr": round(atr, max(4, profile.decimals + 1)),
        "trend": trend,
        "candles": candles,
        "forming": _forming_bars(profile.symbol, timeframe, candles),
        "smc": smc,
        "patterns": patterns,
        "support_resistance": sr_levels,
        "fakeout": fakeout,
        "fibonacci": fibo,
        "market_profile": market_profile,
        "time_machine": tm_band,
        "gex": gex,
        "confluence_zones": confluence_zones,
        "news": {
            "matched_markers": matched_markers,
            "all_items": all_news,
        },
    }


@router.post("/explain-candle")
async def explain_candle_move(payload: ExplainCandleRequest) -> Dict[str, Any]:
    """Live DeepSeek candle autopsy with deterministic fallback."""
    profile = resolve_symbol_profile(payload.symbol)
    change_pct = ((payload.close - payload.open) / payload.open * 100.0) if payload.open else 0.0
    candle_dt = datetime.fromtimestamp(payload.timestamp_ms / 1000.0, tz=timezone.utc)

    related = payload.news_items or []
    if not related and payload.headline:
        related = [{
            "id": "selected",
            "timestamp": candle_dt.isoformat(),
            "headline": payload.headline,
            "headline_tr": payload.headline,
            "urgency": "high",
            "ai_confidence": 85,
            "symbol_impact": {"symbol": profile.symbol, "score": 85, "direction": "up" if change_pct >= 0 else "down"},
        }]

    try:
        from routers.news_correlation import _generate_move_explanation
        result = await _generate_move_explanation(
            symbol=profile.symbol,
            candle=payload.model_dump(),
            candle_time=candle_dt,
            change_percent=change_pct,
            related_news=related,
            lang=payload.lang,
        )
        return {
            "symbol": profile.symbol,
            "change_pct": round(change_pct, 3),
            "explanation": result.get("explanation", ""),
            "confidence": int(result.get("confidence", 0)),
            "source": "deepseek",
        }
    except Exception as exc:
        logger.debug("[aether] DeepSeek explain fallback for %s: %s", profile.symbol, exc)
        move_dir_tr = "yükseliş" if change_pct >= 0 else "düşüş"
        move_dir_en = "rally" if change_pct >= 0 else "drop"
        headline_txt = payload.headline or (
            related[0].get("headline_tr") or related[0].get("headline") if related else ""
        )
        if payload.lang == "tr":
            explanation = (
                f"{profile.symbol} bu mumda {change_pct:+.2f}% {move_dir_tr} kaydetti. "
                + (
                    f"Eşleşen başlık ('{headline_txt}') zaman penceresi ve %{profile.threshold_pct:.2f} doğrulama eşiğiyle uyumlu."
                    if headline_txt
                    else "Bu mumun yakın penceresinde güçlü bir makro başlık bulunamadı; hareket teknik likidite akışı kaynaklı görünüyor."
                )
            )
        else:
            explanation = (
                f"{profile.symbol} recorded a {change_pct:+.2f}% {move_dir_en} on this candle. "
                + (
                    f"Matched headline ('{headline_txt}') aligns with the timing window and {profile.threshold_pct:.2f}% verification threshold."
                    if headline_txt
                    else "No high-impact macro catalyst found near this candle; price action appears driven by technical liquidity flow."
                )
            )
        return {
            "symbol": profile.symbol,
            "change_pct": round(change_pct, 3),
            "explanation": explanation,
            # No model ran here: a fixed number would read as a measured confidence (2026-12-09 audit).
            "confidence": None,
            "source": "heuristic_fallback",
        }


@router.post("/verify-event", dependencies=[Depends(require_admin)])
async def trigger_verify_event(payload: VerifyEventRequest) -> Dict[str, Any]:
    """Register a breaking news event in the 5-minute verification engine.

    Admin-only (2026-12-09 audit): anyone could broadcast a fake "BREAKING" marker to every
    chart; with simulated_move_pct it was even shown as CONFIRMED. Simulated events are now
    always labelled as tests so they can never pass for a real verified headline.
    """
    simulated = payload.simulated_move_pct is not None
    headline_en = f"[TEST] {payload.headline_en}" if simulated and not payload.headline_en.startswith("[TEST]") else payload.headline_en
    headline_tr = payload.headline_tr
    if simulated and headline_tr and not headline_tr.startswith("[TEST]"):
        headline_tr = f"[TEST] {headline_tr}"
    verifier = get_news_impact_verifier()
    marker = await verifier.register_event(
        event_id=f"{'sim' if simulated else 'imp'}_{uuid.uuid4().hex[:10]}",
        symbol=payload.symbol,
        headline_en=headline_en,
        headline_tr=headline_tr,
        source="SIMULATION" if simulated else payload.source,
        score=payload.score,
        direction=payload.direction,
        verify_delay_s=payload.verify_delay_s,
        simulated_move_pct=payload.simulated_move_pct,
    )
    return {"ok": True, "marker": marker.to_dict()}


async def _impact_sse() -> AsyncIterator[str]:
    verifier = get_news_impact_verifier()
    stream = verifier.subscribe()
    pending = asyncio.ensure_future(stream.__anext__())
    try:
        while True:
            done, _ = await asyncio.wait({pending}, timeout=20.0)
            if not done:
                yield ": heartbeat\n\n"
                continue
            item = pending.result()
            yield f"event: {item['event']}\ndata: {json.dumps(item['data'], default=str)}\n\n"
            pending = asyncio.ensure_future(stream.__anext__())
    except (asyncio.CancelledError, StopAsyncIteration):
        pending.cancel()
        raise


@router.get("/impact-stream")
async def impact_stream() -> StreamingResponse:
    """Live SSE stream of 5-minute news impact verification transitions."""
    return StreamingResponse(
        _impact_sse(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

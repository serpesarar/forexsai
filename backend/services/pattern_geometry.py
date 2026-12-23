"""Formasyon motorunun ortak geometrisi: ATR ölçeği, zigzag pivotları ve yaşam döngüsü.

Harmonik ve klasik dedektör aynı pivotları ve aynı sonuç kurallarını kullanır. Bir formasyonun
"tamamlandı" sayılması ile hâlâ geçerli olması ayrı şeylerdir; ikincisini `lifecycle` alanı söyler.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

Candle = Dict[str, Any]
Pivot = Dict[str, Any]

FRACTAL_BARS = 2                 # pivot, iki yanındaki 2 bardan uç olmalı
PIVOT_ATR_MULT = 2.5             # zigzag bacağının en küçük boyu (ATR)
MIN_DEVIATION, MAX_DEVIATION = 0.0015, 0.05
ATR_FALLBACK_PCT = 0.005

ACTIVE = "active"                        # teyitli, hedef ve stop henüz görülmedi
AWAITING_BREAKOUT = "awaiting_breakout"  # klasik şekil hazır, boyun/kenar kırılmadı
AWAITING_D = "awaiting_d"                # harmonik D bölgesi henüz görülmedi
IN_ZONE = "in_zone"                      # fiyat D bölgesinde, dönüş pivotu yok
TARGET_HIT, STOPPED, EXPIRED = "target_hit", "stopped", "expired"
LIVE_STATES = frozenset({ACTIVE, AWAITING_BREAKOUT, AWAITING_D, IN_ZONE})


def atr_abs(candles: Sequence[Candle], end: Optional[int] = None, period: int = 50) -> float:
    """Son `period` barın ortalama gerçek aralığı (fiyat birimi); `end` dahil bara kadar."""
    stop = len(candles) if end is None else end + 1
    tail = candles[max(0, stop - period - 1):stop]
    ranges = [
        max(cur["high"] - cur["low"], abs(cur["high"] - prev["close"]), abs(cur["low"] - prev["close"]))
        for prev, cur in zip(tail, tail[1:])
    ]
    if ranges and sum(ranges) > 0:
        return sum(ranges) / len(ranges)
    return abs(float(candles[-1]["close"])) * ATR_FALLBACK_PCT or 1e-9


def adaptive_deviation(candles: Sequence[Candle]) -> float:
    """Zigzag eşiği: sembolün ve zaman diliminin kendi oynaklığına göre (oran)."""
    last = float(candles[-1]["close"]) or 1e-9
    return min(MAX_DEVIATION, max(MIN_DEVIATION, PIVOT_ATR_MULT * atr_abs(candles, period=len(candles)) / last))


def _pivot(candle: Candle, idx: int, kind: str) -> Pivot:
    return {"time": candle["time"], "price": candle[kind], "high": candle["high"],
            "low": candle["low"], "type": kind, "index": idx}


def _fractals(candles: Sequence[Candle]) -> List[Pivot]:
    out: List[Pivot] = []
    for idx in range(FRACTAL_BARS, len(candles) - FRACTAL_BARS):
        cur = candles[idx]
        around = [candles[j] for j in range(idx - FRACTAL_BARS, idx + FRACTAL_BARS + 1) if j != idx]
        is_high = all(cur["high"] >= b["high"] for b in around)
        is_low = all(cur["low"] <= b["low"] for b in around)
        kinds = [k for k, ok in (("high", is_high), ("low", is_low)) if ok]
        # Aynı bar hem tepe hem dipse mum rengi hangi ucun önce görüldüğünü yaklaşık söyler
        if len(kinds) == 2 and cur["close"] >= cur["open"]:
            kinds.reverse()
        out.extend(_pivot(cur, idx, kind) for kind in kinds)
    return out


def find_pivots(candles: Sequence[Candle], deviation: float) -> List[Pivot]:
    """Sırayla tepe-dip-tepe giden zigzag; her bacak en az `deviation` oranında."""
    if len(candles) < 2 * FRACTAL_BARS + 1:
        return []
    pivots: List[Pivot] = []
    for cand in _fractals(candles):
        if not pivots:
            pivots.append(cand)
            continue
        last = pivots[-1]
        if cand["type"] == last["type"]:
            better = cand["price"] > last["price"] if cand["type"] == "high" else cand["price"] < last["price"]
            if better:
                pivots[-1] = cand
        elif cand["index"] > last["index"]:
            right_side = cand["price"] > last["price"] if cand["type"] == "high" else cand["price"] < last["price"]
            if right_side and abs(cand["price"] - last["price"]) / max(last["price"], 1e-9) >= deviation:
                pivots.append(cand)
    return pivots


def leg_is_clean(candles: Sequence[Candle], start: Pivot, end: Pivot) -> bool:
    """Bacağın iki ucu, aradaki tüm barların gerçek uçları mı (atlanmış tepe/dip yok)."""
    seg = candles[start["index"]:end["index"] + 1]
    lo, hi = min(start["price"], end["price"]), max(start["price"], end["price"])
    return all(b["low"] >= lo - 1e-9 and b["high"] <= hi + 1e-9 for b in seg)


def resolve_outcome(candles: Sequence[Candle], start: int, bullish: bool, target: float,
                    stop: float, max_bars: int) -> Tuple[str, Optional[int]]:
    """`start` barından SONRA hedef mi stop mu? Hedef fitille, stop kapanışla ölçülür.

    Aynı barda ikisi birden olursa stop sayılır. Süre dolarsa `expired`.
    """
    for idx in range(start + 1, len(candles)):
        bar = candles[idx]
        if (bar["close"] < stop) if bullish else (bar["close"] > stop):
            return STOPPED, idx
        if (bar["high"] >= target) if bullish else (bar["low"] <= target):
            return TARGET_HIT, idx
        if idx - start >= max_bars:
            return EXPIRED, idx
    return ACTIVE, None


def bar_seconds(candles: Sequence[Candle]) -> int:
    """Baskın bar aralığı (hafta sonu boşluklarından etkilenmez)."""
    diffs = sorted(b["time"] - a["time"] for a, b in zip(candles, candles[1:]) if b["time"] > a["time"])
    return int(diffs[len(diffs) // 2]) if diffs else 1

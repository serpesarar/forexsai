from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple
import logging

from services.classic_pattern_engine import detect_classics
from services.pattern_geometry import (
    ACTIVE, AWAITING_D, IN_ZONE, LIVE_STATES, STOPPED, Candle, Pivot,
    adaptive_deviation, bar_seconds, find_pivots, leg_is_clean, resolve_outcome,
)

logger = logging.getLogger(__name__)

HARMONIC_PATTERNS: Dict[str, Dict[str, Any]] = {
    "GARTLEY": {"name": "Gartley", "name_tr": "Gartley", "B": {"min": 0.55, "max": 0.68, "ideal": 0.618}, "C": {"min": 0.382, "max": 0.886, "ideal": 0.618}, "D_XA": {"min": 0.746, "max": 0.826, "ideal": 0.786}, "D_BC": {"min": 1.272, "max": 1.618, "ideal": 1.272}},
    "BUTTERFLY": {"name": "Butterfly", "name_tr": "Kelebek", "B": {"min": 0.72, "max": 0.85, "ideal": 0.786}, "C": {"min": 0.382, "max": 0.886, "ideal": 0.618}, "D_XA": {"min": 1.20, "max": 1.68, "ideal": 1.272}, "D_BC": {"min": 1.618, "max": 2.618, "ideal": 1.618}},
    "BAT": {"name": "Bat", "name_tr": "Yarasa", "B": {"min": 0.35, "max": 0.55, "ideal": 0.382}, "C": {"min": 0.382, "max": 0.886, "ideal": 0.618}, "D_XA": {"min": 0.82, "max": 0.92, "ideal": 0.886}, "D_BC": {"min": 1.618, "max": 2.618, "ideal": 2.0}},
    "CRAB": {"name": "Crab", "name_tr": "Yengeç", "B": {"min": 0.35, "max": 0.65, "ideal": 0.618}, "C": {"min": 0.382, "max": 0.886, "ideal": 0.618}, "D_XA": {"min": 1.55, "max": 1.70, "ideal": 1.618}, "D_BC": {"min": 2.618, "max": 3.618, "ideal": 2.618}},
    "DEEP_CRAB": {"name": "Deep Crab", "name_tr": "Derin Yengeç", "B": {"min": 0.82, "max": 0.92, "ideal": 0.886}, "C": {"min": 0.382, "max": 0.886, "ideal": 0.618}, "D_XA": {"min": 1.55, "max": 1.70, "ideal": 1.618}, "D_BC": {"min": 2.0, "max": 3.618, "ideal": 2.618}},
    "SHARK": {"name": "Shark", "name_tr": "Köpekbalığı", "B": {"min": 0.35, "max": 0.65, "ideal": 0.446}, "C": {"min": 1.08, "max": 1.68, "ideal": 1.13}, "D_XA": {"min": 0.82, "max": 0.92, "ideal": 0.886}, "D_BC": {"min": 1.618, "max": 2.236, "ideal": 1.618}},
    # Cypher'da C, AB'nin değil XA'nın uzantısıdır (XC/XA) ve D, XC'nin 0.786 geri çekilmesidir.
    "CYPHER": {"name": "Cypher", "name_tr": "Şifre", "B": {"min": 0.382, "max": 0.618, "ideal": 0.5}, "C": {"min": 1.272, "max": 1.414, "ideal": 1.272}, "D_XA": {"min": 0.746, "max": 0.826, "ideal": 0.786}, "D_BC": None},
}

CLASSIC_PATTERNS: Dict[str, Dict[str, str]] = {
    "DOUBLE_TOP": {"name": "Double Top", "name_tr": "Çift Tepe"},
    "DOUBLE_BOTTOM": {"name": "Double Bottom", "name_tr": "Çift Dip"},
    "ASCENDING_TRIANGLE": {"name": "Ascending Triangle", "name_tr": "Yükselen Üçgen"},
    "DESCENDING_TRIANGLE": {"name": "Descending Triangle", "name_tr": "Alçalan Üçgen"},
    "HEAD_SHOULDERS": {"name": "Head & Shoulders", "name_tr": "Omuz Baş Omuz"},
    "INV_HEAD_SHOULDERS": {"name": "Inv. Head & Shoulders", "name_tr": "Ters Omuz Baş Omuz"},
    "RISING_WEDGE": {"name": "Rising Wedge", "name_tr": "Yükselen Kama"},
    "FALLING_WEDGE": {"name": "Falling Wedge", "name_tr": "Düşen Kama"},
    "TRIPLE_TOP": {"name": "Triple Top", "name_tr": "Üçlü Tepe"},
    "TRIPLE_BOTTOM": {"name": "Triple Bottom", "name_tr": "Üçlü Dip"},
}

#: deviation=None → pivot eşiği sembolün ATR'sinden hesaplanır (sabit %1.5 altında NDX'i boğar, petrolde gürültü sayardı)
DEFAULT_OPTIONS: Dict[str, Optional[float]] = {"deviation": None, "fib_tolerance": 0.03, "min_confidence": 25.0}
ENGINE_VERSION = 2
MAX_FINISHED_PATTERNS = 12       # yanıtta tutulan sonuçlanmış formasyon sayısı


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _as_unix(value: Any, fallback: int) -> int:
    if value is None:
        return fallback
    if isinstance(value, (int, float)):
        numeric = int(value)
        return numeric // 1000 if numeric > 10_000_000_000 else numeric
    if isinstance(value, datetime):
        return int(value.timestamp())
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return fallback
        try:
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            return int(datetime.fromisoformat(text).timestamp())
        except Exception:
            return fallback
    return fallback


def _normalize_timeframe(timeframe: str) -> str:
    text = (timeframe or "4h").strip().lower()
    aliases = {"4H": "4h", "1H": "1h", "30M": "30m", "15M": "15m", "5M": "5m"}
    return aliases.get(timeframe, text)


def _normalize_candles(candles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    normalized: List[Dict[str, Any]] = []
    for idx, candle in enumerate(candles or []):
        open_price = _as_float(candle.get("open", candle.get("o")))
        high_price = _as_float(candle.get("high", candle.get("h")))
        low_price = _as_float(candle.get("low", candle.get("l")))
        close_price = _as_float(candle.get("close", candle.get("c")))
        if high_price <= 0 or low_price <= 0:
            continue
        normalized.append(
            {
                "time": _as_unix(candle.get("time", candle.get("timestamp", candle.get("date", candle.get("datetime")))), idx),
                "open": open_price,
                "high": high_price,
                "low": low_price,
                "close": close_price,
                "volume": _as_float(candle.get("volume", candle.get("v"))),
                "index": len(normalized),
            }
        )
    return normalized


def _in_range(value: float, definition: Dict[str, float], tolerance: float) -> bool:
    return value >= definition["min"] - tolerance and value <= definition["max"] + tolerance


def _range_score(value: float, definition: Dict[str, float]) -> int:
    if value < definition["min"] or value > definition["max"]:
        distance = definition["min"] - value if value < definition["min"] else value - definition["max"]
        return max(0, int(80 - distance * 300))
    span = definition["max"] - definition["min"]
    if span == 0:
        return 100
    normalized = abs(value - definition["ideal"]) / span
    return int(round(100 - normalized * 40))


def _indices_between(start_idx: int, end_idx: int) -> List[int]:
    lo = min(start_idx, end_idx)
    hi = max(start_idx, end_idx)
    return list(range(lo, hi + 1))


def _price_decimals(price: float) -> int:
    ap = abs(price)
    if ap == 0:
        return 2
    if ap < 5.0:
        return 5
    if ap < 20.0:
        return 4
    return 2


def _serialize_point(point: Dict[str, Any]) -> Dict[str, Any]:
    dec = max(4, _price_decimals(float(point["price"])))
    return {"time": point["time"], "price": round(point["price"], dec), "type": point["type"], "index": point["index"]}


def _build_pattern(pattern_type: str, definition: Dict[str, Any], timeframe: str, direction: str, confidence: int, status: str, candle_indices: List[int], points: Dict[str, Dict[str, Any]], target_price: float | None = None, stop_loss: float | None = None, fib_ratios: Dict[str, float] | None = None, projected: Dict[str, Any] | None = None, invalidation_price: float | None = None) -> Dict[str, Any]:
    signal = direction.lower()
    ref_price = next((float(p["price"]) for p in points.values() if p.get("price")), 100.0)
    dec = _price_decimals(ref_price)
    pattern: Dict[str, Any] = {
        "type": pattern_type,
        "name": definition["name"],
        "name_tr": definition.get("name_tr", definition["name"]),
        "timeframe": timeframe,
        "category": "harmonic" if pattern_type in HARMONIC_PATTERNS else "classic",
        "pattern_source": "harmonic_visualizer_4h",
        "signal": signal,
        "direction": direction,
        "confidence": int(confidence),
        "status": status,
        "candle_indices": candle_indices,
        "points": {label: _serialize_point(point) for label, point in points.items()},
    }
    if target_price is not None:
        pattern["target_price"] = round(target_price, dec)
    if stop_loss is not None:
        pattern["stop_loss"] = round(stop_loss, dec)
    if fib_ratios is not None:
        pattern["fib_ratios"] = fib_ratios
    if projected is not None:
        pattern["projected_d"] = projected
    effective_invalidation = invalidation_price if invalidation_price is not None else stop_loss
    if effective_invalidation is not None:
        pattern["invalidation_price"] = round(effective_invalidation, dec)
    return pattern


_RETRACEMENT_HARMONICS = {"GARTLEY", "BAT"}
_C_INSIDE_A_HARMONICS = {"GARTLEY", "BAT", "BUTTERFLY", "CRAB", "DEEP_CRAB"}
_MAX_PIVOT_SKIP = 4              # bacak en çok 3 pivot ileriye uzanır (aradaki uçlar bacağı aşamaz)
_TARGET_AD_RATIO = 0.618         # ilk hedef: AD bacağının 0.618 geri alımı
_STOP_X_BUFFER, _STOP_D_BUFFER = 0.05, 0.10
_BC_MISMATCH_PENALTY = 6
_FORMING_CONFIDENCE_FACTOR = 0.72
_FORMING_MAX_WAIT = 2.0          # C'den sonra en çok (A→C süresi × 2) beklenir
_RESULT_BARS_MIN = 20
_DEDUPE_BARS = 8


def _legs(pivots: List[Pivot], candles: Sequence[Candle], start: int) -> List[int]:
    """`start` pivotundan temiz bir bacakla ulaşılan karşıt pivotlar."""
    out = []
    for j in range(start + 1, min(start + _MAX_PIVOT_SKIP, len(pivots))):
        if pivots[j]["type"] != pivots[start]["type"] and leg_is_clean(candles, pivots[start], pivots[j]):
            out.append(j)
    return out


def _abc_ratios(x: float, a: float, b: float, c: float) -> Dict[str, float]:
    xa, ab, bc = abs(a - x), abs(b - a), abs(c - b)
    return {"ab": ab / xa, "bc": bc / ab, "xc": abs(c - x) / xa}


def _abc_scores(kind: str, r: Dict[str, float], bull: bool, a: float, c: float, tol: float) -> Optional[List[int]]:
    """X-A-B-C bu formasyona uyuyorsa B ve C puanları; uymuyorsa None."""
    spec = HARMONIC_PATTERNS[kind]
    c_beyond_a = c > a if bull else c < a
    if kind in _C_INSIDE_A_HARMONICS and c_beyond_a:
        return None
    c_ratio = r["xc"] if kind == "CYPHER" else r["bc"]
    if not _in_range(r["ab"], spec["B"], tol) or not _in_range(c_ratio, spec["C"], tol):
        return None
    return [_range_score(r["ab"], spec["B"]), _range_score(c_ratio, spec["C"])]


def _d_price(kind: str, ratio: float, x: float, a: float, c: float) -> float:
    """D oranının fiyat karşılığı: Cypher XC'yi, diğerleri XA'yı ölçer."""
    return c - (c - x) * ratio if kind == "CYPHER" else a - (a - x) * ratio


def _completed(kind: str, pts: Dict[str, Pivot], r: Dict[str, float], scores: List[int], tf: str, tol: float,
               min_conf: float, candles: Sequence[Candle]) -> Optional[Dict[str, Any]]:
    spec, bull = HARMONIC_PATTERNS[kind], pts["X"]["type"] == "low"
    x, a, b, c, d = (pts[k]["price"] for k in "XABCD")
    if kind in _RETRACEMENT_HARMONICS and ((d <= x) if bull else (d >= x)):
        return None
    xd = abs(c - d) / abs(c - x) if kind == "CYPHER" else abs(a - d) / abs(a - x)
    cd = abs(d - c) / abs(c - b)
    if not _in_range(xd, spec["D_XA"], tol):
        return None
    all_scores = [*scores, _range_score(xd, spec["D_XA"])]
    penalty = 0
    if spec["D_BC"]:
        if _in_range(cd, spec["D_BC"], tol):
            all_scores.append(_range_score(cd, spec["D_BC"]))
        else:
            penalty = _BC_MISMATCH_PENALTY
    confidence = max(0, int(round(sum(all_scores) / len(all_scores))) - penalty)
    if confidence < min_conf:
        return None
    sign, xa = (1.0 if bull else -1.0), abs(a - x)
    target = d + sign * abs(a - d) * _TARGET_AD_RATIO
    stop = x - sign * xa * _STOP_X_BUFFER if kind in _RETRACEMENT_HARMONICS else d - sign * xa * _STOP_D_BUFFER
    first, last = pts["X"]["index"], pts["D"]["index"]
    lifecycle, resolved = resolve_outcome(candles, last, bull, target, stop, max(_RESULT_BARS_MIN, last - first))
    pattern = _build_pattern(kind, spec, tf, "BULLISH" if bull else "BEARISH", confidence, "COMPLETED",
                             _indices_between(first, last), pts, target, stop,
                             {"ab": round(r["ab"], 3), "bc": round(r["bc"], 3), "cd": round(cd, 3), "xd": round(xd, 3)},
                             invalidation_price=stop)
    return _with_lifecycle(pattern, lifecycle, candles, last, resolved)


def _forming_state(post: Sequence[Candle], bull: bool, c: float, near: float, limit: float) -> Optional[str]:
    """C sonrası barlar: D bekleniyor mu, fiyat bölgede mi; C aşıldıysa veya bölge geçildiyse None."""
    if not post:
        return AWAITING_D
    if (max(p["high"] for p in post) > c) if bull else (min(p["low"] for p in post) < c):
        return None
    if (min(p["close"] for p in post) < limit) if bull else (max(p["close"] for p in post) > limit):
        return None
    touched = (min(p["low"] for p in post) <= near) if bull else (max(p["high"] for p in post) >= near)
    if not touched:
        return AWAITING_D
    in_zone = post[-1]["low"] <= near if bull else post[-1]["high"] >= near
    return IN_ZONE if in_zone else None


def _forming(kind: str, pts: Dict[str, Pivot], r: Dict[str, float], scores: List[int], tf: str, tol: float,
             min_conf: float, candles: Sequence[Candle]) -> Optional[Dict[str, Any]]:
    spec, bull = HARMONIC_PATTERNS[kind], pts["X"]["type"] == "low"
    x, a, c = (pts[k]["price"] for k in "XAC")
    confidence = int(round(sum(scores) / len(scores) * _FORMING_CONFIDENCE_FACTOR))
    c_idx, n = pts["C"]["index"], len(candles)
    if confidence < min_conf or (n - 1 - c_idx) > _FORMING_MAX_WAIT * (c_idx - pts["A"]["index"]):
        return None
    band = spec["D_XA"]
    near, ideal, far = (_d_price(kind, band[k], x, a, c) for k in ("min", "ideal", "max"))
    limit = _d_price(kind, band["max"] + tol, x, a, c)
    if (near >= c if bull else near <= c) or min(near, ideal, far, limit) <= 0:
        return None
    state = _forming_state(candles[c_idx + 1:], bull, c, near, limit)
    if state is None:
        return None
    # D'nin tahmini zamanı her zaman İLERİDEDİR; geçmişe düşen tahmin bir sonraki bara çekilir
    expected = max(n, c_idx + max(1, round((c_idx - pts["A"]["index"]) / 2)))
    when = candles[-1]["time"] + (expected - (n - 1)) * bar_seconds(candles)
    ghost = {"time": when, "price": ideal, "type": "low" if bull else "high", "index": expected}
    pattern = _build_pattern(kind, spec, tf, "BULLISH" if bull else "BEARISH", confidence, "FORMING",
                             _indices_between(pts["X"]["index"], c_idx), {**pts, "D": ghost},
                             fib_ratios={"ab": round(r["ab"], 3), "bc": round(r["bc"], 3), "cd": 0.0, "xd": round(band["ideal"], 3)},
                             projected={"price": round(ideal, _price_decimals(ideal)), "time": when, "index": expected},
                             invalidation_price=limit)
    dec = _price_decimals(ideal)
    pattern["prz"] = {"low": round(min(near, far), dec), "high": round(max(near, far), dec)}
    return _with_lifecycle(pattern, state, candles, None, None)


def _with_lifecycle(pattern: Dict[str, Any], lifecycle: str, candles: Sequence[Candle],
                    confirmed: Optional[int], resolved: Optional[int]) -> Dict[str, Any]:
    pattern["lifecycle"] = lifecycle
    pattern["invalidated"] = lifecycle == STOPPED
    pattern["engine_version"] = ENGINE_VERSION
    pattern["confirmed_at"] = candles[confirmed]["time"] if confirmed is not None else None
    pattern["resolved_at"] = candles[resolved]["time"] if resolved is not None else None
    return pattern


def _dedupe_harmonics(patterns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aynı X ve D'yi paylaşan adaylardan (farklı tür olsa da) oranı en iyi uyan kalır."""
    unique: List[Dict[str, Any]] = []
    for pattern in sorted(patterns, key=lambda p: -p["confidence"]):
        pts = pattern["points"]
        clash = any(
            u["direction"] == pattern["direction"] and u["status"] == pattern["status"]
            and abs(u["points"]["X"]["index"] - pts["X"]["index"]) <= _DEDUPE_BARS
            and abs(u["points"]["D"]["index"] - pts["D"]["index"]) <= _DEDUPE_BARS
            for u in unique
        )
        if not clash:
            unique.append(pattern)
    return unique


def _xabc_chains(pivots: List[Pivot], candles: Sequence[Candle]) -> List[Tuple[int, int, int, int]]:
    legs = [_legs(pivots, candles, i) for i in range(len(pivots))]
    chains = []
    for xi in range(len(pivots)):
        bull, x = pivots[xi]["type"] == "low", pivots[xi]["price"]
        for ai in legs[xi]:
            for bi in legs[ai]:
                b = pivots[bi]["price"]
                if (b <= x) if bull else (b >= x):       # B, X'i kırarsa yapı yok
                    continue
                chains.extend((xi, ai, bi, ci) for ci in legs[bi])
    return chains


def _detect_harmonic_patterns(candles: List[Candle], pivots: List[Pivot], timeframe: str, tol: float,
                              min_confidence: float) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    for xi, ai, bi, ci in _xabc_chains(pivots, candles):
        base = {"X": pivots[xi], "A": pivots[ai], "B": pivots[bi], "C": pivots[ci]}
        x, a, b, c = (base[k]["price"] for k in "XABC")
        ratios, bull = _abc_ratios(x, a, b, c), base["X"]["type"] == "low"
        d_points = _legs(pivots, candles, ci)
        for kind in HARMONIC_PATTERNS:
            scores = _abc_scores(kind, ratios, bull, a, c, tol)
            if scores is None:
                continue
            args = (ratios, scores, timeframe, tol, min_confidence, candles)
            found.extend(filter(None, (_completed(kind, {**base, "D": pivots[di]}, *args) for di in d_points)))
            if ci >= len(pivots) - 2:                    # yalnız grafiğin sağ ucundaki C'den D beklenir
                forming = _forming(kind, base, *args)
                if forming:
                    found.append(forming)
    return _dedupe_harmonics(found)


def _detect_classic_patterns(candles: List[Candle], pivots: List[Pivot], timeframe: str,
                             min_confidence: float) -> List[Dict[str, Any]]:
    """Klasik motorun çıktısını ortak formasyon sözleşmesine çevirir."""
    out = []
    for item in detect_classics(candles, pivots, min_confidence):
        shape = item["shape"]
        confirmed = item["confirmed_index"]
        pattern = _build_pattern(
            shape.kind, CLASSIC_PATTERNS[shape.kind], timeframe, "BULLISH" if shape.bullish else "BEARISH",
            item["confidence"], "COMPLETED" if confirmed is not None else "FORMING",
            _indices_between(shape.first, shape.last), shape.points, item["target"], item["stop"])
        pattern["breakout_level"] = round(item["breakout_level"], _price_decimals(item["breakout_level"]))
        out.append(_with_lifecycle(pattern, item["lifecycle"], candles, confirmed, item["resolved_index"]))
    return out


def _summarize(patterns: List[Dict[str, Any]], timeframe: str) -> Dict[str, Any]:
    bullish_count = sum(1 for pattern in patterns if pattern.get("signal") == "bullish")
    bearish_count = sum(1 for pattern in patterns if pattern.get("signal") == "bearish")
    strongest_signal = "NEUTRAL"
    recommendation = "HOLD"
    adjustment = 0.0
    if bullish_count > bearish_count and bullish_count > 0:
        strongest_signal = "BULLISH"
        recommendation = "BUY"
        adjustment = min(0.2, sum(pattern.get("confidence", 0) for pattern in patterns if pattern.get("signal") == "bullish") / 1000)
    elif bearish_count > bullish_count and bearish_count > 0:
        strongest_signal = "BEARISH"
        recommendation = "SELL"
        adjustment = min(0.2, sum(pattern.get("confidence", 0) for pattern in patterns if pattern.get("signal") == "bearish") / 1000)
    elif bullish_count > 0 and bearish_count > 0:
        strongest_signal = "MIXED"
        adjustment = -0.08
    return {
        "timeframe": timeframe,
        "patterns": patterns,
        "has_patterns": len(patterns) > 0,
        "bullish_count": bullish_count,
        "bearish_count": bearish_count,
        "neutral_count": 0,
        "strongest_signal": strongest_signal,
        "recommendation": recommendation,
        "confidence_adjustment": adjustment,
        "patterns_summary": [f"{pattern.get('name_tr', pattern.get('name'))} ({pattern.get('timeframe', timeframe)})" for pattern in patterns[:5]],
        "top_pattern": patterns[0] if patterns else None,
    }


def _order_patterns(patterns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Önce teyitli-geçerli, sonra oluşan, en sonda (en yeniden eskiye) sonuçlanmış formasyonlar."""
    live = [p for p in patterns if p["lifecycle"] in LIVE_STATES]
    done = [p for p in patterns if p["lifecycle"] not in LIVE_STATES]
    live.sort(key=lambda p: (p["lifecycle"] != ACTIVE, -p["confidence"]))
    done.sort(key=lambda p: -(p.get("resolved_at") or 0))
    return live + done[:MAX_FINISHED_PATTERNS]


def detect_chart_patterns_from_candles(candles: List[Dict[str, Any]], timeframe: str = "4h", options: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Formasyonları bul. Özet ve öneri YALNIZ `lifecycle == active` olanlardan hesaplanır:
    boynu kırılmamış, D'si gelmemiş, hedefini bulmuş ya da bozulmuş formasyon yön kanıtı değildir."""
    normalized_timeframe = _normalize_timeframe(timeframe)
    opts = {**DEFAULT_OPTIONS, **(options or {})}
    normalized = _normalize_candles(candles)
    if len(normalized) < 10:
        return {**_summarize([], normalized_timeframe), "active_count": 0}
    deviation = float(opts["deviation"]) if opts["deviation"] else adaptive_deviation(normalized)
    min_confidence = float(opts["min_confidence"])
    pivots = find_pivots(normalized, deviation)
    patterns = _order_patterns(
        _detect_harmonic_patterns(normalized, pivots, normalized_timeframe, float(opts["fib_tolerance"]), min_confidence)
        + _detect_classic_patterns(normalized, pivots, normalized_timeframe, min_confidence)
    )
    active = [p for p in patterns if p["lifecycle"] == ACTIVE]
    summary = _summarize(active, normalized_timeframe)
    summary["patterns"] = patterns
    summary["active_count"] = len(active)
    summary["engine_version"] = ENGINE_VERSION
    summary["timestamp"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return summary


def drop_running_bar(candles: List[Dict[str, Any]], now: float | None = None) -> List[Dict[str, Any]]:
    """Koşan mumu ele: kapanmamış barın `close`u anlık fiyattır, kırılım/stop teyidi sayılamaz."""
    normalized = _normalize_candles(candles)
    if len(normalized) < 2:
        return candles
    now = datetime.now(timezone.utc).timestamp() if now is None else now
    cutoff = now - bar_seconds(normalized)
    return [bar for bar in normalized if bar["time"] <= cutoff]


async def detect_chart_patterns(symbol: str, timeframe: str = "4h", limit: int = 260, options: Dict[str, Any] | None = None) -> Dict[str, Any]:
    from services.data_fetcher import fetch_ohlc_data

    normalized_timeframe = _normalize_timeframe(timeframe)
    try:
        candles = await fetch_ohlc_data(symbol, timeframe=normalized_timeframe, limit=limit)
        result = detect_chart_patterns_from_candles(drop_running_bar(candles or []), normalized_timeframe, options)
        result["symbol"] = symbol
        return result
    except Exception as exc:
        logger.warning("Shared pattern detection failed for %s %s: %s", symbol, normalized_timeframe, exc)
        result = _summarize([], normalized_timeframe)
        result["symbol"] = symbol
        result["error"] = str(exc)
        return result


async def get_pattern_adjustment(symbol: str, timeframe: str = "4h") -> Dict[str, Any]:
    result = await detect_chart_patterns(symbol, timeframe=timeframe)
    return {
        "has_patterns": result.get("has_patterns", False),
        "patterns": [p for p in result.get("patterns", []) if p.get("lifecycle") == ACTIVE],
        "bullish_count": result.get("bullish_count", 0),
        "bearish_count": result.get("bearish_count", 0),
        "neutral_count": result.get("neutral_count", 0),
        "strongest_signal": result.get("strongest_signal", "NEUTRAL"),
        "recommendation": result.get("recommendation", "HOLD"),
        "confidence_adjustment": result.get("confidence_adjustment", 0),
        "patterns_summary": result.get("patterns_summary", []),
        "timeframe": result.get("timeframe", _normalize_timeframe(timeframe)),
        "top_pattern": result.get("top_pattern"),
        "source": "harmonic_visualizer_4h",
    }

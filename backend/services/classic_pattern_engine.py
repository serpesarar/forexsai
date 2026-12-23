"""Klasik formasyonlar: çift/üçlü tepe-dip, omuz baş omuz, üçgen ve kama.

Kural: şekil tek başına formasyon değildir. Boyun çizgisi (veya kenar) KAPANIŞLA kırılınca "COMPLETED"
olur; öncesinde "FORMING / awaiting_breakout"tur. Toleransların hepsi ATR birimindedir.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from services.pattern_geometry import (
    ACTIVE, AWAITING_BREAKOUT, Candle, Pivot, atr_abs, resolve_outcome,
)

EQUAL_TOL_ATR = 1.0              # "aynı seviye" sayılan iki uç arası en büyük fark
EQUAL_TOL_HEIGHT = 0.20          # …ve formasyon yüksekliğine oranı
HEAD_PROMINENCE_ATR = 1.0        # baş, omuzları en az bu kadar aşmalı
SHOULDER_TOL_HEIGHT = 0.35       # omuz farkı / baş yüksekliği
STOP_BUFFER_ATR = 0.25           # stop, ucun bu kadar ötesinde
FLAT_SLOPE_ATR = 0.75            # kenar boyunca toplam kayma bundan azsa "yatay"
MIN_CONVERGENCE = 0.75           # son genişlik / ilk genişlik üst sınırı
LINE_FIT_TOL_ATR = 0.6           # pivotların kenar çizgisinden en büyük sapması
WEDGE_PIVOTS = 5
MIN_WAIT_BARS = 10               # kırılım için en az bekleme
RESULT_BARS_MULT = 2             # kırılımdan sonra geçerlilik = formasyon boyu × 2
CONF_BASE, CONF_SPAN = 50, 45

Line = Tuple[float, float]       # (eğim, sabit): fiyat = eğim*bar + sabit


@dataclass
class Shape:
    """Teyit öncesi şekil. `trigger` kırılacak kenar, `extreme` şekli bozan uç."""
    kind: str
    bullish: bool
    points: Dict[str, Pivot]
    trigger: Line
    extreme: float
    height: float
    quality: float
    origin_target: Optional[float] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def first(self) -> int:
        return min(p["index"] for p in self.points.values())

    @property
    def last(self) -> int:
        return max(p["index"] for p in self.points.values())


def _at(line: Line, idx: float) -> float:
    return line[0] * idx + line[1]


def _through(a: Pivot, b: Pivot) -> Line:
    slope = (b["price"] - a["price"]) / max(1, b["index"] - a["index"])
    return slope, a["price"] - slope * a["index"]


def _fit(points: Sequence[Pivot]) -> Line:
    n = len(points)
    mx = sum(p["index"] for p in points) / n
    my = sum(p["price"] for p in points) / n
    den = sum((p["index"] - mx) ** 2 for p in points) or 1e-9
    slope = sum((p["index"] - mx) * (p["price"] - my) for p in points) / den
    return slope, my - slope * mx


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _had_prior_move(pivots: Sequence[Pivot], first: int, neck: float, bullish: bool) -> bool:
    """Dönüş formasyonu, döndüreceği bir hareketin ucunda oluşur: önceki pivot boynun ötesinde olmalı."""
    if first == 0:
        return False
    before = pivots[first - 1]["price"]
    return before > neck if bullish else before < neck


def _equal_extremes(pivots: List[Pivot], i: int, count: int, atr: float) -> Optional[Shape]:
    """Çift (count=2) veya üçlü (count=3) tepe/dip."""
    seq = pivots[i:i + 2 * count - 1]
    if len(seq) < 2 * count - 1:
        return None
    tops, valleys = seq[0::2], seq[1::2]
    bullish = tops[0]["type"] == "low"
    prices = [p["price"] for p in tops]
    neck = max(v["price"] for v in valleys) if bullish else min(v["price"] for v in valleys)
    extreme = min(prices) if bullish else max(prices)
    height = abs(extreme - neck)
    spread = max(prices) - min(prices)
    tol = min(EQUAL_TOL_ATR * atr, EQUAL_TOL_HEIGHT * height)
    if height <= 0 or spread > tol or not _had_prior_move(pivots, i, neck, bullish):
        return None
    names = {(2, False): "DOUBLE_TOP", (2, True): "DOUBLE_BOTTOM", (3, False): "TRIPLE_TOP", (3, True): "TRIPLE_BOTTOM"}
    return Shape(names[(count, bullish)], bullish, dict(zip("ABC", tops)), (0.0, neck), extreme, height,
                 _clamp01(1 - spread / tol))


def _head_shoulders(pivots: List[Pivot], i: int, atr: float) -> Optional[Shape]:
    seq = pivots[i:i + 5]
    if len(seq) < 5:
        return None
    left, n1, head, n2, right = seq
    bullish = head["type"] == "low"
    sign = -1.0 if bullish else 1.0
    prominence = min(sign * (head["price"] - left["price"]), sign * (head["price"] - right["price"]))
    neck = _through(n1, n2)
    height = sign * (head["price"] - _at(neck, head["index"]))
    shoulder_gap = abs(left["price"] - right["price"])
    if prominence < HEAD_PROMINENCE_ATR * atr or height <= 0 or shoulder_gap > SHOULDER_TOL_HEIGHT * height:
        return None
    if sign * (right["price"] - _at(neck, right["index"])) <= 0 or sign * (left["price"] - _at(neck, left["index"])) <= 0:
        return None
    level = max(n1["price"], n2["price"]) if bullish else min(n1["price"], n2["price"])
    if not _had_prior_move(pivots, i, level, bullish):
        return None
    kind = "INV_HEAD_SHOULDERS" if bullish else "HEAD_SHOULDERS"
    # Stop sağ omzun ötesidir: sağ omuz aşılırsa yapı bozulmuştur, başı beklemek gerekmez
    return Shape(kind, bullish, {"A": left, "B": head, "C": right}, neck, right["price"], height,
                 _clamp01(1 - shoulder_gap / (SHOULDER_TOL_HEIGHT * height)))


def _converging(pivots: List[Pivot], i: int, atr: float) -> Optional[Shape]:
    """Yükselen/alçalan üçgen ve kama: daralan iki kenar."""
    seq = pivots[i:i + WEDGE_PIVOTS]
    if len(seq) < WEDGE_PIVOTS:
        return None
    highs, lows = [p for p in seq if p["type"] == "high"], [p for p in seq if p["type"] == "low"]
    top, bottom = _fit(highs), _fit(lows)
    start, end = seq[0]["index"], seq[-1]["index"]
    fit_err = max([abs(p["price"] - _at(top, p["index"])) for p in highs] + [abs(p["price"] - _at(bottom, p["index"])) for p in lows])
    w0, w1 = _at(top, start) - _at(bottom, start), _at(top, end) - _at(bottom, end)
    if fit_err > LINE_FIT_TOL_ATR * atr or w0 <= 0 or w1 <= 0 or w1 / w0 > MIN_CONVERGENCE:
        return None
    span, flat = end - start, FLAT_SLOPE_ATR * atr
    top_move, bottom_move = top[0] * span, bottom[0] * span
    kind = _converging_kind(top_move, bottom_move, flat)
    if kind is None:
        return None
    bullish = kind in ("ASCENDING_TRIANGLE", "FALLING_WEDGE")
    extreme = lows[-1]["price"] if bullish else highs[-1]["price"]
    origin = (highs[0]["price"] if bullish else lows[0]["price"]) if "WEDGE" in kind else None
    points = {"A": highs[0], "B": highs[-1], "C": lows[0], "D": lows[-1]}
    return Shape(kind, bullish, points, top if bullish else bottom, extreme, w0,
                 _clamp01(1 - fit_err / (LINE_FIT_TOL_ATR * atr)), origin, {"apex_ratio": round(w1 / w0, 2)})


def _converging_kind(top_move: float, bottom_move: float, flat: float) -> Optional[str]:
    if abs(top_move) <= flat and bottom_move > flat:
        return "ASCENDING_TRIANGLE"
    if abs(bottom_move) <= flat and top_move < -flat:
        return "DESCENDING_TRIANGLE"
    if top_move > flat and bottom_move > flat:
        return "RISING_WEDGE"
    if top_move < -flat and bottom_move < -flat:
        return "FALLING_WEDGE"
    return None


def _find_breakout(candles: Sequence[Candle], shape: Shape) -> Tuple[str, Optional[int]]:
    """Son pivottan sonra kenar mı kırıldı, uç mu aşıldı? → ('confirmed'|'failed'|'waiting'|'stale', bar)."""
    limit = shape.last + max(MIN_WAIT_BARS, shape.last - shape.first)
    for idx in range(shape.last + 1, len(candles)):
        close, edge = candles[idx]["close"], _at(shape.trigger, idx)
        if (close < shape.extreme) if shape.bullish else (close > shape.extreme):
            return "failed", idx
        if (close > edge) if shape.bullish else (close < edge):
            return "confirmed", idx
        if idx > limit:
            return "stale", idx
    return "waiting", None


def _finalize(candles: Sequence[Candle], shape: Shape, atr: float) -> Optional[Dict[str, Any]]:
    """Şekli sözleşme alanlarına çevir; geçerliliği hiç başlamamış (bozulan/bayatlayan) şekil dönmez."""
    state, idx = _find_breakout(candles, shape)
    if state in ("failed", "stale"):
        return None
    sign = 1.0 if shape.bullish else -1.0
    at_bar = idx if idx is not None else len(candles) - 1
    level = _at(shape.trigger, at_bar)
    stop = shape.extreme - sign * STOP_BUFFER_ATR * atr
    target = shape.origin_target if shape.origin_target is not None else level + sign * shape.height
    entry = candles[at_bar]["close"] if idx is not None else level
    if sign * (target - entry) <= 0 or sign * (level - stop) <= 0:
        return None
    lifecycle, resolved = AWAITING_BREAKOUT, None
    if idx is not None:
        max_bars = max(MIN_WAIT_BARS, RESULT_BARS_MULT * (shape.last - shape.first))
        lifecycle, resolved = resolve_outcome(candles, idx, shape.bullish, target, stop, max_bars)
    return {"shape": shape, "lifecycle": lifecycle, "confirmed_index": idx, "resolved_index": resolved,
            "breakout_level": level, "target": target, "stop": stop,
            "confidence": int(round(CONF_BASE + CONF_SPAN * shape.quality))}


def _drop_overlaps(found: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aynı yönde, aynı bölgede tek formasyon: önce daha çok pivotlu, sonra daha düzgün olan kalır."""
    kept: List[Dict[str, Any]] = []
    for item in sorted(found, key=lambda f: (-len(f["shape"].points), -f["confidence"])):
        shape = item["shape"]
        clash = any(
            k["shape"].bullish == shape.bullish
            and min(k["shape"].last, shape.last) - max(k["shape"].first, shape.first) > 0
            for k in kept
        )
        if not clash:
            kept.append(item)
    return kept


def detect_classics(candles: Sequence[Candle], pivots: List[Pivot], min_confidence: float) -> List[Dict[str, Any]]:
    """Tüm klasik formasyonlar (yaşam döngüsüyle)."""
    builders: List[Callable[[int, float], Optional[Shape]]] = [
        lambda i, atr: _equal_extremes(pivots, i, 3, atr),
        lambda i, atr: _equal_extremes(pivots, i, 2, atr),
        lambda i, atr: _head_shoulders(pivots, i, atr),
        lambda i, atr: _converging(pivots, i, atr),
    ]
    found: List[Dict[str, Any]] = []
    for i in range(len(pivots)):
        for build in builders:
            atr = atr_abs(candles, end=pivots[i]["index"] if pivots[i]["index"] > 20 else None)
            shape = build(i, atr)
            item = _finalize(candles, shape, atr) if shape else None
            if item and item["confidence"] >= min_confidence:
                found.append(item)
    live = [f for f in found if f["lifecycle"] in (ACTIVE, AWAITING_BREAKOUT)]
    done = [f for f in found if f["lifecycle"] not in (ACTIVE, AWAITING_BREAKOUT)]
    return _drop_overlaps(live) + _drop_overlaps(done)

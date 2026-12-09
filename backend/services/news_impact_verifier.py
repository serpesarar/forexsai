"""News Impact Verifier & Confluence Engine for Aether Chart Studio.

Ports and unifies the 5-minute verification protocol from
`news_impact_engine.py` + `historical_news_matcher.py` into the FastAPI backend:
  - Symbol-aware 5-minute displacement thresholds (XAU 0.15%, NDX/DAX 0.25%, USOIL 0.40%).
  - Fundamental macro keywords (CPI, NFP, FOMC, Powell, Lagarde, OPEC, etc.) are always PERMANENT.
  - Real-time SSE broadcast queue for pending -> confirmed/permanent transitions.
  - Candle-to-news matching across canonical symbol families.
  - Multi-layer Confluence Heatmap detector (SMC OB + S/R + Fibonacci + Market Profile).

Read-only / informational: never opens orders and never writes to prediction_logs.
"""

from __future__ import annotations

import asyncio
import logging
import math
from collections import deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Deque, Dict, List, Optional, Tuple

from services.news_candle_matcher import get_matching_impact, normalize_symbol, symbols_match

logger = logging.getLogger(__name__)

# Fundamental (always-permanent) keyword list
FUNDAMENTAL_KEYWORDS: Tuple[str, ...] = (
    "cpi", "nfp", "gdp", "pce", "pmi", "fomc", "fed ",
    "interest rate", "rate decision", "rate cut", "rate hike",
    "payrolls", "non-farm", "employment", "jobless claims",
    "retail sales", "consumer price", "producer price",
    "ecb", "boj", "rba", "boc", "snb", "rbnz",
    "powell", "lagarde", "ueda", "bailey",
    "opec", "opec+", "oil output", "production cut",
    "earnings", "eps", "revenue beat", "revenue miss",
    "industrial production", "unemployment", "eia ", "crude inventories",
)

# Symbol-aware 5-minute verification thresholds (% price displacement)
SYMBOL_THRESHOLD_PCT: Dict[str, float] = {
    "XAUUSD": 0.15,
    "NDX.INDX": 0.25,
    "GDAXI.INDX": 0.25,
    "USOIL.FOREX": 0.40,
    "VIX": 1.50,
    "DXY": 0.10,
}
DEFAULT_THRESHOLD_PCT: float = 0.20
VERIFICATION_DELAY_S: int = 300  # 5 minutes

CANONICAL_TO_PANEL_SYMBOL: Dict[str, str] = {
    "NDX": "NDX.INDX",
    "DAX": "GDAXI.INDX",
    "XAUUSD": "XAUUSD",
    "USOIL": "USOIL.FOREX",
    "VIX": "VIX",
    "DXY": "DXY",
}


def canonical_panel_symbol(symbol: str) -> str:
    """Resolve any symbol alias to the canonical panel symbol."""
    norm = normalize_symbol(symbol)
    return CANONICAL_TO_PANEL_SYMBOL.get(norm, symbol)


def get_symbol_threshold_pct(symbol: str, candles: Optional[List[Dict[str, Any]]] = None) -> float:
    """Return the 5-minute verification % threshold for a symbol (auto-calibrated for new symbols)."""
    panel_sym = canonical_panel_symbol(symbol)
    if panel_sym in SYMBOL_THRESHOLD_PCT:
        return SYMBOL_THRESHOLD_PCT[panel_sym]
    try:
        from services.aether_symbol_registry import resolve_symbol_profile
        return resolve_symbol_profile(symbol, candles).threshold_pct
    except Exception:
        return DEFAULT_THRESHOLD_PCT


def is_fundamental_headline(text: str) -> bool:
    """Check whether a headline belongs to always-permanent macro/fundamental news."""
    if not text:
        return False
    lowered = f" {text.lower()} "
    return any(kw in lowered for kw in FUNDAMENTAL_KEYWORDS)


def _parse_ts_ms(value: Any) -> Optional[int]:
    """Parse unix seconds, unix ms, or ISO timestamp into unix milliseconds."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        if not math.isfinite(num) or num <= 0:
            return None
        return int(num if num > 1e12 else num * 1000)
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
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
            return None
    return None


def timeframe_to_ms(timeframe: str) -> int:
    """Convert timeframe string (5m, 15m, 30m, 1h, 4h, 1d) to milliseconds."""
    tf = (timeframe or "1h").strip().lower()
    mapping = {
        "1m": 60_000,
        "5m": 5 * 60_000,
        "15m": 15 * 60_000,
        "30m": 30 * 60_000,
        "1h": 60 * 60_000,
        "4h": 4 * 60 * 60_000,
        "1d": 24 * 60 * 60_000,
    }
    return mapping.get(tf, 60 * 60_000)


@dataclass
class VerifiedImpactMarker:
    id: str
    symbol: str
    headline_en: str
    headline_tr: str
    source: str
    timestamp_ms: int
    status: str  # permanent | confirmed | pending | dismissed | info
    direction: str  # up | down | neutral
    move_pct: float
    threshold_pct: float
    score: int
    reasoning_tr: str
    reasoning_en: str
    entry_price: Optional[float] = None
    verified_price: Optional[float] = None
    symbols: List[str] = field(default_factory=list)
    latency_s: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class NewsImpactVerifier:
    """In-memory 5-minute news impact verification engine with SSE broadcasting."""

    def __init__(self, max_markers: int = 250) -> None:
        self._markers: Deque[VerifiedImpactMarker] = deque(maxlen=max_markers)
        self._subscribers: List[asyncio.Queue[Dict[str, Any]]] = []
        self._tasks: set[asyncio.Task[Any]] = set()

    def _get_live_price(self, symbol: str) -> Optional[float]:
        """Read latest cached price from DataHub (non-blocking, fail-open)."""
        # 2026-12-09 audit: data_hub has no get_hub() → ImportError, entry_price was always None
        # and every real event was dismissed. Use module-level get_price + candle_cache fallback.
        panel_sym = canonical_panel_symbol(symbol)
        try:
            from services import data_hub
            price = data_hub.get_price(panel_sym)
            if price and float(price) > 0:
                return float(price)
        except Exception as exc:
            logger.debug("DataHub price lookup skipped for %s: %s", symbol, exc)
        try:
            from database.supabase_client import get_supabase_client, is_db_available
            if is_db_available():
                client = get_supabase_client()
                res = (
                    client.table("candle_cache").select("close")
                    .eq("symbol", panel_sym).eq("timeframe", "1m")
                    .order("candle_time", desc=True).limit(1).execute()
                )
                rows = (res.get("data") if isinstance(res, dict) else getattr(res, "data", None)) or []
                if rows and float(rows[0].get("close") or 0) > 0:
                    return float(rows[0]["close"])
        except Exception as exc:
            logger.debug("candle_cache price fallback skipped for %s: %s", symbol, exc)
        return None

    async def broadcast(self, event_type: str, payload: Dict[str, Any]) -> None:
        """Broadcast marker lifecycle event to all active SSE subscribers."""
        message = {"event": event_type, "data": payload}
        stale: List[asyncio.Queue[Dict[str, Any]]] = []
        for q in self._subscribers:
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                stale.append(q)
        for q in stale:
            if q in self._subscribers:
                self._subscribers.remove(q)

    async def subscribe(self) -> AsyncIterator[Dict[str, Any]]:
        """Yield live verification events for SSE clients."""
        q: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=64)
        self._subscribers.append(q)
        try:
            while True:
                item = await q.get()
                yield item
        finally:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def get_recent_markers(self, symbol: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Return recent verified/pending markers, optionally filtered by symbol."""
        out: List[Dict[str, Any]] = []
        for m in reversed(self._markers):
            if m.status == "dismissed":
                continue
            if symbol and not symbols_match(symbol, m.symbol) and not any(
                symbols_match(symbol, s) for s in m.symbols
            ):
                continue
            out.append(m.to_dict())
            if len(out) >= limit:
                break
        return out

    async def register_event(
        self,
        *,
        event_id: str,
        symbol: str,
        headline_en: str,
        headline_tr: Optional[str] = None,
        source: str = "Newsfeed",
        score: int = 80,
        direction: str = "neutral",
        verify_delay_s: int = VERIFICATION_DELAY_S,
        simulated_move_pct: Optional[float] = None,
    ) -> VerifiedImpactMarker:
        """Register an incoming news event and schedule 5-minute price verification."""
        panel_sym = canonical_panel_symbol(symbol)
        threshold = get_symbol_threshold_pct(panel_sym)
        fundamental = is_fundamental_headline(headline_en) or is_fundamental_headline(headline_tr or "")
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        entry_price = await asyncio.to_thread(self._get_live_price, panel_sym)

        initial_status = "permanent" if fundamental else "pending"
        marker = VerifiedImpactMarker(
            id=event_id,
            symbol=panel_sym,
            headline_en=headline_en,
            headline_tr=headline_tr or headline_en,
            source=source,
            timestamp_ms=now_ms,
            status=initial_status,
            direction=direction,
            move_pct=0.0,
            threshold_pct=threshold,
            score=score,
            reasoning_tr=(
                f"Makro başlık tespit edildi ({panel_sym} eşiği %{threshold:.2f}) — takvim bağlamı olarak işaretlendi, fiyat teyidi bekleniyor."
                if fundamental
                else f"5 dakikalık etki doğrulama başlatıldı ({panel_sym} eşiği %{threshold:.2f})."
            ),
            reasoning_en=(
                f"Macro headline detected ({panel_sym} threshold {threshold:.2f}%) — pinned as calendar context, price check pending."
                if fundamental
                else f"5-minute impact verification started ({panel_sym} threshold {threshold:.2f}%)."
            ),
            entry_price=entry_price,
            symbols=[panel_sym],
            latency_s=0.6,
        )
        self._markers.append(marker)
        await self.broadcast("marker_created", marker.to_dict())

        task = asyncio.create_task(
            self._verify_after_delay(marker, delay_s=max(1, verify_delay_s), simulated_move_pct=simulated_move_pct)
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return marker

    async def _verify_after_delay(
        self,
        marker: VerifiedImpactMarker,
        delay_s: int,
        simulated_move_pct: Optional[float] = None,
    ) -> None:
        """Wait `delay_s` seconds, measure actual price displacement, and finalize status."""
        try:
            await asyncio.sleep(delay_s)
            if simulated_move_pct is not None:
                move_pct = round(float(simulated_move_pct), 3)
                verified_price = (
                    round(marker.entry_price * (1.0 + move_pct / 100.0), 4)
                    if marker.entry_price
                    else None
                )
            else:
                verified_price = await asyncio.to_thread(self._get_live_price, marker.symbol)
                if marker.entry_price and verified_price and marker.entry_price > 0:
                    move_pct = round(((verified_price - marker.entry_price) / marker.entry_price) * 100.0, 3)
                else:
                    move_pct = 0.0

            marker.verified_price = verified_price
            marker.move_pct = move_pct
            if move_pct > 0.01:
                marker.direction = "up"
            elif move_pct < -0.01:
                marker.direction = "down"

            passed = abs(move_pct) >= marker.threshold_pct
            if marker.status == "permanent":
                # Macro headlines stay pinned as calendar context, but only a real move is "verified".
                verdict_tr = "fiyatla teyit edildi" if passed else "fiyat teyidi YOK (eşik altı) — yalnız takvim bağlamı"
                verdict_en = "price-confirmed" if passed else "NOT price-confirmed (below threshold) — calendar context only"
                marker.reasoning_tr = (
                    f"Makro başlık: {move_pct:+.2f}% hareket ({marker.symbol} eşiği %{marker.threshold_pct:.2f}) — {verdict_tr}."
                )
                marker.reasoning_en = (
                    f"Macro headline: {move_pct:+.2f}% move ({marker.symbol} threshold {marker.threshold_pct:.2f}%) — {verdict_en}."
                )
            elif passed:
                marker.status = "confirmed"
                marker.score = min(99, max(marker.score, 88))
                marker.reasoning_tr = (
                    f"5dk doğrulama BAŞARILI: {move_pct:+.2f}% mum tepkisi "
                    f"%{marker.threshold_pct:.2f} eşiğini aştı — muma kalıcı kilitlendi."
                )
                marker.reasoning_en = (
                    f"5m verification PASSED: {move_pct:+.2f}% candle move exceeded "
                    f"{marker.threshold_pct:.2f}% threshold — permanently locked to candle."
                )
            else:
                marker.status = "dismissed"
                marker.reasoning_tr = (
                    f"5dk hareket (%{abs(move_pct):.2f}) eşik altında (<%{marker.threshold_pct:.2f}) — elendi."
                )
                marker.reasoning_en = (
                    f"5m move ({abs(move_pct):.2f}%) below threshold (<{marker.threshold_pct:.2f}%) — dismissed."
                )

            await self.broadcast("marker_verified", marker.to_dict())
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("News verification task failed for %s: %s", marker.id, exc)


def match_news_to_candles(
    symbol: str,
    candles: List[Dict[str, Any]],
    news_items: List[Dict[str, Any]],
    timeframe: str = "1h",
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Match news stories to visible candles and classify verification status.

    Returns:
        (matched_markers_for_symbol, enriched_all_news_list)
    """
    panel_sym = canonical_panel_symbol(symbol)
    tf_ms = timeframe_to_ms(timeframe)
    # The threshold is calibrated for a 5-minute move. A 1h/1d candle's body is naturally larger,
    # so applying the 5m number there marked almost every headline "confirmed" (2026-12-09 audit).
    # Scale by sqrt(time) like volatility; never below the 5m threshold.
    threshold = get_symbol_threshold_pct(panel_sym) * max(1.0, math.sqrt(tf_ms / 300_000.0))
    max_snap_ms = max(tf_ms * 1.5, 30 * 60_000)

    # Pre-index candle timestamps
    candle_times: List[Tuple[int, int, Dict[str, Any]]] = []
    for idx, c in enumerate(candles):
        ts_ms = _parse_ts_ms(c.get("timestamp") or c.get("time") or c.get("candle_time"))
        if ts_ms is not None:
            candle_times.append((idx, ts_ms, c))

    matched_markers: List[Dict[str, Any]] = []
    all_news_out: List[Dict[str, Any]] = []

    for raw in news_items:
        nid = str(raw.get("id") or raw.get("story_id") or f"news_{len(all_news_out)}")
        headline_en = str(raw.get("headline") or raw.get("title") or raw.get("headline_en") or "").strip()
        headline_tr = str(raw.get("headline_tr") or headline_en).strip()
        if not headline_en and not headline_tr:
            continue

        ts_ms = _parse_ts_ms(
            raw.get("timestamp_ms")
            or raw.get("published_at")
            or raw.get("first_seen_at")
            or raw.get("timestamp")
            or raw.get("created_at")
        )
        source = str(raw.get("source") or raw.get("first_source") or raw.get("publisher") or "Newsfeed")
        latency_s = raw.get("latency_s")
        impacts = raw.get("impacts") or []
        raw_symbols = raw.get("symbols") or []

        # Determine affected canonical symbols
        affected: List[str] = []
        for s in raw_symbols:
            ps = canonical_panel_symbol(str(s))
            if ps in SYMBOL_THRESHOLD_PCT and ps not in affected:
                affected.append(ps)
        for imp in impacts:
            imp_sym = imp.get("symbol")
            if imp_sym:
                ps = canonical_panel_symbol(str(imp_sym))
                if ps in SYMBOL_THRESHOLD_PCT and ps not in affected:
                    affected.append(ps)

        matched_impact = get_matching_impact(impacts, panel_sym, include_global=True)
        affects_current = (
            panel_sym in affected
            or matched_impact is not None
            or any(symbols_match(panel_sym, s) for s in raw_symbols)
        )
        if affects_current and panel_sym not in affected:
            affected.insert(0, panel_sym)

        fundamental = is_fundamental_headline(headline_en) or is_fundamental_headline(headline_tr)
        base_score = int(
            raw.get("score")
            or raw.get("relevance")
            or (matched_impact.get("score") if matched_impact else 0)
            or raw.get("ai_confidence")
            or (82 if fundamental else 65)
        )

        # Snap to nearest candle when affecting current chart
        candle_idx: Optional[int] = None
        candle_move_pct: float = float(raw.get("move_pct") or 0.0)
        direction: str = str(
            raw.get("direction")
            or (matched_impact.get("direction") if matched_impact else "neutral")
            or "neutral"
        ).lower()
        if direction in {"bullish", "buy", "positive"}:
            direction = "up"
        elif direction in {"bearish", "sell", "negative"}:
            direction = "down"

        if affects_current and ts_ms is not None and candle_times:
            best_idx = None
            best_dist = float("inf")
            best_candle = None
            for idx, cts, c in candle_times:
                # Prefer candle that contains timestamp or nearest within max_snap_ms
                dist = 0 if (cts <= ts_ms < cts + tf_ms) else abs(ts_ms - cts)
                if dist < best_dist:
                    best_dist = dist
                    best_idx = idx
                    best_candle = c
            if best_idx is not None and best_candle is not None and best_dist <= max_snap_ms:
                candle_idx = best_idx
                o = float(best_candle.get("open", 0) or 0)
                cl = float(best_candle.get("close", 0) or 0)
                if o > 0 and candle_move_pct == 0.0:
                    candle_move_pct = round(((cl - o) / o) * 100.0, 3)
                if candle_move_pct > 0.01:
                    direction = "up"
                elif candle_move_pct < -0.01:
                    direction = "down"

        # Status classification following news_impact_engine.py
        explicit_status = raw.get("status")
        if explicit_status in {"permanent", "confirmed", "pending"}:
            status = explicit_status
        elif fundamental:
            status = "permanent"
        elif candle_idx is not None and abs(candle_move_pct) >= threshold:
            status = "confirmed"
        else:
            status = "info"

        reasoning_tr = str(
            raw.get("reasoning_tr")
            or (matched_impact.get("reasoning_tr") if matched_impact else "")
            or (
                f"{panel_sym} mum hareketi {candle_move_pct:+.2f}% ile %{threshold:.2f} eşiğine göre değerlendirildi."
                if candle_idx is not None
                else "Çok kaynaklı canlı haber akışı üzerinden sınıflandırıldı."
            )
        )
        reasoning_en = str(
            raw.get("reasoning_en")
            or (matched_impact.get("reasoning") if matched_impact else "")
            or (
                f"{panel_sym} candle move {candle_move_pct:+.2f}% evaluated against {threshold:.2f}% verification threshold."
                if candle_idx is not None
                else "Classified via multi-source live newsfeed engine."
            )
        )

        enriched = {
            "id": nid,
            "headline_tr": headline_tr,
            "headline_en": headline_en,
            "source": source,
            "latency_s": latency_s,
            "timestamp_ms": ts_ms,
            "symbols": affected or [panel_sym] if affects_current else affected,
            "affects_current": affects_current,
            "candle_index": candle_idx,
            "status": status,
            "direction": direction,
            "move_pct": round(candle_move_pct, 3),
            "threshold_pct": threshold,
            "score": min(100, max(0, base_score)),
            "reasoning_tr": reasoning_tr,
            "reasoning_en": reasoning_en,
        }
        all_news_out.append(enriched)
        if affects_current and candle_idx is not None:
            matched_markers.append(enriched)

    return matched_markers, all_news_out


def compute_confluence_zones(
    *,
    current_price: float,
    atr: float,
    order_blocks: List[Dict[str, Any]],
    sr_levels: List[Dict[str, Any]],
    fibo_levels: List[Dict[str, Any]],
    profile: Optional[Dict[str, Any]] = None,
    gex: Optional[Dict[str, Any]] = None,
    harmonic: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Detect tight price zones where 2+ independent technical layers overlap within ~0.65*ATR.

    Uses bounded centroid/span clustering (avoiding single-linkage chaining drift) and
    includes optional Harmonic PRZ (point D) confluence.
    """
    if not current_price or current_price <= 0:
        return []
    tol = max(atr * 0.65, current_price * 0.0015)

    points: List[Tuple[float, str, str]] = []  # (price, layer_tag, bias)
    for ob in order_blocks:
        if ob.get("mitigated"):
            continue
        top = float(ob.get("top") or ob.get("high") or 0)
        bot = float(ob.get("bottom") or ob.get("low") or 0)
        if top > 0 and bot > 0:
            mid = (top + bot) / 2.0
            bias = "bull" if str(ob.get("type", "")).lower().startswith("bull") else "bear"
            points.append((mid, "SMC OB", bias))

    for sr in sr_levels:
        p = float(sr.get("price") or 0)
        if p > 0:
            t = str(sr.get("type", "")).lower()
            bias = "bull" if t == "support" else "bear" if t == "resistance" else "neutral"
            points.append((p, "S/R", bias))

    for fib in fibo_levels:
        p = float(fib.get("price") or 0)
        ratio = str(fib.get("ratio") or "")
        if p > 0 and ratio in {"0.5", "0.618", "0.786", "1.272", "1.618"}:
            points.append((p, f"Fib {ratio}", "neutral"))

    if profile:
        for k, tag in (("poc", "POC"), ("vah", "VAH"), ("val", "VAL")):
            v = profile.get(k)
            if v and float(v) > 0:
                points.append((float(v), tag, "neutral"))

    if gex:
        for k, tag, b in (("call_wall", "GEX Call", "bear"), ("put_wall", "GEX Put", "bull"), ("gamma_flip", "Gamma Flip", "neutral")):
            v = gex.get(k)
            if v and float(v) > 0:
                points.append((float(v), tag, b))

    if harmonic and not harmonic.get("invalidated"):
        pts_list = harmonic.get("points") or []
        d_pt = pts_list[-1] if isinstance(pts_list, list) and len(pts_list) >= 5 else None
        d_price = float(d_pt.get("p") or d_pt.get("price") or 0) if isinstance(d_pt, dict) else 0.0
        if d_price > 0:
            h_bias = "bull" if str(harmonic.get("dir", "")).lower().startswith("bull") else "bear"
            points.append((d_price, "Harmonic PRZ", h_bias))

    if not points:
        return []

    points.sort(key=lambda item: item[0])
    # Bounded-span centroid clustering: prevents single-linkage chaining drift
    clusters: List[List[Tuple[float, str, str]]] = []
    for pt in points:
        if not clusters:
            clusters.append([pt])
            continue
        cur = clusters[-1]
        cl_min = cur[0][0]
        cl_mean = sum(x[0] for x in cur) / len(cur)
        if (pt[0] - cl_min) <= tol * 1.35 and (pt[0] - cl_mean) <= tol:
            cur.append(pt)
        else:
            clusters.append([pt])

    zones: List[Dict[str, Any]] = []
    for cl in clusters:
        unique_layers = list(dict.fromkeys(x[1] for x in cl))
        if len(unique_layers) < 2:
            continue
        prices = [x[0] for x in cl]
        center = sum(prices) / len(prices)
        bull_votes = sum(1 for x in cl if x[2] == "bull")
        bear_votes = sum(1 for x in cl if x[2] == "bear")
        bias = "bull" if bull_votes > bear_votes else "bear" if bear_votes > bull_votes else "neutral"
        strength = min(100, 45 + len(unique_layers) * 16)
        zones.append({
            "price_center": round(center, 4),
            "price_low": round(min(prices) - tol * 0.35, 4),
            "price_high": round(max(prices) + tol * 0.35, 4),
            "layers": unique_layers,
            "layer_count": len(unique_layers),
            "strength": strength,
            "bias": bias,
        })

    zones.sort(key=lambda z: (z["layer_count"], z["strength"]), reverse=True)
    return zones[:6]


_verifier_singleton: Optional[NewsImpactVerifier] = None


def get_news_impact_verifier() -> NewsImpactVerifier:
    """Return global NewsImpactVerifier singleton."""
    global _verifier_singleton
    if _verifier_singleton is None:
        _verifier_singleton = NewsImpactVerifier()
    return _verifier_singleton

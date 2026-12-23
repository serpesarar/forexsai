"""Haber–mum eşleştirme servisi: son haberleri önem + ölçülmüş tepkiyle birleştirir (salt okuma, yapay zekâsız).

Aynı açıklamanın kopyaları (aynı tür, 10 dk içinde) tek olaya toplanır; hangi muma düştüğünü grafik, elindeki gerçek
mumlardan belirler. Kaynaklar: `news_stories` ve `candle_cache` 1 dk barları (yazarı kutu kaydedicisi).
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

from database.supabase_client import get_supabase_client
from services.candle_cache_store import load_history
from services.newsfeed.catalog import SOURCES
from services.newsfeed.classifier import ALL_SYMBOLS
from services.newsfeed.importance import LEVEL_RANK, assess
from services.newsfeed.reaction import MinuteSeries, measure

logger = logging.getLogger(__name__)

MAX_HOURS = 14 * 24
HISTORY_BARS = 45_000        # 14 gün + 28 günlük taban
TAIL_BARS = 400              # kaydedici son 320 barı yeniden yazar
SERIES_TTL_S = 45.0
STORY_TTL_S = 30.0
STORY_REFRESH_S = 2 * 3600   # n_sources sonradan artar
MAX_PUBLISH_LAG_S = 1800     # yayın saati bundan eskiyse haber bize geç gelmiştir; hangi mumu etkilediği bilinemez
CLUSTER_S = 600
OVERLAP_S = 900
MAX_EVENTS = 400
PAGE = 1000
NOISY_SOURCE = "google_news_macro"
_COLUMNS = "id,headline,url,first_seen_at,published_at,first_source,tier,event_type,symbols,urgency,n_sources,is_opinion"
_SOURCE_NAMES = {s.id: s.name for s in SOURCES}
_SURPRISE = re.compile(r"\bactual\s+(-?\d[\d.,]*)\s*([%a-z]*)\s*\((?:forecast|est\.?|expected|consensus)\s+(-?\d[\d.,]*)", re.I)


def _epoch(value: str | None) -> float | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() if value else None


def event_time(row: dict[str, Any]) -> float | None:
    """Haberin piyasaya düştüğü an: yayın saati güvenilirse o, değilse ilk görülme; geç gelen haber None."""
    seen, pub = _epoch(row["first_seen_at"]), _epoch(row.get("published_at"))
    if pub is None or pub > seen:
        return seen
    return pub if seen - pub <= MAX_PUBLISH_LAG_S else None


def surprise_note(headline: str) -> str | None:
    """Başlık gerçekleşen ve beklenen sayıyı veriyorsa kıyas cümlesi (yön yorumu yok)."""
    m = _SURPRISE.search(headline)
    if not m:
        return None
    actual, forecast = (float(m.group(g).replace(",", "").rstrip(".")) for g in (1, 3))
    if actual == forecast:
        return "Veri beklentiyle aynı geldi; sürpriz yok."
    return f"Veri beklentinin {'üstünde' if actual > forecast else 'altında'} geldi."


def cluster(stories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aynı türden, 10 dk içindeki başlıkları tek olayda toplar; en önemli (eşitse en erken) başlık olaya adını verir."""
    out: list[dict[str, Any]] = []
    open_by_kind: dict[str, dict[str, Any]] = {}
    for s in sorted(stories, key=lambda x: x["ts"]):
        group = open_by_kind.get(s["kind"])
        if group is None or s["ts"] - group["start"] > CLUSTER_S:
            group = {"start": s["ts"], "members": []}
            open_by_kind[s["kind"]] = group
            out.append(group)
        group["members"].append(s)
    events = []
    for g in out:
        lead = max(g["members"], key=lambda m: (LEVEL_RANK[m["importance"]], -m["ts"]))
        others = [m for m in g["members"] if m is not lead]
        events.append({**lead, "also": [{k: m[k] for k in ("id", "headline", "url", "source", "ts")} for m in others[:8]],
                       "n_headlines": len(g["members"])})
    return events


class ReactionService:
    """Bar ve haber önbelleği + olay üretimi. Ağ çağrıları iş parçacığında, sembol başına tek seferde."""

    def __init__(self) -> None:
        self._series: dict[str, tuple[float, MinuteSeries]] = {}
        self._bars: dict[str, dict[int, float]] = {}
        self._stories: dict[str, dict[str, Any]] = {}
        self._story_at = 0.0
        self._final: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _load_series(self, symbol: str) -> MinuteSeries | None:
        bars = self._bars.get(symbol, {})
        missing = int((time.time() - max(bars)) // 60) if bars else HISTORY_BARS
        rows = load_history(symbol, "1m", min(HISTORY_BARS, max(TAIL_BARS, missing + TAIL_BARS)))
        bars.update({int(r["timestamp"] // 1000): r["close"] for r in rows})
        if not bars:
            return None
        for old in sorted(bars)[:-HISTORY_BARS]:
            del bars[old]
        self._bars[symbol] = bars
        return MinuteSeries(np.fromiter(bars.keys(), dtype=np.int64), np.fromiter(bars.values(), dtype=float))

    async def _get_series(self, symbol: str) -> MinuteSeries | None:
        async with self._locks.setdefault(symbol, asyncio.Lock()):
            at, series = self._series.get(symbol, (0.0, None))
            if series is None or time.monotonic() - at > SERIES_TTL_S:
                series = await asyncio.to_thread(self._load_series, symbol)
                if series is not None:
                    self._series[symbol] = (time.monotonic(), series)
            return series

    def _load_stories(self) -> None:
        now = datetime.now(timezone.utc)
        horizon = now - timedelta(hours=MAX_HOURS)
        newest = max((_epoch(r["first_seen_at"]) for r in self._stories.values()), default=None)
        since = datetime.fromtimestamp(newest - STORY_REFRESH_S, timezone.utc) if newest else horizon
        db, offset = get_supabase_client(), 0
        if db is None:
            raise RuntimeError("veritabanı bağlantısı yok")
        while True:
            res = (db.table("news_stories").select(_COLUMNS).neq("first_source", NOISY_SOURCE)
                   .gte("first_seen_at", max(since, horizon).isoformat()).order("first_seen_at").range(offset, offset + PAGE - 1).execute())
            rows = (res.get("data") if isinstance(res, dict) else res.data) or []
            self._stories.update({r["id"]: r for r in rows})
            if len(rows) < PAGE:
                break
            offset += PAGE
        cut = horizon.timestamp()
        self._stories = {k: r for k, r in self._stories.items() if _epoch(r["first_seen_at"]) >= cut}

    async def _get_stories(self) -> list[dict[str, Any]]:
        async with self._locks.setdefault("_stories", asyncio.Lock()):
            if not self._stories or time.monotonic() - self._story_at > STORY_TTL_S:
                await asyncio.to_thread(self._load_stories)
                self._story_at = time.monotonic()
            return list(self._stories.values())

    @staticmethod
    def _to_event(row: dict[str, Any], ts: float) -> dict[str, Any]:
        imp = assess(row["headline"], row["tier"], ts, n_sources=row["n_sources"], urgency=row["urgency"],
                     is_opinion=row["is_opinion"], event_type=row["event_type"])
        return {"id": row["id"], "ts": int(ts), "headline": row["headline"], "url": row["url"], "event_type": row["event_type"],
                "source": _SOURCE_NAMES.get(row["first_source"], row["first_source"]), "n_sources": row["n_sources"],
                "importance": imp.level, "kind": imp.kind, "kind_label": imp.label, "importance_reason": imp.reason, "scheduled": imp.scheduled}

    def _measured(self, series: MinuteSeries, ev: dict[str, Any], symbol: str) -> dict[str, Any]:
        key = (symbol, ev["id"], ev["importance"])
        if key in self._final:
            return self._final[key]
        result = measure(series, ev["ts"], ev["importance"], symbol, ev["kind"], ev["scheduled"])
        if "60" in result.get("windows", {}):   # 60 dk dolmadan sonuç değişebilir
            self._final[key] = result
        return result

    def build(self, stories: list[dict[str, Any]], series: MinuteSeries, symbol: str, hours: int, min_level: str,
              now: float) -> dict[str, Any]:
        """Saf birleştirme (ağ yok): filtre → toplama → ölçüm."""
        picked = []
        for row in stories:
            if symbol not in row["symbols"]:
                continue
            ts = event_time(row)
            if ts is None or ts < now - hours * 3600:
                continue
            ev = self._to_event(row, ts)
            if LEVEL_RANK[ev["importance"]] >= LEVEL_RANK[min_level]:
                picked.append(ev)
        events = cluster(picked)
        important = [e["ts"] for e in events if LEVEL_RANK[e["importance"]] >= LEVEL_RANK["high"]]
        shown = sorted(events, key=lambda e: e["ts"], reverse=True)[:MAX_EVENTS]
        for ev in shown:
            ev["reaction"] = self._measured(series, ev, symbol)
            ev["surprise"] = surprise_note(ev["headline"])
            ev["overlap"] = sum(1 for t in important if t != ev["ts"] and abs(t - ev["ts"]) <= OVERLAP_S)
        return {"symbol": symbol, "hours": hours, "min_importance": min_level, "total": len(events),
                "truncated": len(events) > MAX_EVENTS, "events": shown}

    async def reactions(self, symbol: str, hours: int, min_level: str) -> dict[str, Any]:
        """Sembolün son `hours` saatindeki olaylar ve ölçülen tepkileri; en yeniden eskiye."""
        stories, series = await asyncio.gather(self._get_stories(), self._get_series(symbol))
        if series is None:
            raise RuntimeError(f"{symbol} için 1 dk bar yok")
        now = time.time()
        live = {r["id"] for r in stories}
        if len(self._final) > 4 * MAX_EVENTS * len(ALL_SYMBOLS):
            self._final = {k: v for k, v in self._final.items() if k[1] in live}
        out = await asyncio.to_thread(self.build, stories, series, symbol, hours, min_level, now)
        last_bar = max(self._bars[symbol])
        return {**out, "last_bar_at": datetime.fromtimestamp(last_bar, timezone.utc).isoformat()}


_service: ReactionService | None = None


def get_reaction_service() -> ReactionService:
    """Süreç geneli tek örnek."""
    global _service
    if _service is None:
        _service = ReactionService()
    return _service

"""Günlük mum tekilleştirme: bir işlem gününe tek bar.

`eod` serisinde aynı gün üç ayrı damgayla birikmişti: eski broker satırları (00:00 UTC veya New York 17:00),
Yahoo'nun kalıcı damgası (seans açılışı) ve Yahoo'nun gün içindeki koşan barı (rastgele saniye). Zaman
damgasıyla tekilleştirme bunları ayrı gün sanıyordu; RSI/EMA/ADR aynı günü 2-10 kez sayıyordu.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

_NY, _BERLIN = ZoneInfo("America/New_York"), ZoneInfo("Europe/Berlin")
_SESSION_ROLL = timedelta(hours=7)      # işlem günü New York 17:00'de döner
_WEEKEND = 5

RANK_BROKER, RANK_RUNNING, RANK_CANONICAL = 0, 1, 2


def _ny_time(timestamp_ms: int) -> datetime:
    return datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc).astimezone(_NY)


def trading_day(timestamp_ms: int) -> str:
    """Barın ait olduğu işlem günü (YYYY-MM-DD); Pazar açılışı Pazartesi'ye yazılır."""
    # Duvar saatiyle toplanır: DST geçişinde gün sınırı New York 17:00'de kalır
    return (_ny_time(timestamp_ms).replace(tzinfo=None) + _SESSION_ROLL).date().isoformat()


def stamp_rank(timestamp_ms: int) -> int:
    """Damganın güvenilirliği: Yahoo seans damgası > koşan bar > eski broker satırı."""
    ny = _ny_time(timestamp_ms)
    berlin = ny.astimezone(_BERLIN)
    utc = ny.astimezone(timezone.utc)
    clock = (ny.hour, ny.minute, ny.second)
    if clock in ((0, 0, 0), (9, 30, 0)) or (berlin.hour, berlin.minute, berlin.second) == (9, 0, 0):
        return RANK_CANONICAL
    if clock == (17, 0, 0) or (utc.hour, utc.minute, utc.second) in ((0, 0, 0), (21, 0, 0), (22, 0, 0)):
        return RANK_BROKER
    return RANK_RUNNING


def _sane(candle: Dict) -> Dict:
    """Yahoo vadelilerinde kapanış bazen [low, high] dışına düşer; bar kendi uçlarını kapsamalı."""
    prices = [float(candle[k]) for k in ("open", "high", "low", "close")]
    return {**candle, "high": max(prices), "low": min(prices)}


def _one_per_day(candles: List[Dict]) -> Dict[str, Dict]:
    days: Dict[str, Dict] = {}
    for candle in sorted(candles, key=lambda c: c.get("timestamp") or 0):
        ts = int(candle.get("timestamp") or 0)
        if ts <= 0:
            continue
        day = trading_day(ts)
        if datetime.fromisoformat(day).weekday() >= _WEEKEND:
            continue
        prev = days.get(day)
        if prev is None or stamp_rank(ts) >= stamp_rank(int(prev["timestamp"])):
            days[day] = _sane(candle)
    return days


def merge_daily(existing: List[Dict], new: Optional[List[Dict]] = None, limit: Optional[int] = None) -> List[Dict]:
    """Gün başına tek bar, eski→yeni. Taze Yahoo çekimi (koşan dahil) aynı günün eskisini ezer."""
    merged = _one_per_day(existing)
    for day, candle in _one_per_day(new or []).items():
        if day not in merged or stamp_rank(int(candle["timestamp"])) != RANK_BROKER \
                or stamp_rank(int(merged[day]["timestamp"])) == RANK_BROKER:
            merged[day] = candle
    out = [merged[day] for day in sorted(merged)]
    return out[-limit:] if limit else out

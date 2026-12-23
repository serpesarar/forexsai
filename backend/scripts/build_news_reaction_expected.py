"""Planlı ABD verilerinin tipik 15 dk tepki katını uzun geçmişten çıkarır → `data/news_reaction_expected.json`.

Kullanım: python scripts/build_news_reaction_expected.py TAKVIM.csv NDX.INDX=a.parquet GDAXI.INDX=b.parquet ...
Takvim sütunları: event (NFP|CPI|FOMC), date (YYYY-MM-DD, New York). Barlar: `t` (epoch sn, UTC) ve kapanış (`close`|`c`).
Ölçüm canlıdakiyle AYNI koddur (`reaction.MinuteSeries`); yalnız START'tan sonraki olaylar kullanılır.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.newsfeed.reaction import _EXPECTED_FILE, PRIMARY, MinuteSeries, _et_minute, _window  # noqa: E402

START = date(2023, 1, 1)
WARMUP_DAYS = 40
_ET = ZoneInfo("America/New_York")
_CALENDAR_KINDS = {"NFP": ("nfp", 8, 30), "CPI": ("cpi", 8, 30), "FOMC": ("fomc", 14, 0)}
# Yayımlanmış tarih listesi yok; haftalık olağan gün/saat kullanılır (tatil haftası kayması birkaç olayı bulandırır).
_WEEKLY_KINDS = {"claims": (3, 8, 30), "eia_crude": (2, 10, 30)}


def _epoch(d: date, hour: int, minute: int) -> float:
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=_ET).astimezone(timezone.utc).timestamp()


def events(calendar_csv: str, last: date) -> dict[str, list[float]]:
    """Tür → açıklama anları."""
    cal = pd.read_csv(calendar_csv).drop_duplicates()
    out: dict[str, list[float]] = {}
    busy: set[date] = set()
    for name, (kind, hh, mm) in _CALENDAR_KINDS.items():
        days = [d for d in pd.to_datetime(cal[cal.event == name].date).dt.date if START <= d <= last]
        busy.update(days)
        out[kind] = [_epoch(d, hh, mm) for d in days]
    for kind, (weekday, hh, mm) in _WEEKLY_KINDS.items():
        span = [START + timedelta(days=i) for i in range((last - START).days + 1)]
        out[kind] = [_epoch(d, hh, mm) for d in span if d.weekday() == weekday and d not in busy]
    return out


def main(calendar_csv: str, specs: list[str]) -> None:
    """Tabloyu yazar ve ekrana basar."""
    table: dict[str, dict] = {}
    warm = datetime(START.year, START.month, START.day, tzinfo=timezone.utc) - timedelta(days=WARMUP_DAYS)
    for spec in specs:
        symbol, path = spec.split("=", 1)
        bars = pd.read_parquet(path)
        close = "close" if "close" in bars else "c"
        bars = bars[bars.t >= warm.timestamp()].drop_duplicates("t")
        series = MinuteSeries(bars.t.to_numpy(), bars[close].to_numpy())
        last = datetime.fromtimestamp(int(bars.t.max()), timezone.utc).date()
        table[symbol] = {}
        for kind, stamps in events(calendar_csv, last).items():
            wins = [w for ts in stamps if (w := _window(series, _et_minute(ts) - series.start, PRIMARY))]
            r = np.array([w.ratio for w in wins])
            half = len(r) // 2
            table[symbol][kind] = {"n": len(r), "ratio": round(float(np.median(r)), 2), "q25": round(float(np.quantile(r, .25)), 2),
                                   "q75": round(float(np.quantile(r, .75)), 2),
                                   "ilk_yari": round(float(np.median(r[:half])), 2), "son_yari": round(float(np.median(r[half:])), 2)}
            print(symbol, kind, table[symbol][kind])
    _EXPECTED_FILE.write_text(json.dumps({
        "aciklama": "15 dk mutlak hareket / aynı saatin önceki 28 gündeki medyanı; olayların medyanı. Yön içermez.",
        "baslangic": START.isoformat(), "uretici": "scripts/build_news_reaction_expected.py", "table": table,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])

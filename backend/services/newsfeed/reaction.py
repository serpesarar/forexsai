"""Haber → fiyat tepkisi: "bu mum bu haberde olağandan ne kadar farklı davrandı?"

Yöntem (saf, ağsız, testli):
- Başlangıç fiyatı, haberin geldiği dakikadan ÖNCEKİ 1 dk barın kapanışıdır; tepki 5/15/60 dk sonrasına ölçülür.
- "Olağan": aynı New York saatinin ±15 dakikası, yalnız ÖNCEKİ 20 işlem günü. Geleceğe bakmaz; açılış saatinin doğal
  oynaklığı haber etkisi sayılmaz.
- "Beklenen": aynı tür geçmiş haberlerin tipik katı (`news_reaction_expected.json`); örnek azsa olağanın kendisi (1,0×).
- Yargı 15 dakikalık pencereden verilir. "Güçlü" eşiği o saatin en büyük %5'idir: habersiz de 20'de 1 görülür, bu yüzden
  metinler neden değil OLASILIK söyler. Piyasa kapalıyken gelen haberin açılış boşluğu haber etkisi sayılmaz (Defter E95).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

HORIZONS = (5, 15, 60)
PRIMARY = 15
BASE_DAYS = 28            # takvim günü; ≈20 işlem günü
BASE_HALF_WINDOW = 15
BASE_MIN_SAMPLES = 150
PRE_MINUTES = 60
MAX_GAP_FILL = 2
STRONG_PCT = 0.95
STRONG_OVER_EXPECTED = 1.5
ELEVATED_PCT = 0.85
WEAK_PCT = 0.35
WEAK_OVER_EXPECTED = 0.6
KNOWN_MOVER_RATIO = 1.5   # bu katın üstündeki türler 'fiyatı oynattığı bilinen' sayılır
WEAK_OF_KNOWN = 0.5
PRE_MOVE_PCT = 0.80
EXPECTED_MIN_N = 12
DAY = 1440
_ET = ZoneInfo("America/New_York")
_EXPECTED_FILE = Path(__file__).resolve().parents[2] / "data" / "news_reaction_expected.json"


def _et_minute(ts: float) -> int:
    """Epoch → New York yerel dakika sayacı (yaz saati değişse de aynı yerel saat aynı satıra düşer)."""
    dt = datetime.fromtimestamp(ts, timezone.utc)
    return int((ts + dt.astimezone(_ET).utcoffset().total_seconds()) // 60)


@lru_cache(maxsize=1)
def expected_table() -> dict[str, Any]:
    """Sembol → tür → {n, ratio}; dosya yoksa boş (beklenti 1,0× olur)."""
    try:
        return json.loads(_EXPECTED_FILE.read_text(encoding="utf-8")).get("table", {})
    except (OSError, ValueError):
        return {}


def expected_ratio(symbol: str, kind: str) -> tuple[float, int]:
    """Bu türün bu sembolde tipik tepki katı ve örnek sayısı."""
    row = expected_table().get(symbol, {}).get(kind)
    if not row or row["n"] < EXPECTED_MIN_N:
        return 1.0, int(row["n"]) if row else 0
    return float(row["ratio"]), int(row["n"])


class MinuteSeries:
    """Bir sembolün 1 dk kapanışları, New York dakika ızgarasında."""

    def __init__(self, ts_s: np.ndarray, close: np.ndarray) -> None:
        order = np.argsort(ts_s)
        ts_s, close = np.asarray(ts_s)[order], np.asarray(close, dtype=float)[order]
        # Ofset gün içinde değişmez; satır başına zoneinfo çağırmamak için gün başına bir kez hesaplanır.
        days = ts_s // 86400
        offs = {d: _et_minute(d * 86400 + 43200) - int((d * 86400 + 43200) // 60) for d in np.unique(days)}
        mins = (ts_s // 60).astype(int) + np.array([offs[d] for d in days])
        self.start = int(mins[0])
        self.last = int(mins[-1])
        grid = np.full(self.last - self.start + 1, np.nan)
        grid[mins - self.start] = np.log(close)
        self.raw = ~np.isnan(grid)
        for _ in range(MAX_GAP_FILL):
            hole = np.isnan(grid)
            hole[0] = False
            grid[hole] = np.roll(grid, 1)[hole]
        self.log = grid

    def move(self, i: int, h: int) -> float:
        """i. dakikadan önceki kapanıştan h dakika sonrasına log getiri."""
        a, b = i - 1, i - 1 + h
        return float(self.log[b] - self.log[a]) if a >= 0 and b < len(self.log) else float("nan")

    def usual(self, i: int, h: int) -> np.ndarray:
        """Önceki günlerin aynı saatindeki mutlak h-dakikalık hareketler (yalnız olaydan önce tamamlananlar)."""
        k = np.arange(1, BASE_DAYS + 1)[:, None] * DAY
        idx = (i - k + np.arange(-BASE_HALF_WINDOW, BASE_HALF_WINDOW + 1)).ravel()
        idx = idx[(idx - 1 >= 0) & (idx - 1 + h < i)]
        v = np.abs(self.log[idx - 1 + h] - self.log[idx - 1])
        return v[~np.isnan(v)]


@dataclass(frozen=True)
class Window:
    """Tek ufkun ölçümü."""

    move_pct: float
    ratio: float      # olağan medyanın katı
    pct: float        # olağan dağılımdaki yüzdelik (0-1)


def _window(series: MinuteSeries, i: int, h: int) -> Window | None:
    r = series.move(i, h)
    base = series.usual(i, h)
    if np.isnan(r) or len(base) < BASE_MIN_SAMPLES:
        return None
    med = float(np.median(base))
    if med <= 0:
        return None
    return Window(round(float(np.expm1(r)) * 100, 3), round(abs(r) / med, 2), round(float((base < abs(r)).mean()), 3))


def _x(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def _is_weak(main: Window, exp: float) -> bool:
    """Tipik tepkisi büyük olan türde kıyas o türle, diğerlerinde olağan hareketle yapılır."""
    if exp >= KNOWN_MOVER_RATIO:
        return main.ratio <= WEAK_OF_KNOWN * exp
    return main.pct <= WEAK_PCT and main.ratio <= WEAK_OVER_EXPECTED


def _verdict(level: str, w: dict[int, Window], pre: Window | None, exp: float, scheduled: bool) -> tuple[str, str, str]:
    """(kod, mumun üstündeki kısa not, açıklama). Önemsiz haberde güçlü hareket habere bağlanmaz."""
    main, late = w[PRIMARY], w.get(60)
    important = level in ("critical", "high")
    bigger = round((1 - main.pct) * 100)
    size = f"15 dakikada olağanın {_x(main.ratio)} katı hareket; bu saatlerde daha büyüğünün görülme sıklığı %{max(1, bigger)}"
    known = f" (bu türde tipik: {_x(exp)} kat)" if exp >= KNOWN_MOVER_RATIO else ""
    if main.pct >= STRONG_PCT and main.ratio >= STRONG_OVER_EXPECTED * exp:
        if not important:
            return "unlinked", "(güçlü hareket; nedeni bu haber olmayabilir)", f"{size}; bu önemdeki haberler genelde fiyatı oynatmaz, aynı anda başka bir neden aranmalı."
        if late and late.move_pct * main.move_pct < 0:
            return "reversed", "(güçlü tepki, sonra geri alındı)", f"{size}{known}; 60. dakikada fiyat ters tarafa geçti."
        return "strong", "(beklenenden güçlü tepki)", f"{size}{known}."
    if important and _is_weak(main, exp):
        if pre and pre.pct >= PRE_MOVE_PCT:
            return "priced_in", "(önceden fiyatlanmış olabilir)", (
                f"{size}{known}. Haberden önceki 1 saatte olağanın {_x(pre.ratio)} katı hareket vardı (%{pre.move_pct:+.2f}).".replace("%+", "+%").replace("%-", "-%"))
        note = "(beklenenden zayıf; önceden fiyatlanmış olabilir)" if scheduled else "(beklenenden zayıf tepki)"
        return "weak", note, f"{size}{known}. Öncesinde belirgin bir hareket görülmedi."
    if important and main.pct >= ELEVATED_PCT and main.ratio >= STRONG_OVER_EXPECTED * exp:
        return "elevated", "(olağandan büyük tepki)", f"{size}{known}."
    return "usual", "(olağan tepki)", f"{size}{known}."


def measure(series: MinuteSeries, event_ts: float, level: str, symbol: str, kind: str, scheduled: bool = False) -> dict[str, Any]:
    """Bir haberin ölçülen tepkisi. `status`: measured | pending | closed | no_baseline."""
    i = _et_minute(event_ts) - series.start
    if i < 1:
        return {"status": "no_baseline"}
    if i - 1 >= len(series.log) or i - 1 + PRIMARY >= len(series.log):
        recent = series.raw[-6:].any() and i - 1 <= len(series.log) + PRIMARY
        return {"status": "pending" if recent else "closed"}
    if np.isnan(series.log[i - 1]) or not series.raw[i:i + 3].any() or np.isnan(series.move(i, PRIMARY)):
        return {"status": "closed"}
    windows = {h: x for h in HORIZONS if (x := _window(series, i, h))}
    if PRIMARY not in windows:
        return {"status": "no_baseline"}
    pre = _window(series, i - PRE_MINUTES, PRE_MINUTES) if i > PRE_MINUTES else None
    # Tablo planlı açıklama anından ölçüldü; plansız başlığa ("Fed'li konuştu") uygulanmaz.
    exp, exp_n = expected_ratio(symbol, kind) if scheduled else (1.0, 0)
    code, note, text = _verdict(level, windows, pre, exp, scheduled)
    return {"status": "measured", "verdict": code, "note": note, "explanation": text,
            "windows": {str(h): {"move_pct": x.move_pct, "ratio": x.ratio, "pct": x.pct} for h, x in windows.items()},
            "pre": {"move_pct": pre.move_pct, "ratio": pre.ratio, "pct": pre.pct} if pre else None,
            "expected_ratio": round(exp, 2), "expected_n": exp_n}

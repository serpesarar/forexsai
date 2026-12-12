"""Spot VIX anlık tahmini — Yahoo spot (≈15 dk gecikmeli) + β·ΔPepperstone (gerçek zamanlı vadeli CFD).

Neden (defter VA-07 / E190, research/vixreg_alternatif_20261212/RAPOR.md Ek 2):
- Ücretsiz spot VIX gecikmeli: Yahoo ^VIX `exchangeDataDelayedBy=15`.
- Pepperstone MT5 `VIX` gerçek zamanlı (spot'la aynı dakika hareket) ama vadeli tabanlı: seviyesi spot'tan −3…+1,6
  farklı; 18,4 eşiğine ham verilince eşik çevresinde rejim %36 ters çıkıyor (Temmuz VIXREG SELL kayıpları).
- Birleşim: spot(τ) + β·[Pep(şimdi) − Pep(τ)], τ = son Yahoo 1m barının kapanışı. 2 hafta RTH ölçümü:
  ort. mutlak hata 0,26 → 0,12, eşik ±1 içinde rejim hatası %9,3 → %6,7 (β = 1,48, ilk yarıdan; ikinci yarıda tuttu).
Saf fonksiyon: G/Ç yok, test edilebilir.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

DEFAULT_BETA = 1.48            # Δspot / Δvadeli (15 dk), VA-07
DEFAULT_MAX_GAP_MIN = 30.0     # kanıt 15 dk ufuk için; daha uzun boşlukta yalnız spot
PEP_FRESH_S = 180.0            # Pepperstone "şimdi" değeri bu kadar taze olmalı
PEP_BASE_LEAD_S = 30.0         # τ'dan en çok bu kadar sonraki nokta da τ değeri sayılır (okuma zamanlaması)
PEP_BASE_MAX_LAG_S = 600.0     # τ'dan önceki son değer en çok bu kadar eski olabilir (tik yoksa fiyat değişmemiştir)
MAX_ABS_DELTA = 6.0            # β·ΔPep bundan büyükse veri hatası say, düzeltme uygulama
YAHOO_BAR_S = 60.0             # yfinance 1m indeksi bar BAŞLANGICI → kapanış = +60 sn

SOURCE_NOWCAST = "nowcast_pep_yahoo"
SOURCE_SPOT = "yfinance_1m"


@dataclass(frozen=True)
class Nowcast:
    value: float
    source: str
    reason: str
    spot: float
    spot_close_ts: float
    pep_now: Optional[float] = None
    pep_base: Optional[float] = None
    gap_min: Optional[float] = None
    beta: Optional[float] = None

    def as_dict(self) -> dict:
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


def _value_at(points: Sequence[tuple[float, float]], target: float) -> Optional[tuple[float, float]]:
    """target anındaki değer: target+LEAD'e kadar olan SON nokta (tik gelmediyse fiyat değişmemiştir)."""
    best = None
    for ts, v in points:
        if ts <= target + PEP_BASE_LEAD_S and (best is None or ts > best[0]):
            best = (ts, v)
    if best is None or target - best[0] > PEP_BASE_MAX_LAG_S:
        return None
    return best


def compute(spot: float, spot_bar_start_ts: float, pep_points: Sequence[tuple[float, float]], now_ts: float,
            beta: float = DEFAULT_BETA, max_gap_min: float = DEFAULT_MAX_GAP_MIN) -> Nowcast:
    """Spot tahmini. pep_points: (epoch_utc, değer) — Pepperstone vadeli; sırasız olabilir.

    Düzeltme uygulanamıyorsa (Pepperstone yok/bayat, τ'da nokta yok, boşluk büyük, aşırı sıçrama)
    değer = Yahoo spot, kaynak = yfinance_1m ve `reason` nedenini söyler.
    """
    tau = float(spot_bar_start_ts) + YAHOO_BAR_S
    base = Nowcast(value=float(spot), source=SOURCE_SPOT, reason="", spot=float(spot), spot_close_ts=tau)
    if not pep_points:
        return Nowcast(**{**base.__dict__, "reason": "pep_yok"})
    latest = max(pep_points, key=lambda p: p[0])
    if now_ts - latest[0] > PEP_FRESH_S:
        return Nowcast(**{**base.__dict__, "reason": "pep_bayat"})
    gap_min = (latest[0] - tau) / 60.0
    if gap_min <= 0:
        return Nowcast(**{**base.__dict__, "reason": "spot_guncel", "gap_min": gap_min})
    if gap_min > max_gap_min:
        return Nowcast(**{**base.__dict__, "reason": "bosluk_buyuk", "gap_min": gap_min})
    ref = _value_at(pep_points, tau)
    if ref is None:
        return Nowcast(**{**base.__dict__, "reason": "pep_tau_yok", "gap_min": gap_min})
    delta = beta * (latest[1] - ref[1])
    if abs(delta) > MAX_ABS_DELTA:
        return Nowcast(**{**base.__dict__, "reason": "asiri_sicrama", "gap_min": gap_min})
    return Nowcast(value=float(spot) + delta, source=SOURCE_NOWCAST, reason="ok", spot=float(spot),
                   spot_close_ts=tau, pep_now=latest[1], pep_base=ref[1], gap_min=gap_min, beta=beta)

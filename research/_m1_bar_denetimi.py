"""NDX/NAS100 1m veri dosyaları için gün başı bar denetimi (E192, DSO-01).

Bir araştırma motoru yeni bir pencerede koşulmadan önce:
  1) hafta içi her UTC gününde yeterli bar var mı (eksik gün / kısmi gün),
  2) piyasa kapalıyken yazılmış bar var mı.
Kapalı saatler CME endeks vadelisi takvimine göre New York saatiyle tanımlanır (yaz/kış saatini zoneinfo çözer):
günlük ara 17:00–18:00 NY, Cuma 17:00 → Pazar 18:00 NY kapalı. Pepperstone NAS100 sunucu saati = NY + 7,
yani bu ara sunucuda 00:00–01:00'dır.

Neden: 2026-11-28'de kurulan birleşik MT5 dosyasında 11-19 kısmi, 11-20 yok, 11-23 yalnız 20 bar kalmıştı
(kutu dökümü 11-19 sabahıydı, kaydedici 11-19→23 durmuştu) ve motor son haftaları sessizce yanlış üretti.
Broker `indicator_snapshots` ise günlük arada ve Cuma kapanışından sonra da bar yazıyor (gerçek işlem yok);
bu yüzden boşluk o kaynaktan doldurulurken kapalı saat barları ayıklanmalıdır.

Kullanım:
    from _m1_bar_denetimi import gun_basi_bar_denetimi, kapali_saat_maskesi
    rapor = gun_basi_bar_denetimi(m1["t"])          # t = UTC epoch saniye
    print(rapor["eksik_gunler"]); print(rapor["kapali_saat_bar"])
    python3 research/_m1_bar_denetimi.py <dosya.parquet> [başlangıç YYYY-MM-DD]
"""
from __future__ import annotations

import sys
from typing import Iterable

import numpy as np
import pandas as pd

NY_TZ = "America/New_York"
GUNLUK_ARA_SAATI_NY = 17          # 17:00–17:59 NY kapalı
CUMA_KAPANIS_SAATI_NY = 17        # Cuma 17:00 NY → Pazar 18:00 NY kapalı
PAZAR_ACILIS_SAATI_NY = 18
TAM_GUN_ESIGI = 1200              # hafta içi tam gün ≈1.379 bar (Cuma ≈1.255); altı "eksik" sayılır


def kapali_saat_maskesi(t: Iterable[int]) -> np.ndarray:
    """True → bar piyasa kapalıyken (günlük ara, hafta sonu) yazılmış."""
    ny = pd.to_datetime(pd.Series(np.asarray(t, dtype=np.int64)), unit="s", utc=True).dt.tz_convert(NY_TZ)
    h, d = ny.dt.hour.to_numpy(), ny.dt.dayofweek.to_numpy()   # 0 = Pazartesi
    ara = (h == GUNLUK_ARA_SAATI_NY) & (d <= 3)
    cuma = (d == 4) & (h >= CUMA_KAPANIS_SAATI_NY)
    cumartesi = d == 5
    pazar = (d == 6) & (h < PAZAR_ACILIS_SAATI_NY)
    return ara | cuma | cumartesi | pazar


def gun_basi_bar_denetimi(t: Iterable[int], izinli: Iterable[str] = (), esik: int = TAM_GUN_ESIGI) -> dict:
    """Hafta içi UTC günlerinin bar sayısı + kapalı saat barları.

    izinli: bilinen tatil/yarım gün tarihleri (YYYY-MM-DD) — eksik listesinden çıkarılır.
    Dönen sözlük: gunluk (Series), eksik_gunler (DataFrame), kapali_saat_bar (int), kapali_ornek (list).
    """
    ts = pd.to_datetime(pd.Series(np.asarray(t, dtype=np.int64)), unit="s", utc=True)
    gun = ts.dt.strftime("%Y-%m-%d")
    say = gun.groupby(gun).size()
    tum = pd.date_range(ts.min().normalize(), ts.max().normalize(), freq="D", tz="UTC")
    hafta_ici = [x.strftime("%Y-%m-%d") for x in tum if x.dayofweek < 5]
    gunluk = say.reindex(hafta_ici, fill_value=0)
    izin = set(izinli)
    son_gun = ts.max().strftime("%Y-%m-%d")      # son gün henüz bitmemiş olabilir
    eksik = gunluk[(gunluk < esik) & ~gunluk.index.isin(izin) & (gunluk.index != son_gun)]
    kapali = kapali_saat_maskesi(ts.astype("int64") // 10**9)
    return {
        "gunluk": gunluk,
        "eksik_gunler": eksik.rename("bar").to_frame(),
        "kapali_saat_bar": int(kapali.sum()),
        "kapali_ornek": ts[kapali].dt.strftime("%Y-%m-%d %H:%M").head(10).tolist(),
    }


def _main(argv: list[str]) -> None:
    yol = argv[1]
    bas = argv[2] if len(argv) > 2 else None
    m1 = pd.read_parquet(yol, columns=["t"])
    if bas:
        m1 = m1[m1["t"] >= pd.Timestamp(bas, tz="UTC").value // 10**9]
    r = gun_basi_bar_denetimi(m1["t"])
    print(f"hafta içi gün {len(r['gunluk'])}, eksik (<{TAM_GUN_ESIGI} bar) {len(r['eksik_gunler'])}, "
          f"kapalı saatte bar {r['kapali_saat_bar']}")
    if len(r["eksik_gunler"]):
        print(r["eksik_gunler"].to_string())
    if r["kapali_saat_bar"]:
        print("kapalı saat örnek:", r["kapali_ornek"])


if __name__ == "__main__":
    _main(sys.argv)

"""Dukascopy günlük 1 dk mum dosyaları (BID/ASK, HACİMLİ) — sıralı, devam edebilen indirici (2026-11-29).

Herkese açık datafeed: https://datafeed.dukascopy.com/datafeed/<SYM>/<Y>/<M0>/<D>/<SIDE>_candles_min_1.bi5
(ay 0 tabanlı). Kayıt = 24 bayt big-endian: saniye(int), open, close, low, high (int, ×1e-3 fiyat), hacim (float).
Sunucu sık istekte 503 verir → PACE_S bekleme + üstel geri çekilme. Var olan dosya atlanır (devam).
404 → boş dosya (o gün veri yok). Çıktı: veri_merkezi/data/duka/<SYM>/<SIDE>/YYYYMMDD.bi5

  python veri_merkezi/src/duka_m1_indir.py            # KUYRUK sırasıyla hepsi
  DUKA_ONLY=USATECHIDXUSD:BID python ...              # tek kalem
"""
from __future__ import annotations

import datetime as D
import os
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(os.getenv("DUKA_OUT_DIR") or ROOT / "veri_merkezi/data/duka")   # kutuda OneDrive dışı: C:\\forexsai_veri\\duka
URL = "https://datafeed.dukascopy.com/datafeed/{s}/{y}/{m:02d}/{d:02d}/{side}_candles_min_1.bi5"
PACE_S = float(os.getenv("DUKA_PACE_S", "4.0"))
START = D.date.fromisoformat(os.getenv("DUKA_START", "2016-01-01"))
END = D.date.fromisoformat(os.getenv("DUKA_END", "2026-11-27"))
# 2026-11-29 bölüşüm (sunucu IP başına yavaşlatıyor): Mac DUKA_END=2021-05-31, kutu DUKA_START=2021-06-01
# → kutu dosyaları veri_merkezi/src/duka_kutu_aktar.py ile research-xfer üzerinden Mac'e gelir.
# Öncelik sırası: NDX iki taraf (spread + hacim), sonra bağımsız ABD endeksleri, sonra diğerleri
KUYRUK = [("USATECHIDXUSD", "BID"), ("USATECHIDXUSD", "ASK"), ("USA500IDXUSD", "BID"), ("USA30IDXUSD", "BID"),
          ("DEUIDXEUR", "BID"), ("LIGHTCMDUSD", "BID"), ("XAUUSD", "BID"), ("USA500IDXUSD", "ASK")]
# Daha önce indirilmiş NDX BID günlük mumları (ndx_tf_yapilandirma) → kopyalanır, yeniden indirilmez
ESKI_NDX_BID = [ROOT / "research/ndx_tf_yapilandirma_20261117/out/duka_m1_2025",
                ROOT / "research/ndx_tf_yapilandirma_20261117/out/duka_m1_ek"]


def gunler():
    x = START
    while x <= END:
        if x.weekday() != 5:          # Cumartesi işlem yok
            yield x
        x += D.timedelta(1)


def eski_kopyala(dst: Path) -> int:
    n = 0
    for d in ESKI_NDX_BID:
        for f in d.glob("*_BID.bi5") if d.exists() else []:
            t = dst / f.name.replace("_BID", "")
            if not t.exists():
                shutil.copy2(f, t); n += 1
    return n


def indir(sym: str, side: str, log) -> None:
    dst = OUT / sym / side
    dst.mkdir(parents=True, exist_ok=True)
    if sym == "USATECHIDXUSD" and side == "BID":
        log(f"{sym} {side}: eski dosyalardan {eski_kopyala(dst)} kopyalandı")
    todo = [x for x in gunler() if not (dst / f"{x:%Y%m%d}.bi5").exists() and not (dst / f"{x:%Y%m%d}.err").exists()]
    log(f"{sym} {side}: kalan {len(todo)} gün")
    wait = 60
    for i, x in enumerate(todo, 1):
        u = URL.format(s=sym, y=x.year, m=x.month - 1, d=x.day, side=side)
        tries = 0
        while True:
            try:
                data = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}),
                                              timeout=60).read()
                (dst / f"{x:%Y%m%d}.bi5").write_bytes(data)
                wait = 60
                break
            except urllib.error.HTTPError as ex:
                if ex.code == 404:
                    (dst / f"{x:%Y%m%d}.bi5").write_bytes(b"")
                    break
                code = ex.code
            except Exception as ex:  # noqa: BLE001
                code = type(ex).__name__
            tries += 1
            # Dukascopy bazı tatil günlerinde 404 yerine kalıcı 503 döndürüyor (2016-01-01 ölçüldü) → 3 denemede geç
            if tries >= 3:
                (dst / f"{x:%Y%m%d}.err").write_text(str(code))
                log(f"atla {code} {sym} {side} {x} (3 deneme)")
                break
            log(f"engel {code} {sym} {side} {x} bekle {wait}s")
            time.sleep(wait)
            wait = min(wait * 2, 1800)
        if i % 100 == 0:
            log(f"{sym} {side}: {i}/{len(todo)} ({x})")
        time.sleep(PACE_S)
    errs = sorted(dst.glob("*.err"))
    log(f"{sym} {side}: BİTTİ (atlanan {len(errs)} gün; yeniden denemek için .err dosyalarını sil)")


def main() -> None:
    logf = OUT / f"indirme_{START:%Y%m%d}_{END:%Y%m%d}.log"
    OUT.mkdir(parents=True, exist_ok=True)

    def log(msg: str) -> None:
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True)
        with open(logf, "a") as f:
            f.write(line + "\n")

    only = os.getenv("DUKA_ONLY")
    kuyruk = [tuple(only.split(":"))] if only else KUYRUK
    for sym, side in kuyruk:
        indir(sym, side, log)


if __name__ == "__main__":
    main()

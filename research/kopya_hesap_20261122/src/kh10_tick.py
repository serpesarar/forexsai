"""KH-10 — scalper'lar Dukascopy tick verisiyle (PROTOCOL.md KH-10 ön kaydı).

Kullanım:
  .venv/bin/python -I research/kopya_hesap_20261122/src/kh10_tick.py indir   # yalnız işlem saatlerinin tick dosyaları
  .venv/bin/python -I research/kopya_hesap_20261122/src/kh10_tick.py olc
Tick dosyası: datafeed.dukascopy.com/datafeed/<SYM>/<YYYY>/<MM-1>/<DD>/<HH>h_ticks.bi5 (lzma, kayıt 20 bayt big-endian:
ms ofset u32, ask u32, bid u32, ask hacim f32, bid hacim f32; fiyat = tamsayı / ölçek). Zaman UTC.
"""
from __future__ import annotations

import http.client
import json
import lzma
import struct
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402
import kh09_kopya_duzeltilmis as K9  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
TICK = KOK / "data" / "tick"
HESAPLAR = {"2269966": ("XAU", "XAUUSD", 1000.0, "BreakZone Scalper"),
            "2361794": ("NDX", "USATECHIDXUSD", 1000.0, "AI Wall Street")}
MAKS_SURE_SN = 6 * 3600
GECIKME = [0, 1, 2, 5, 10, 30, 60]
N_BOOT = 5000
ISCI = 4
_TL = threading.local()


def islemler(h: str) -> pd.DataFrame:
    ens = HESAPLAR[h][0]
    poz = pd.read_parquet(K.POZ)
    g = poz[(poz["hesap"] == h) & (poz["symbol"].map(K.enstruman) == ens)].copy()
    bar = K.bar_yukle(ens)
    model, oran, tt = K9.hizala(g, bar)
    g = g.assign(u_gir=tt[0], u_cik=tt[1], model=model, hizalama=oran)
    return g


def saatler(g: pd.DataFrame) -> set[int]:
    s = set()
    for a, b in zip(g["u_gir"], g["u_cik"]):
        if b - a > MAKS_SURE_SN:
            continue
        for hs in range(a // 3600, (b + max(GECIKME) + 60) // 3600 + 1):
            s.add(hs)
    return s


def _baglanti() -> http.client.HTTPSConnection:
    c = getattr(_TL, "c", None)
    if c is None:
        c = _TL.c = http.client.HTTPSConnection("datafeed.dukascopy.com", timeout=120)
    return c


def _indir_bir(feed: str, saat: int) -> str:
    t = pd.Timestamp(saat * 3600, unit="s")
    yol = TICK / feed / f"{t:%Y%m%d_%H}.bi5"
    if yol.exists():
        return "var"
    url = f"/datafeed/{feed}/{t:%Y}/{t.month - 1:02d}/{t:%d}/{t:%H}h_ticks.bi5"
    bekle = 10
    for _ in range(6):
        try:
            c = _baglanti()
            c.request("GET", url, headers={"User-Agent": "Mozilla/5.0", "Connection": "keep-alive"})
            r = c.getresponse()
            govde = r.read()
            if r.status in (200, 404):
                yol.write_bytes(govde if r.status == 200 else b"")
                return str(r.status)
        except Exception:  # noqa: BLE001 — ağ hatasında yeniden dene
            _TL.c = None
        time.sleep(bekle)
        bekle = min(bekle * 2, 120)
    return "hata"


def indir() -> None:
    for h, (_, feed, _, ad) in HESAPLAR.items():
        g = islemler(h)
        s = sorted(saatler(g))
        (TICK / feed).mkdir(parents=True, exist_ok=True)
        print(ad, "model", g["model"].iat[0], "hizalama", round(g["hizalama"].iat[0], 3), "saat", len(s), flush=True)
        with ThreadPoolExecutor(ISCI) as ex:
            sonuc = list(ex.map(lambda x: _indir_bir(feed, x), s))
        print(ad, pd.Series(sonuc).value_counts().to_dict(), flush=True)


def tick_oku(feed: str, saat: int, olcek: float) -> np.ndarray:
    """(t_ms_utc, ask, bid) dizisi."""
    t = pd.Timestamp(saat * 3600, unit="s")
    ham = (TICK / feed / f"{t:%Y%m%d_%H}.bi5").read_bytes() if (TICK / feed / f"{t:%Y%m%d_%H}.bi5").exists() else b""
    if not ham:
        return np.empty((0, 3))
    veri = lzma.decompress(ham)
    k = np.frombuffer(veri, dtype=">u4").reshape(-1, 5)
    return np.column_stack([saat * 3600 * 1000 + k[:, 0].astype("int64"), k[:, 1] / olcek, k[:, 2] / olcek])


def olc() -> None:
    rng = np.random.default_rng(10)
    rapor = {}
    for h, (_, feed, olcek, ad) in HESAPLAR.items():
        g = islemler(h)
        g = g[(g["u_cik"] - g["u_gir"]) <= MAKS_SURE_SN].copy()
        s = sorted(saatler(g))
        parcalar = [tick_oku(feed, x, olcek) for x in s]
        tk = np.concatenate([p for p in parcalar if len(p)]) if parcalar else np.empty((0, 3))
        tk = tk[np.argsort(tk[:, 0], kind="stable")]
        tms, ask, bid = tk[:, 0], tk[:, 1], tk[:, 2]
        yon = np.where(g["side"] == "buy", 1, -1)
        ref = g["open_price"].to_numpy()
        kendi = yon * (g["close_price"].to_numpy() - ref) / ref * 1e4
        satir = {"n": len(g), "dislanan_uzun": int((islemler(h)["u_cik"] - islemler(h)["u_gir"] > MAKS_SURE_SN).sum()),
                 "kendi_bp": round(float(kendi.mean()), 3), "taban_fark_medyan": None, "gecikme": {}}
        gun = (g["u_gir"] // 86400).to_numpy()
        for d in GECIKME:
            ig = np.searchsorted(tms, (g["u_gir"].to_numpy() + d) * 1000)
            ic = np.searchsorted(tms, (g["u_cik"].to_numpy() + d) * 1000)
            ok = (ig < len(tms)) & (ic < len(tms))
            ig, ic = np.minimum(ig, len(tms) - 1), np.minimum(ic, len(tms) - 1)
            ok &= (tms[ig] - (g["u_gir"].to_numpy() + d) * 1000 < 120_000)  # 2 dk'dan uzak tick → veri yok say
            giris = np.where(yon > 0, ask[ig], bid[ig])
            cikis = np.where(yon > 0, bid[ic], ask[ic])
            r = np.where(ok, yon * (cikis - giris) / giris * 1e4, np.nan)
            m = ~np.isnan(r)
            yari = m.sum() // 2
            rr = r[m]
            gunler, ters = np.unique(gun[m], return_inverse=True)
            top, adet = np.bincount(ters, weights=rr), np.bincount(ters)
            sec = rng.integers(0, len(gunler), (N_BOOT, len(gunler)))
            p = float(((top[sec].sum(1) / adet[sec].sum(1)) > 0).mean())
            kayit = {"n": int(m.sum()), "ort_bp": round(float(rr.mean()), 3), "isabet": round(float((rr > 0).mean()), 3),
                     "P": round(p, 4), "yari1": round(float(rr[:yari].mean()), 3), "yari2": round(float(rr[yari:].mean()), 3),
                     "spread_bp_medyan": round(float(np.median((ask[ig] - bid[ig])[m] / bid[ig][m] * 1e4)), 2)}
            if d == 0:
                kayit["kendi_ile_korelasyon"] = round(float(np.corrcoef(rr, kendi[m])[0, 1]), 3)
                kayit["kendi_eksi_t0_bp"] = round(float((kendi[m] - rr).mean()), 3)
                satir["taban_fark_medyan"] = round(float(np.median(ref[m] - giris[m])), 4)
            satir["gecikme"][f"{d}sn"] = kayit
        esik = 1 - 0.05 / len(HESAPLAR)
        def gec(k: dict) -> bool:
            return k["ort_bp"] > 0 and k["P"] >= esik and k["yari1"] > 0 and k["yari2"] > 0
        g1, g5 = gec(satir["gecikme"]["1sn"]), gec(satir["gecikme"]["5sn"])
        satir["hukum"] = "B (kopyalanabilir)" if (g1 and g5) else ("C (yalnız 1 sn)" if g1 else "X")
        rapor[ad] = satir
    (KOK / "results" / "kh10_tick.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(rapor, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"indir": indir, "olc": olc}[sys.argv[1]]()

"""KH-03 giriş kenarı — PROTOCOL.md'deki donmuş tanımlar.

Her hesabın bizim enstrümanlarımızdaki (XAU, NDX, DAX, USOIL, majör FX) pozisyonları kendi 1m barlarımızla yeniden oynatılır:
- Gerçek (kopya): giriş = hesabın giriş dakikasından SONRAKİ 1m açılışı + gerçek spread (kopya gecikmesi), çıkış = hesabın
  çıkış zamanındaki ilk bar açılışı (en az 1 bar tutuş). Getiri bp, spread dahil.
- Plasebo: aynı sembol/yön/tutuş, giriş aynı ISO haftasında rastgele iş günü + aynı saat + rastgele dakika (200 tekrar).
- Ters: aynı zamanlar, ters yön.
Saat ekseni: broker sunucu saati → UTC ofseti hesap×enstrüman başına fiyat hizalamasıyla seçilir (sabit −5…+5 sa ya da
"New York + 7" modeli); hizalama < %90 ise o hesap×enstrüman dışarıda kalır.
B: fark (gerçek − plasebo) > 0 ∧ gün bloklu bootstrap P ≥ 1 − 0,10/N_test ∧ iki kronolojik yarı > 0 ∧ spread ×1,5'te gerçek > 0.

Kullanım: .venv/bin/python -I research/kopya_hesap_20261122/src/kh03_giris_kenari.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
ROOT = KOK.parents[1]
POZ = KOK / "data" / "pozisyonlar.parquet"
CIKTI = KOK / "results"

N_PLASEBO = 200
N_BOOT = 5000
MIN_POZ = 150
HIZA_MIN = 0.90
ALFA = 0.10
SPREAD_STRES = 1.5
MAKS_BOSLUK_SN = 600  # giriş barı istenen dakikadan bu kadar uzaksa (seans kapalı) pozisyon atılır
TOHUM = 20261122
NY = ZoneInfo("America/New_York")

KAYNAK = {
    "XAU": ("research/fibo_altin_bolge_20261116/cache/XAU_1m_raw.parquet", "ask_open"),
    "DAX": ("research/fibo_altin_bolge_20261116/cache/DAX_1m_raw.parquet", "ask_open"),
    "NDX": ("research/nom_20261113/data/ndx_1m_v3_duka.parquet", "spr"),
    "OIL": ("research/haber_derin_20261105/data/OILb_1m.parquet", "ask_open"),
    **{p: (f"research/fx_yuksek_isabet_20261120/data/duka_{p}_1m.parquet", "a_o")
       for p in ("EURUSD", "GBPUSD", "AUDUSD", "USDCAD")},
}
ESLE = [(r"^XAUUSD", "XAU"), (r"^(USTEC|NDX|NAS100|US100)", "NDX"), (r"^(DE40|GDAXI|GER40|DE30)", "DAX"),
        (r"^(XTIUSD|USOIL|WTI|SpotCrude)", "OIL"), (r"^EURUSD", "EURUSD"), (r"^GBPUSD", "GBPUSD"),
        (r"^AUDUSD", "AUDUSD"), (r"^USDCAD", "USDCAD")]


def enstruman(sembol: str) -> str | None:
    for desen, ad in ESLE:
        if re.match(desen, sembol, re.I):
            return ad
    return None


def bar_yukle(ad: str) -> pd.DataFrame:
    yol, ask = KAYNAK[ad]
    d = pd.read_parquet(ROOT / yol).rename(columns={"o": "open", "h": "high", "l": "low", "c": "close"})
    spr = d[ask] if ask == "spr" else d[ask] - d["open"]
    spr = spr.where(spr > 0)
    d = pd.DataFrame({"t": d["t"].astype("int64"), "open": d["open"], "high": d["high"], "low": d["low"],
                      "close": d["close"], "spr": spr.fillna(spr.median())})
    return d.drop_duplicates("t").sort_values("t").reset_index(drop=True)


def ny7_ofset_sn(t_sunucu: np.ndarray) -> np.ndarray:
    """'New York + 7' sunucusu: UTC = sunucu − (2 sa kış / 3 sa ABD yaz saati)."""
    yaklasik = pd.to_datetime(t_sunucu - 2 * 3600, unit="s", utc=True)
    yaz = np.array([x.astimezone(NY).dst().total_seconds() > 0 for x in yaklasik])
    return np.where(yaz, 3 * 3600, 2 * 3600)


def hizala(p: pd.DataFrame, bar: pd.DataFrame) -> tuple[str, float, np.ndarray]:
    """En iyi saat modeli; dönüş (model, hizalama oranı, UTC giriş/çıkış dizisi)."""
    t_ac = p["open_time"].astype("int64").to_numpy() // 10**9
    t_kap = p["close_time"].astype("int64").to_numpy() // 10**9
    adaylar = {f"sabit{h:+d}": np.full(len(p), h * 3600) for h in range(-5, 6)}
    adaylar["ny7"] = ny7_ofset_sn(t_ac)
    bt = bar["t"].to_numpy()
    tol = np.maximum(2 * bar["spr"].median(), 3e-4 * p["open_price"].to_numpy())
    en_iyi = ("", -1.0, None)
    for ad, ofs in adaylar.items():
        u = (t_ac - ofs) // 60 * 60
        i = np.searchsorted(bt, u)
        ok = (i < len(bt)) & (bt[np.minimum(i, len(bt) - 1)] == u)
        if ok.sum() < 0.5 * len(p):
            continue
        j = np.minimum(i, len(bt) - 1)
        orta = (bar["high"].to_numpy()[j] + bar["low"].to_numpy()[j]) / 2
        taban = np.median((p["open_price"].to_numpy() - orta)[ok])  # broker/besleme fiyat tabanı farkı
        x = p["open_price"].to_numpy() - taban
        icinde = ok & (x >= bar["low"].to_numpy()[j] - tol) & (x <= bar["high"].to_numpy()[j] + tol)
        oran = icinde.sum() / len(p)
        if oran > en_iyi[1]:
            en_iyi = (ad, oran, np.stack([t_ac - ofs, t_kap - ofs]))
    return en_iyi


def getiri(bar: pd.DataFrame, t_giris: np.ndarray, tutus_bar: np.ndarray, yon: np.ndarray, k: float) -> np.ndarray:
    """Sonraki bar açılışından gir, tutus_bar bar sonra açılışta çık; bp, spread×k dahil. Geçersiz → NaN."""
    bt, op, sp = bar["t"].to_numpy(), bar["open"].to_numpy(), bar["spr"].to_numpy() * k
    i = np.searchsorted(bt, t_giris // 60 * 60 + 60)
    j = i + np.maximum(tutus_bar, 1)
    gecerli = (j < len(bt)) & (np.abs(bt[np.minimum(i, len(bt) - 1)] - (t_giris // 60 * 60 + 60)) <= MAKS_BOSLUK_SN)
    i, j = np.minimum(i, len(bt) - 1), np.minimum(j, len(bt) - 1)
    giris = np.where(yon > 0, op[i] + sp[i], op[i])
    cikis = np.where(yon > 0, op[j], op[j] + sp[j])
    r = yon * (cikis - giris) / op[i] * 1e4
    return np.where(gecerli, r, np.nan)


def plasebo(bar: pd.DataFrame, t_giris: np.ndarray, tutus_bar: np.ndarray, yon: np.ndarray, rng) -> np.ndarray:
    gun = pd.to_datetime(t_giris, unit="s", utc=True)
    pazartesi = (gun.normalize() - pd.to_timedelta(gun.weekday, unit="D")).astype("int64").to_numpy() // 10**9
    saat = gun.hour.to_numpy() * 3600
    ort = np.full(len(t_giris), np.nan)
    toplam, adet = np.zeros(len(t_giris)), np.zeros(len(t_giris))
    for _ in range(N_PLASEBO):
        t = pazartesi + rng.integers(0, 5, len(t_giris)) * 86400 + saat + rng.integers(0, 60, len(t_giris)) * 60
        r = getiri(bar, t - 60, tutus_bar, yon, 1.0)  # getiri() sonraki bara geçtiği için bir dakika geri
        m = ~np.isnan(r)
        toplam[m] += r[m]
        adet[m] += 1
    ort[adet > 0] = toplam[adet > 0] / adet[adet > 0]
    return ort


def bootstrap_p(fark: np.ndarray, gun: np.ndarray, rng) -> float:
    gunler, ters = np.unique(gun, return_inverse=True)
    toplam = np.bincount(ters, weights=fark)
    adet = np.bincount(ters)
    secim = rng.integers(0, len(gunler), (N_BOOT, len(gunler)))
    ort = toplam[secim].sum(1) / adet[secim].sum(1)
    return float((ort > 0).mean())


def hesap_olc(p: pd.DataFrame, barlar: dict, rng) -> tuple[pd.DataFrame, list[dict]]:
    satirlar, hiza = [], []
    for ens, g in p.groupby("ens"):
        bar = barlar[ens]
        g = g[(g["open_time"] >= pd.to_datetime(bar["t"].iloc[0], unit="s")) &
              (g["close_time"] <= pd.to_datetime(bar["t"].iloc[-1], unit="s"))]
        if len(g) < 20:
            continue
        model, oran, tt = hizala(g, bar)
        hiza.append({"ens": ens, "n": len(g), "model": model, "hizalama": round(oran, 3)})
        if oran < HIZA_MIN:
            continue
        yon = np.where(g["side"] == "buy", 1, -1)
        tutus = np.maximum((tt[1] // 60 - tt[0] // 60).astype(int), 1)
        g = g.assign(t_utc=tt[0], gercek=getiri(bar, tt[0], tutus, yon, 1.0),
                     gercek_stres=getiri(bar, tt[0], tutus, yon, SPREAD_STRES),
                     ters=getiri(bar, tt[0], tutus, -yon, 1.0), plasebo=plasebo(bar, tt[0], tutus, yon, rng),
                     kendi_bp=yon * (g["close_price"] - g["open_price"]) / g["open_price"] * 1e4)
        satirlar.append(g)
    return (pd.concat(satirlar) if satirlar else pd.DataFrame()), hiza


def hukum(d: pd.DataFrame, n_test: int, rng) -> dict:
    d = d.dropna(subset=["gercek", "plasebo"]).sort_values("t_utc")
    fark = (d["gercek"] - d["plasebo"]).to_numpy()
    gun = (d["t_utc"] // 86400).to_numpy()
    yari = len(d) // 2
    p = bootstrap_p(fark, gun, rng)
    sonuc = {"n": len(d), "gun": int(len(np.unique(gun))), "kendi_bp": d["kendi_bp"].mean(), "gercek_bp": d["gercek"].mean(),
             "plasebo_bp": d["plasebo"].mean(), "fark_bp": fark.mean(), "ters_bp": d["ters"].mean(),
             "gercek_stres_bp": d["gercek_stres"].mean(), "P_fark_pozitif": p,
             "yari1_fark": fark[:yari].mean(), "yari2_fark": fark[yari:].mean(), "esik_P": 1 - ALFA / n_test}
    gecti = (sonuc["fark_bp"] > 0 and p >= sonuc["esik_P"] and sonuc["yari1_fark"] > 0 and sonuc["yari2_fark"] > 0
             and sonuc["gercek_stres_bp"] > 0)
    sonuc["hukum"] = "B" if gecti else "X"
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in sonuc.items()}


if __name__ == "__main__":
    rng = np.random.default_rng(TOHUM)
    poz = pd.read_parquet(POZ)
    poz["ens"] = poz["symbol"].map(enstruman)
    poz = poz[poz["ens"].notna() & poz["close_time"].notna()]
    uygun = poz.groupby("hesap").size()
    uygun = uygun[uygun >= MIN_POZ].index.tolist()
    barlar = {e: bar_yukle(e) for e in poz.loc[poz["hesap"].isin(uygun), "ens"].unique()}
    olc, hizalar = {}, {}
    for h in uygun:
        d, hz = hesap_olc(poz[poz["hesap"] == h], barlar, rng)
        hizalar[h] = hz
        if len(d) >= MIN_POZ:
            olc[h] = d
    n_test = max(len(olc), 1)
    rapor = {"n_test": n_test, "hizalama": hizalar, "hesap": {}, "hesap_ens": {}}
    for h, d in olc.items():
        rapor["hesap"][h] = hukum(d, n_test, rng)
        rapor["hesap_ens"][h] = {e: hukum(g, n_test, rng) for e, g in d.groupby("ens") if len(g) >= 50}
        d.to_parquet(CIKTI / f"kh03_islemler_{h}.parquet")
    (CIKTI / "kh03_sonuc.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps(rapor, ensure_ascii=False, indent=1, default=str))

"""KH-12 — klon strateji AKK (altın kırılım kopyası), PROTOCOL.md KH-12 ön kaydı.

Sinyal (k−1 kapanışında): kapanış > önceki 60 barın tepesi ∧ kapanış > EMA240 → AL; ayna SAT. Giriş k açılışı + gerçek spread.
Aynı anda tek pozisyon. Çıkış geometrileri Soma + CWDT XAU işlemlerinden (birleşik medyan, $ birimi — KH-11'de $ CV'si ATR'den düşük):
G1 SL+TP (güvenlik tavanı 1 gün), G2 yalnız zaman, G3 SL+zaman. Aynı barda SL ve TP → SL.
Dönem: KEŞİF 2018–2021, TEST 2022–2023, KASA 2024-01 → 2026-11-13. Tabanlar: trend-yalnız rastgele dakika, hep AL rastgele dakika.
Duyarlılık (hükme girmez, ön kayıt sonrası eklendi): mesafeler fiyatın bp'si olarak ölçeklenmiş; trend EMA1440.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402
import kh05_ornek_islemler as O  # noqa: E402
import kh09_kopya_duzeltilmis as K9  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
N_KIRILIM = 60
EMA_N = 240
GUVENLIK_TAVAN_SN = 86400
DONEM = [("KEŞİF", "2018-01-01", "2022-01-01"), ("TEST", "2022-01-01", "2024-01-01"), ("KASA", "2024-01-01", "2026-11-14")]
N_BOOT = 5000
ESIK_P = 1 - 0.05 / 3


def geometri() -> dict:
    """Soma (2268766) + CWDT (2347514) XAU: zararlı SL mesafesi, TP mesafesi ($), tutuş (sn) birleşik medyanları."""
    poz = pd.read_parquet(K.POZ)
    bar = K.bar_yukle("XAU")
    parca = []
    for h in ("2268766", "2347514"):
        p = poz[(poz["hesap"] == h) & poz["symbol"].str.upper().str.startswith("XAUUSD")].copy()
        p = O.cikis_tipleri(h, p["grup"].iat[0], p)
        p = p[(p["open_time"] >= pd.to_datetime(bar["t"].iloc[0], unit="s")) & (p["close_time"] <= pd.to_datetime(bar["t"].iloc[-1], unit="s"))]
        _, _, tt = K9.hizala(p, bar)
        parca.append(p.assign(sure=tt[1] - tt[0]))
    p = pd.concat(parca)
    yon = np.where(p["side"] == "buy", 1, -1)
    mesafe = yon * (p["seviye"] - p["open_price"])
    sl = float((-mesafe[(p["tip"] == "SL") & (p["net"] < 0)]).median())
    tp = float(mesafe[p["tip"] == "TP"].median())
    sure = float(p["sure"].median())
    fiyat = float(p["open_price"].median())
    return {"SL_$": round(sl, 2), "TP_$": round(tp, 2), "sure_sn": int(sure), "ref_fiyat": round(fiyat, 1)}


def bar_hazirla(ema_n: int) -> pd.DataFrame:
    d = pd.read_parquet(K.ROOT / K.KAYNAK["XAU"][0])
    spr = (d["ask_open"] - d["open"]).where(lambda s: s > 0)
    d = pd.DataFrame({"t": d["t"].astype("int64"), "o": d["open"], "h": d["high"], "l": d["low"], "c": d["close"],
                      "s": spr.fillna(spr.median())}).drop_duplicates("t").sort_values("t").reset_index(drop=True)
    c = d["c"]
    ust = d["h"].rolling(N_KIRILIM).max().shift(1)   # k−1 kapanışı, k−2..k−1−N tepesi ile (k−1'de bakıldığında)
    alt = d["l"].rolling(N_KIRILIM).min().shift(1)
    ema = c.ewm(span=ema_n, adjust=False).mean()
    sinyal = np.where((c > ust) & (c > ema), 1, np.where((c < alt) & (c < ema), -1, 0))
    d["sinyal_sonraki"] = pd.Series(sinyal).shift(1).fillna(0).astype(int)  # k barında işlem açılır
    d["trend_sonraki"] = pd.Series(np.where(c > ema, 1, -1)).shift(1).fillna(0).astype(int)
    return d


def islem(d: dict, i: int, yon: int, g: dict, mod: str, spr_k: float, olcek: float) -> tuple[float, int]:
    """i barının açılışında gir; (bp, çıkış bar indeksi)."""
    t, o, h, l, s = d["t"], d["o"], d["h"], d["l"], d["s"] * spr_k
    giris = o[i] + s[i] if yon > 0 else o[i]
    sl, tp = g["SL_$"] * olcek, g["TP_$"] * olcek
    tavan = t[i] + (g["sure_sn"] if mod in ("G2", "G3") else GUVENLIK_TAVAN_SN)
    j_son = min(np.searchsorted(t, tavan), len(t) - 1)
    if mod in ("G1", "G3"):
        hh, ll, ss = h[i:j_son], l[i:j_son], s[i:j_son]
        if yon > 0:
            sl_v, tp_v = ll <= giris - sl, (hh >= giris + tp) if mod == "G1" else np.zeros(len(hh), bool)
        else:
            sl_v, tp_v = hh + ss >= giris + sl, (ll + ss <= giris - tp) if mod == "G1" else np.zeros(len(hh), bool)
        a = np.flatnonzero(sl_v)
        b = np.flatnonzero(tp_v)
        a0, b0 = (a[0] if len(a) else 10**9), (b[0] if len(b) else 10**9)
        if a0 < 10**9 and a0 <= b0:
            return -sl / giris * 1e4, i + a0
        if b0 < 10**9:
            return tp / giris * 1e4, i + b0
    cikis = o[j_son] if yon > 0 else o[j_son] + s[j_son]
    return yon * (cikis - giris) / giris * 1e4, j_son


def kosu(df: pd.DataFrame, g: dict, mod: str, spr_k: float = 1.0, bp_olcek: bool = False) -> pd.DataFrame:
    d = {k: df[k].to_numpy() for k in ("t", "o", "h", "l", "s")}
    sig = df["sinyal_sonraki"].to_numpy()
    adaylar = np.flatnonzero(sig != 0)
    out, serbest = [], -1
    for i in adaylar:
        if i <= serbest:
            continue
        olcek = d["o"][i] / g["ref_fiyat"] if bp_olcek else 1.0
        r, j = islem(d, i, int(sig[i]), g, mod, spr_k, olcek)
        out.append((d["t"][i], int(sig[i]), r))
        serbest = j
    return pd.DataFrame(out, columns=["t", "yon", "bp"])


def taban(df: pd.DataFrame, g: dict, mod: str, n: int, tur: str, rng) -> pd.DataFrame:
    d = {k: df[k].to_numpy() for k in ("t", "o", "h", "l", "s")}
    idx = np.sort(rng.choice(np.arange(N_KIRILIM + EMA_N, len(df) - 2000), n, replace=False))
    yon = df["trend_sonraki"].to_numpy()[idx] if tur == "trend" else np.ones(n, int)
    r = [islem(d, i, int(y), g, mod, 1.0, 1.0)[0] for i, y in zip(idx, yon)]
    return pd.DataFrame({"t": d["t"][idx], "yon": yon, "bp": r})


def istat(x: pd.DataFrame, rng) -> dict:
    if len(x) < 10:
        return {"n": int(len(x))}
    gun = (x["t"] // 86400).to_numpy()
    u, inv = np.unique(gun, return_inverse=True)
    top, adet = np.bincount(inv, weights=x["bp"].to_numpy()), np.bincount(inv)
    sec = rng.integers(0, len(u), (N_BOOT, len(u)))
    p = float(((top[sec].sum(1) / adet[sec].sum(1)) > 0).mean())
    yari = len(x) // 2
    return {"n": int(len(x)), "ort_bp": round(float(x["bp"].mean()), 2), "isabet": round(float((x["bp"] > 0).mean()), 3),
            "P": round(p, 4), "yari1": round(float(x["bp"].iloc[:yari].mean()), 2), "yari2": round(float(x["bp"].iloc[yari:].mean()), 2),
            "toplam_bp": round(float(x["bp"].sum()), 0)}


def donemle(x: pd.DataFrame) -> dict:
    out = {}
    for ad, a, b in DONEM:
        ta, tb = pd.Timestamp(a).timestamp(), pd.Timestamp(b).timestamp()
        out[ad] = x[(x["t"] >= ta) & (x["t"] < tb)]
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(12)
    g = geometri()
    print("geometri", g, flush=True)
    df = bar_hazirla(EMA_N)
    rapor = {"geometri": g, "ana": {}, "duyarlilik": {}}
    for mod in ("G1", "G2", "G3"):
        x = kosu(df, g, mod)
        xs = kosu(df, g, mod, spr_k=1.5)
        dx, ds = donemle(x), donemle(xs)
        kayit = {}
        for ad in dx:
            n = len(dx[ad])
            kayit[ad] = {"AKK": istat(dx[ad], rng), "spread1.5": istat(ds[ad], rng)}
            if ad == "TEST" and n:
                alt = df[(df["t"] >= pd.Timestamp("2022-01-01").timestamp()) & (df["t"] < pd.Timestamp("2024-01-01").timestamp())].reset_index(drop=True)
                kayit[ad]["trend_yalniz"] = istat(taban(alt, g, mod, min(n, 3000), "trend", rng), rng)
                kayit[ad]["hep_al"] = istat(taban(alt, g, mod, min(n, 3000), "al", rng), rng)
        te = kayit["TEST"]
        gecti = (te["AKK"].get("ort_bp", -1) > 0 and te["AKK"]["ort_bp"] > te["trend_yalniz"].get("ort_bp", 9e9)
                 and te["AKK"]["P"] >= ESIK_P and te["AKK"]["yari1"] > 0 and te["AKK"]["yari2"] > 0
                 and kayit["KEŞİF"]["AKK"].get("ort_bp", -1) > 0 and te["spread1.5"].get("ort_bp", -1) > 0)
        kayit["hukum"] = "B" if gecti else "X"
        rapor["ana"][mod] = kayit
        print(mod, json.dumps(kayit, ensure_ascii=False), flush=True)
    for ad, (bp_olcek, ema_n) in {"bp_olcekli": (True, EMA_N), "ema1440": (False, 1440)}.items():
        dfx = df if ema_n == EMA_N else bar_hazirla(ema_n)
        rapor["duyarlilik"][ad] = {}
        for mod in ("G1", "G2", "G3"):
            dx = donemle(kosu(dfx, g, mod, bp_olcek=bp_olcek))
            rapor["duyarlilik"][ad][mod] = {k: istat(v, rng) for k, v in dx.items()}
        print("duyarlılık", ad, json.dumps(rapor["duyarlilik"][ad], ensure_ascii=False), flush=True)
    (KOK / "results" / "kh12_akk.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")

"""KH-09 — KH-03'ün hata düzeltmeli yeniden koşusu (KH-08 denetiminde bulunan üç uygulama hatası).

Düzeltmeler (ölçütler KH-03 ile AYNI; yalnız uygulama hataları):
 1. Saat: broker sunucuları AB yaz saati tarihlerinde geçiyor (EET/EEST, UTC+2/+3). Aday modeller: "eet", "ny7", sabit −5…+5.
 2. Tutuş: çıkış bar SAYISIYLA değil ZAMANLA bulunur (çıkış dakikasından sonraki ilk bar açılışı, en az giriş+1 bar).
    Eskiden hafta sonu/seans boşluğuna denk gelen uzun işlemlerde çıkış geç bir zamana kayıyordu. Plasebo da aynı süreyi zamanla korur.
 3. Kırılım ölçüsü: hesap ve rastgele dakika için AYNI tanım — girişten önceki barın kapanışı, ondan önceki N barın tepesinin
    üstünde (alış) / dibinin altında (satış). Broker ask fiyatı kullanılmaz.
Çıktı: results/kh09_sonuc.json, results/kh09_ozet.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402
import kh05_ornek_islemler as O  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
EET = ZoneInfo("Europe/Athens")
HESAPLAR = {"2269966": "BreakZone Scalper", "2361794": "AI Wall Street", "2268766": "Soma PureGold",
            "2347514": "CWDT BAXP", "2111391": "TirolRisk"}
LOOKBACK = [5, 15, 60, 240]


def eet_ofset_sn(t_sunucu: np.ndarray) -> np.ndarray:
    yaklasik = pd.to_datetime(t_sunucu - 2 * 3600, unit="s", utc=True)
    return np.array([x.astimezone(EET).utcoffset().total_seconds() for x in yaklasik]).astype("int64")


def adim(bt: np.ndarray) -> int:
    """Bar aralığı (sn): 1m veride 60 (eski davranış birebir), M5 yedeğinde 300 (KH-18)."""
    return int(np.median(np.diff(bt[: min(len(bt), 5000)]))) if len(bt) > 2 else 60


def hizala(p: pd.DataFrame, bar: pd.DataFrame) -> tuple[str, float, np.ndarray]:
    t_ac = p["open_time"].astype("int64").to_numpy() // 10**9
    t_kap = p["close_time"].astype("int64").to_numpy() // 10**9
    adaylar = {f"sabit{h:+d}": np.full(len(p), h * 3600) for h in range(-5, 6)}
    adaylar["ny7"] = K.ny7_ofset_sn(t_ac)
    adaylar["eet"] = eet_ofset_sn(t_ac)
    bt, hi, lo = bar["t"].to_numpy(), bar["high"].to_numpy(), bar["low"].to_numpy()
    tol = np.maximum(2 * bar["spr"].median(), 3e-4 * p["open_price"].to_numpy())
    st = adim(bt)
    en_iyi = ("", -1.0, None)
    for ad, ofs in adaylar.items():
        ua, uk = (t_ac - ofs) // st * st, (t_kap - ofs) // st * st
        ia, ik = np.searchsorted(bt, ua), np.searchsorted(bt, uk)
        ja, jk = np.minimum(ia, len(bt) - 1), np.minimum(ik, len(bt) - 1)
        oka, okk = (ia < len(bt)) & (bt[ja] == ua), (ik < len(bt)) & (bt[jk] == uk)
        if oka.sum() < 0.5 * len(p):
            continue
        taban = np.median((p["open_price"].to_numpy() - (hi[ja] + lo[ja]) / 2)[oka])
        xa, xk = p["open_price"].to_numpy() - taban, p["close_price"].to_numpy() - taban
        ic = oka & okk & (xa >= lo[ja] - tol) & (xa <= hi[ja] + tol) & (xk >= lo[jk] - tol) & (xk <= hi[jk] + tol)
        oran = ic.mean()
        if oran > en_iyi[1]:
            en_iyi = (ad, float(oran), np.stack([t_ac - ofs, t_kap - ofs]))
    return en_iyi


def getiri(bar: pd.DataFrame, t_gir: np.ndarray, t_cik: np.ndarray, yon: np.ndarray, k: float) -> np.ndarray:
    bt, op, sp = bar["t"].to_numpy(), bar["open"].to_numpy(), bar["spr"].to_numpy() * k
    st = adim(bt)
    hedef = t_gir // st * st + st                      # girişten SONRA açılan ilk bar (1m: +1 dk; M5: sonraki 5 dk açılışı)
    i = np.searchsorted(bt, hedef)
    j = np.maximum(np.searchsorted(bt, t_cik // st * st + st), i + 1)
    gecerli = (j < len(bt)) & (i < len(bt))
    i, j = np.minimum(i, len(bt) - 1), np.minimum(j, len(bt) - 1)
    gecerli &= np.abs(bt[i] - hedef) <= K.MAKS_BOSLUK_SN
    giris = np.where(yon > 0, op[i] + sp[i], op[i])
    cikis = np.where(yon > 0, op[j], op[j] + sp[j])
    return np.where(gecerli, yon * (cikis - giris) / op[i] * 1e4, np.nan)


def plasebo(bar: pd.DataFrame, t_gir: np.ndarray, sure: np.ndarray, yon: np.ndarray, rng) -> np.ndarray:
    gun = pd.to_datetime(t_gir, unit="s", utc=True)
    pzt = (gun.normalize() - pd.to_timedelta(gun.weekday, unit="D")).astype("int64").to_numpy() // 10**9
    saat = gun.hour.to_numpy() * 3600
    top, adet = np.zeros(len(t_gir)), np.zeros(len(t_gir))
    for _ in range(K.N_PLASEBO):
        t = pzt + rng.integers(0, 5, len(t_gir)) * 86400 + saat + rng.integers(0, 60, len(t_gir)) * 60 - 60
        r = getiri(bar, t, t + sure, yon, 1.0)
        m = ~np.isnan(r)
        top[m] += r[m]
        adet[m] += 1
    return np.where(adet > 0, top / np.maximum(adet, 1), np.nan)


def kirilim(bar: pd.DataFrame, u: np.ndarray, yon: np.ndarray, rng) -> dict:
    bt, hi, lo, cl = (bar[c].to_numpy() for c in ("t", "high", "low", "close"))
    k = np.searchsorted(bt, u // 60 * 60)
    m = (k > max(LOOKBACK) + 1) & (k < len(bt))
    k, yon = k[m], yon[m]
    rk = rng.integers(max(LOOKBACK) + 2, len(bt) - 1, 5000)
    out = {}
    for n in LOOKBACK:
        def oran(idx: np.ndarray, y: np.ndarray | None) -> float:
            ref = cl[idx - 1]
            ust = np.array([hi[i - 1 - n:i - 1].max() for i in idx])
            alt = np.array([lo[i - 1 - n:i - 1].min() for i in idx])
            if y is None:
                return float(((ref > ust).mean() + (ref < alt).mean()) / 2)
            return float(np.where(y > 0, ref > ust, ref < alt).mean())
        out[f"{n}dk"] = {"hesap": round(oran(k, yon), 3), "rastgele": round(oran(rk, None), 3)}
    return out


EMA_N = 240


def trend_yon(bar: pd.DataFrame, u: np.ndarray) -> np.ndarray:
    """Girişten önceki barın kapanışı 240 barlık (≈4 sa) EMA'nın üstündeyse +1, altındaysa −1."""
    if "ema" not in bar:
        bar["ema"] = pd.Series(bar["close"].to_numpy()).ewm(span=EMA_N, adjust=False).mean().to_numpy()
    k = np.clip(np.searchsorted(bar["t"].to_numpy(), u // 60 * 60) - 1, 0, len(bar) - 1)
    return np.where(bar["close"].to_numpy()[k] > bar["ema"].to_numpy()[k], 1, -1)


def hesap_olc(h: str, poz: pd.DataFrame, barlar: dict, rng) -> tuple[pd.DataFrame, list]:
    p = poz[poz["hesap"] == h].copy()
    p["ens"] = p["symbol"].map(K.enstruman)
    parca, hiza = [], []
    for ens, g in p[p["ens"].notna()].groupby("ens"):
        bar = barlar[ens]
        g = g[(g["open_time"] >= pd.to_datetime(bar["t"].iloc[0], unit="s")) &
              (g["close_time"] <= pd.to_datetime(bar["t"].iloc[-1], unit="s"))]
        if len(g) < 20:
            continue
        model, oran, tt = hizala(g, bar)
        kayit = {"ens": ens, "n": len(g), "model": model, "hizalama_giris_cikis": round(oran, 3)}
        hiza.append(kayit)
        if oran < K.HIZA_MIN:
            continue
        yon = np.where(g["side"] == "buy", 1, -1)
        sure = tt[1] - tt[0]
        kayit["kirilim"] = kirilim(bar, tt[0], yon, rng)
        ty = trend_yon(bar, tt[0])
        parca.append(g.assign(t_utc=tt[0], gercek=getiri(bar, tt[0], tt[1], yon, 1.0),
                              trend_kurali=getiri(bar, tt[0], tt[1], ty, 1.0), trend_uyum=(ty == yon),
                              hep_alis=getiri(bar, tt[0], tt[1], np.ones_like(yon), 1.0),
                              gercek_stres=getiri(bar, tt[0], tt[1], yon, K.SPREAD_STRES),
                              ters=getiri(bar, tt[0], tt[1], -yon, 1.0), plasebo=plasebo(bar, tt[0], sure, yon, rng),
                              kendi_bp=yon * (g["close_price"] - g["open_price"]) / g["open_price"] * 1e4))
    return (pd.concat(parca) if parca else pd.DataFrame()), hiza


if __name__ == "__main__":
    rng = np.random.default_rng(K.TOHUM)
    poz = pd.read_parquet(K.POZ)
    barlar = {e: K.bar_yukle(e) for e in K.KAYNAK}
    olc, hiza = {}, {}
    for h in HESAPLAR:
        d, hz = hesap_olc(h, poz, barlar, rng)
        hiza[h] = hz
        if len(d) >= K.MIN_POZ:
            olc[h] = d
    n_test = len(olc)
    rapor = {"n_test": n_test, "hizalama": hiza, "hesap": {}, "hesap_ens": {}}
    for h, d in olc.items():
        rapor["hesap"][h] = K.hukum(d, n_test, rng)
        rapor["hesap_ens"][h] = {e: K.hukum(g, n_test, rng) for e, g in d.groupby("ens") if len(g) >= 50}
        d.to_parquet(KOK / "results" / f"kh09_islemler_{h}.parquet")
    (KOK / "results" / "kh09_sonuc.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    for h, hz in hiza.items():
        print(HESAPLAR[h], [(x["ens"], x["n"], x["model"], x["hizalama_giris_cikis"]) for x in hz])
    for h, r in rapor["hesap"].items():
        print(HESAPLAR[h], {k: r[k] for k in ("n", "kendi_bp", "gercek_bp", "plasebo_bp", "fark_bp", "P_fark_pozitif",
                                             "yari1_fark", "yari2_fark", "gercek_stres_bp", "ters_bp", "hukum")})
    for h, e in rapor["hesap_ens"].items():
        for ens, r in e.items():
            print("  ", HESAPLAR[h], ens, {k: r[k] for k in ("n", "kendi_bp", "gercek_bp", "plasebo_bp", "fark_bp", "P_fark_pozitif", "hukum")})
    for h, d in olc.items():
        for ens, g in d.groupby("ens"):
            print("  yön", HESAPLAR[h], ens, len(g), "hesap", round(g["gercek"].mean(), 2), "trend kuralı",
                  round(g["trend_kurali"].mean(), 2), "hep alış", round(g["hep_alis"].mean(), 2), "trend uyumu",
                  round(g["trend_uyum"].mean(), 2), "| trendle aynı", round(g.loc[g.trend_uyum, "gercek"].mean(), 2),
                  "trende ters", round(g.loc[~g.trend_uyum, "gercek"].mean(), 2), "alış", round(g.loc[g.side == "buy", "gercek"].mean(), 2),
                  "satış", round(g.loc[g.side == "sell", "gercek"].mean(), 2))
    for h, hz in hiza.items():
        for x in hz:
            if "kirilim" in x:
                print("  kırılım", HESAPLAR[h], x["ens"], x["kirilim"])

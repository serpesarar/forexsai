"""KH-08 — Katman 1 yeniden doğrulama: "profilde kârlı, bizde neden değil?" (betimleyici + hata avı).

Her hesap × enstrüman için:
 A. Saat ekseni: ay ay hizalama oranı (giriş VE çıkış fiyatı bizim 1m barın [low, high] içinde mi), ny7 vs sabit ofsetler.
 B. Fiyat tabanı: broker − Dukascopy farkı ay ay (kayıyor mu).
 C. Getiri ayrıştırması (bp, işlem başı ort.):
    c0 sağlayıcının kendi fiyatları (spread'i zaten ödemiş)
    c1 bizim barlarda AYNI dakika (giriş/çıkış dakikasının kapanışı), spread'siz  → veri uyumu
    c2 c1 + spread
    c3 giriş 1 dk gecikmeli (sonraki bar açılışı) + spread, çıkış sağlayıcının çıkış dakikası kapanışı
    c4 KH-03 kopyası: giriş sonraki bar açılışı, çıkış çıkıştan sonraki ilk bar açılışı, min 1 bar, + spread
 D. Seans (giriş UTC saati): Asya 00–07, Londra 07–13, NY 13–21, Geç 21–24 — c0 ve c4.
 E. Profil: tutuş dağılımı, yön, sinyal başına pozisyon, N dk kırılım oranı (gerçek vs rastgele dakika),
    zararlı SL çıkışlarının stop mesafesi, TP mesafesi.
Çıktı: results/kh08_dogrulama.md
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402
import kh05_ornek_islemler as O  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
HESAPLAR = {"2269966": "BreakZone Scalper", "2361794": "AI Wall Street", "2268766": "Soma PureGold",
            "2347514": "CWDT BAXP", "2111391": "TirolRisk"}
LOOKBACK = [5, 15, 30, 60, 240]
SEANS = [(0, 7, "Asya"), (7, 13, "Londra"), (13, 21, "New York"), (21, 24, "Geç")]


def ofset_model(ad: str, t: np.ndarray) -> np.ndarray:
    return K.ny7_ofset_sn(t) if ad == "ny7" else np.full(len(t), int(ad.replace("sabit", "")) * 3600)


def bar_idx(bt: np.ndarray, u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    i = np.searchsorted(bt, u // 60 * 60)
    j = np.minimum(i, len(bt) - 1)
    return j, (i < len(bt)) & (bt[j] == u // 60 * 60)


def icinde(px: np.ndarray, bar: pd.DataFrame, j: np.ndarray, ok: np.ndarray, taban: float, tol: np.ndarray) -> np.ndarray:
    x = px - taban
    return ok & (x >= bar["low"].to_numpy()[j] - tol) & (x <= bar["high"].to_numpy()[j] + tol)


def saat_denetimi(g: pd.DataFrame, bar: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    bt = bar["t"].to_numpy()
    t_ac = g["open_time"].astype("int64").to_numpy() // 10**9
    t_kp = g["close_time"].astype("int64").to_numpy() // 10**9
    tol = np.maximum(2 * bar["spr"].median(), 3e-4 * g["open_price"].to_numpy())
    ay = g["open_time"].dt.strftime("%Y-%m").to_numpy()
    sonuc = {}
    for ad in ["ny7"] + [f"sabit{h:+d}" for h in range(-1, 5)]:
        o = ofset_model(ad, t_ac)
        ja, oka = bar_idx(bt, t_ac - o)
        jk, okk = bar_idx(bt, t_kp - o)
        orta = (bar["high"].to_numpy()[ja] + bar["low"].to_numpy()[ja]) / 2
        taban = np.median((g["open_price"].to_numpy() - orta)[oka]) if oka.any() else 0.0
        both = icinde(g["open_price"].to_numpy(), bar, ja, oka, taban, tol) & icinde(g["close_price"].to_numpy(), bar, jk, okk, taban, tol)
        sonuc[ad] = pd.Series(both).groupby(ay).mean()
    d = pd.DataFrame(sonuc)
    d["n"] = pd.Series(ay).value_counts()
    d["en_iyi"] = d.drop(columns="n").idxmax(axis=1)
    return d.round(2), float(np.mean(list(sonuc["ny7"])))


def ayristir(g: pd.DataFrame, bar: pd.DataFrame) -> pd.DataFrame:
    bt, op, cl, sp = (bar[c].to_numpy() for c in ("t", "open", "close", "spr"))
    t_ac = g["open_time"].astype("int64").to_numpy() // 10**9
    t_kp = g["close_time"].astype("int64").to_numpy() // 10**9
    o = K.ny7_ofset_sn(t_ac)
    ua, uk = t_ac - o, t_kp - o
    ja, oka = bar_idx(bt, ua)
    jk, okk = bar_idx(bt, uk)
    orta = (bar["high"].to_numpy()[ja] + bar["low"].to_numpy()[ja]) / 2
    taban = np.median((g["open_price"].to_numpy() - orta)[oka])
    yon = np.where(g["side"] == "buy", 1, -1)
    ref = g["open_price"].to_numpy()
    c0 = yon * (g["close_price"].to_numpy() - ref) / ref * 1e4
    c1 = yon * (cl[jk] - cl[ja]) / ref * 1e4
    spr_bp = (sp[ja] + sp[jk]) / 2 / ref * 1e4
    c2 = c1 - spr_bp
    jn = np.minimum(ja + 1, len(bt) - 1)
    c3 = yon * (cl[jk] - op[jn]) / ref * 1e4 - spr_bp
    tutus = np.maximum((uk // 60 - ua // 60).astype(int), 1)
    c4 = K.getiri(bar, ua, tutus, yon, 1.0)
    ok = oka & okk
    return g.assign(u=ua, c0=c0, c1=np.where(ok, c1, np.nan), c2=np.where(ok, c2, np.nan), c3=np.where(ok, c3, np.nan),
                    c4=c4, spr_bp=spr_bp, taban=taban, tutus_sn=(t_kp - t_ac))


def kirilim(g: pd.DataFrame, bar: pd.DataFrame, rng) -> pd.DataFrame:
    bt, hi, lo = bar["t"].to_numpy(), bar["high"].to_numpy(), bar["low"].to_numpy()
    j, ok = bar_idx(bt, g["u"].to_numpy())
    px = g["open_price"].to_numpy() - g["taban"].to_numpy()
    yon = np.where(g["side"] == "buy", 1, -1)
    rand_j = rng.integers(max(LOOKBACK), len(bt) - 1, 5000)
    satir = {}
    for n in LOOKBACK:
        ust = np.array([hi[max(k - n, 0):k].max() if k >= n else np.nan for k in j])
        alt = np.array([lo[max(k - n, 0):k].min() if k >= n else np.nan for k in j])
        kir = np.where(yon > 0, px > ust, px < alt)[ok]
        r_ust = np.array([hi[k - n:k].max() for k in rand_j])
        r_alt = np.array([lo[k - n:k].min() for k in rand_j])
        r_px = bar["open"].to_numpy()[rand_j]
        rnd = ((r_px > r_ust).mean() + (r_px < r_alt).mean()) / 2
        satir[f"{n} dk"] = (kir.mean(), rnd)
    return pd.DataFrame(satir, index=["hesap", "rastgele dakika"]).round(3)


def ozet(d: pd.DataFrame) -> pd.DataFrame:
    c = ["c0", "c1", "c2", "c3", "c4"]
    return pd.DataFrame({"n": d[c].notna().sum(), "ort_bp": d[c].mean(), "isabet": (d[c] > 0).mean()}).T.round(2)


def seans(d: pd.DataFrame) -> pd.DataFrame:
    h = pd.to_datetime(d["u"], unit="s").dt.hour
    etiket = pd.cut(h, [s[0] for s in SEANS] + [24], right=False, labels=[s[2] for s in SEANS])
    return d.groupby(etiket, observed=True).agg(n=("c0", "size"), kendi_bp=("c0", "mean"), kopya_bp=("c4", "mean"),
                                                 ayni_dk_bp=("c2", "mean")).round(2)


def profil(d: pd.DataFrame) -> dict:
    t = d["tutus_sn"]
    olay = d.groupby([d["open_time"].dt.floor("min"), "side"]).size()
    sl_kayip = d[(d["tip"] == "SL") & (d["net"] < 0)]
    yon = np.where(sl_kayip["side"] == "buy", 1, -1)
    sl_bp = (yon * (sl_kayip["open_price"] - sl_kayip["seviye"]) / sl_kayip["open_price"] * 1e4)
    tp = d[d["tip"] == "TP"]
    tp_bp = (np.where(tp["side"] == "buy", 1, -1) * (tp["seviye"] - tp["open_price"]) / tp["open_price"] * 1e4)
    return {"n": len(d), "alis_payi": round((d["side"] == "buy").mean(), 2),
            "tutus_p25_medyan_p75_dk": [round(x / 60, 1) for x in t.quantile([.25, .5, .75])],
            "1dk_alti_tutus": round((t < 60).mean(), 2), "sinyal_basina_poz_medyan": float(olay.median()),
            "sinyal_basina_poz_maks": int(olay.max()), "zarar_SL_mesafe_bp_medyan": round(float(sl_bp.median()), 1),
            "TP_mesafe_bp_medyan": round(float(tp_bp.median()), 1) if len(tp) else None,
            "cikis": d["tip"].value_counts(normalize=True).round(2).to_dict(), "ort_spread_bp": round(float(d["spr_bp"].mean()), 2)}


def md(d: pd.DataFrame) -> str:
    return O.md(d)


if __name__ == "__main__":
    rng = np.random.default_rng(8)
    poz = pd.read_parquet(K.POZ)
    barlar = {e: K.bar_yukle(e) for e in K.KAYNAK}
    cikti = ["# KH-08 — Katman 1 yeniden doğrulama (2026-11-22)\n",
             "c0 sağlayıcının kendi fiyatı · c1 bizim bar aynı dakika spread'siz · c2 c1+spread · "
             "c3 giriş +1 dk, çıkış aynı dakika, +spread · c4 KH-03 kopyası\n"]
    for h, ad in HESAPLAR.items():
        p = poz[poz["hesap"] == h].copy()
        p = O.cikis_tipleri(h, p["grup"].iat[0], p)
        p["ens"] = p["symbol"].map(K.enstruman)
        for ens, g in p[p["ens"].notna()].groupby("ens"):
            bar = barlar[ens]
            g = g[(g["open_time"] >= pd.to_datetime(bar["t"].iloc[0], unit="s")) &
                  (g["close_time"] <= pd.to_datetime(bar["t"].iloc[-1], unit="s"))]
            if len(g) < 50:
                continue
            saat, ny7 = saat_denetimi(g, bar)
            d = ayristir(g, bar)
            cikti.append(f"\n## {ad} ({h}) — {ens}, n {len(g)}\n")
            cikti.append(f"Saat ekseni (giriş VE çıkış bizim barda, ay ay; ort. ny7 {ny7:.2f}):\n\n{md(saat)}\n")
            taban = d.groupby(d['open_time'].dt.strftime('%Y-%m'))['open_price'].count()
            cikti.append(f"Fiyat tabanı (broker − Duka): {d['taban'].iat[0]:.4g}\n")
            cikti.append(f"Getiri ayrıştırması:\n\n{md(ozet(d))}\n")
            cikti.append(f"Seans (UTC):\n\n{md(seans(d))}\n")
            cikti.append(f"Kırılım oranı (giriş fiyatı önceki N dk tepesinin üstünde / dibinin altında):\n\n{md(kirilim(d, bar, rng))}\n")
            cikti.append(f"Profil: {profil(d)}\n")
            d.to_parquet(KOK / "results" / f"kh08_{h}_{ens}.parquet")
    metin = "\n".join(cikti)
    (KOK / "results" / "kh08_dogrulama.md").write_text(metin, encoding="utf-8")
    print(metin)

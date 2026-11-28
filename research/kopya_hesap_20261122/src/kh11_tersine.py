"""KH-11 — 6 hesabın sistemini tersine mühendislik (PROTOCOL.md KH-11 ön kaydı).

Giriş: dakika × yön adayları üzerinde nedensel özellikler → karar ağacı (KEŞİF %60 / TEST %40), tek-özellik kaldıraç.
Çıkış: zarar-SL ve TP mesafesi ($ ve ATR birimi, CV), kârda SL payı, tutuş, sinyal başına pozisyon/lot.
Çıktı: results/kh11_tersine.md + results/kh11_tersine.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.tree import DecisionTreeClassifier, export_text

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402
import kh05_ornek_islemler as O  # noqa: E402
import kh09_kopya_duzeltilmis as K9  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
HESAPLAR = {"2269966": "BreakZone Scalper", "2361794": "AI Wall Street", "2268766": "Soma PureGold",
            "2347514": "CWDT BAXP", "2111391": "TirolRisk", "2103795": "Bitcoin Scalp Pro"}
KIRILIM = [5, 15, 30, 60, 240]
EMA = [60, 240, 1440]
GETIRI = [5, 15, 60]
NEGATIF_MAKS = 300_000
MIN_OLAY = 80
DERINLIK, YAPRAK = 4, 200


def ozellik_tablosu(bar: pd.DataFrame) -> pd.DataFrame:
    """Her bar k için yalnız k−1 ve öncesinden hesaplanan ham özellikler (yön hizası sonra)."""
    c, h, lo = bar["close"], bar["high"], bar["low"]
    tr = np.maximum(h - lo, np.maximum((h - c.shift()).abs(), (lo - c.shift()).abs()))
    atr = tr.rolling(14).mean()
    f = pd.DataFrame({"t": bar["t"]})
    c1, atr1 = c.shift(1), atr.shift(1)
    for n in KIRILIM:
        f[f"ust{n}"] = (c1 > h.rolling(n).max().shift(2)).astype(np.int8)
        f[f"alt{n}"] = (c1 < lo.rolling(n).min().shift(2)).astype(np.int8)
    for n in EMA:
        f[f"ema{n}"] = np.sign(c1 - c.ewm(span=n, adjust=False).mean().shift(1))
    for n in GETIRI:
        f[f"ret{n}"] = (c1 - c.shift(1 + n)) / atr1
    f["atr_oran"] = atr1 / atr.rolling(1440, min_periods=200).median().shift(1)
    hh, ll = h.rolling(60).max().shift(1), lo.rolling(60).min().shift(1)
    f["konum60"] = (c1 - ll) / (hh - ll)
    zaman = pd.to_datetime(bar["t"], unit="s")
    f["saat"], f["gun"] = zaman.dt.hour, zaman.dt.dayofweek
    f["atr"] = atr1
    return f


def hizali(f: pd.DataFrame, yon: int) -> pd.DataFrame:
    a = pd.DataFrame({"t": f["t"].to_numpy(), "yon": yon})
    for n in KIRILIM:
        a[f"kirilim{n}"] = f[f"ust{n}"] if yon > 0 else f[f"alt{n}"]
    for n in EMA:
        a[f"trend{n}"] = (f[f"ema{n}"] * yon > 0).astype(np.int8)
    for n in GETIRI:
        a[f"getiri{n}"] = f[f"ret{n}"] * yon
    a["atr_oran"] = f["atr_oran"]
    a["konum60"] = f["konum60"] if yon > 0 else 1 - f["konum60"]
    a["saat"], a["gun"] = f["saat"], f["gun"]
    return a


OZ = ([f"kirilim{n}" for n in KIRILIM] + [f"trend{n}" for n in EMA] + [f"getiri{n}" for n in GETIRI]
      + ["atr_oran", "konum60", "saat", "gun"])


def giris_coz(g: pd.DataFrame, bar: pd.DataFrame, rng) -> dict:
    t0, t1 = int(g["u_gir"].min()) - 86400, int(g["u_gir"].max()) + 60
    b = bar[(bar["t"] >= t0 - 3 * 86400) & (bar["t"] <= t1)].reset_index(drop=True)
    f = ozellik_tablosu(b)
    f = f[f["t"] >= t0].reset_index(drop=True)
    olay = g.assign(dk=g["u_gir"] // 60 * 60, yon=np.where(g["side"] == "buy", 1, -1)).drop_duplicates(["dk", "yon"])
    satir = []
    for yon in (1, -1):
        a = hizali(f, yon)
        hedef = set(olay.loc[olay["yon"] == yon, "dk"].tolist())
        a["etiket"] = a["t"].isin(hedef).astype(np.int8)
        satir.append(a)
    d = pd.concat(satir, ignore_index=True).dropna(subset=OZ)
    poz, neg = d[d["etiket"] == 1], d[d["etiket"] == 0]
    if len(neg) > NEGATIF_MAKS:
        neg = neg.sample(NEGATIF_MAKS, random_state=11)
    d = pd.concat([poz, neg]).sort_values("t")
    kesim = np.quantile(poz["t"], 0.6)
    ke, te = d[d["t"] <= kesim], d[d["t"] > kesim]
    agac = DecisionTreeClassifier(max_depth=DERINLIK, min_samples_leaf=YAPRAK, class_weight="balanced", random_state=0)
    agac.fit(ke[OZ], ke["etiket"])
    auc = roc_auc_score(te["etiket"], agac.predict_proba(te[OZ])[:, 1]) if te["etiket"].nunique() == 2 else np.nan
    oran_taban = poz.shape[0] / (poz.shape[0] + len(neg))
    kaldirac = {}
    for c in OZ[:8]:
        m = d[c] == 1
        kaldirac[c] = {"olaylarda": round(float(poz[c].mean()), 3), "adaylarda": round(float(neg[c].mean()), 3),
                       "kaldirac": round(float(d.loc[m, "etiket"].mean() / oran_taban), 1) if m.any() else None}
    saat_dag = poz["saat"].value_counts(normalize=True).sort_index().round(3).to_dict()
    onem = dict(sorted(zip(OZ, agac.feature_importances_.round(3)), key=lambda x: -x[1])[:6])
    return {"olay": int(len(poz)), "aday_negatif": int(len(neg)), "TEST_AUC": round(float(auc), 3),
            "hukum": "çözüldü" if auc >= 0.85 else ("kısmen" if auc >= 0.70 else "çözülemedi"),
            "onem": onem, "kaldirac": kaldirac, "saat_dagilimi_utc": saat_dag,
            "agac": export_text(agac, feature_names=OZ, max_depth=DERINLIK)}


def cikis_coz(g: pd.DataFrame, bar: pd.DataFrame) -> dict:
    bt = bar["t"].to_numpy()
    c, h, lo = bar["close"], bar["high"], bar["low"]
    tr = np.maximum(h - lo, np.maximum((h - c.shift()).abs(), (lo - c.shift()).abs()))
    atr = tr.rolling(14).mean().shift(1).to_numpy()
    k = np.clip(np.searchsorted(bt, g["u_gir"].to_numpy() // 60 * 60), 0, len(bt) - 1)
    g = g.assign(atr=atr[k], tutus_dk=(g["u_cik"] - g["u_gir"]) / 60)
    yon = np.where(g["side"] == "buy", 1, -1)
    g["mesafe"] = yon * (g["seviye"] - g["open_price"])

    def ist(x: pd.Series) -> dict:
        x = x.dropna()
        if len(x) < 10:
            return {"n": int(len(x))}
        return {"n": int(len(x)), "medyan": round(float(x.median()), 3), "p25": round(float(x.quantile(.25)), 3),
                "p75": round(float(x.quantile(.75)), 3), "CV": round(float(x.std() / abs(x.mean())), 2) if x.mean() else None}
    kayip_sl = g[(g["tip"] == "SL") & (g["net"] < 0)]
    tp = g[g["tip"] == "TP"]
    olay = g.groupby([g["u_gir"] // 60, "side"]).agg(poz=("net", "size"), lot=("volume", "sum"))
    lot_zaman = np.corrcoef(np.arange(len(olay)), olay["lot"])[0, 1] if len(olay) > 10 else np.nan
    return {"zarar_SL_$": ist(-kayip_sl["mesafe"]), "zarar_SL_ATR": ist(-kayip_sl["mesafe"] / kayip_sl["atr"]),
            "TP_$": ist(tp["mesafe"]), "TP_ATR": ist(tp["mesafe"] / tp["atr"]),
            "karda_SL_payi": round(float(((g["tip"] == "SL") & (g["net"] > 0)).sum() / max((g["tip"] == "SL").sum(), 1)), 2),
            "cikis_tipi": g["tip"].value_counts(normalize=True).round(2).to_dict(),
            "tutus_dk": ist(g["tutus_dk"]), "kazanan_tutus_dk": ist(g.loc[g["net"] > 0, "tutus_dk"]),
            "kaybeden_tutus_dk": ist(g.loc[g["net"] < 0, "tutus_dk"]),
            "sinyal_basina_poz": ist(olay["poz"]), "sinyal_basina_lot": ist(olay["lot"]),
            "lot_zamanla_korelasyon": round(float(lot_zaman), 2)}


def hesap_isle(h: str, poz: pd.DataFrame, barlar: dict, rng) -> dict:
    p = poz[poz["hesap"] == h].copy()
    p = O.cikis_tipleri(h, p["grup"].iat[0], p)
    p["ens"] = p["symbol"].map(lambda s: K.enstruman(s) or ("BTC" if s.upper().startswith("BTC") else None))
    out = {}
    for ens, g in p[p["ens"].notna()].groupby("ens"):
        bar = barlar[ens]
        g = g[(g["open_time"] >= pd.to_datetime(bar["t"].iloc[0], unit="s")) &
              (g["close_time"] <= pd.to_datetime(bar["t"].iloc[-1], unit="s"))]
        if len(g) < MIN_OLAY:
            continue
        model, oran, tt = K9.hizala(g, bar)
        if tt is None:  # bar örtüşmesi yok (ör. petrol)
            out[ens] = {"n_poz": int(len(g)), "saat_modeli": None, "hizalama": None}
            continue
        g = g.assign(u_gir=tt[0], u_cik=tt[1])
        kayit = {"n_poz": int(len(g)), "saat_modeli": model, "hizalama": round(oran, 3)}
        if oran >= K.HIZA_MIN:
            kayit["giris"] = giris_coz(g, bar, rng)
            kayit["cikis"] = cikis_coz(g, bar)
        out[ens] = kayit
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(11)
    poz = pd.read_parquet(K.POZ)
    barlar = {e: K.bar_yukle(e) for e in K.KAYNAK}
    barlar["BTC"] = O.btc_bar()
    rapor = {}
    for h, ad in HESAPLAR.items():
        rapor[ad] = hesap_isle(h, poz, barlar, rng)
        for ens, k in rapor[ad].items():
            gi = k.get("giris", {})
            print(ad, ens, k["n_poz"], k["saat_modeli"], k["hizalama"], "AUC", gi.get("TEST_AUC"), gi.get("hukum"), gi.get("onem"), flush=True)
    (KOK / "results" / "kh11_tersine.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

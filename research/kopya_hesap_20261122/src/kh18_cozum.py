"""KH-18 C — Market Anomalies EA kural çözümü + hesaptan önceki bağımsız dönem (PROTOCOL KH-18).
Özellikler (ön kayıt): UTC saati, haftanın günü, gotobi, ay sonu ±2 iş günü, son 1/4/24 sa getiri z, EMA240 (M5 ≈ 20 sa) trendi, 1 sa kırılım.
Giriş ağacı derinlik 3 (giriş M5 barları vs aynı dönem rastgele M5 barları ×20), yön ağacı derinlik 3. Kural → M15 2022-11 → 2025-10 tek atış,
çıkış SL 23 bp + 316 dk, maliyet ham spread + 0,35 bp komisyon. Çıktı results/kh18_cozum.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, export_text

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK.parents[1] / "yeni deneme"))
import broker_time as bt  # noqa: E402

FX = KOK.parent / "fx_secim_20261113" / "data" / "fx"
OZ = ["saat", "gun", "gotobi", "ay_sonu", "z1", "z4", "z24", "trend", "kirilim"]
OZ_Y = ["z1", "z4", "z24", "trend", "kirilim", "saat"]
SL_BP, T_DK, KOM_BP = 23.0, 316, 0.35
BAGIMSIZ = ("2022-11-07", "2025-11-03")
TOHUM = 20261125


def bar(tf: str) -> pd.DataFrame:
    d = pd.read_csv(FX / f"USDJPY_{tf}.csv.gz")
    s = d.t.to_numpy(np.int64)
    u, inv = np.unique(s // 3600, return_inverse=True)
    off = np.array([bt.rule_offset_sec(int(x) * 3600) for x in u], np.int64)
    d["t"] = s - off[inv]
    d["spr"] = d.sp * 0.001
    return d.sort_values("t").reset_index(drop=True)


def ozellik(d: pd.DataFrame) -> pd.DataFrame:
    st = int(np.median(np.diff(d.t.to_numpy()[:5000])))
    k = lambda dk: max(1, dk * 60 // st)  # noqa: E731
    c = d.c
    z = pd.to_datetime(d.t, unit="s", utc=True)
    jst = z.dt.tz_convert("Asia/Tokyo")
    r1 = np.log(c / c.shift(k(60)))
    vol = r1.rolling(k(60 * 24 * 20), min_periods=k(60 * 24 * 5)).std()
    ay_son = (z + pd.offsets.BDay(2)).dt.month != z.dt.month
    ema = c.ewm(span=k(60 * 20), adjust=False).mean()
    hh = d.h.shift(1).rolling(k(60)).max()
    ll = d.l.shift(1).rolling(k(60)).min()
    return pd.DataFrame({"saat": z.dt.hour, "gun": z.dt.weekday, "gotobi": jst.dt.day.isin([5, 10, 15, 20, 25, 30]).astype(int),
                         "ay_sonu": ay_son.astype(int), "z1": r1 / vol, "z4": np.log(c / c.shift(k(240))) / (vol * 2),
                         "z24": np.log(c / c.shift(k(1440))) / (vol * np.sqrt(24)), "trend": np.sign(c - ema),
                         "kirilim": np.where(c > hh, 1, np.where(c < ll, -1, 0))}).shift(1)        # karar: önceki KAPANMIŞ bar


def ogren(M5: pd.DataFrame, giris: pd.DataFrame) -> dict:
    F = ozellik(M5)
    i = np.searchsorted(M5.t.to_numpy(), giris.t_utc.to_numpy() // 300 * 300)
    i = np.clip(i, 0, len(M5) - 1)
    rng = np.random.default_rng(TOHUM)
    a, b = i.min(), i.max()
    neg = np.setdiff1d(rng.integers(a, b, 20 * len(i)), i)
    X = pd.concat([F.iloc[i], F.iloc[neg]]).reset_index(drop=True)
    y = np.r_[np.ones(len(i)), np.zeros(len(neg))]
    ok = X[OZ].notna().all(axis=1).to_numpy()
    t1 = DecisionTreeClassifier(max_depth=3, min_samples_leaf=30, class_weight="balanced", random_state=0).fit(X.loc[ok, OZ], y[ok])
    Fy = F.iloc[i].reset_index(drop=True)
    yy = np.where(giris.side.to_numpy() == "buy", 1, -1)
    oky = Fy[OZ_Y].notna().all(axis=1).to_numpy()
    t2 = DecisionTreeClassifier(max_depth=3, min_samples_leaf=30, random_state=0).fit(Fy.loc[oky, OZ_Y], yy[oky])
    sk = t1.predict_proba(X.loc[ok, OZ])[:, 1]
    esik = float(np.quantile(sk[y[ok] == 0], 1 - 1 / 20))
    from sklearn.metrics import roc_auc_score
    return {"t1": t1, "t2": t2, "esik": esik, "auc_ic": round(float(roc_auc_score(y[ok], sk)), 3),
            "yon_isabet_ic": round(float((t2.predict(Fy.loc[oky, OZ_Y]) == yy[oky]).mean()), 3),
            "agac_giris": export_text(t1, feature_names=OZ), "agac_yon": export_text(t2, feature_names=OZ_Y)}


def geri_test(B: pd.DataFrame, K: dict, a: str, b: str, rastgele: bool = False, spk: float = 1.0) -> pd.DataFrame:
    F = ozellik(B)
    t = B.t.to_numpy()
    m = (t >= pd.Timestamp(a, tz="UTC").timestamp()) & (t < pd.Timestamp(b, tz="UTC").timestamp()) & F[OZ].notna().all(axis=1).to_numpy()
    j = np.flatnonzero(m)
    sk = K["t1"].predict_proba(F.iloc[j][OZ])[:, 1]
    ates = sk >= K["esik"]
    yon = K["t2"].predict(F.iloc[j][OZ_Y]).astype(int)
    if rastgele:                                      # plasebo: aynı ateşleme sayısı, aynı UTC saati dağılımı, rastgele gün; aynı yön
        rng = np.random.default_rng(TOHUM)
        saat = F.saat.to_numpy()[j]
        havuz = {h: j[saat == h] for h in np.unique(saat)}
        sec = j[ates]
        ates_i = np.array([rng.choice(havuz[s]) for s in saat[ates]])
        yon_a = yon[ates]
        o = np.argsort(ates_i)
        ji, yi = ates_i[o], yon_a[o]
    else:
        ji, yi = j[ates], yon[ates]
    o, h, l, sp = B.o.to_numpy(), B.h.to_numpy(), B.l.to_numpy(), B.spr.to_numpy() * spk
    kayit, serbest = [], -1
    for i, y in zip(ji, yi):
        if i <= serbest or i + 1 >= len(B):
            continue
        e = i
        E = o[e] + (sp[e] if y > 0 else 0)
        SL = E * (1 - y * SL_BP / 1e4)
        k = e
        px = None
        while k < len(B) - 1:
            if k > e and t[k] - t[e] >= T_DK * 60:
                px = o[k] + (0 if y > 0 else sp[k])
                break
            lo, hi = (l[k], h[k]) if y > 0 else (l[k] + sp[k], h[k] + sp[k])
            if (y > 0 and lo <= SL) or (y < 0 and hi >= SL):
                px = SL
                break
            k += 1
        if px is None:
            break
        kayit.append((t[e], y, y * (px - E) / E * 1e4 - KOM_BP))
        serbest = k
    r = pd.DataFrame(kayit, columns=["t0", "y", "bp"])
    r["R"] = r.bp / SL_BP
    return r


def ozet(r: pd.DataFrame) -> dict:
    if len(r) < 3:
        return {"n": len(r)}
    gun = r.t0 // 86400
    kod, ters = np.unique(gun, return_inverse=True)
    top, ad = np.bincount(ters, weights=r.bp), np.bincount(ters).astype(float)
    sec = np.random.default_rng(TOHUM).integers(0, len(kod), (2000, len(kod)))
    P = float((top[sec].sum(1) / ad[sec].sum(1) > 0).mean())
    yari = len(r) // 2
    yil = r.groupby(pd.to_datetime(r.t0, unit="s").dt.year).bp.mean().round(2).to_dict()
    return {"n": len(r), "ort_bp": round(float(r.bp.mean()), 3), "isabet": round(float((r.bp > 0).mean()), 3), "P_EV": round(P, 4),
            "yarilar_bp": [round(float(r.bp[:yari].mean()), 2), round(float(r.bp[yari:].mean()), 2)], "AL_payi": round(float((r.y > 0).mean()), 3),
            "yillik_bp": {int(k): v for k, v in yil.items()}}


def main() -> None:
    poz = pd.read_parquet(KOK / "results/kh16_islemler_2342700.parquet")
    M5 = bar("M5")
    M5 = M5.rename(columns={"o": "o", "h": "h", "l": "l", "c": "c"})
    K = ogren(M5, poz)
    print("ağaç iç AUC", K["auc_ic"], "yön isabeti (iç)", K["yon_isabet_ic"])
    print(K["agac_giris"]); print(K["agac_yon"])
    M15 = bar("M15")
    a, b = BAGIMSIZ
    r = geri_test(M15, K, a, b)
    out = {"auc_ic": K["auc_ic"], "yon_isabet_ic": K["yon_isabet_ic"], "agac_giris": K["agac_giris"], "agac_yon": K["agac_yon"],
           "bagimsiz": ozet(r), "bagimsiz_stres": ozet(geri_test(M15, K, a, b, spk=1.5)), "plasebo": ozet(geri_test(M15, K, a, b, rastgele=True)),
           "hesap_donemi_M5": ozet(geri_test(M5, K, "2025-11-10", "2026-11-14"))}
    son3 = all(out["bagimsiz"].get("yillik_bp", {}).get(y, -1) > 0 for y in (2023, 2024, 2025))
    b_ = out["bagimsiz"]
    out["hukum"] = "B" if (b_.get("n", 0) >= 150 and b_["ort_bp"] > 0 and b_["P_EV"] >= 0.95 and min(b_["yarilar_bp"]) > 0 and son3
                           and out["bagimsiz_stres"]["ort_bp"] > 0 and b_["ort_bp"] > out["plasebo"].get("ort_bp", 9)) else "X"
    for k in ("bagimsiz", "bagimsiz_stres", "plasebo", "hesap_donemi_M5", "hukum"):
        print(k, out[k])
    (KOK / "results/kh18_cozum.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

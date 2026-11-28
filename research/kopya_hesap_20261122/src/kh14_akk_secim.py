"""KH-14 — AKK-S: hesapların AKK sinyallerinden hangisini seçtiğini öğren, 2018–2023'te bağımsız sına (PROTOCOL.md KH-14)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402
import kh09_kopya_duzeltilmis as K9  # noqa: E402
import kh11_tersine as T  # noqa: E402
import kh12_akk as A  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
EGITIM = ("2024-01-01", "2025-07-01")
ILERI = ("2025-07-01", "2026-11-14")
BAGIMSIZ = ("2018-01-01", "2024-01-01")
YARI = "2021-01-01"
UST_PAY = 0.02
rng = np.random.default_rng(14)


def ts(s: str) -> float:
    return pd.Timestamp(s).timestamp()


def ozellikler(df: pd.DataFrame) -> pd.DataFrame:
    bar = pd.DataFrame({"t": df["t"], "open": df["o"], "high": df["h"], "low": df["l"], "close": df["c"]})
    f = T.ozellik_tablosu(bar)
    h1440, l1440 = df["h"].rolling(1440).max().shift(1), df["l"].rolling(1440).min().shift(1)
    f["konum1440"] = (df["c"].shift(1) - l1440) / (h1440 - l1440)
    gun = pd.to_datetime(df["t"], unit="s").dt.floor("D")
    gh = df["h"].groupby(gun).cummax().shift(1)
    gl = df["l"].groupby(gun).cummin().shift(1)
    f["gun_tepe_uzak"] = (gh - df["c"].shift(1)) / f["atr"]
    f["gun_dip_uzak"] = (df["c"].shift(1) - gl) / f["atr"]
    f["sinyal60"] = (df["sinyal_sonraki"] != 0).astype(int).rolling(60).sum().shift(1)
    return f


def hizali_ozellik(f: pd.DataFrame, yon: np.ndarray, idx: np.ndarray) -> pd.DataFrame:
    a = pd.DataFrame(index=range(len(idx)))
    for n in T.KIRILIM:
        a[f"kirilim{n}"] = np.where(yon > 0, f[f"ust{n}"].to_numpy()[idx], f[f"alt{n}"].to_numpy()[idx])
    for n in T.EMA:
        a[f"trend{n}"] = (f[f"ema{n}"].to_numpy()[idx] * yon > 0).astype(int)
    for n in T.GETIRI:
        a[f"getiri{n}"] = f[f"ret{n}"].to_numpy()[idx] * yon
    a["atr_oran"] = f["atr_oran"].to_numpy()[idx]
    a["konum60"] = np.where(yon > 0, f["konum60"].to_numpy()[idx], 1 - f["konum60"].to_numpy()[idx])
    a["konum1440"] = np.where(yon > 0, f["konum1440"].to_numpy()[idx], 1 - f["konum1440"].to_numpy()[idx])
    a["ucta_uzak"] = np.where(yon > 0, f["gun_tepe_uzak"].to_numpy()[idx], f["gun_dip_uzak"].to_numpy()[idx])
    a["sinyal60"] = f["sinyal60"].to_numpy()[idx]
    a["saat"], a["gun"] = f["saat"].to_numpy()[idx], f["gun"].to_numpy()[idx]
    return a


def etiketler(t_sig: np.ndarray, yon: np.ndarray) -> np.ndarray:
    poz = pd.read_parquet(K.POZ)
    bar = K.bar_yukle("XAU")
    ev = []
    for h in ("2268766", "2347514"):
        p = poz[(poz["hesap"] == h) & poz["symbol"].str.upper().str.startswith("XAUUSD")]
        p = p[(p["open_time"] >= pd.to_datetime(bar["t"].iloc[0], unit="s")) & (p["close_time"] <= pd.to_datetime(bar["t"].iloc[-1], unit="s"))]
        _, _, tt = K9.hizala(p, bar)
        ev.append(pd.DataFrame({"t": tt[0], "y": np.where(p["side"] == "buy", 1, -1)}))
    ev = pd.concat(ev)
    lab = np.zeros(len(t_sig), bool)
    for y in (1, -1):
        tv = np.sort(ev.loc[ev["y"] == y, "t"].to_numpy())
        m = np.flatnonzero(yon == y)
        j = np.searchsorted(tv, t_sig[m] - 120)
        lab[m] = (j < len(tv)) & (tv[np.minimum(j, len(tv) - 1)] < t_sig[m] + 60)
    return lab


def strateji(df: pd.DataFrame, secili: np.ndarray, g: dict, spr_k: float) -> pd.DataFrame:
    d = {k: df[k].to_numpy() for k in ("t", "o", "h", "l", "s")}
    sig = df["sinyal_sonraki"].to_numpy()
    out, serbest = [], -1
    for i in secili:
        if i <= serbest:
            continue
        r, j = A.islem(d, int(i), int(sig[i]), g, "G1", spr_k, 1.0)
        out.append((d["t"][i], r))
        serbest = j
    return pd.DataFrame(out, columns=["t", "bp"])


if __name__ == "__main__":
    g = A.geometri()
    df = A.bar_hazirla(A.EMA_N)
    f = ozellikler(df)
    idx = np.flatnonzero(df["sinyal_sonraki"].to_numpy() != 0)
    yon = df["sinyal_sonraki"].to_numpy()[idx]
    t_sig = df["t"].to_numpy()[idx]
    X = hizali_ozellik(f, yon, idx)
    ok = X.notna().all(axis=1).to_numpy()
    idx, yon, t_sig, X = idx[ok], yon[ok], t_sig[ok], X[ok].reset_index(drop=True)
    y = etiketler(t_sig, yon)
    egit = (t_sig >= ts(EGITIM[0])) & (t_sig < ts(EGITIM[1]))
    ileri = (t_sig >= ts(ILERI[0])) & (t_sig < ts(ILERI[1]))
    bag = (t_sig >= ts(BAGIMSIZ[0])) & (t_sig < ts(BAGIMSIZ[1]))
    model = HistGradientBoostingClassifier(max_depth=3, max_iter=200, learning_rate=0.05, class_weight="balanced", random_state=0)
    model.fit(X[egit], y[egit])
    p = model.predict_proba(X)[:, 1]
    esik = float(np.quantile(p[egit], 1 - UST_PAY))
    rapor = {"egitim_n": int(egit.sum()), "egitim_eslesme": round(float(y[egit].mean()), 4), "esik": esik,
             "ileri_AUC": round(float(roc_auc_score(y[ileri], p[ileri])), 3),
             "ileri_secili_eslesme": round(float(y[ileri & (p >= esik)].mean()), 3) if (ileri & (p >= esik)).any() else None}
    for ad, m in {"ILERI_2025-26": ileri, "BAGIMSIZ_2018-23": bag}.items():
        sec = idx[m & (p >= esik)]
        hepsi = idx[m]
        s1, s15, ham = strateji(df, sec, g, 1.0), strateji(df, sec, g, 1.5), strateji(df, hepsi, g, 1.0)
        kayit = {"AKK-S": A.istat(s1, rng), "AKK-S_spread1.5": A.istat(s15, rng), "AKK_filtresiz": A.istat(ham, rng)}
        if ad.startswith("BAGIMSIZ"):
            kayit["2018-20"] = A.istat(s1[s1["t"] < ts(YARI)], rng)
            kayit["2021-23"] = A.istat(s1[s1["t"] >= ts(YARI)], rng)
            for yil in range(2018, 2024):
                kayit[str(yil)] = A.istat(s1[(s1["t"] >= ts(f"{yil}-01-01")) & (s1["t"] < ts(f"{yil + 1}-01-01"))], rng)
            b = kayit["AKK-S"]
            gecti = (b.get("ort_bp", -1) > 0 and b["P"] >= 0.95 and kayit["2018-20"].get("ort_bp", -1) > 0
                     and kayit["2021-23"].get("ort_bp", -1) > 0 and kayit["AKK-S_spread1.5"].get("ort_bp", -1) > 0
                     and b["ort_bp"] > kayit["AKK_filtresiz"].get("ort_bp", 9e9))
            kayit["hukum"] = "B" if gecti else "X"
        rapor[ad] = kayit
    imp = pd.Series(np.zeros(X.shape[1]), index=X.columns)
    (KOK / "results" / "kh14_akk_secim.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(rapor, ensure_ascii=False, indent=1))

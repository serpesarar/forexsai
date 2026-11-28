"""KH-01 mekanik parmak izi + H1 (tepe vs orta) — PROTOCOL.md'deki donmuş tanımlar.

Girdi: data/pozisyonlar.parquet (kh_yukle.py). Çıktı: results/kh01_parmak_izi.csv + stdout özet.
Kullanım:  .venv/bin/python -I research/kopya_hesap_20261122/src/kh01_parmak_izi.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact

KOK = Path(__file__).resolve().parents[1]
GIRDI = KOK / "data" / "pozisyonlar.parquet"
CIKTI = KOK / "results" / "kh01_parmak_izi.csv"

# Donmuş eşikler (PROTOCOL.md KH-01) — sonuçlara bakarak DEĞİŞTİRME
IZGARA_PAYI_MIN = 0.20
LOT_ORANI_MART = 1.5
DERINLIK_MART = 5
GIZLI_SL_MAX = 0.20
GIZLI_ISABET_MIN = 0.75
GIZLI_ODEME_MAX = 0.5
H1_P_ESIK = 0.10
KUYRUK_SINIFLARI = {"IZGARA_MARTINGALE", "IZGARA", "GIZLI_KUYRUK"}


def sepetle(g: pd.DataFrame) -> pd.DataFrame:
    """Tek (hesap, sembol, yön) içinde zaman çakışan pozisyon zincirleri; ızgara eklemesi işareti."""
    g = g.sort_values("open_time").copy()
    kapanis = g["close_time"].fillna(pd.Timestamp.max)
    isaret = 1 if g["side"].iat[0] == "buy" else -1
    sepet, sira, izgara = [], [], []
    sid, acik_son, son_giris, k = 0, pd.Timestamp.min, np.nan, 0
    for t, fiyat, bitis in zip(g["open_time"], g["open_price"], kapanis):
        if t >= acik_son:  # açık pozisyon yok → yeni sepet
            sid, k, son_giris = sid + 1, 0, np.nan
        k += 1
        izgara.append(bool(k > 1 and (fiyat - son_giris) * isaret < 0))
        sepet.append(sid)
        sira.append(k)
        son_giris = fiyat
        acik_son = max(acik_son, bitis) if k > 1 else bitis
    g["sepet"], g["sira"], g["izgara"] = sepet, sira, izgara
    return g


def hesap_izi(p: pd.DataFrame) -> dict:
    s = pd.concat([sepetle(g) for _, g in p.groupby(["symbol", "side"])], ignore_index=True)
    s["sepet_id"] = s["symbol"] + "|" + s["side"] + "|" + s["sepet"].astype(str)
    sp = s.groupby("sepet_id").agg(derinlik=("sira", "max"), net=("net", "sum"))
    derin = s[s["sepet_id"].isin(sp.index[sp["derinlik"] >= 3])]
    lot1 = derin[derin["sira"] == 1].set_index("sepet_id")["volume"]
    lot3 = derin[derin["sira"] == 3].set_index("sepet_id")["volume"]
    kazanc, kayip = p.loc[p["net"] > 0, "net"], p.loc[p["net"] < 0, "net"]
    sepet_kar = sp.loc[sp["net"] > 0, "net"]
    tutus = (p["close_time"] - p["open_time"]).dt.total_seconds() / 60
    return {
        "n": len(p), "ilk": p["open_time"].min(), "son": p["open_time"].max(),
        "semboller": ",".join(p["symbol"].value_counts().head(4).index),
        "izgara_payi": s["izgara"].mean(),
        "lot_orani": float((lot3 / lot1).median()) if len(lot3) else np.nan,
        "maks_derinlik": int(sp["derinlik"].max()),
        "sl_payi": float((p["sl"].fillna(0) > 0).mean()) if p["sl"].notna().any() else np.nan,
        "isabet": float((p["net"] > 0).mean()),
        "odeme_orani": float(kazanc.mean() / -kayip.mean()) if len(kazanc) and len(kayip) else np.nan,
        "kuyruk_orani": float(-sp["net"].min() / sepet_kar.median()) if len(sepet_kar) and sp["net"].min() < 0 else 0.0,
        "tutus_medyan_dk": float(tutus.median()),
        "net_toplam": float(p["net"].sum()),
    }


def sinifla(r: pd.Series) -> str:
    if r["izgara_payi"] >= IZGARA_PAYI_MIN:
        mart = (r["lot_orani"] >= LOT_ORANI_MART) or (r["maks_derinlik"] >= DERINLIK_MART)
        return "IZGARA_MARTINGALE" if mart else "IZGARA"
    if (r["sl_payi"] < GIZLI_SL_MAX) and r["isabet"] >= GIZLI_ISABET_MIN and r["odeme_orani"] < GIZLI_ODEME_MAX:
        return "GIZLI_KUYRUK"
    return "YONLU"


def h1_testi(iz: pd.DataFrame) -> str:
    kuyruk = iz["sinif"].isin(KUYRUK_SINIFLARI)
    tablo = [[int((kuyruk & (iz.grup == g)).sum()), int((~kuyruk & (iz.grup == g)).sum())] for g in ("T", "O")]
    if min(sum(tablo[0]), sum(tablo[1])) == 0:
        return f"H1 ölçülemedi (T/O grubundan biri boş): {tablo}"
    _, p = fisher_exact(tablo, alternative="greater")
    hukum = "B" if p < H1_P_ESIK else "X"
    return f"H1 kuyruk payı T {tablo[0][0]}/{sum(tablo[0])} vs O {tablo[1][0]}/{sum(tablo[1])}, Fisher p={p:.3f} → {hukum}"


if __name__ == "__main__":
    poz = pd.read_parquet(GIRDI)
    satir = [{"hesap": h, "grup": g, **hesap_izi(p)} for (h, g), p in poz.groupby(["hesap", "grup"])]
    iz = pd.DataFrame(satir)
    iz["sinif"] = iz.apply(sinifla, axis=1)
    CIKTI.parent.mkdir(exist_ok=True)
    iz.to_csv(CIKTI, index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(iz[["hesap", "grup", "n", "semboller", "izgara_payi", "lot_orani", "maks_derinlik",
                  "sl_payi", "isabet", "odeme_orani", "kuyruk_orani", "sinif"]].round(3).to_string(index=False))
    print(iz.groupby(["grup", "sinif"]).size().to_string())
    print(h1_testi(iz))

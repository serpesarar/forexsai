"""KH-01 (web özeti) — tarayıcıda MQL5 export'larından hesaplanan hesap özetlerini sınıflar ve sıralar.

Girdi: results/kh01_web_ham.txt (sayfa içi JS özeti, 2026-11-22). Çıktı: results/kh01_web_siralama.csv.
Not: export'ta SL/TP kolonları yok; `kayip_sl_payi` = zararlı pozisyonlardan "[sl ...]" işaretiyle kapananların payı
(ön kayıttaki sl_payi'nin vekili — PROTOCOL.md'de belirtildi).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parents[1]
KOL = ["sinyal_id", "n", "ilk", "son", "semboller", "isabet", "ort_kazanc", "ort_kayip", "pf", "net", "en_kotu_islem",
       "tutus_medyan_dk", "izgara_payi", "maks_derinlik", "lot_orani", "lot_max_min", "sepet_n", "en_kotu_sepet",
       "medyan_sepet_kar", "eslesme", "cikis_sl", "cikis_tp", "cikis_so", "sl_karda_payi", "kayip_sl_payi", "sl_bp", "tp_bp"]


def sinif(r: pd.Series) -> str:
    lot = r["lot_orani"] if pd.notna(r["lot_orani"]) else 1.0
    if r["izgara_payi"] >= 0.20:
        return "IZGARA_MARTINGALE" if (lot >= 1.5 or r["maks_derinlik"] >= 5) else "IZGARA"
    odeme = r["ort_kazanc"] / r["ort_kayip"] if r["ort_kayip"] else float("inf")
    if r["kayip_sl_payi"] < 0.20 and r["isabet"] >= 0.75 and odeme < 0.5:
        return "GIZLI_KUYRUK"
    return "YONLU"


def stop_tipi(r: pd.Series) -> str:
    if r["eslesme"] < 0.9:
        return "ölçülemedi"
    if r["kayip_sl_payi"] >= 0.6:
        return "gerçek SL"
    if r["cikis_sl"] > 0 and r["sl_karda_payi"] >= 0.7:
        return "yalnız kâr kilidi (zararda stopsuz)"
    return "stopsuz (zarar bot/elle kapatılıyor)"


if __name__ == "__main__":
    d = pd.read_csv(KOK / "results" / "kh01_web_ham.txt", sep=";", names=KOL, dtype={"sinyal_id": str})
    m = pd.read_csv(KOK / "data" / "raw" / "manifest.csv", dtype={"sinyal_id": str})
    d = m[["sinyal_id", "grup", "isim", "growth_pct", "drawdown_pct", "leverage"]].merge(d, on="sinyal_id")
    d["odeme_orani"] = (d["ort_kazanc"] / d["ort_kayip"]).round(2)
    d["kuyruk_orani"] = (-d["en_kotu_sepet"] / d["medyan_sepet_kar"]).round(0)
    d["kurtarma"] = (d["net"] / -d["en_kotu_sepet"].where(d["en_kotu_sepet"] < 0)).round(1)
    d["sinif"] = d.apply(sinif, axis=1)
    d["stop"] = d.apply(stop_tipi, axis=1)
    d.to_csv(KOK / "results" / "kh01_web_siralama.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 22):
        print(d[["grup", "sinyal_id", "isim", "semboller", "n", "isabet", "odeme_orani", "pf", "drawdown_pct", "izgara_payi",
                 "maks_derinlik", "lot_orani", "lot_max_min", "cikis_sl", "cikis_tp", "kayip_sl_payi", "sl_karda_payi",
                 "kuyruk_orani", "kurtarma", "tutus_medyan_dk", "sinif", "stop"]].to_string(index=False))
    print(d.groupby(["grup", "sinif"]).size())

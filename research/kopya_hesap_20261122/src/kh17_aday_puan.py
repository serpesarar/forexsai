"""KH-17 — MQL5 liste değerlerinden aday ön süzgeci (indirmeden önce). Kullanım: python src/kh17_aday_puan.py [dosya.csv ...]
Girdi: kullanıcının liste sayfasından elle doldurduğu/yapıştırdığı CSV (şablon data/raw/aday_sablon.csv) — kolonlar:
  sinyal_id, isim, weeks, trades, win_pct, pf, drawdown_pct, ea_pct, [semboller], [ort_tutus_dk]
Argümansız: data/raw/aday_*.csv + manifest.csv (kalibrasyon). Çıktı: results/kh17_adaylar.md
Kural (KH-17, 30 hesapla kalibre; KANIT DEĞİL, ön süzgeç): win_pct ≤ 72 ∧ pf < 1,5 (ızgara/gizli kuyruk hesapları yüksek isabet + yüksek PF
gösterir; 30'da yönlü 9/10 geçer, ızgara 1/20 geçer) ∧ weeks ≥ 52 ∧ trades ≥ 300 ∧ ea_pct ≥ 90 ∧ drawdown ≤ %60 ∧ bizim enstrüman (varsa)
∧ ort. tutuş ≥ 15 dk (varsa). Sıralama büyümeye göre DEĞİL (büyüme lotla şişer, KH-15): örneklem (trades) ↓, sonra drawdown ↑."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parents[1]
BIZIM = re.compile(r"XAU|GOLD|USTEC|NAS|NDX|US100|GER|DE40|DAX|XTI|WTI|OIL|CRUDE|EURUSD|GBPUSD|AUDUSD|USDCAD|USDJPY|EURAUD|GBPAUD", re.I)
SINIR = {"win_pct": 72, "pf": 1.5, "weeks": 52, "trades": 300, "ea_pct": 90, "drawdown_pct": 60, "tutus": 15}


def sayi(v):
    if pd.isna(v):
        return float("nan")
    return float(re.sub(r"[^0-9.\-]", "", str(v).replace(",", ".")) or "nan")


def degerlendir(d: pd.DataFrame) -> pd.DataFrame:
    for k in ("weeks", "trades", "win_pct", "pf", "drawdown_pct", "ea_pct", "ort_tutus_dk"):
        if k in d:
            d[k] = d[k].map(sayi)
    neden = []
    for _, r in d.iterrows():
        n = []
        if r.win_pct > SINIR["win_pct"]:
            n.append(f"isabet %{r.win_pct:.0f} > 72 (ızgara/kuyruk imzası)")
        if r.pf >= SINIR["pf"]:
            n.append(f"PF {r.pf:.2f} ≥ 1,5 (ızgara imzası)")
        if r.weeks < SINIR["weeks"]:
            n.append("< 52 hafta")
        if r.trades < SINIR["trades"]:
            n.append("< 300 işlem")
        if "ea_pct" in d and r.ea_pct < SINIR["ea_pct"]:
            n.append("robot < %90")
        if r.drawdown_pct > SINIR["drawdown_pct"]:
            n.append(f"düşüş %{r.drawdown_pct:.0f}")
        if "semboller" in d and isinstance(r.get("semboller"), str) and r.semboller.strip() and not BIZIM.search(r.semboller):
            n.append("bizim enstrüman yok")
        if "ort_tutus_dk" in d and r.ort_tutus_dk == r.ort_tutus_dk and r.ort_tutus_dk < SINIR["tutus"]:
            n.append("tutuş < 15 dk (kopyalanamaz)")
        neden.append("; ".join(n))
    d["neden"] = neden
    d["aday"] = d.neden == ""
    return d.sort_values(["aday", "trades", "drawdown_pct"], ascending=[False, False, True])


def main(dosyalar: list[str]) -> None:
    yollar = [Path(x) for x in dosyalar] or sorted((KOK / "data/raw").glob("aday_*.csv"))
    parca = [pd.read_csv(y, sep=None, engine="python").assign(kaynak=y.name) for y in yollar if "sablon" not in y.name]
    kal = degerlendir(pd.read_csv(KOK / "data/raw/manifest.csv"))
    s = pd.read_csv(KOK / "results/kh01_web_siralama.csv")[["sinyal_id", "izgara_payi", "isabet", "ort_kazanc", "ort_kayip"]]
    k = kal.merge(s, on="sinyal_id")
    kotu = (k.izgara_payi >= 0.2) | ((k.isabet >= 0.75) & (k.ort_kazanc / k.ort_kayip < 0.5))
    sat = [f"# KH-17 aday ön süzgeci\n\nKalibrasyon (30 hesap, yalnız liste değerleri): yönlü {int((k.aday & ~kotu).sum())}/{int((~kotu).sum())} geçti,"
           f" ızgara/kuyruk {int((k.aday & kotu).sum())}/{int(kotu.sum())} geçti.\n"]
    if parca:
        d = degerlendir(pd.concat(parca, ignore_index=True))
        sat += ["| Sıra | Hesap | Hafta | İşlem | İsabet | PF | Düşüş | Durum | Bağlantı |", "|---|---|---|---|---|---|---|---|---|"]
        for i, (_, r) in enumerate(d.iterrows(), 1):
            sat.append(f"| {i} | {r.get('isim', '')} ({int(r.sinyal_id)}) | {r.weeks:.0f} | {r.trades:.0f} | %{r.win_pct:.0f} | {r.pf:.2f} | "
                       f"%{r.drawdown_pct:.0f} | {'**ADAY → indir**' if r.aday else r.neden} | https://www.mql5.com/en/signals/{int(r.sinyal_id)} |")
    else:
        sat.append("Henüz aday listesi yok: `data/raw/aday_sablon.csv`'yi kopyalayıp `aday_<tarih>.csv` olarak doldur.")
    (KOK / "results/kh17_adaylar.md").write_text("\n".join(sat) + "\n")
    print("\n".join(sat))


if __name__ == "__main__":
    main(sys.argv[1:])

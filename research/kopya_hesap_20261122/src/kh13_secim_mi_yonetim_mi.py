"""KH-13 (betimleyici) — AKK sinyallerinden hesapların GİRDİKLERİ ile girmedikleri aynı geometride farklı mı?
Seçim mi yönetim mi: hesap-eşleşen sinyaller AKK geometrisinde kârlıysa sır seçimde; değilse yönetimde (iz süren stop, ekleme).
KASA dönemi (2024-01 → 2026-11-13), her sinyal bağımsız (tek pozisyon kısıtı yok). Eşleşme: aynı yön, hesap girişi sinyal barının ±120 sn içinde.
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K, kh05_ornek_islemler as O, kh09_kopya_duzeltilmis as K9, kh12_akk as A  # noqa: E402

g = A.geometri()
df = A.bar_hazirla(A.EMA_N)
df = df[df["t"] >= pd.Timestamp("2024-01-01").timestamp()].reset_index(drop=True)
d = {k: df[k].to_numpy() for k in ("t", "o", "h", "l", "s")}
sig = df["sinyal_sonraki"].to_numpy(); idx = np.flatnonzero(sig != 0)
poz = pd.read_parquet(K.POZ); bar = K.bar_yukle("XAU")
for h, ad in [("2268766", "Soma"), ("2347514", "CWDT"), ("2111391", "TirolRisk"), ("2269966", "BreakZone")]:
    p = poz[(poz["hesap"] == h) & poz["symbol"].str.upper().str.startswith("XAUUSD")]
    p = p[(p["open_time"] >= pd.to_datetime(bar["t"].iloc[0], unit="s")) & (p["close_time"] <= pd.to_datetime(bar["t"].iloc[-1], unit="s"))]
    _, _, tt = K9.hizala(p, bar)
    ev = pd.DataFrame({"t": tt[0], "y": np.where(p["side"] == "buy", 1, -1)}).drop_duplicates()
    t_ilk, t_son = ev["t"].min(), ev["t"].max()
    sec = idx[(d["t"][idx] >= t_ilk) & (d["t"][idx] <= t_son)]
    es = np.zeros(len(sec), bool)
    for y in (1, -1):
        tv = np.sort(ev.loc[ev["y"] == y, "t"].to_numpy())
        m = sig[sec] == y
        j = np.searchsorted(tv, d["t"][sec[m]] - 120)
        es[np.flatnonzero(m)] = (j < len(tv)) & (tv[np.minimum(j, len(tv) - 1)] <= d["t"][sec[m]] + 120)
    for mod in ("G1", "G2"):
        r = np.array([A.islem(d, int(i), int(sig[i]), g, mod, 1.0, 1.0)[0] for i in sec])
        print(f"{ad:10s} {mod} sinyal {len(sec)} hesapla eşleşen {es.sum()} ({es.mean():.1%}) | eşleşen ort {r[es].mean():+.2f} bp | eşleşmeyen {r[~es].mean():+.2f} bp | hesabın olay sayısı {len(ev)}, AKK'ye düşen payı {es.sum()/len(ev):.1%}")

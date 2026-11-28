"""Hesaplar arası ortak giriş: XAU'da ±30 sn içinde aynı yönde giriş olayı payı + zaman kaydırma plasebosu + önde/geride.

Betimleyici; hüküm yok. Not: momentum/kırılım sistemleri büyük hareketlerde doğal olarak aynı anda tetiklenebilir —
kaydırma plasebosu bunu ölçmez, bu yüzden %10–15 düzeyi ortak tetik olabilir; %80 düzeyi ortak sistem/işletmeci işaretidir.
Kullanım: .venv/bin/python -I research/kopya_hesap_20261122/src/kh06_ortak_giris.py
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
AD = {"2268766": "Soma", "2347514": "CWDT", "2269966": "BreakZone", "2111391": "TirolRisk"}
PENCERE_SN = 30
N_PLASEBO = 50


def olaylar(x: pd.DataFrame, h: str) -> pd.DataFrame:
    return x[x["hesap"] == h].drop_duplicates(subset=["t", "side"])[["t", "side", "open_price"]]


def eslesme(a: pd.DataFrame, b: pd.DataFrame, kayma: int = 0) -> list[tuple[int, float]]:
    out = []
    for s in ("buy", "sell"):
        tb = b[b["side"] == s].sort_values("t")
        arr, px = tb["t"].to_numpy(), tb["open_price"].to_numpy()
        for t, pa in zip(a.loc[a["side"] == s, "t"].to_numpy() + kayma, a.loc[a["side"] == s, "open_price"]):
            i = np.searchsorted(arr, t - PENCERE_SN)
            if i < len(arr) and arr[i] <= t + PENCERE_SN:
                out.append((arr[i] - t, px[i] - pa))
    return out


if __name__ == "__main__":
    p = pd.read_parquet(KOK / "data" / "pozisyonlar.parquet")
    x = p[p["symbol"].str.upper().str.startswith("XAUUSD")].copy()
    x["t"] = x["open_time"].astype("int64") // 10**9
    rng = np.random.default_rng(1)
    satir = []
    for a, b in combinations([h for h in AD if (x["hesap"] == h).any()], 2):
        A, B = olaylar(x, a), olaylar(x, b)
        lo, hi = max(A["t"].min(), B["t"].min()), min(A["t"].max(), B["t"].max())
        A, B = A[A["t"].between(lo, hi)], B[B["t"].between(lo, hi)]
        if min(len(A), len(B)) < 20:
            continue
        e = eslesme(A, B)
        pl = [len(eslesme(A, B, int(k))) for k in rng.integers(3600, 7 * 86400, N_PLASEBO)]
        lag = np.array([z[0] for z in e])
        satir.append({"cift": f"{AD[a]}×{AD[b]}", "olay_a": len(A), "olay_b": len(B), "ortak": len(e),
                      "ortak_payi_a": round(len(e) / len(A), 3), "plasebo_ort": round(float(np.mean(pl)), 1),
                      "b_gecikme_medyan_sn": float(np.median(lag)) if len(lag) else None,
                      "ayni_saniye": round(float((lag == 0).mean()), 2) if len(lag) else None})
    d = pd.DataFrame(satir)
    d.to_csv(KOK / "results" / "kh06_ortak_giris.csv", index=False)
    print(d.to_string(index=False))

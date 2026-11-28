"""Katman 1 örnek işlemlerini mum grafiğinde gösterir (betimleyici).

Her hesaptan bir örnek giriş olayı (kh05 tablosundan): giriş/çıkış okları, girişten önceki 60 dk tepe/dip çizgisi,
history'de varsa son stop/TP seviyesi. Saat Türkiye saati (UTC+3). Mum boyu pencere uzunluğuna göre 1/5/15 dk.
Çıktı: results/kh07_grafik_<hesap>.png + results/kh07_grafik_hepsi.png
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402
import kh05_ornek_islemler as O  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
TR = 3 * 3600
# (hesap, ad, giriş zamanı sunucu saati, sembol) — kh05 örnek tablolarından seçildi
ORNEK = [
    ("2269966", "BreakZone Scalper (XAU)", "2026-11-05 02:17", "XAUUSDb"),
    ("2268766", "Soma PureGold (XAU)", "2026-11-10 18:20", "XAUUSD"),
    ("2347514", "CWDT BAXP (XAU)", "2026-11-12 16:56", "XAUUSD"),
    ("2361794", "AI Wall Street (USTEC)", "2026-10-30 14:04", "USTEC"),
    ("2111391", "TirolRisk (EURUSD)", "2026-11-04 10:41", "EURUSD"),
]
ONCE_DK, SONRA_DK = 90, 30
YESIL, KIRMIZI, MAVI, GRI = "#2e9e5b", "#d1495b", "#3366cc", "#888888"


def olay_sec(b: pd.DataFrame, zaman: str, sembol: str) -> pd.DataFrame:
    t = pd.Timestamp(zaman)
    g = b[(b["symbol"] == sembol) & (b["open_time"].dt.floor("min") == t)]
    if g.empty:
        raise ValueError(f"{sembol} {zaman} bulunamadı")
    return g


def mumlar(bar: pd.DataFrame, t0: int, t1: int) -> pd.DataFrame:
    d = bar[(bar["t"] >= t0) & (bar["t"] <= t1)].copy()
    dk = (t1 - t0) / 60
    adim = 1 if dk <= 180 else 5 if dk <= 900 else 15
    d["k"] = d["t"] // (adim * 60) * adim * 60
    m = d.groupby("k").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"))
    m.index = pd.to_datetime(m.index + TR, unit="s")
    return m, adim


def ciz(ax, bar: pd.DataFrame, g: pd.DataFrame, baslik: str) -> None:
    yon = g["side"].iat[0]
    t_gir = int(g["t_utc"].min())
    sure = int((g["close_time"] - g["open_time"]).dt.total_seconds().median())  # sepette medyan tutuş
    t_cik = t_gir + sure
    m, adim = mumlar(bar, t_gir - ONCE_DK * 60, t_cik + max(SONRA_DK * 60, sure // 4))
    taban = np.median(g["open_price"] - bar.set_index("t")["close"].reindex([t_gir // 60 * 60 - 60]).fillna(g["open_price"].iat[0]).iat[0])
    w = adim / (24 * 60) * 0.7
    for t, r in m.iterrows():
        renk = YESIL if r["close"] >= r["open"] else KIRMIZI
        ax.vlines(t, r["low"], r["high"], color=renk, lw=0.8)
        ax.bar(t, abs(r["close"] - r["open"]) or (r["high"] - r["low"]) * 0.02, w, bottom=min(r["open"], r["close"]), color=renk)
    once = bar[(bar["t"] >= t_gir // 60 * 60 - 3600) & (bar["t"] < t_gir // 60 * 60)]
    x0, x1 = pd.to_datetime(t_gir - 3600 + TR, unit="s"), pd.to_datetime(t_gir + TR, unit="s")
    ax.hlines([once["high"].max(), once["low"].min()], x0, x1, colors=GRI, linestyles="--", lw=1)
    ax.text(x0, once["high"].max(), " önceki 60 dk tepe", va="bottom", fontsize=7, color=GRI)
    ax.text(x0, once["low"].min(), " önceki 60 dk dip", va="top", fontsize=7, color=GRI)
    giris = g["open_price"].mean() - taban
    cikis = g["close_price"].median() - taban
    xg, xc = pd.to_datetime(t_gir + TR, unit="s"), pd.to_datetime(t_cik + TR, unit="s")
    ax.scatter([xg], [giris], marker="^" if yon == "buy" else "v", s=140, color=MAVI, zorder=5,
               label=f"giriş {'AL' if yon == 'buy' else 'SAT'} {g['open_price'].mean():.5g}")
    ax.scatter([xc], [cikis], marker="X", s=110, color="black", zorder=5,
               label=f"çıkış (medyan) {g["close_price"].median():.5g} ({', '.join(sorted(set(g['tip'])))})")
    ax.plot([xg, xc], [giris, cikis], color=MAVI, lw=1, ls=":")
    if g["seviye"].notna().any():
        ax.axhline(g["seviye"].dropna().median() - taban, color="orange", lw=1, ls="-.", label="son stop/TP seviyesi")
    net = g["net"].sum()
    ax.set_title(f"{baslik} — {len(g)} pozisyon, {g['volume'].sum():.2f} lot, net {net:+,.0f} $ · {adim} dk mum",
                 fontsize=9)
    ax.legend(fontsize=7, loc="best")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b %H:%M"))
    ax.tick_params(labelsize=7)
    ax.grid(alpha=0.2)


if __name__ == "__main__":
    poz = pd.read_parquet(K.POZ)
    barlar = {e: K.bar_yukle(e) for e in K.KAYNAK}
    fig, axs = plt.subplots(3, 2, figsize=(16, 15))
    for ax, (h, ad, zaman, sembol) in zip(axs.flat, ORNEK):
        p, _, _, b = O.hesap_isle(h, poz, barlar)
        g = olay_sec(b, zaman, sembol)
        bar = barlar[K.enstruman(sembol)]
        ciz(ax, bar, g, ad)
        f2, a2 = plt.subplots(figsize=(11, 5.5))
        ciz(a2, bar, g, ad)
        f2.tight_layout()
        f2.savefig(KOK / "results" / f"kh07_grafik_{h}.png", dpi=130)
        plt.close(f2)
    axs.flat[-1].axis("off")
    axs.flat[-1].text(0.02, 0.95, "Okuma\n\n▲/▼ mavi: hesabın girişi (fiyat bizim Dukascopy\nbarımıza hizalandı)\n✕ siyah: çıkış\n"
                      "Gri kesik: girişten önceki 60 dk tepe/dip\nTuruncu: history'deki son stop/TP seviyesi\n\n"
                      "Ortak örüntü: alış önceki 60 dk tepesinin üstünde,\nsatış dibinin altında — kırılım/momentum girişi.\n"
                      "Saatler Türkiye saati.", va="top", fontsize=10)
    fig.suptitle("Katman 1 hesapları — örnek işlemler grafik üzerinde", fontsize=13)
    fig.tight_layout()
    fig.savefig(KOK / "results" / "kh07_grafik_hepsi.png", dpi=110)
    print("tamam")

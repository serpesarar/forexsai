"""Katman 1 hesapları — enstrüman dağılımı, giriş yeri profili ve son 5 işlem örneği (betimleyici, hüküm yok).

Giriş bağlamı yalnız girişten ÖNCE kapanmış barlarla hesaplanır (bizim 1m barlarımız, KH-03 saat hizalamasıyla):
- konum60: giriş fiyatının önceki 60 dk aralığındaki yeri (0 = dip, 1 = tepe)
- once15_bp: girişten önceki 15 dk hareket (bp)
- trend4s: fiyat, önceki 240 bar EMA'sının üstünde mi
Kapanış tipi: history'deki "[sl …]" / "[tp …]" yorumu; yoksa "bot/elle".

Kullanım: .venv/bin/python -I research/kopya_hesap_20261122/src/kh05_ornek_islemler.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
HESAPLAR = {"2269966": "BreakZone Scalper HFM", "2268766": "Soma PureGold Indexes and Oil", "2111391": "TirolRisk Der Swinger",
            "2361794": "AI Wall Street EA", "2347514": "CWDT BAXP", "2103795": "Bitcoin Scalp Pro"}
ORNEK_N = 5
PENCERE = 60
ONCE = 15
EMA_N = 240
TR = 3 * 3600  # Türkiye saati = UTC+3


def btc_bar() -> pd.DataFrame:
    d = pd.read_parquet(K.ROOT / "research/btc_5y_20261021/data/btc_1m.parquet")
    t = pd.to_datetime(d["ts"], utc=True).astype("int64") // 10**9
    return pd.DataFrame({"t": t, "open": d["open"], "high": d["high"], "low": d["low"], "close": d["close"],
                         "spr": d["close"] * 1e-4}).sort_values("t").reset_index(drop=True)


def cikis_tipleri(hesap: str, grup: str, p: pd.DataFrame) -> pd.DataFrame:
    h = pd.read_csv(KOK / "data/raw/history" / f"{hesap}_{grup}.history.csv", sep=";", encoding="utf-8-sig", dtype=str)
    h = h[h["Direction"] == "Out"].copy()
    h["t"] = pd.to_datetime(h["Time"], format="%Y.%m.%d %H:%M:%S")
    h["px"] = h["Price"].str.replace(" ", "").astype(float).round(5)
    yorum = h["Comment"].fillna("")
    h["tip"] = np.select([yorum.str.contains(r"\[sl"), yorum.str.contains(r"\[tp"), yorum.str.contains("so:")],
                         ["SL", "TP", "stop-out"], "bot/elle")
    h["seviye"] = yorum.str.extract(r"\[(?:sl|tp) ([\d.\s]+)\]")[0].str.replace(" ", "").astype(float)
    h["sira"] = h.groupby(["Symbol", "t", "px"]).cumcount()
    p = p.assign(px=p["close_price"].round(5))
    p["sira"] = p.groupby(["symbol", "close_time", "px"]).cumcount()
    m = p.merge(h[["Symbol", "t", "px", "sira", "tip", "seviye"]], left_on=["symbol", "close_time", "px", "sira"],
                right_on=["Symbol", "t", "px", "sira"], how="left")
    return m.drop(columns=["Symbol", "t", "px", "sira"]).assign(tip=lambda x: x["tip"].fillna("?"))


def baglam(g: pd.DataFrame, bar: pd.DataFrame, t_utc: np.ndarray) -> pd.DataFrame:
    bt, hi, lo, cl = (bar[c].to_numpy() for c in ("t", "high", "low", "close"))
    ema = pd.Series(cl).ewm(span=EMA_N, adjust=False).mean().to_numpy()
    i = np.searchsorted(bt, t_utc // 60 * 60)  # giriş dakikasının barı; bağlam ondan ÖNCEKİ barlar
    kon, once, tr = [], [], []
    dakika = t_utc // 60 * 60
    for k, dk in zip(i, dakika):
        if k < EMA_N or k >= len(bt) or bt[k] != dk:  # bar verisinin dışı / seans boşluğu → bağlam yok
            kon.append(np.nan), once.append(np.nan), tr.append(np.nan)
            continue
        h60, l60 = hi[k - PENCERE:k].max(), lo[k - PENCERE:k].min()
        ref = cl[k - 1]
        kon.append((ref - l60) / (h60 - l60) if h60 > l60 else np.nan)
        once.append((ref / cl[k - 1 - ONCE] - 1) * 1e4)
        tr.append(ref > ema[k - 1])
    return g.assign(konum60=np.round(kon, 2), once15_bp=np.round(once, 1), trend_ust=tr)


def hesap_isle(hesap: str, poz: pd.DataFrame, barlar: dict) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    p = poz[poz["hesap"] == hesap].copy()
    grup = p["grup"].iat[0]
    p = cikis_tipleri(hesap, grup, p)
    p["ens"] = p["symbol"].map(lambda s: K.enstruman(s) or ("BTC" if s.upper().startswith("BTC") else None))
    p["bp"] = np.where(p["side"] == "buy", 1, -1) * (p["close_price"] - p["open_price"]) / p["open_price"] * 1e4
    dag = (p.groupby("symbol").agg(islem=("net", "size"), alis_payi=("side", lambda s: (s == "buy").mean()),
                                   isabet=("net", lambda s: (s > 0).mean()), net=("net", "sum"),
                                   tutus_dk=("close_time", lambda s: np.nan))
           .sort_values("islem", ascending=False))
    dag["tutus_dk"] = (p.assign(dk=(p["close_time"] - p["open_time"]).dt.total_seconds() / 60)
                       .groupby("symbol")["dk"].median())
    dag["pay"] = dag["islem"] / dag["islem"].sum()
    notlar, parcalar = [], []
    for ens, g in p[p["ens"].notna()].groupby("ens"):
        bar = barlar.get(ens)
        if bar is None:
            continue
        model, oran, tt = K.hizala(g, bar)
        notlar.append(f"{ens}: saat modeli {model}, hizalama {oran:.0%}")
        if oran < K.HIZA_MIN:
            continue
        parcalar.append(baglam(g.assign(t_utc=tt[0]), bar, tt[0]))
    b = pd.concat(parcalar) if parcalar else p.iloc[0:0]
    return p, dag, notlar, b


def md(d: pd.DataFrame, index: bool = True) -> str:
    """tabulate'siz basit markdown tablo."""
    d = d.reset_index() if index else d
    satir = ["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * len(d.columns)]
    satir += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |" for r in d.itertuples(index=False)]
    return "\n".join(satir)


def rastgele_taban(b: pd.DataFrame, barlar: dict, rng) -> dict:
    """Aynı enstrüman ve dönemden rastgele dakikalarda konum60 — "nerede açıyor" kıyas tabanı."""
    parca = []
    for ens, g in b.groupby("ens"):
        bar = barlar[ens]
        t = rng.integers(int(g["t_utc"].min()), int(g["t_utc"].max()), 3000)
        r = baglam(pd.DataFrame({"x": np.zeros(len(t))}), bar, t)
        parca.append(r["konum60"].dropna())
    k = pd.concat(parca) if parca else pd.Series(dtype=float)
    return {"rastgele_medyan_konum60": k.median(), "rastgele_ust10": (k >= 0.9).mean(), "rastgele_alt10": (k <= 0.1).mean()}


def profil(b: pd.DataFrame) -> dict:
    if "konum60" not in b:
        return {}
    b = b.dropna(subset=["konum60"])
    if b.empty:
        return {}
    al, sat = b[b["side"] == "buy"], b[b["side"] == "sell"]
    yon = np.where(b["side"] == "buy", 1, -1)
    return {"n_baglam": len(b), "alis_medyan_konum60": al["konum60"].median(), "satis_medyan_konum60": sat["konum60"].median(),
            "alis_ust10": (al["konum60"] >= 0.9).mean(), "satis_alt10": (sat["konum60"] <= 0.1).mean(),
            "alis_alt_ucte": (al["konum60"] < 1 / 3).mean(), "satis_ust_ucte": (sat["konum60"] > 2 / 3).mean(),
            "ters_hareket_payi": (yon * b["once15_bp"] < 0).mean(),
            "trendle_ayni_yon": ((b["side"] == "buy") == b["trend_ust"]).mean()}


def ornekler(p: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Bağlamı ölçülebilen en kalabalık enstrümanda son 5 AYRI giriş olayı (aynı dakika+yön = tek olay)."""
    kaynak = b.dropna(subset=["konum60"]) if "konum60" in b else b
    if kaynak.empty:
        kaynak = p.assign(t_utc=np.nan, konum60=np.nan, once15_bp=np.nan, trend_ust=np.nan)
    ana = kaynak["symbol"].value_counts().index[0]
    s = kaynak[kaynak["symbol"] == ana].copy()
    s["olay"] = s["open_time"].dt.floor("min").astype(str) + s["side"]
    s["tutus_dk"] = (s["close_time"] - s["open_time"]).dt.total_seconds() / 60
    s["mesafe_bp"] = ((s["seviye"] - s["open_price"]) / s["open_price"] * 1e4 * np.where(s["side"] == "buy", 1, -1))
    o = s.groupby("olay", sort=False).agg(
        giris_sunucu=("open_time", "min"), t_utc=("t_utc", "min"), sembol=("symbol", "first"), yon=("side", "first"),
        pozisyon=("net", "size"), lot=("volume", "sum"), giris=("open_price", "mean"), cikis=("close_price", "mean"),
        tutus_dk=("tutus_dk", "median"), bp=("bp", "mean"), net=("net", "sum"),
        cikis_tipi=("tip", lambda x: ",".join(sorted(set(x)))), stop_tp_bp=("mesafe_bp", "median"),
        konum60=("konum60", "first"), once15_bp=("once15_bp", "first"), trend_ust=("trend_ust", "first"))
    o = o.sort_values("giris_sunucu").tail(ORNEK_N)
    o["giris_tr"] = o["t_utc"].map(lambda x: "" if pd.isna(x) else pd.Timestamp(int(x) + TR, unit="s").strftime("%Y-%m-%d %H:%M"))
    return o.drop(columns=["t_utc"])


if __name__ == "__main__":
    poz = pd.read_parquet(K.POZ)
    barlar = {e: K.bar_yukle(e) for e in K.KAYNAK}
    barlar["BTC"] = btc_bar()
    cikti = ["# Katman 1 — enstrümanlar, giriş yeri ve son 5 işlem (2026-11-22)\n"]
    for h, ad in HESAPLAR.items():
        p, dag, notlar, b = hesap_isle(h, poz, barlar)
        pr = profil(b)
        if pr:
            pr.update(rastgele_taban(b.dropna(subset=["konum60"]), barlar, np.random.default_rng(7)))
        ex = p["tip"].value_counts(normalize=True).round(3).to_dict()
        cikti.append(f"\n## {ad} ({h})\nÇıkış tipleri: {ex}\nHizalama: {'; '.join(notlar)}\nGiriş profili: "
                     f"{ {k: round(v, 3) for k, v in pr.items()} }\n")
        cikti.append(md(dag.round(3)))
        o = ornekler(p, b)
        cikti.append("\n" + md(o.round({"lot": 2, "giris": 5, "cikis": 5, "tutus_dk": 1, "bp": 1, "net": 2,
                                          "stop_tp_bp": 1, "konum60": 2, "once15_bp": 1}), index=False) + "\n")
    metin = "\n".join(cikti)
    (KOK / "results" / "kh05_ornek_islemler.md").write_text(metin, encoding="utf-8")
    print(metin)

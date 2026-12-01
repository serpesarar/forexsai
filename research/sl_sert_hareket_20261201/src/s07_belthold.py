"""EK-3b: 30m aleyhte belt-hold → girme, uzun geçmiş sentetik braket 5 kaynakta (sonradan tek hipotez)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd, talib
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT / "research/ndx_islem_hacmi_20261201/src"))
from hv_diger import load_1m, atr5, GEO  # noqa
import sh_core as C  # noqa
SRCS = [("MT5 NAS100", ROOT / "research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet", (2.0, 0.727, range(14, 21))),
        ("MT5 GER40", ROOT / "veri_merkezi/data/mt5_m1/GER40.parquet", GEO["GDAXI.INDX"]),
        ("Duka DAX", ROOT / "research/fibo_altin_bolge_20261116/cache/DAX_1m_raw.parquet", GEO["GDAXI.INDX"]),
        ("Duka XAU", ROOT / "research/fibo_altin_bolge_20261116/cache/XAU_1m_raw.parquet", GEO["XAUUSD"]),
        ("MT5 SpotCrude", ROOT / "veri_merkezi/data/mt5_m1/SpotCrude.parquet", GEO["USOIL.FOREX"])]
out = []
for lab, p, (ksl, rr, hours) in SRCS:
    d = load_1m(p); t = d.t.to_numpy(np.int64); o, h, l, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a5 = atr5(t, h, l, c)
    b = t // 1800
    g = pd.DataFrame({"b": b, "o": o, "h": h, "l": l, "c": c}).groupby("b").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"))
    bh = talib.CDLBELTHOLD(*(g[k].to_numpy(float) for k in "ohlc"))
    end = (g.index.to_numpy() + 1) * 1800
    hr = (t // 3600) % 24; mn = (t // 60) % 60; dow = pd.to_datetime(t, unit="s").dayofweek.to_numpy()
    for i in np.flatnonzero((mn == 0) & np.isin(hr, list(hours)) & (dow < 5)):
        k = i + 1
        if k >= len(t) - 2 or t[k] - t[i] != 60 or not np.isfinite(a5[k]) or a5[k] <= 0:
            continue
        q = int(np.searchsorted(end, t[k], side="right")) - 1
        if q < 20:
            continue
        sl = ksl * a5[k]; tp = rr * sl; e = min(len(t), k + 480)
        yr = pd.Timestamp(int(t[k]), unit="s").year; per = "TRAIN" if yr <= 2022 else ("VAL" if yr <= 2024 else "OOS")
        for sgn in (1, -1):
            S, T = o[k] - sgn * sl, o[k] + sgn * tp
            hs = (l[k:e] <= S) if sgn > 0 else (h[k:e] >= S); ht = (h[k:e] >= T) if sgn > 0 else (l[k:e] <= T)
            a = hs | ht
            if not a.any():
                continue
            off = int(np.argmax(a))
            R = -1.0 if hs[off] else rr
            out.append({"kaynak": lab, "period": per, "day": int(t[k] // 86400), "R": R, "flag": int(np.sign(bh[q]) * sgn == -1)})
    print(lab, "tamam", flush=True)
df = pd.DataFrame(out); df.to_pickle(HERE.parent / "results/s07_belthold.pkl")
rows = []
for lab, g in df.groupby("kaynak", sort=False):
    f = g[g.flag == 1]; nf = g[g.flag == 0]
    dR = -f.R.mean()                      # girmemek = −R; işaret: + ise belt-hold'lu işlemler eksi
    d = {"kaynak": lab, "n": len(g), "n_bayrak": len(f), "SL_bayrak": round((f.R < 0).mean(), 3), "SL_diger": round((nf.R < 0).mean(), 3),
         "R_bayrak": round(f.R.mean(), 3), "R_diger": round(nf.R.mean(), 3), "girme_dR": round(dR, 3)}
    for p in ("TRAIN", "VAL", "OOS"):
        ff = f[f.period == p]; d[f"girme_dR_{p}"] = round(-ff.R.mean(), 3) if len(ff) > 9 else None
    dd = f.groupby("day").R.agg(["sum", "count"]).to_numpy(); rng = np.random.default_rng(2)
    bs = dd[rng.integers(0, len(dd), (2000, len(dd)))].sum(1)
    d["P_girme>0"] = round(float(np.mean(-bs[:, 0] / bs[:, 1] > 0)), 3)
    d["fark_vs_diger"] = round(nf.R.mean() - f.R.mean(), 3)   # belt-hold'lu işlemler diğerlerinden ne kadar kötü
    rows.append(d)
r = pd.DataFrame(rows); r.to_csv(HERE.parent / "results/s07_belthold.csv", index=False); print(r.to_string(index=False))

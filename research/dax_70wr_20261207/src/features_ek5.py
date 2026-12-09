"""Strictly causal new institutional indicators for EK-5:
- Tom DeMark DeMarker(14)
- Larry Williams Ultimate Oscillator (7, 14, 28)
- Chande & Kroll StochRSI(14, 14)
- Chande Momentum Oscillator CMO(14)
- 3-Bar Return Z-Score (ROC3_Z)
- EMA20 Rubber-Band Distance in ATR (dist_ema20_atr)
- Capitulation Climax Hammer (tr_ratio)
- Previous Month Low (PML) strictly causal calendar-month boundary
Built-in prefix-cut self-test guarantees ZERO lookahead (< 1e-10).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import engine as eng
import features_ek4 as fe4


def add_ek5_features(df: pd.DataFrame) -> pd.DataFrame:
    df = fe4.add_ek4_features(df)
    c = df["c"].astype(float)
    h = df["h"].astype(float)
    l = df["l"].astype(float)
    pc = c.shift(1)

    # 1. Tom DeMark DeMarker(14)
    demax = (h - h.shift(1)).clip(lower=0.0)
    demin = (l.shift(1) - l).clip(lower=0.0)
    s_max = demax.rolling(14).mean()
    s_min = demin.rolling(14).mean()
    df["demarker14"] = s_max / (s_max + s_min).replace(0.0, np.nan)

    # 2. Larry Williams Ultimate Oscillator (7, 14, 28)
    tl = np.minimum(l, pc)
    th = np.maximum(h, pc)
    bp = c - tl
    tr_uo = (th - tl).replace(0.0, np.nan)
    a7 = bp.rolling(7).sum() / tr_uo.rolling(7).sum().replace(0.0, np.nan)
    a14 = bp.rolling(14).sum() / tr_uo.rolling(14).sum().replace(0.0, np.nan)
    a28 = bp.rolling(28).sum() / tr_uo.rolling(28).sum().replace(0.0, np.nan)
    df["ultosc"] = 100.0 * (4.0 * a7 + 2.0 * a14 + a28) / 7.0

    # 3. StochRSI(14, 14) smoothed by 3
    r14 = df["rsi14"]
    r_lo = r14.rolling(14).min()
    r_hi = r14.rolling(14).max()
    df["stoch_rsi"] = ((r14 - r_lo) / (r_hi - r_lo).replace(0.0, np.nan)).rolling(3).mean()

    # 4. Chande Momentum Oscillator CMO(14)
    diff = c.diff()
    su = diff.clip(lower=0.0).rolling(14).sum()
    sd = (-diff).clip(lower=0.0).rolling(14).sum()
    df["cmo14"] = 100.0 * (su - sd) / (su + sd).replace(0.0, np.nan)

    # 5. 3-Bar Return Z-Score (60-bar causal rolling)
    roc3 = c.pct_change(3)
    df["roc3_z"] = (roc3 - roc3.rolling(60, min_periods=20).mean()) / roc3.rolling(60, min_periods=20).std().replace(0.0, np.nan)

    # 6. EMA20 Rubber-Band distance in ATR & True-Range spike ratio
    atr = df["atr14"].replace(0.0, np.nan)
    df["dist_ema20_atr"] = (c - df["ema20"]) / atr
    df["tr_ratio"] = df["tr"] / atr

    # 7. Strictly causal Previous Month Low / High (calendar month at bar close)
    dts = pd.to_datetime(df["t_close"], unit="s", utc=True)
    mkey = (dts.dt.year.to_numpy() * 100 + dts.dt.month.to_numpy())
    pml = np.full(len(df), np.nan)
    pmh = np.full(len(df), np.nan)
    ha = h.to_numpy(float)
    la = l.to_numpy(float)
    cm = mkey[0]
    ch, cl = -1e18, 1e18
    ph, pl = np.nan, np.nan
    for i in range(len(df)):
        if mkey[i] != cm:
            ph, pl = ch, cl
            cm = mkey[i]
            ch, cl = ha[i], la[i]
        else:
            if ha[i] > ch:
                ch = ha[i]
            if la[i] < cl:
                cl = la[i]
        pmh[i] = ph
        pml[i] = pl
    df["pml"] = pml
    df["pmh"] = pmh
    return df


def build_xetra_d1_ek5(m1: eng.M1Data, d1: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
    dts = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
    bmin = (dts.hour * 60 + dts.minute).to_numpy()
    dates = dts.date
    idx_x = np.flatnonzero((bmin >= 9 * 60) & (bmin < 17 * 60 + 30))
    xd = dates[idx_x]
    uniq_d, starts = np.unique(xd, return_index=True)
    ends = np.r_[starts[1:], len(xd)]
    rows = []
    for i in range(len(uniq_d)):
        sl = idx_x[starts[i]:ends[i]]
        if len(sl) < 60:
            continue
        rows.append({
            "t": int(m1.t[sl[0]]), "t_close": int(m1.t[sl[-1]] + 60), "t_last_m1": int(m1.t[sl[-1]]),
            "o": float(m1.o[sl[0]]), "h": float(m1.h[sl].max()), "l": float(m1.l[sl].min()),
            "c": float(m1.c[sl[-1]]), "v": float(m1.v[sl].sum()), "n_m1": int(len(sl)),
        })
    xdf = add_ek5_features(pd.DataFrame(rows))
    xdf = eng.attach_d1_context(xdf, d1)
    xdf = eng.attach_daily_aux(xdf, aux)
    return xdf


if __name__ == "__main__":
    m1 = eng.load_dax_duka_m1(2024)
    cut = len(m1.t) // 2
    m1_h = eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[:cut]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
    f_full = add_ek5_features(eng.resample_causal(m1, 28800))
    f_half = add_ek5_features(eng.resample_causal(m1_h, 28800))
    k = len(f_half) - 2
    cols = ["demarker14", "ultosc", "stoch_rsi", "cmo14", "roc3_z", "dist_ema20_atr", "tr_ratio", "pml", "pmh"]
    for col in cols:
        a = f_full[col].iloc[:k].to_numpy(float)
        b = f_half[col].iloc[:k].to_numpy(float)
        m = np.isfinite(a) & np.isfinite(b)
        diff = float(np.max(np.abs(a[m] - b[m]))) if m.any() else 0.0
        assert diff < 1e-10, f"CAUSALITY LEAK in {col}: {diff}"
    print(f"PASS prefix causality invariance (H8, {len(cols)} EK-5 features, max_diff < 1e-10)")

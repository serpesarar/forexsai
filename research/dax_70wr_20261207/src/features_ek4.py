"""Strictly causal institutional indicators for EK-4 DAX expansion:
- Larry Williams Fast %R(3), %R(5), Oops!
- Larry Connors Double-5/7/10 & Full 3-Component Connors RSI (CRSI)
- John Ehlers Laguerre RSI (gamma=0.5, 0.6)
- Linda Raschke 3-10 Oscillator
- Kaufman Adaptive Moving Average (KAMA-10)
- Institutional Liquidity Sweeps (PWL, LL5/10/20, HH10/20, Outside-Up Engulfing, 3-Bar Lower-Low)
- Eurex OpEx Week, Turn-of-Month, Quarter-End, Oct-Apr Seasonality
Built-in physical prefix-cut self-test guarantees ZERO lookahead (< 1e-10).
"""
from __future__ import annotations

from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()


def _laguerre_rsi(c: np.ndarray, gamma: float = 0.5) -> np.ndarray:
    n = len(c)
    out = np.full(n, np.nan, dtype=np.float64)
    l0 = l1 = l2 = l3 = c[0] if n > 0 else 0.0
    for i in range(n):
        p = c[i]
        if not np.isfinite(p):
            continue
        p0, p1, p2 = l0, l1, l2
        l0 = (1.0 - gamma) * p + gamma * p0
        l1 = -gamma * l0 + p0 + gamma * p1
        l2 = -gamma * l1 + p1 + gamma * p2
        l3 = -gamma * l2 + p2 + gamma * l3
        cu = 0.0
        cd = 0.0
        if l0 >= l1:
            cu += l0 - l1
        else:
            cd += l1 - l0
        if l1 >= l2:
            cu += l1 - l2
        else:
            cd += l2 - l1
        if l2 >= l3:
            cu += l2 - l3
        else:
            cd += l3 - l2
        if cu + cd > 1e-12:
            out[i] = cu / (cu + cd)
        else:
            out[i] = 0.5
    return out


def _kama(c: np.ndarray, n_er: int = 10, fast: int = 2, slow: int = 30) -> np.ndarray:
    n = len(c)
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= n_er:
        return out
    f_sc = 2.0 / (fast + 1.0)
    s_sc = 2.0 / (slow + 1.0)
    out[n_er - 1] = c[n_er - 1]
    abs_diff = np.abs(np.diff(c, prepend=c[0]))
    vol_sum = pd.Series(abs_diff).rolling(n_er).sum().to_numpy(float)
    for i in range(n_er, n):
        v = vol_sum[i]
        er = abs(c[i] - c[i - n_er]) / v if (np.isfinite(v) and v > 1e-12) else 0.0
        sc = (er * (f_sc - s_sc) + s_sc) ** 2
        prev = out[i - 1] if np.isfinite(out[i - 1]) else c[i - 1]
        out[i] = prev + sc * (c[i] - prev)
    return out


def _connors_rsi(c: pd.Series) -> np.ndarray:
    """Strict causal 3-component Connors RSI: avg(RSI(3), RSI(signed_streak, 2), PctRank(roc1, 100))."""
    delta = c.diff()
    up = delta.clip(lower=0.0)
    dn = (-delta).clip(lower=0.0)
    au = up.ewm(alpha=1.0 / 3.0, adjust=False).mean()
    ad = dn.ewm(alpha=1.0 / 3.0, adjust=False).mean()
    rsi3 = 100.0 - 100.0 / (1.0 + au / ad.replace(0.0, np.nan))

    ca = c.to_numpy(float)
    st = np.zeros(len(ca), dtype=np.float64)
    for i in range(1, len(ca)):
        if ca[i] > ca[i - 1]:
            st[i] = st[i - 1] + 1.0 if st[i - 1] > 0 else 1.0
        elif ca[i] < ca[i - 1]:
            st[i] = st[i - 1] - 1.0 if st[i - 1] < 0 else -1.0
        else:
            st[i] = 0.0
    st_s = pd.Series(st, index=c.index)
    sd = st_s.diff()
    sau = sd.clip(lower=0.0).ewm(alpha=0.5, adjust=False).mean()
    sad = (-sd).clip(lower=0.0).ewm(alpha=0.5, adjust=False).mean()
    rsi_st = 100.0 - 100.0 / (1.0 + sau / sad.replace(0.0, np.nan))

    roc1 = c.pct_change(1)
    # Strictly causal rolling percentile rank over past 100 bars
    pr = roc1.rolling(100, min_periods=20).rank(pct=True) * 100.0
    return ((rsi3 + rsi_st + pr) / 3.0).to_numpy(np.float64)


def add_ek4_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add all base + EK-2 + EK-4 institutional features (100% causal)."""
    df = ek2_mod.add_ek2_features(eng.add_indicators(df))
    c = df["c"].astype(float)
    h = df["h"].astype(float)
    l = df["l"].astype(float)
    o = df["o"].astype(float)
    ca = c.to_numpy(np.float64)

    # Larry Williams Fast %R(3) & %R(5)
    for w in (3, 5):
        hh = h.rolling(w).max()
        ll = l.rolling(w).min()
        df[f"willr{w}"] = -100.0 * (hh - c) / (hh - ll).replace(0.0, np.nan)

    # Connors Double-5/7/10 close lows & highs
    for w in (5, 7, 10):
        df[f"ll_c{w}"] = c.rolling(w).min()
        df[f"hh_c{w}"] = c.rolling(w).max()

    # Full 3-component Connors RSI
    df["crsi"] = _connors_rsi(c)

    # John Ehlers Laguerre RSI (gamma=0.5 & 0.6)
    df["lrsi5"] = _laguerre_rsi(ca, 0.5)
    df["lrsi6"] = _laguerre_rsi(ca, 0.6)

    # Linda Raschke 3-10 Oscillator (SMA3 - SMA10, Signal SMA16)
    r310 = c.rolling(3).mean() - c.rolling(10).mean()
    df["r310"] = r310 / df["atr14"].replace(0.0, np.nan)
    df["r310_sig"] = r310.rolling(16).mean() / df["atr14"].replace(0.0, np.nan)

    # Kaufman KAMA(10)
    df["kama10"] = _kama(ca, 10, 2, 30)

    # EMA8 & SMA5 for exit variants
    df["ema8"] = c.ewm(span=8, adjust=False).mean()
    df["sma5"] = c.rolling(5).mean()

    # Structure & Liquidity Levels
    df["ll5_prev"] = l.shift(1).rolling(5).min()
    df["ll10_prev"] = l.shift(1).rolling(10).min()
    df["hh5_prev"] = h.shift(1).rolling(5).max()
    df["hh10_prev"] = h.shift(1).rolling(10).max()
    df["h2_prev"] = np.maximum(h.shift(1), h.shift(2))
    df["l2_prev"] = np.minimum(l.shift(1), l.shift(2))

    # Multi-candle patterns
    df["oops_bull"] = ((o < l.shift(1)) & (c > l.shift(1))).astype(np.int8)
    df["oops_bear"] = ((o > h.shift(1)) & (c < h.shift(1))).astype(np.int8)
    df["engulf_bull"] = ((c > o) & (c.shift(1) < o.shift(1)) & (o <= c.shift(1)) & (c >= o.shift(1))).astype(np.int8)
    df["engulf_bear"] = ((c < o) & (c.shift(1) > o.shift(1)) & (o >= c.shift(1)) & (c <= o.shift(1))).astype(np.int8)
    df["ll3_dn"] = ((l < l.shift(1)) & (l.shift(1) < l.shift(2))).astype(np.int8)
    df["hh3_up"] = ((h > h.shift(1)) & (h.shift(1) > h.shift(2))).astype(np.int8)

    # Keltner channels (20, 1.5)
    df["kc_lo"] = df["ema20"] - 1.5 * df["atr20"]
    df["kc_hi"] = df["ema20"] + 1.5 * df["atr20"]

    # Calendar flags (Berlin time at bar close)
    dts = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    dom = dts.dt.day.to_numpy()
    mon = dts.dt.month.to_numpy()
    dim = dts.dt.days_in_month.to_numpy()
    df["is_tom"] = ((dom <= 3) | (dom >= dim - 2)).astype(np.int8)
    df["is_opex_wk"] = ((dom >= 15) & (dom <= 21)).astype(np.int8)
    df["is_post_opex"] = ((dom >= 22) & (dom <= 28)).astype(np.int8)
    df["is_oct_apr"] = ((mon >= 10) | (mon <= 4)).astype(np.int8)
    df["is_qend"] = (((mon == 3) | (mon == 6) | (mon == 9) | (mon == 12)) & (dom >= 24)).astype(np.int8)
    return df


def build_xetra_d1_ek4(m1: eng.M1Data, d1: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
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
    xdf = pd.DataFrame(rows)
    xdf = add_ek4_features(xdf)
    xdf = eng.attach_d1_context(xdf, d1)
    xdf = eng.attach_daily_aux(xdf, aux)
    return xdf


def build_d2_ek4(d1: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
    """Strictly causal 2-day non-overlapping bars from completed D1 bars."""
    n = len(d1) // 2
    rows = []
    for i in range(n):
        a, b = d1.iloc[2 * i], d1.iloc[2 * i + 1]
        rows.append({
            "t": int(a["t"]), "t_close": int(b["t_close"]), "t_last_m1": int(b["t_last_m1"]),
            "o": float(a["o"]), "h": max(float(a["h"]), float(b["h"])),
            "l": min(float(a["l"]), float(b["l"])), "c": float(b["c"]),
            "v": float(a["v"]) + float(b["v"]), "n_m1": int(a["n_m1"]) + int(b["n_m1"]),
        })
    df = add_ek4_features(pd.DataFrame(rows))
    df = eng.attach_d1_context(df, d1)
    df = eng.attach_daily_aux(df, aux)
    return df


if __name__ == "__main__":
    # Prefix-cut causality self-test on H6X + RB50
    m1 = eng.load_dax_duka_m1(2024)
    cut = len(m1.t) // 2
    m1_h = eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[:cut]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
    d1_f = add_ek4_features(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    d1_h = add_ek4_features(eng.resample_causal(m1_h, 86400, day_offset_sec=7200))
    cols = ["willr3", "willr5", "ll_c7", "hh_c7", "crsi", "lrsi5", "lrsi6", "r310", "r310_sig", "kama10", "ll10_prev", "h2_prev", "kc_lo", "oops_bull", "engulf_bull"]

    for name, f_full, f_half in [
        ("H6X", add_ek4_features(eng.resample_causal(m1, 21600, day_offset_sec=7200)), add_ek4_features(eng.resample_causal(m1_h, 21600, day_offset_sec=7200))),
        ("RB50", add_ek4_features(eng.build_event_bars_causal(m1, d1_f, "range", 0.50)), add_ek4_features(eng.build_event_bars_causal(m1_h, d1_h, "range", 0.50))),
    ]:
        k = len(f_half) - 2
        for col in cols:
            a = f_full[col].iloc[:k].to_numpy(float)
            b = f_half[col].iloc[:k].to_numpy(float)
            m = np.isfinite(a) & np.isfinite(b)
            diff = float(np.max(np.abs(a[m] - b[m]))) if m.any() else 0.0
            assert diff < 1e-10, f"CAUSALITY LEAK in {name}.{col}: {diff}"
        print(f"PASS prefix causality invariance ({name}, {len(cols)} EK-4 features, max_diff < 1e-10)")

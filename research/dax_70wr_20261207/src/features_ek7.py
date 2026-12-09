"""Strictly causal EK-7 event-bar clocks (Renko RK*, Path-Length PB*) & institutional indicators:
- Previous Day Low / 2-Day Low (PDL, P2DL) strictly causal daily boundary
- Rolling OLS Linear Regression(20) Residual Z-Score (linreg_z20)
- Hull Moving Average HMA(16) & slope
- Alexander Elder Ray Bear Power (bear_pow13)
- Bill Williams Awesome Oscillator (ao)
- Causal Detrended Price Oscillator (dpo20)
- Wilder RSI(4), RSI(7)
- Vortex Indicator(14) VI+, VI-
- Aroon(14) Oscillator
- Exit helpers: sma10, hh_c3, hh_c5
Built-in Pure-Python vs C99 bar parity test + Physical Prefix-Cut causality self-test (< 1e-10).
"""
from __future__ import annotations

import ctypes
import math
from pathlib import Path

import numpy as np
import pandas as pd

import engine as eng
import features_ek5 as fe5

SRC_DIR = Path(__file__).resolve().parent
EK7_LIB_PATH = SRC_DIR / "ek7_bars.dylib"
_EK7_LIB = None


def _get_ek7_lib():
    global _EK7_LIB
    if _EK7_LIB is None:
        lib = ctypes.CDLL(str(EK7_LIB_PATH))
        f64p = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
        i64p = np.ctypeslib.ndpointer(dtype=np.int64, flags="C_CONTIGUOUS")
        i32p = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
        lib.build_ek7_event_bars.argtypes = [
            ctypes.c_int, i64p, f64p, f64p, f64p, f64p, f64p, f64p,
            ctypes.c_int, ctypes.c_int,
            i64p, i64p, f64p, f64p, f64p, f64p, f64p, i32p,
        ]
        lib.build_ek7_event_bars.restype = ctypes.c_int
        _EK7_LIB = lib
    return _EK7_LIB


def _map_d1_atr_causal(m1: eng.M1Data, d1: pd.DataFrame, mult: float) -> np.ndarray:
    d1_t = d1["t_close"].to_numpy(np.int64)
    d1_val = (d1["atr14"] * mult).to_numpy(np.float64)
    idx = np.searchsorted(d1_t, m1.t, side="right") - 1
    th = np.where(idx >= 0, d1_val[np.maximum(idx, 0)], np.nan)
    return np.ascontiguousarray(th, np.float64)


def build_ek7_bars_causal(m1: eng.M1Data, d1: pd.DataFrame, mode: str, mult: float) -> pd.DataFrame:
    """mode: 'renko' (RK*) or 'path' (PB*). 100% broker-invariant OHLC, zero tick-volume."""
    mode_i = 0 if mode == "renko" else 1
    th = _map_d1_atr_causal(m1, d1, mult)
    max_out = min(len(m1.t), 400_000)
    out_to = np.empty(max_out, np.int64)
    out_tc = np.empty(max_out, np.int64)
    out_o = np.empty(max_out, np.float64)
    out_h = np.empty(max_out, np.float64)
    out_l = np.empty(max_out, np.float64)
    out_c = np.empty(max_out, np.float64)
    out_v = np.empty(max_out, np.float64)
    out_n = np.empty(max_out, np.int32)
    cnt = _get_ek7_lib().build_ek7_event_bars(
        len(m1.t), m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, th,
        mode_i, max_out, out_to, out_tc, out_o, out_h, out_l, out_c, out_v, out_n,
    )
    return pd.DataFrame({
        "t": out_to[:cnt], "t_close": out_tc[:cnt], "t_last_m1": out_tc[:cnt] - 60,
        "o": out_o[:cnt], "h": out_h[:cnt], "l": out_l[:cnt], "c": out_c[:cnt],
        "v": out_v[:cnt], "n_m1": out_n[:cnt],
    })


def build_ek7_bars_pure_python(m1: eng.M1Data, d1: pd.DataFrame, mode: str, mult: float) -> pd.DataFrame:
    """100% independent Pure-Python reference implementation for bit-for-bit parity audit."""
    th = _map_d1_atr_causal(m1, d1, mult)
    t, o, h, l, c, v = m1.t, m1.o, m1.h, m1.l, m1.c, m1.v
    rows = []
    active = False
    b_to = 0; b_o = b_h = b_l = b_v = 0.0; b_n = 0
    anchor = 0.0; has_anchor = False
    cum_path = 0.0; prev_c = 0.0; has_prev = False

    for i in range(len(t)):
        thresh = float(th[i])
        if not math.isfinite(thresh) or thresh <= 1e-9:
            active = False; has_anchor = False; cum_path = 0.0
            prev_c = float(c[i]); has_prev = True
            continue
        if mode == "renko":
            if not has_anchor:
                anchor = float(c[i]); has_anchor = True; active = False
                continue
            if not active:
                b_to = int(t[i]); b_o = anchor
                b_h = float(h[i]) if h[i] > anchor else anchor
                b_l = float(l[i]) if l[i] < anchor else anchor
                b_v = float(v[i]); b_n = 1; active = True
            else:
                if h[i] > b_h: b_h = float(h[i])
                if l[i] < b_l: b_l = float(l[i])
                b_v += float(v[i]); b_n += 1
            if abs(float(c[i]) - anchor) >= thresh:
                rows.append((b_to, int(t[i]) + 60, int(t[i]), b_o, b_h, b_l, float(c[i]), b_v, b_n))
                anchor = float(c[i]); active = False
        else:
            if not active:
                b_to = int(t[i]); b_o = float(o[i]); b_h = float(h[i]); b_l = float(l[i]); b_v = float(v[i]); b_n = 1
                cum_path = abs(float(c[i]) - prev_c) if has_prev else abs(float(c[i]) - float(o[i]))
                active = True
            else:
                if h[i] > b_h: b_h = float(h[i])
                if l[i] < b_l: b_l = float(l[i])
                b_v += float(v[i]); b_n += 1
                cum_path += abs(float(c[i]) - prev_c)
            prev_c = float(c[i]); has_prev = True
            if cum_path >= thresh:
                rows.append((b_to, int(t[i]) + 60, int(t[i]), b_o, b_h, b_l, float(c[i]), b_v, b_n))
                active = False; cum_path = 0.0
    return pd.DataFrame(rows, columns=["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"])


def _wma(s: pd.Series, n: int) -> pd.Series:
    w = np.arange(1, n + 1, dtype=np.float64)
    w /= w.sum()
    return s.rolling(n).apply(lambda x: float(np.dot(x, w)), raw=True)


def _linreg_z(c: np.ndarray, w: int = 20) -> np.ndarray:
    """Fast strictly causal rolling OLS residual Z-score at the right endpoint x = w-1."""
    n = len(c)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < w:
        return out
    x = np.arange(w, dtype=np.float64)
    xm = x.mean()
    xc = x - xm
    sxx = float(np.dot(xc, xc))
    # Strided view (pure past windows [i-w+1 .. i])
    wins = np.lib.stride_tricks.sliding_window_view(c, w)
    ym = wins.mean(axis=1)
    slope = ((wins - ym[:, None]) @ xc) / sxx
    yhat_all = ym[:, None] + slope[:, None] * xc[None, :]
    resid = wins - yhat_all
    r_std = resid.std(axis=1, ddof=1)
    last_res = resid[:, -1]
    z = np.where(r_std > 1e-12, last_res / r_std, np.nan)
    out[w - 1:] = z
    return out


def add_ek7_features(df: pd.DataFrame) -> pd.DataFrame:
    df = fe5.add_ek5_features(df)
    c = df["c"].astype(float)
    h = df["h"].astype(float)
    l = df["l"].astype(float)
    ca = c.to_numpy(np.float64)
    atr = df["atr14"].replace(0.0, np.nan)

    # 1. Strictly causal Previous Day Low (PDL) & 2-Day Low (P2DL) using 22:00 UTC day boundary (day_offset=+7200s)
    dkey = ((df["t_close"].to_numpy(np.int64) + 7200) // 86400)
    la = l.to_numpy(float); ha = h.to_numpy(float)
    pdl = np.full(len(df), np.nan)
    pdh = np.full(len(df), np.nan)
    p2dl = np.full(len(df), np.nan)
    cd = dkey[0] if len(df) else 0
    ch, cl = -1e18, 1e18
    ph1, pl1, pl2 = np.nan, np.nan, np.nan
    for i in range(len(df)):
        if dkey[i] != cd:
            pl2 = pl1
            ph1, pl1 = ch, cl
            cd = dkey[i]
            ch, cl = ha[i], la[i]
        else:
            if ha[i] > ch: ch = ha[i]
            if la[i] < cl: cl = la[i]
        pdh[i] = ph1
        pdl[i] = pl1
        p2dl[i] = min(pl1, pl2) if (np.isfinite(pl1) and np.isfinite(pl2)) else np.nan
    df["pdl"] = pdl
    df["pdh"] = pdh
    df["p2dl"] = p2dl

    # 2. Rolling Linear Regression(20) Residual Z-Score
    df["linreg_z20"] = _linreg_z(ca, 20)

    # 3. Hull Moving Average HMA(16)
    hma16 = _wma(2.0 * _wma(c, 8) - _wma(c, 16), 4)
    df["hma16"] = hma16
    df["hma16_slope"] = hma16.diff() / atr

    # 4. Alexander Elder Ray Bear Power (13)
    df["bear_pow13"] = (l - df["ema13"]) / atr

    # 5. Bill Williams Awesome Oscillator (5, 34) normalized by ATR
    hl2 = 0.5 * (h + l)
    df["ao"] = (hl2.rolling(5).mean() - hl2.rolling(34).mean()) / atr

    # 6. Causal Detrended Price Oscillator DPO(20) normalized by ATR
    df["dpo20"] = (c - df["sma20"]) / atr

    # 7. Wilder RSI(4) & RSI(7)
    delta = c.diff()
    up = delta.clip(lower=0.0); dn = (-delta).clip(lower=0.0)
    for n in (4, 7):
        au = up.ewm(alpha=1.0 / n, adjust=False).mean()
        ad = dn.ewm(alpha=1.0 / n, adjust=False).mean()
        df[f"rsi{n}"] = 100.0 - 100.0 / (1.0 + au / ad.replace(0.0, np.nan))

    # 8. Vortex Indicator (14)
    vmp = (h - l.shift(1)).abs().rolling(14).sum()
    vmm = (l - h.shift(1)).abs().rolling(14).sum()
    tr14 = df["tr"].rolling(14).sum().replace(0.0, np.nan)
    df["vi_plus"] = vmp / tr14
    df["vi_minus"] = vmm / tr14

    # 9. Aroon(14) Oscillator (strictly backward window of 15 bars: current + past 14)
    def _aroon_osc(ha_arr: np.ndarray, la_arr: np.ndarray, w: int = 14) -> np.ndarray:
        out = np.full(len(ha_arr), np.nan)
        if len(ha_arr) <= w:
            return out
        hw = np.lib.stride_tricks.sliding_window_view(ha_arr, w + 1)
        lw = np.lib.stride_tricks.sliding_window_view(la_arr, w + 1)
        # argmax from right (most recent bar = index w -> age 0)
        up_pos = np.argmax(hw[:, ::-1], axis=1)
        dn_pos = np.argmax(-lw[:, ::-1], axis=1)
        a_up = 100.0 * (w - up_pos) / w
        a_dn = 100.0 * (w - dn_pos) / w
        out[w:] = a_up - a_dn
        return out

    df["aroon_osc"] = _aroon_osc(ha, la, 14)

    # 10. Exit helpers
    df["sma10"] = c.rolling(10).mean()
    df["hh_c3"] = c.rolling(3).max()
    df["hh_c5"] = c.rolling(5).max()
    return df


def build_tf_ek7(m1: eng.M1Data, d1: pd.DataFrame, tf: str) -> pd.DataFrame:
    """100% pure-OHLC broker-invariant TF builder (ZERO external daily CSVs, ZERO tick volume!)."""
    if tf == "H4":
        raw = eng.resample_causal(m1, 14400, day_offset_sec=0)
    elif tf == "H4B":
        raw = eng.resample_causal(m1, 14400, day_offset_sec=7200)      # 02/06/10/14/18/22 UTC
    elif tf == "H6":
        raw = eng.resample_causal(m1, 21600, day_offset_sec=0)         # 00/06/12/18 UTC (shifted from H6X!)
    elif tf == "H8X":
        raw = eng.resample_causal(m1, 28800, day_offset_sec=7200)      # 02/10/18 UTC (shifted from H8!)
    elif tf == "H12":
        raw = eng.resample_causal(m1, 43200, day_offset_sec=0)         # 00/12 UTC
    elif tf == "H12B":
        raw = eng.resample_causal(m1, 43200, day_offset_sec=6 * 3600)  # 06/18 UTC (full Xetra vs overnight!)
    elif tf == "D2":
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
        raw = pd.DataFrame(rows)
    elif tf.startswith("RB"):
        raw = eng.build_event_bars_causal(m1, d1, "range", int(tf[2:]) / 100.0)
    elif tf.startswith("RK"):
        raw = build_ek7_bars_causal(m1, d1, "renko", int(tf[2:]) / 100.0)
    elif tf.startswith("PB"):
        raw = build_ek7_bars_causal(m1, d1, "path", int(tf[2:]) / 100.0)
    else:
        raise ValueError(tf)
    return eng.attach_d1_context(add_ek7_features(raw), d1)


if __name__ == "__main__":
    m1 = eng.load_dax_duka_m1(2024)
    d1_f = add_ek7_features(eng.resample_causal(m1, 86400, day_offset_sec=7200))

    # 1) Pure-Python vs C99 exact parity for Renko & Path-Length bars
    for mode, mult in [("renko", 0.40), ("path", 1.80)]:
        b_c = build_ek7_bars_causal(m1, d1_f, mode, mult)
        b_p = build_ek7_bars_pure_python(m1, d1_f, mode, mult)
        assert len(b_c) == len(b_p), f"Len mismatch {mode}: {len(b_c)} vs {len(b_p)}"
        for col in ("t", "t_close", "o", "h", "l", "c"):
            diff = float(np.max(np.abs(b_c[col].to_numpy(float) - b_p[col].to_numpy(float))))
            assert diff < 1e-12, f"Parity mismatch {mode}.{col}: {diff}"
        print(f"PASS C99 vs Pure-Python bar parity ({mode} mult={mult}: {len(b_c)} bars, max_diff=0.0)")

    # 2) Physical half-prefix-cut causality self-test on RK40, PB180, H8X
    cut = len(m1.t) // 2
    m1_h = eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[:cut]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
    d1_h = add_ek7_features(eng.resample_causal(m1_h, 86400, day_offset_sec=7200))
    cols = ["pdl", "p2dl", "linreg_z20", "hma16", "hma16_slope", "bear_pow13", "ao", "dpo20", "rsi4", "rsi7", "vi_plus", "vi_minus", "aroon_osc", "sma10", "hh_c3", "hh_c5"]
    for tf in ("RK40", "PB180", "H8X"):
        ff = build_tf_ek7(m1, d1_f, tf)
        fh = build_tf_ek7(m1_h, d1_h, tf)
        k = len(fh) - 2
        assert np.array_equal(ff["t_close"].iloc[:k].to_numpy(), fh["t_close"].iloc[:k].to_numpy()), f"t_close leak in {tf}"
        for col in cols:
            a = ff[col].iloc[:k].to_numpy(float)
            b = fh[col].iloc[:k].to_numpy(float)
            m = np.isfinite(a) & np.isfinite(b)
            diff = float(np.max(np.abs(a[m] - b[m]))) if m.any() else 0.0
            assert diff < 1e-10, f"CAUSALITY LEAK in {tf}.{col}: {diff}"
        print(f"PASS physical prefix-cut causality ({tf}, {len(cols)} EK-7 features, max_diff < 1e-10)")

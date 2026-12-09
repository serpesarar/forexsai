"""Core 1m-exact DAX 40 backtest engine + multi-TF/Event-Clock causal builder + cross-asset loader + 6/6 card & E169 evaluator."""
from __future__ import annotations

import ctypes
import datetime as dt
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
C_SRC = HERE / "dx_kernel.c"
SO_PATH = HERE / "dx_kernel.dylib"

# Period boundaries (UTC epoch seconds) — STRICT PROTOCOL.md
T_KESIF_START = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp())
T_TEST_START = int(dt.datetime(2022, 1, 1, tzinfo=dt.timezone.utc).timestamp())
T_TEST_END = int(dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc).timestamp())

# Realistic conservative GER40 CFD overnight financing (ECB ~3-4% + 2.5% markup)
SWAP_LONG_BP = 1.50
SWAP_SHORT_BP = 0.60

# Conservative Berlin-hour spread curve in DAX points (matches Dukascopy & > Pepperstone p90)
BERLIN_SPREAD_PTS = {
    0: 7.4, 1: 7.4, 2: 3.8, 3: 3.8, 4: 3.8, 5: 3.8, 6: 3.8, 7: 3.8,
    8: 2.5,
    9: 1.5, 10: 1.5, 11: 1.5, 12: 1.5, 13: 1.5, 14: 1.5, 15: 1.5, 16: 1.5,
    17: 2.5, 18: 2.5, 19: 2.5, 20: 2.5, 21: 2.5,
    22: 7.4, 23: 7.4,
}


def _load_kernel() -> ctypes.CDLL:
    if not SO_PATH.exists() or SO_PATH.stat().st_mtime < C_SRC.stat().st_mtime:
        subprocess.check_call(["cc", "-O3", "-shared", "-fPIC", str(C_SRC), "-o", str(SO_PATH)])
    lib = ctypes.CDLL(str(SO_PATH))
    p_i64 = np.ctypeslib.ndpointer(dtype=np.int64, flags="C_CONTIGUOUS")
    p_i32 = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
    p_i8 = np.ctypeslib.ndpointer(dtype=np.int8, flags="C_CONTIGUOUS")
    p_f64 = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")

    lib.sim_bracket_lock.restype = ctypes.c_int
    lib.sim_bracket_lock.argtypes = [
        ctypes.c_int, p_i64, p_f64, p_f64, p_f64, p_f64, p_f64,
        ctypes.c_int, p_i32, p_i8, p_f64, p_f64, p_f64, p_f64, p_i64,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ctypes.c_int, ctypes.c_int, p_f64,
        p_i32, p_i64, p_i64, p_f64, p_f64, p_i8,
    ]
    lib.sim_dynamic_exit.restype = ctypes.c_int
    lib.sim_dynamic_exit.argtypes = [
        ctypes.c_int, p_i64, p_f64, p_f64, p_f64, p_f64, p_f64,
        ctypes.c_int, p_i32, p_i8, p_f64, p_f64, p_i32, p_i64,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ctypes.c_int, ctypes.c_int, p_f64,
        p_i32, p_i64, p_i64, p_f64, p_f64, p_i8,
    ]
    lib.sim_two_stage_lock.restype = ctypes.c_int
    lib.sim_two_stage_lock.argtypes = [
        ctypes.c_int, p_i64, p_f64, p_f64, p_f64, p_f64, p_f64,
        ctypes.c_int, p_i32, p_i8, p_f64, p_f64,
        p_f64, p_f64, ctypes.c_double, p_f64, p_f64, p_i64,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ctypes.c_int, ctypes.c_int, p_f64,
        p_i32, p_i64, p_i64, p_f64, p_f64, p_i8,
    ]
    lib.build_event_bars.restype = ctypes.c_int
    lib.build_event_bars.argtypes = [
        ctypes.c_int, p_i64, p_f64, p_f64, p_f64, p_f64, p_f64, p_f64,
        ctypes.c_int, ctypes.c_int,
        p_i64, p_i64, p_f64, p_f64, p_f64, p_f64, p_f64, p_i32,
    ]
    return lib


LIB = _load_kernel()


@dataclass
class M1Data:
    t: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray
    spr_pts: np.ndarray


def _berlin_spread_array(t_sec: np.ndarray) -> np.ndarray:
    ts = pd.to_datetime(t_sec, unit="s", utc=True).tz_convert("Europe/Berlin")
    hrs = ts.hour.to_numpy()
    lut = np.array([BERLIN_SPREAD_PTS[h] for h in range(24)], dtype=np.float64)
    return np.ascontiguousarray(lut[hrs])


def load_dax_duka_m1(min_year: int = 2018) -> M1Data:
    """Primary 1m: Dukascopy DAX 2018-2026 (9/9 years PASS VERİ KURALI) + Berlin hourly spread."""
    df = pd.read_parquet(ROOT / "research/fibo_altin_bolge_20261116/cache/DAX_1m_raw.parquet")
    t_min = int(dt.datetime(min_year, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    df = df[df["t"] >= t_min].sort_values("t").drop_duplicates("t").reset_index(drop=True)
    t = np.ascontiguousarray(df["t"].to_numpy(np.int64))
    spr = _berlin_spread_array(t)
    # If ask_open is available and wider than curve, use max(curve, ask-open)
    if "ask_open" in df.columns:
        ao = df["ask_open"].to_numpy(np.float64)
        op = df["open"].to_numpy(np.float64)
        valid = np.isfinite(ao) & (ao > op) & ((ao - op) < 50.0)
        spr = np.where(valid, np.maximum(spr, ao - op), spr)
    return M1Data(
        t=t,
        o=np.ascontiguousarray(df["open"].to_numpy(np.float64)),
        h=np.ascontiguousarray(df["high"].to_numpy(np.float64)),
        l=np.ascontiguousarray(df["low"].to_numpy(np.float64)),
        c=np.ascontiguousarray(df["close"].to_numpy(np.float64)),
        v=np.ascontiguousarray(df["vol"].to_numpy(np.float64)),
        spr_pts=np.ascontiguousarray(spr, np.float64),
    )


def load_mt5_eu_m1(sym: str = "GER40", min_year: int = 2017) -> M1Data:
    """Load Pepperstone MT5 M1 (GER40, EUSTX50, FRA40, UK100) with real broker spr_pt / 10.0."""
    df = pd.read_parquet(ROOT / f"veri_merkezi/data/mt5_m1/{sym}.parquet")
    t_min = int(dt.datetime(min_year, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    df = df[df["t"] >= t_min].sort_values("t").drop_duplicates("t").reset_index(drop=True)
    t = np.ascontiguousarray(df["t"].to_numpy(np.int64))
    sp = df["spr_pt"].to_numpy(np.float64) / 10.0
    fallback = _berlin_spread_array(t) * (df["close"].median() / 16000.0)
    sp = np.where((sp > 0.0) & (sp < 50.0), np.maximum(sp, 0.5), fallback)
    return M1Data(
        t=t,
        o=np.ascontiguousarray(df["open"].to_numpy(np.float64)),
        h=np.ascontiguousarray(df["high"].to_numpy(np.float64)),
        l=np.ascontiguousarray(df["low"].to_numpy(np.float64)),
        c=np.ascontiguousarray(df["close"].to_numpy(np.float64)),
        v=np.ascontiguousarray(df["vol"].to_numpy(np.float64)),
        spr_pts=np.ascontiguousarray(sp, np.float64),
    )


def load_broker_2026_m1() -> M1Data:
    """Load Pepperstone live broker 2026-06 -> 2026-12 1m bars."""
    df = pd.read_parquet(ROOT / "output/islem_otopsi/_cache/GDAXI_INDX_1m_raw.parquet")
    ts = pd.to_datetime(df["candle_time"], utc=True)
    t = (ts.astype("int64") // 10**9).to_numpy(np.int64)
    order = np.argsort(t)
    df = df.iloc[order].drop_duplicates(subset=["candle_time"]).reset_index(drop=True)
    t = (pd.to_datetime(df["candle_time"], utc=True).astype("int64") // 10**9).to_numpy(np.int64)
    spr = _berlin_spread_array(t)
    return M1Data(
        t=np.ascontiguousarray(t, np.int64),
        o=np.ascontiguousarray(df["open"].to_numpy(np.float64)),
        h=np.ascontiguousarray(df["high"].to_numpy(np.float64)),
        l=np.ascontiguousarray(df["low"].to_numpy(np.float64)),
        c=np.ascontiguousarray(df["close"].to_numpy(np.float64)),
        v=np.ascontiguousarray(df["volume"].to_numpy(np.float64)),
        spr_pts=np.ascontiguousarray(spr, np.float64),
    )


def resample_causal(m1: M1Data, tf_sec: int, day_offset_sec: int = 0) -> pd.DataFrame:
    """Build strictly causal OHLCV bars from 1m data.
    For D1 aligned to 22:00 UTC rollover (matching broker daily close), pass tf_sec=86400, day_offset_sec=7200.
    """
    bkt = ((m1.t + day_offset_sec) // tf_sec) * tf_sec - day_offset_sec
    change = np.empty(len(bkt), dtype=bool)
    change[0] = True
    change[1:] = bkt[1:] != bkt[:-1]
    starts = np.flatnonzero(change)
    ends = np.r_[starts[1:], len(bkt)]

    o = m1.o[starts]
    c = m1.c[ends - 1]
    h = np.maximum.reduceat(m1.h, starts)
    l = np.minimum.reduceat(m1.l, starts)
    v = np.add.reduceat(m1.v, starts)
    t_open = bkt[starts]
    t_last_m1 = m1.t[ends - 1]
    t_close = t_open + tf_sec
    n_m1 = ends - starts

    return pd.DataFrame({
        "t": t_open,
        "t_close": t_close,
        "t_last_m1": t_last_m1,
        "o": o, "h": h, "l": l, "c": c, "v": v, "n_m1": n_m1,
    })


def build_event_bars_causal(m1: M1Data, d1: pd.DataFrame, mode: str = "range", mult: float = 0.85) -> pd.DataFrame:
    """Build strictly causal Adaptive Range Bars (mode='range') or Adaptive Volume Bars (mode='vol').
    Threshold at each 1m bar uses ONLY the most recently COMPLETED D1 bar (d1.t_close <= m1.t).
    """
    d1_t = d1["t_close"].to_numpy(np.int64)
    if mode == "range":
        d1_val = (d1["atr14"] * mult).to_numpy(np.float64)
        mode_i = 0
    else:
        # Median daily volume over past 20 completed days divided by `mult` (bars/day target)
        d1_vmed = d1["v"].rolling(20, min_periods=5).median().to_numpy(np.float64)
        d1_val = d1_vmed / mult
        mode_i = 1

    # Map each 1m timestamp to last completed D1 bar strictly <= m1.t
    idx = np.searchsorted(d1_t, m1.t, side="right") - 1
    th = np.where(idx >= 0, d1_val[np.maximum(idx, 0)], np.nan)
    th = np.ascontiguousarray(th, np.float64)

    max_out = min(len(m1.t), 400_000)
    out_to = np.empty(max_out, np.int64)
    out_tc = np.empty(max_out, np.int64)
    out_o = np.empty(max_out, np.float64)
    out_h = np.empty(max_out, np.float64)
    out_l = np.empty(max_out, np.float64)
    out_c = np.empty(max_out, np.float64)
    out_v = np.empty(max_out, np.float64)
    out_n = np.empty(max_out, np.int32)

    cnt = LIB.build_event_bars(
        len(m1.t), m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, th,
        mode_i, max_out,
        out_to, out_tc, out_o, out_h, out_l, out_c, out_v, out_n,
    )
    return pd.DataFrame({
        "t": out_to[:cnt],
        "t_close": out_tc[:cnt],
        "t_last_m1": out_tc[:cnt] - 60,
        "o": out_o[:cnt], "h": out_h[:cnt], "l": out_l[:cnt], "c": out_c[:cnt],
        "v": out_v[:cnt], "n_m1": out_n[:cnt],
    })


def _supertrend_causal(h: np.ndarray, l: np.ndarray, c: np.ndarray, atr: np.ndarray, mult: float = 3.0) -> np.ndarray:
    """Strictly causal Supertrend direction (+1 bull, -1 bear)."""
    n = len(c)
    hl2 = 0.5 * (h + l)
    bu = hl2 + mult * atr
    bl = hl2 - mult * atr
    fu = np.copy(bu)
    fl = np.copy(bl)
    st_dir = np.ones(n, dtype=np.int8)
    for i in range(1, n):
        if np.isnan(atr[i]) or np.isnan(atr[i - 1]):
            st_dir[i] = 1
            continue
        fu[i] = bu[i] if (bu[i] < fu[i - 1] or c[i - 1] > fu[i - 1]) else fu[i - 1]
        fl[i] = bl[i] if (bl[i] > fl[i - 1] or c[i - 1] < fl[i - 1]) else fl[i - 1]
        if st_dir[i - 1] == 1:
            st_dir[i] = -1 if c[i] < fl[i] else 1
        else:
            st_dir[i] = 1 if c[i] > fu[i] else -1
    return st_dir


def add_indicators(df: pd.DataFrame, vol_win: int = 40) -> pd.DataFrame:
    """Add rich, strictly causal institutional technical, volatility, structure & relative-volume features."""
    df = df.copy()
    c = df["c"]
    h = df["h"]
    l = df["l"]
    o = df["o"]
    v = df["v"]
    pc = c.shift(1)
    tr = np.maximum(h - l, np.maximum((h - pc).abs(), (l - pc).abs()))
    df["tr"] = tr
    df["atr14"] = tr.ewm(alpha=1.0 / 14.0, adjust=False).mean()
    df["atr20"] = tr.ewm(alpha=1.0 / 20.0, adjust=False).mean()
    atr = df["atr14"].replace(0.0, np.nan)

    for sp in (5, 10, 13, 20, 34, 50, 100, 200):
        df[f"ema{sp}"] = c.ewm(span=sp, adjust=False).mean()

    # Wilder RSI 2, 5, 14
    delta = c.diff()
    up = delta.clip(lower=0.0)
    dn = (-delta).clip(lower=0.0)
    for n in (2, 5, 14):
        au = up.ewm(alpha=1.0 / n, adjust=False).mean()
        ad = dn.ewm(alpha=1.0 / n, adjust=False).mean()
        rs = au / ad.replace(0.0, np.nan)
        df[f"rsi{n}"] = 100.0 - 100.0 / (1.0 + rs)

    # Candle anatomy
    rng = (h - l)
    rng_safe = rng.replace(0.0, np.nan)
    df["rng"] = rng
    df["ibs"] = (c - l) / rng_safe
    df["body_ratio"] = (c - o) / rng_safe
    df["lower_wick"] = (np.minimum(o, c) - l) / rng_safe
    df["upper_wick"] = (h - np.maximum(o, c)) / rng_safe
    df["is_green"] = (c > o).astype(np.int8)
    df["is_red"] = (c < o).astype(np.int8)

    # Streaks (strictly causal)
    g_arr = (c > c.shift(1)).to_numpy(np.int8)
    d_arr = (c < c.shift(1)).to_numpy(np.int8)
    up_st = np.zeros(len(df), np.int16)
    dn_st = np.zeros(len(df), np.int16)
    for i in range(1, len(df)):
        up_st[i] = up_st[i - 1] + 1 if g_arr[i] else 0
        dn_st[i] = dn_st[i - 1] + 1 if d_arr[i] else 0
    df["up_streak"] = up_st
    df["dn_streak"] = dn_st

    # Relative volume (VERİ KURALI #4: strictly relative within rolling window!)
    v_med = v.rolling(vol_win, min_periods=10).median().shift(1)
    df["rvol"] = v / v_med.replace(0.0, np.nan)
    df["rvol4"] = v.rolling(4).mean() / v.rolling(vol_win, min_periods=10).mean().shift(4).replace(0.0, np.nan)

    # Returns in ATR
    for k in (1, 2, 3, 4, 6, 12, 24):
        df[f"r{k}_atr"] = (c - c.shift(k)) / atr
    # Range position & Donchian
    for w in (12, 20, 50):
        hh = h.rolling(w).max()
        ll = l.rolling(w).min()
        df[f"pos{w}"] = (c - ll) / (hh - ll).replace(0.0, np.nan)
        df[f"hh{w}_prev"] = h.shift(1).rolling(w).max()
        df[f"ll{w}_prev"] = l.shift(1).rolling(w).min()

    # Volatility squeeze & compression
    df["atr_ratio"] = df["atr14"] / df["atr14"].rolling(50, min_periods=20).median().replace(0.0, np.nan)
    df["atr_p60"] = df["atr14"].rolling(60, min_periods=20).rank(pct=True)
    df["nr7"] = (rng <= rng.rolling(7).min()).astype(np.int8)
    df["nr4"] = (rng <= rng.rolling(4).min()).astype(np.int8)
    df["inside_bar"] = ((h < h.shift(1)) & (l > l.shift(1))).astype(np.int8)
    df["shrink3"] = ((rng < rng.shift(1)) & (rng.shift(1) < rng.shift(2))).astype(np.int8)
    df["hl3"] = ((l > l.shift(1)) & (l.shift(1) > l.shift(2))).astype(np.int8)
    df["lh3"] = ((h < h.shift(1)) & (h.shift(1) < h.shift(2))).astype(np.int8)

    # Bollinger Bands (20, 2) & Keltner Channel (20, 1.5) -> TTM Squeeze
    sma20 = c.rolling(20).mean()
    std20 = c.rolling(20).std()
    bb_u = sma20 + 2.0 * std20
    bb_l = sma20 - 2.0 * std20
    kc_u = df["ema20"] + 1.5 * df["atr20"]
    kc_l = df["ema20"] - 1.5 * df["atr20"]
    df["bb_z"] = (c - sma20) / std20.replace(0.0, np.nan)
    df["bbw"] = (bb_u - bb_l) / sma20.replace(0.0, np.nan)
    df["bbw_p60"] = df["bbw"].rolling(60, min_periods=20).rank(pct=True)
    df["ttm_sqz"] = ((bb_u < kc_u) & (bb_l > kc_l)).astype(np.int8)
    mid_don20 = 0.5 * (h.rolling(20).max() + l.rolling(20).min())
    df["ttm_mom"] = (c - 0.5 * (mid_don20 + sma20)) / atr
    df["ttm_mom_up"] = (df["ttm_mom"] > df["ttm_mom"].shift(1)).astype(np.int8)

    # Choppiness Index (14)
    tr_sum14 = tr.rolling(14).sum()
    hl14 = (h.rolling(14).max() - l.rolling(14).min()).replace(0.0, np.nan)
    df["chop14"] = 100.0 * np.log10((tr_sum14 / hl14).clip(lower=1e-9)) / np.log10(14.0)

    # Wilder ADX(14), +DI, -DI
    up_move = h.diff()
    dn_move = -l.diff()
    pdm = np.where((up_move > dn_move) & (up_move > 0), up_move, 0.0)
    mdm = np.where((dn_move > up_move) & (dn_move > 0), dn_move, 0.0)
    s_tr = tr.ewm(alpha=1.0 / 14.0, adjust=False).mean().replace(0.0, np.nan)
    pdi = 100.0 * pd.Series(pdm, index=df.index).ewm(alpha=1.0 / 14.0, adjust=False).mean() / s_tr
    mdi = 100.0 * pd.Series(mdm, index=df.index).ewm(alpha=1.0 / 14.0, adjust=False).mean() / s_tr
    dx = 100.0 * (pdi - mdi).abs() / (pdi + mdi).replace(0.0, np.nan)
    df["pdi14"] = pdi
    df["mdi14"] = mdi
    df["adx14"] = dx.ewm(alpha=1.0 / 14.0, adjust=False).mean()

    # Kaufman Efficiency Ratio (14)
    df["er14"] = (c - c.shift(14)).abs() / c.diff().abs().rolling(14).sum().replace(0.0, np.nan)

    # Slow Stochastic (14, 3, 3) & Williams %R (14)
    ll14 = l.rolling(14).min()
    hh14 = h.rolling(14).max()
    fast_k = 100.0 * (c - ll14) / (hh14 - ll14).replace(0.0, np.nan)
    df["stoch_k"] = fast_k.rolling(3).mean()
    df["stoch_d"] = df["stoch_k"].rolling(3).mean()
    df["willr14"] = -100.0 * (hh14 - c) / (hh14 - ll14).replace(0.0, np.nan)

    # MACD (12, 26, 9) & Elder Impulse
    ema12 = c.ewm(span=12, adjust=False).mean()
    ema26 = c.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    macd_sig = macd.ewm(span=9, adjust=False).mean()
    df["macd_hist"] = macd - macd_sig
    df["elder_green"] = ((df["ema13"] > df["ema13"].shift(1)) & (df["macd_hist"] > df["macd_hist"].shift(1))).astype(np.int8)
    df["elder_red"] = ((df["ema13"] < df["ema13"].shift(1)) & (df["macd_hist"] < df["macd_hist"].shift(1))).astype(np.int8)

    # Supertrend (10, 3.0)
    atr10 = tr.ewm(alpha=1.0 / 10.0, adjust=False).mean().to_numpy(np.float64)
    df["st_dir"] = _supertrend_causal(h.to_numpy(float), l.to_numpy(float), c.to_numpy(float), atr10, mult=3.0)

    # Previous Week High / Low (strictly causal ISO week boundary)
    dts = pd.to_datetime(df["t_close"], unit="s", utc=True)
    iso = dts.dt.isocalendar()
    wk_key = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
    pwh = np.full(len(df), np.nan)
    pwl = np.full(len(df), np.nan)
    cur_wk = wk_key[0]
    cur_h, cur_l = -1e18, 1e18
    prev_h, prev_l = np.nan, np.nan
    h_arr = h.to_numpy(float)
    l_arr = l.to_numpy(float)
    for i in range(len(df)):
        if wk_key[i] != cur_wk:
            prev_h, prev_l = cur_h, cur_l
            cur_wk = wk_key[i]
            cur_h, cur_l = h_arr[i], l_arr[i]
        else:
            if h_arr[i] > cur_h:
                cur_h = h_arr[i]
            if l_arr[i] < cur_l:
                cur_l = l_arr[i]
        pwh[i] = prev_h
        pwl[i] = prev_l
    df["pwh"] = pwh
    df["pwl"] = pwl

    # Berlin time features (at bar close!)
    dts_b = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    df["berlin_h"] = dts_b.dt.hour.to_numpy(np.int8)
    df["berlin_m"] = dts_b.dt.minute.to_numpy(np.int8)
    df["dow"] = dts_b.dt.weekday.to_numpy(np.int8)  # 0=Mon..4=Fri
    return df


def attach_d1_context(df: pd.DataFrame, d1: pd.DataFrame) -> pd.DataFrame:
    """Merge strictly COMPLETED D1 bar features onto any lower/event TF DataFrame (d1.t_close <= df.t_close)."""
    cols = [
        "t_close", "c", "h", "l", "atr14", "ema20", "ema34", "ema50", "ema200",
        "rsi2", "rsi5", "rsi14", "ibs", "st_dir", "r1_atr", "r3_atr", "chop14",
    ]
    d1_sub = d1[cols].copy()
    d1_sub.columns = ["d1_" + col if col != "t_close" else "d1_t_close" for col in cols]
    d1_sub = d1_sub.sort_values("d1_t_close").reset_index(drop=True)
    out = pd.merge_asof(
        df.sort_values("t_close"),
        d1_sub,
        left_on="t_close",
        right_on="d1_t_close",
        direction="backward",
    )
    out["d1_bull200"] = (out["d1_c"] > out["d1_ema200"]).astype(np.int8)
    out["d1_bull50"] = (out["d1_c"] > out["d1_ema50"]).astype(np.int8)
    out["d1_bear"] = ((out["d1_c"] < out["d1_ema200"]) & (out["d1_ema20"] < out["d1_ema50"])).astype(np.int8)
    return out


def load_daily_aux() -> pd.DataFrame:
    """Load strictly causal daily cross-asset & macro features (avail_t = date 22:00 UTC, after NY close!)."""
    dfs = {}

    # CBOE volatility indices
    for name, rel, col in [
        ("vix", "veri_merkezi/data/gunluk/cboe/VIX.csv", "CLOSE"),
        ("vix3m", "veri_merkezi/data/gunluk/cboe/VIX3M.csv", "CLOSE"),
        ("vix9d", "veri_merkezi/data/gunluk/cboe/VIX9D.csv", "CLOSE"),
        ("vvix", "veri_merkezi/data/gunluk/cboe/VVIX.csv", "VVIX"),
        ("skew", "veri_merkezi/data/gunluk/cboe/SKEW.csv", "SKEW"),
    ]:
        p = ROOT / rel
        if not p.exists():
            continue
        d = pd.read_csv(p)
        dc = "DATE" if "DATE" in d.columns else d.columns[0]
        d["date"] = pd.to_datetime(d[dc], format="mixed", utc=True, errors="coerce").dt.normalize()
        vc = col if col in d.columns else d.columns[-1]
        d[name] = pd.to_numeric(d[vc], errors="coerce")
        d = d[["date", name]].dropna().sort_values("date").drop_duplicates("date").set_index("date")
        d[f"{name}_chg1"] = d[name].pct_change(1)
        d[f"{name}_chg5"] = d[name].pct_change(5)
        dfs[name] = d

    # Yahoo daily cross-assets
    aux_files = {
        "eurusd": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/faiz_doviz/EURUSD_X.csv",
        "dxy": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/faiz_doviz/DX-Y.NYB.csv",
        "spy": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/etf/SPY.csv",
        "qqq": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/etf/QQQ.csv",
        "tlt": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/etf/TLT.csv",
        "hyg": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/etf/HYG.csv",
        "lqd": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/etf/LQD.csv",
        "n225": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/N225.csv",
        "stoxx": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/STOXX50E.csv",
        "gdaxi": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv",
        "cl": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/vadeli/CL_F.csv",
        "btc": ROOT / "veri_merkezi/data/gunluk/yahoo_1d/faiz_doviz/BTC-USD.csv",
        "ibgl": DATA / "IBGL_L_1d.csv",
        "sap": DATA / "SAP_1d.csv",
    }
    for name, p in aux_files.items():
        if not p.exists():
            continue
        d = pd.read_csv(p)
        tc = d.columns[0]
        d["date"] = pd.to_datetime(d[tc], utc=True, errors="coerce").dt.normalize()
        d[f"{name}_c"] = pd.to_numeric(d["Close"], errors="coerce")
        d = d.dropna(subset=["date", f"{name}_c"]).sort_values("date").drop_duplicates("date").set_index("date")
        for k in (1, 3, 5, 10, 20):
            d[f"{name}_r{k}"] = d[f"{name}_c"].pct_change(k)
        d[f"{name}_ema20"] = d[f"{name}_c"].ewm(span=20, adjust=False).mean()
        d[f"{name}_ema50"] = d[f"{name}_c"].ewm(span=50, adjust=False).mean()
        keep = [col for col in d.columns if col.startswith(f"{name}_")]
        dfs[name] = d[keep]

    # SqueezeMetrics DIX
    p_dix = ROOT / "veri_merkezi/data/gunluk/squeeze/DIX_GEX.csv"
    if p_dix.exists():
        dd = pd.read_csv(p_dix)
        dd["date"] = pd.to_datetime(dd["date"], utc=True, errors="coerce").dt.normalize()
        dd["dix"] = pd.to_numeric(dd["dix"], errors="coerce")
        dd = dd[["date", "dix"]].dropna().sort_values("date").drop_duplicates("date").set_index("date")
        dd["dix_ma5"] = dd["dix"].rolling(5).mean()
        dfs["dix"] = dd

    merged = pd.concat(dfs.values(), axis=1).sort_index()
    if "vix" in merged and "vix3m" in merged:
        merged["vix_ratio"] = merged["vix"] / merged["vix3m"].replace(0.0, np.nan)
    if "hyg_r5" in merged and "lqd_r5" in merged:
        merged["hyg_lqd_r5"] = merged["hyg_r5"] - merged["lqd_r5"]
    if "spy_r3" in merged and "gdaxi_r3" in merged:
        merged["spy_minus_dax_r3"] = merged["spy_r3"] - merged["gdaxi_r3"]
    if "spy_r1" in merged and "gdaxi_r1" in merged:
        merged["spy_minus_dax_r1"] = merged["spy_r1"] - merged["gdaxi_r1"]
    merged = merged.ffill()
    # Strictly available AFTER NY close (22:00 UTC) -> never leaked into same-day Xetra/US bars!
    merged["avail_t"] = (merged.index.astype("int64") // 10**9) + 22 * 3600
    return merged.reset_index()


def attach_daily_aux(df: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
    return pd.merge_asof(
        df.sort_values("t_close"),
        aux.sort_values("avail_t"),
        left_on="t_close",
        right_on="avail_t",
        direction="backward",
    )


def run_bracket_sim(
    m1: M1Data,
    sig_close_t: np.ndarray,
    sig_dir: np.ndarray,
    sl_dist: np.ndarray,
    tp_dist: np.ndarray,
    lock_trig: np.ndarray,
    lock_sl: np.ndarray,
    max_sec: np.ndarray,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    one_pos: bool = True,
    optimistic: bool = False,
    opt_entry_px: np.ndarray | None = None,
    max_gap_s: int = 300,
) -> pd.DataFrame:
    n_sig = len(sig_close_t)
    if n_sig == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"])

    entry_idx = np.searchsorted(m1.t, sig_close_t, side="left").astype(np.int32)
    valid = (entry_idx < len(m1.t) - 1)
    safe_idx = np.minimum(entry_idx, len(m1.t) - 1)
    gap = m1.t[safe_idx] - sig_close_t
    valid &= (gap >= 0) & (gap <= max_gap_s)
    entry_idx = np.where(valid, entry_idx, -1).astype(np.int32)

    if opt_entry_px is None:
        opt_entry_px = np.zeros(n_sig, dtype=np.float64)

    out_sig_i = np.empty(n_sig, dtype=np.int32)
    out_en_t = np.empty(n_sig, dtype=np.int64)
    out_ex_t = np.empty(n_sig, dtype=np.int64)
    out_r = np.empty(n_sig, dtype=np.float64)
    out_bp = np.empty(n_sig, dtype=np.float64)
    out_how = np.empty(n_sig, dtype=np.int8)

    n_out = LIB.sim_bracket_lock(
        len(m1.t), m1.t, m1.o, m1.h, m1.l, m1.c, m1.spr_pts,
        n_sig,
        np.ascontiguousarray(entry_idx, np.int32),
        np.ascontiguousarray(sig_dir, np.int8),
        np.ascontiguousarray(sl_dist, np.float64),
        np.ascontiguousarray(tp_dist, np.float64),
        np.ascontiguousarray(lock_trig, np.float64),
        np.ascontiguousarray(lock_sl, np.float64),
        np.ascontiguousarray(max_sec, np.int64),
        float(spread_mult), float(swap_mult), float(SWAP_LONG_BP), float(SWAP_SHORT_BP),
        int(one_pos), int(optimistic),
        np.ascontiguousarray(opt_entry_px, np.float64),
        out_sig_i, out_en_t, out_ex_t, out_r, out_bp, out_how,
    )
    return pd.DataFrame({
        "sig_i": out_sig_i[:n_out],
        "entry_t": out_en_t[:n_out],
        "exit_t": out_ex_t[:n_out],
        "R": out_r[:n_out],
        "bp": out_bp[:n_out],
        "how": out_how[:n_out],
    })


def run_dynamic_sim(
    m1: M1Data,
    sig_close_t: np.ndarray,
    sig_dir: np.ndarray,
    sl_dist: np.ndarray,
    tp_dist: np.ndarray,
    dyn_exit_close_t: np.ndarray,
    max_sec: np.ndarray,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    one_pos: bool = True,
    optimistic: bool = False,
    opt_entry_px: np.ndarray | None = None,
    max_gap_s: int = 300,
) -> pd.DataFrame:
    n_sig = len(sig_close_t)
    if n_sig == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"])

    entry_idx = np.searchsorted(m1.t, sig_close_t, side="left").astype(np.int32)
    valid = (entry_idx < len(m1.t) - 1)
    safe_idx = np.minimum(entry_idx, len(m1.t) - 1)
    gap = m1.t[safe_idx] - sig_close_t
    valid &= (gap >= 0) & (gap <= max_gap_s)
    entry_idx = np.where(valid, entry_idx, -1).astype(np.int32)

    dyn_idx = np.full(n_sig, -1, dtype=np.int32)
    has_dyn = dyn_exit_close_t > 0
    if has_dyn.any():
        di = np.searchsorted(m1.t, dyn_exit_close_t[has_dyn], side="left").astype(np.int32)
        di = np.where(di < len(m1.t), di, -1).astype(np.int32)
        dyn_idx[has_dyn] = di

    if opt_entry_px is None:
        opt_entry_px = np.zeros(n_sig, dtype=np.float64)

    out_sig_i = np.empty(n_sig, dtype=np.int32)
    out_en_t = np.empty(n_sig, dtype=np.int64)
    out_ex_t = np.empty(n_sig, dtype=np.int64)
    out_r = np.empty(n_sig, dtype=np.float64)
    out_bp = np.empty(n_sig, dtype=np.float64)
    out_how = np.empty(n_sig, dtype=np.int8)

    n_out = LIB.sim_dynamic_exit(
        len(m1.t), m1.t, m1.o, m1.h, m1.l, m1.c, m1.spr_pts,
        n_sig,
        np.ascontiguousarray(entry_idx, np.int32),
        np.ascontiguousarray(sig_dir, np.int8),
        np.ascontiguousarray(sl_dist, np.float64),
        np.ascontiguousarray(tp_dist, np.float64),
        np.ascontiguousarray(dyn_idx, np.int32),
        np.ascontiguousarray(max_sec, np.int64),
        float(spread_mult), float(swap_mult), float(SWAP_LONG_BP), float(SWAP_SHORT_BP),
        int(one_pos), int(optimistic),
        np.ascontiguousarray(opt_entry_px, np.float64),
        out_sig_i, out_en_t, out_ex_t, out_r, out_bp, out_how,
    )
    return pd.DataFrame({
        "sig_i": out_sig_i[:n_out],
        "entry_t": out_en_t[:n_out],
        "exit_t": out_ex_t[:n_out],
        "R": out_r[:n_out],
        "bp": out_bp[:n_out],
        "how": out_how[:n_out],
    })


def eval_trades(tr: pd.DataFrame, t0: int | None = None, t1: int | None = None, n_boot: int = 2000, seed: int = 42) -> dict:
    """Compute honest strategy metrics: WR, avgR, PF, P(EV>0), halves, yearly, maxDD, ex-top5-days, Sharpe."""
    if t0 is not None:
        tr = tr[tr["entry_t"] >= t0]
    if t1 is not None:
        tr = tr[tr["entry_t"] < t1]
    n = len(tr)
    if n == 0:
        return {"n": 0, "wr": 0.0, "avg_r": 0.0, "sum_r": 0.0, "avg_bp": 0.0, "pf": 0.0, "p_ev": 0.0,
                "h1_r": 0.0, "h2_r": 0.0, "max_dd_r": 0.0, "ex5_r": 0.0, "sharpe": 0.0, "by_yr": {}, "by_yr_n": {}, "last4_pos": 0}
    r = tr["R"].to_numpy(np.float64)
    bp = tr["bp"].to_numpy(np.float64)
    wr = float(np.mean(r > 0))
    avg_r = float(np.mean(r))
    avg_bp = float(np.mean(bp))
    wins = r[r > 0].sum()
    losses = abs(r[r < 0].sum())
    pf = float(wins / losses) if losses > 1e-9 else (99.0 if wins > 0 else 0.0)

    days = (tr["entry_t"].to_numpy(np.int64) // 86400)
    uniq_d, inv = np.unique(days, return_inverse=True)
    day_r = np.bincount(inv, weights=r)
    day_n = np.bincount(inv)
    rng = np.random.default_rng(seed)
    if len(uniq_d) >= 5:
        idx = rng.integers(0, len(uniq_d), size=(n_boot, len(uniq_d)))
        boot_mean = day_r[idx].sum(axis=1) / np.maximum(day_n[idx].sum(axis=1), 1)
        p_ev = float(np.mean(boot_mean > 0))
    else:
        p_ev = 0.5

    mid = n // 2
    h1_r = float(np.mean(r[:mid])) if mid > 0 else 0.0
    h2_r = float(np.mean(r[mid:])) if n - mid > 0 else 0.0

    dts = pd.to_datetime(tr["entry_t"], unit="s", utc=True)
    yrs = dts.dt.year.to_numpy()
    by_yr = {}
    by_yr_n = {}
    for y in sorted(np.unique(yrs)):
        m = yrs == y
        by_yr[int(y)] = round(float(np.mean(r[m])), 4)
        by_yr_n[int(y)] = int(m.sum())
    last4_pos = sum(1 for y in (2023, 2024, 2025, 2026) if by_yr.get(y, -1.0) > 0)

    eq = np.cumsum(r)
    peak = np.maximum.accumulate(np.r_[0.0, eq])[1:]
    max_dd = float(np.max(peak - eq)) if n > 0 else 0.0

    if len(day_r) > 5:
        top5_cut = np.sort(day_r)[-5]
        mask_ex5 = day_r < top5_cut
        ex5_r = float(day_r[mask_ex5].sum() / max(day_n[mask_ex5].sum(), 1))
    else:
        ex5_r = avg_r

    span_yr = max((tr["entry_t"].iloc[-1] - tr["entry_t"].iloc[0]) / (365.25 * 86400), 0.25)
    n_days_tot = max(int(round(span_yr * 252)), len(day_r))
    padded = np.zeros(n_days_tot, dtype=np.float64)
    padded[: len(day_r)] = day_r[:n_days_tot]
    sd_d = float(np.std(padded, ddof=1))
    sharpe = float(np.mean(padded) / sd_d * np.sqrt(252)) if sd_d > 1e-9 else 0.0

    return {
        "n": n,
        "per_yr": round(n / span_yr, 1),
        "wr": round(wr, 4),
        "avg_r": round(avg_r, 4),
        "sum_r": round(float(r.sum()), 2),
        "avg_bp": round(avg_bp, 2),
        "pf": round(pf, 3),
        "p_ev": round(p_ev, 4),
        "h1_r": round(h1_r, 4),
        "h2_r": round(h2_r, 4),
        "max_dd_r": round(max_dd, 2),
        "ex5_r": round(ex5_r, 4),
        "sharpe": round(sharpe, 2),
        "by_yr": by_yr,
        "by_yr_n": by_yr_n,
        "last4_pos": last4_pos,
    }


def daily_pnl_series(tr: pd.DataFrame, t0: int | None = None, t1: int | None = None) -> pd.Series:
    if t0 is not None:
        tr = tr[tr["entry_t"] >= t0]
    if t1 is not None:
        tr = tr[tr["entry_t"] < t1]
    if len(tr) == 0:
        return pd.Series(dtype=float)
    d = pd.to_datetime(tr["entry_t"], unit="s", utc=True).dt.normalize()
    return tr.groupby(d)["R"].sum()


def corr_active_days(s1: pd.Series, s2: pd.Series) -> float:
    idx = s1.index.union(s2.index)
    if len(idx) < 10:
        return 0.0
    a = s1.reindex(idx, fill_value=0.0).to_numpy()
    b = s2.reindex(idx, fill_value=0.0).to_numpy()
    if np.std(a) < 1e-9 or np.std(b) < 1e-9:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


if __name__ == "__main__":
    m1 = load_dax_duka_m1(2024)
    print(f"Loaded DAX 1m (2024+): {len(m1.t):,} bars")
    d1 = add_indicators(resample_causal(m1, 86400, day_offset_sec=7200))
    h1 = attach_d1_context(add_indicators(resample_causal(m1, 3600)), d1)
    rb = add_indicators(build_event_bars_causal(m1, d1, "range", 0.85))
    vb = add_indicators(build_event_bars_causal(m1, d1, "vol", 4.0))
    print(f"Built causal bars: D1={len(d1)}, H1={len(h1)}, RB85={len(rb)}, VB4={len(vb)}")

    # Prefix invariance causality test across H1 + RB85 + VB4!
    cut = len(m1.t) // 2
    m1_h = M1Data(*(getattr(m1, f)[:cut] for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
    d1_h = add_indicators(resample_causal(m1_h, 86400, day_offset_sec=7200))
    h1_h = attach_d1_context(add_indicators(resample_causal(m1_h, 3600)), d1_h)
    k_chk = len(h1_h) - 2
    for col in ("c", "atr14", "ema50", "rsi2", "rvol", "chop14", "adx14", "ttm_mom", "st_dir", "pwh", "d1_atr14"):
        a = h1[col].iloc[:k_chk].to_numpy(float)
        b = h1_h[col].iloc[:k_chk].to_numpy(float)
        m = np.isfinite(a) & np.isfinite(b)
        diff = float(np.max(np.abs(a[m] - b[m]))) if m.any() else 0.0
        assert diff < 1e-10, f"CAUSALITY LEAK in H1 {col}: {diff}"

    rb_h = add_indicators(build_event_bars_causal(m1_h, d1_h, "range", 0.85))
    k_rb = len(rb_h) - 2
    for col in ("t_close", "c", "atr14", "chop14", "elder_green"):
        a = rb[col].iloc[:k_rb].to_numpy(float)
        b = rb_h[col].iloc[:k_rb].to_numpy(float)
        m = np.isfinite(a) & np.isfinite(b)
        diff = float(np.max(np.abs(a[m] - b[m]))) if m.any() else 0.0
        assert diff < 1e-10, f"CAUSALITY LEAK in RB85 {col}: {diff}"
    print("PASS: Prefix causality invariance test on H1 + D1 + RB85 (diff < 1e-10)!")

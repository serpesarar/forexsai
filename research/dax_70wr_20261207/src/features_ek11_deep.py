"""EK-11 Deep Research Feature Engine (ZERO-LEAKAGE, 4 Untapped Paradigms):
  Pillar A: Real-Time 1-Minute Synchronized NAS100 <-> DAX Lead-Lag & Beta-Residual Dispersion
            (uses mt5_nas100_m1_2017_2026.parquet, strict ndx_t + 60 <= bar_t_close - extra_lag_sec!)
  Pillar B: 18 Untouched Full-Coverage Global Macro / Real-Rates / Bond-Vol / Sector-Ratio /
            Breadth / Asia-Export / Yen-Carry datasets with conservative publication lags:
            - US ETFs & Vol: avail_t = trading_date 22:00 UTC (strict YYYY-MM-DD local date parsing!)
            - FRED Daily Rates (DFII10, DGS2, DGS10, T10Y2Y, T5YIE): avail_t = obs_date + 1d + 22:00 UTC (+46h!)
            - FRED Weekly (NFCI, WALCL/WTREGEN/RRP NetLiq): avail_t = obs_date + 7d + 22:00 UTC (+7d!)
            - Same-Morning Asia Export (KS11, TWII, HSI, AXJO; close 05:30-08:00 UTC): avail_t = date 09:00 UTC
  Pillar C: Statistical Physics / Econophysics (0 external data):
            - Garman-Klass vol ratio (GK5 / GK20), Causal Lo-MacKinlay Variance Ratio VR(4),
              Lag-1 Return Autocorrelation AC1(20), Rolling Return Skewness (skew20),
              Multi-Bar Asymmetric Lower-Wick Absorption (lwick_sum2)
  Pillar D: Deterministic Calendar Overnight / Session Timed Exit Timestamps
            (HOLD_OVN1 -> next weekday 09:05 Berlin, HOLD_OVN2 -> 2nd weekday 09:05 Berlin,
             HOLD_24H_CL -> next weekday 17:25 Berlin, HOLD_48H_CL -> 2nd weekday 17:25 Berlin).

Includes built-in physical half-prefix-cut self-test verifying max_diff < 1e-10 across ALL pillars!
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import engine as eng
import features_ek7 as fe7
import clocks_ek8 as ck8

ROOT = eng.ROOT
BERLIN = ZoneInfo("Europe/Berlin")
NDX_M1_PATH = ROOT / "research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet"


@dataclass
class CrossM1:
    t_close: np.ndarray  # int64 UTC epoch of bar CLOSE (= t_open + 60)
    c: np.ndarray        # float64 bar close price


def load_nas100_m1(t_cut: int | None = None) -> CrossM1:
    """Load real-time 1m NAS100 close series; optionally physically truncate to t_close <= t_cut."""
    df = pd.read_parquet(NDX_M1_PATH, columns=["t", "close"])
    t_close = df["t"].to_numpy(np.int64) + 60
    c = df["close"].to_numpy(np.float64)
    ok = np.isfinite(c) & (c > 0.0)
    t_close = t_close[ok]
    c = c[ok]
    order = np.argsort(t_close, kind="mergesort")
    t_close = t_close[order]
    c = c[order]
    # Keep last value if duplicate timestamp exists
    _, uniq_rev = np.unique(t_close[::-1], return_index=True)
    keep = np.sort(len(t_close) - 1 - uniq_rev)
    t_close = np.ascontiguousarray(t_close[keep], np.int64)
    c = np.ascontiguousarray(c[keep], np.float64)
    if t_cut is not None:
        m = t_close <= int(t_cut)
        t_close = np.ascontiguousarray(t_close[m], np.int64)
        c = np.ascontiguousarray(c[m], np.float64)
    return CrossM1(t_close=t_close, c=c)


def _lookup_price_at(t_close_arr: np.ndarray, c_arr: np.ndarray, query_t: np.ndarray, max_stale_sec: int) -> tuple[np.ndarray, np.ndarray]:
    """Strictly causal backward lookup: last bar with t_close <= query_t within max_stale_sec."""
    pos = np.searchsorted(t_close_arr, query_t, side="right") - 1
    n = len(query_t)
    px = np.full(n, np.nan, dtype=np.float64)
    ts = np.full(n, -1, dtype=np.int64)
    valid = pos >= 0
    if not valid.any():
        return px, ts
    p_v = pos[valid]
    dt_stale = query_t[valid] - t_close_arr[p_v]
    fresh = (dt_stale >= 0) & (dt_stale <= max_stale_sec)
    idx_ok = np.flatnonzero(valid)[fresh]
    p_ok = p_v[fresh]
    px[idx_ok] = c_arr[p_ok]
    ts[idx_ok] = t_close_arr[p_ok]
    return px, ts


def attach_nas100_causal(
    df: pd.DataFrame,
    m1_dax: eng.M1Data,
    ndx: CrossM1,
    extra_lag_sec: int = 0,
) -> pd.DataFrame:
    """Attach strictly causal 1-minute synchronized NAS100 <-> DAX lead-lag & dispersion features."""
    df = df.copy()
    tc = df["t_close"].to_numpy(np.int64)
    q_now = tc - int(extra_lag_sec)

    # Current closed NAS100 price at bar_t_close - extra_lag_sec (max 2h stale; covers short maintenance)
    ndx_c, ndx_tc = _lookup_price_at(ndx.t_close, ndx.c, q_now, max_stale_sec=7200)
    df["ndx_c"] = ndx_c
    df["ndx_bar_tc"] = ndx_tc

    # Exact fixed-horizon lookback returns from 1m feeds (works identically on XETRA_D1, H6X, RB50!)
    dax_m1_tc = m1_dax.t + 60
    dax_m1_c = m1_dax.c
    dax_now = df["c"].to_numpy(np.float64)

    for label, lb_s, stale_s in [
        ("2h", 7200, 14400),
        ("4h", 14400, 14400),
        ("8h", 28800, 28800),
        ("24h", 86400, 72 * 3600),
        ("120h", 5 * 86400, 96 * 3600),
    ]:
        ndx_prev, _ = _lookup_price_at(ndx.t_close, ndx.c, q_now - lb_s, max_stale_sec=stale_s)
        dax_prev, _ = _lookup_price_at(dax_m1_tc, dax_m1_c, tc - lb_s, max_stale_sec=stale_s)
        r_n = np.where((ndx_prev > 0) & np.isfinite(ndx_c), (ndx_c / ndx_prev) - 1.0, np.nan)
        r_d = np.where((dax_prev > 0) & np.isfinite(dax_now), (dax_now / dax_prev) - 1.0, np.nan)
        df[f"ndx_r_{label}"] = r_n
        df[f"dax_r_{label}"] = r_d
        df[f"nd_spr_{label}"] = r_n - r_d

    # Bar-to-bar synchronized returns, rolling spread Z-score & causal 60-bar Beta-Adjusted Residual
    s_ndx = pd.Series(ndx_c, index=df.index)
    s_dax = pd.Series(dax_now, index=df.index)
    r_n_bar = np.log(s_ndx / s_ndx.shift(1))
    r_d_bar = np.log(s_dax / s_dax.shift(1))
    spr_bar = r_n_bar - r_d_bar
    df["ndx_r_bar"] = r_n_bar
    df["nd_spr_bar"] = spr_bar
    df["nd_z_spr20"] = (spr_bar - spr_bar.rolling(20, min_periods=12).mean()) / spr_bar.rolling(20, min_periods=12).std().replace(0.0, np.nan)
    df["nd_z_ndx20"] = (r_n_bar - r_n_bar.rolling(20, min_periods=12).mean()) / r_n_bar.rolling(20, min_periods=12).std().replace(0.0, np.nan)

    # Strictly causal beta estimated on bars [t-60 .. t-1] -> NEVER uses current bar's pair!
    cov60 = r_d_bar.rolling(60, min_periods=25).cov(r_n_bar).shift(1)
    var60 = r_n_bar.rolling(60, min_periods=25).var().shift(1).replace(0.0, np.nan)
    beta60 = (cov60 / var60).clip(lower=0.10, upper=2.00)
    resid = r_d_bar - beta60 * r_n_bar
    df["nd_beta60"] = beta60
    df["nd_resid"] = resid
    df["nd_z_resid20"] = (resid - resid.rolling(20, min_periods=12).mean()) / resid.rolling(20, min_periods=12).std().replace(0.0, np.nan)
    # 2-bar cumulative beta residual (catches multi-bar relative underperformance!)
    resid2 = resid + resid.shift(1)
    df["nd_z_resid2_20"] = (resid2 - resid2.rolling(20, min_periods=12).mean()) / resid2.rolling(20, min_periods=12).std().replace(0.0, np.nan)
    return df


def _read_yahoo_local_date(path: Path, col: str = "Close") -> pd.Series:
    """Parse Yahoo CSV keeping the EXACT local trading date YYYY-MM-DD (prevents +08/+09/+11 UTC -1d shift!)."""
    d = pd.read_csv(path)
    dc = d.columns[0]
    dates = pd.to_datetime(d[dc].astype(str).str.slice(0, 10), format="%Y-%m-%d", utc=True, errors="coerce")
    vals = pd.to_numeric(d[col], errors="coerce")
    s = pd.Series(vals.to_numpy(np.float64), index=dates).dropna()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s


def _read_cboe_series(path: Path, col: str) -> pd.Series:
    d = pd.read_csv(path)
    dc = "DATE" if "DATE" in d.columns else d.columns[0]
    dates = pd.to_datetime(d[dc], format="mixed", utc=True, errors="coerce").dt.normalize()
    vc = col if col in d.columns else d.columns[-1]
    vals = pd.to_numeric(d[vc], errors="coerce")
    s = pd.Series(vals.to_numpy(np.float64), index=dates).dropna()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s


def _read_fred_series(path: Path) -> pd.Series:
    d = pd.read_csv(path)
    dates = pd.to_datetime(d[d.columns[0]].astype(str).str.slice(0, 10), format="%Y-%m-%d", utc=True, errors="coerce")
    vals = pd.to_numeric(d[d.columns[1]], errors="coerce")
    s = pd.Series(vals.to_numpy(np.float64), index=dates).dropna()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s


def load_deep_aux(t_cut: int | None = None, extra_delay_sec: int = 0) -> dict[str, pd.DataFrame]:
    """Load all 18 untouched MANIFEST daily/weekly series grouped by exact conservative publication schedule."""
    g = ROOT / "veri_merkezi/data/gunluk"
    extra = int(extra_delay_sec)

    # ---- Group 1: US ETFs & Vol Surface (avail_t = trading_date 22:00 UTC) ----
    us_map = {}
    for nm, rel in [
        ("xli", "yahoo_1d/etf/XLI.csv"),
        ("xlu", "yahoo_1d/etf/XLU.csv"),
        ("xly", "yahoo_1d/etf/XLY.csv"),
        ("xlp", "yahoo_1d/etf/XLP.csv"),
        ("rsp", "yahoo_1d/etf/RSP.csv"),
        ("spy", "yahoo_1d/etf/SPY.csv"),
        ("iwm", "yahoo_1d/etf/IWM.csv"),
        ("smh", "yahoo_1d/etf/SMH.csv"),
        ("xlf", "yahoo_1d/etf/XLF.csv"),
        ("fxy", "yahoo_1d/etf/FXY.csv"),
        ("gld", "yahoo_1d/etf/GLD.csv"),
        ("qqq", "yahoo_1d/etf/QQQ.csv"),
        ("qqqe", "yahoo_1d/etf/QQQE.csv"),
        ("xlb", "yahoo_1d/etf/XLB.csv"),
        ("xle", "yahoo_1d/etf/XLE.csv"),
        ("ief", "yahoo_1d/etf/IEF.csv"),
        ("shy", "yahoo_1d/etf/SHY.csv"),
        ("move", "yahoo_1d/vol/MOVE.csv"),
        ("skew", "yahoo_1d/vol/SKEW.csv"),
    ]:
        p = g / rel
        if p.exists():
            us_map[nm] = _read_yahoo_local_date(p)
    for nm, rel, col in [
        ("vix", "cboe/VIX.csv", "CLOSE"),
        ("vix6m", "cboe/VIX6M.csv", "CLOSE"),
        ("ovx", "cboe/OVX.csv", "OVX"),
        ("gvz", "cboe/GVZ.csv", "GVZ"),
        ("vxn", "cboe/VXN.csv", "CLOSE"),
    ]:
        p = g / rel
        if p.exists():
            us_map[nm] = _read_cboe_series(p, col)

    df_us = pd.DataFrame(us_map).sort_index().ffill()
    # Institutional ratios & vol metrics (strictly causal backward rolling!)
    for num, den, rname in [
        ("xli", "xlu", "xli_xlu"),
        ("xly", "xlp", "xly_xlp"),
        ("rsp", "spy", "rsp_spy"),
        ("iwm", "spy", "iwm_spy"),
        ("smh", "spy", "smh_spy"),
        ("xlf", "xlu", "xlf_xlu"),
        ("qqqe", "qqq", "qqqe_qqq"),
        ("xlb", "xlu", "xlb_xlu"),
        ("ief", "shy", "ief_shy"),
    ]:
        if num in df_us and den in df_us:
            rat = df_us[num] / df_us[den].replace(0.0, np.nan)
            df_us[f"{rname}_r5"] = rat.pct_change(5)
            df_us[f"{rname}_gt_e20"] = (rat > rat.ewm(span=20, adjust=False).mean()).astype(np.int8)

    for nm in ("smh", "fxy", "gld", "xle", "move", "ovx", "gvz", "skew", "vxn"):
        if nm in df_us:
            s = df_us[nm]
            df_us[f"{nm}_r3"] = s.pct_change(3)
            df_us[f"{nm}_r5"] = s.pct_change(5)
            df_us[f"{nm}_gt_e20"] = (s > s.ewm(span=20, adjust=False).mean()).astype(np.int8)
    if "vix" in df_us and "vix6m" in df_us:
        df_us["vix_vix6m"] = df_us["vix"] / df_us["vix6m"].replace(0.0, np.nan)
    if "vix" in df_us and "vxn" in df_us:
        df_us["vix_vxn"] = df_us["vix"] / df_us["vxn"].replace(0.0, np.nan)
    df_us["avail_t_us"] = (df_us.index.astype("int64") // 10**9) + 22 * 3600 + extra
    df_us = df_us.reset_index(drop=True)

    # ---- Group 2: FRED Daily Rates & Broad USD (STRICT +1d + 22:00 UTC = +46h release lag!) ----
    # Compute each series' rolling diffs/EMAs on its OWN native calendar BEFORE merging (zero cross-calendar coupling!)
    fd_frames = []
    for nm in ("DFII10", "DGS2", "DGS10", "T10Y2Y", "T10Y3M", "T5YIE", "DTWEXBGS"):
        p = g / f"fred/{nm}.csv"
        if not p.exists():
            continue
        k = nm.lower()
        s = _read_fred_series(p)
        sub = pd.DataFrame({
            k: s,
            f"{k}_d5": s - s.shift(5),
            f"{k}_d10": s - s.shift(10),
            f"{k}_r10": s.pct_change(10),
            f"{k}_lt_e20": (s < s.ewm(span=20, adjust=False).mean()).astype(np.float64),
        })
        fd_frames.append(sub)
    df_fd = pd.concat(fd_frames, axis=1).sort_index().ffill()
    df_fd["avail_t_fred_d"] = (df_fd.index.astype("int64") // 10**9) + (24 + 22) * 3600 + extra
    df_fd = df_fd.reset_index(drop=True)

    # ---- Group 3: FRED Weekly Financial Conditions, Stress, Claims & Fed Net Liquidity (STRICT +7d + 22:00 UTC!) ----
    # Compute every weekly series on its OWN native weekly observations BEFORE merging (zero cross-calendar coupling!)
    fw_frames = []
    if (g / "fred/NFCI.csv").exists():
        s = _read_fred_series(g / "fred/NFCI.csv")
        fw_frames.append(pd.DataFrame({"nfci": s, "nfci_d4w": s - s.shift(4)}))
    if (g / "fred/STLFSI4.csv").exists():
        s = _read_fred_series(g / "fred/STLFSI4.csv")
        fw_frames.append(pd.DataFrame({"stlfsi4": s, "stlfsi4_d4w": s - s.shift(4), "stlfsi4_lt0": (s < 0.0).astype(np.float64)}))
    if (g / "fred/ICSA.csv").exists():
        s = _read_fred_series(g / "fred/ICSA.csv")
        fw_frames.append(pd.DataFrame({
            "icsa": s,
            "icsa_d4w": s - s.shift(4),
            "icsa_lt_e60": (s < s.ewm(span=10, adjust=False).mean()).astype(np.float64),  # exact native 10-week EMA!
        }))
    if all((g / f"fred/{nm}.csv").exists() for nm in ("WALCL", "WTREGEN", "RRPONTSYD")):
        w_df = pd.concat({nm.lower(): _read_fred_series(g / f"fred/{nm}.csv") for nm in ("WALCL", "WTREGEN", "RRPONTSYD")}, axis=1).sort_index().ffill()
        net_liq = w_df["walcl"] - w_df["wtregen"] - w_df["rrpontsyd"] * 1000.0
        fw_frames.append(pd.DataFrame({
            "netliq_d4w": net_liq - net_liq.shift(20),
            "netliq_gt_e20": (net_liq > net_liq.ewm(span=20, adjust=False).mean()).astype(np.float64),
        }))
    df_fw = pd.concat(fw_frames, axis=1).sort_index().ffill()
    df_fw["avail_t_fred_w"] = (df_fw.index.astype("int64") // 10**9) + (7 * 24 + 22) * 3600 + extra
    df_fw = df_fw.reset_index(drop=True)

    # ---- Group 4: Same-Morning Asia-Pacific Export Lead (close 05:30-08:00 UTC -> avail_t = date 09:00 UTC) ----
    as_map = {}
    for nm, rel in [
        ("ks11", "yahoo_1d/endeks/KS11.csv"),
        ("twii", "yahoo_1d/endeks/TWII.csv"),
        ("hsi", "yahoo_1d/endeks/HSI.csv"),
        ("axjo", "yahoo_1d/endeks/AXJO.csv"),
    ]:
        p = g / rel
        if p.exists():
            as_map[nm] = _read_yahoo_local_date(p)
    df_as = pd.DataFrame(as_map).sort_index().ffill()
    for nm in list(as_map.keys()):
        s = df_as[nm]
        df_as[f"{nm}_r1"] = s.pct_change(1)
        df_as[f"{nm}_r3"] = s.pct_change(3)
        df_as[f"{nm}_r5"] = s.pct_change(5)
        df_as[f"{nm}_gt_e20"] = (s > s.ewm(span=20, adjust=False).mean()).astype(np.int8)
    if "ks11_r1" in df_as and "twii_r1" in df_as:
        df_as["asia_semi_r1"] = 0.5 * (df_as["ks11_r1"] + df_as["twii_r1"])
        df_as["asia_semi_r3"] = 0.5 * (df_as["ks11_r3"] + df_as["twii_r3"])
    if all(f"{k}_r1" in df_as for k in ("ks11", "twii", "hsi", "axjo")):
        df_as["asia_all_r1"] = 0.25 * (df_as["ks11_r1"] + df_as["twii_r1"] + df_as["hsi_r1"] + df_as["axjo_r1"])
        df_as["asia_all_r3"] = 0.25 * (df_as["ks11_r3"] + df_as["twii_r3"] + df_as["hsi_r3"] + df_as["axjo_r3"])
    df_as["avail_t_asia"] = (df_as.index.astype("int64") // 10**9) + 9 * 3600 + extra
    df_as = df_as.reset_index(drop=True)

    out = {"us": df_us, "fred_d": df_fd, "fred_w": df_fw, "asia": df_as}
    if t_cut is not None:
        tc_i = int(t_cut)
        out["us"] = out["us"][out["us"]["avail_t_us"] <= tc_i].reset_index(drop=True)
        out["fred_d"] = out["fred_d"][out["fred_d"]["avail_t_fred_d"] <= tc_i].reset_index(drop=True)
        out["fred_w"] = out["fred_w"][out["fred_w"]["avail_t_fred_w"] <= tc_i].reset_index(drop=True)
        out["asia"] = out["asia"][out["asia"]["avail_t_asia"] <= tc_i].reset_index(drop=True)
    return out


def attach_deep_aux(df: pd.DataFrame, deep_aux: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Strictly causal backward merge_asof across all 4 publication schedules."""
    res = df.sort_values("t_close").reset_index(drop=True)
    for key, col in [
        ("us", "avail_t_us"),
        ("fred_d", "avail_t_fred_d"),
        ("fred_w", "avail_t_fred_w"),
        ("asia", "avail_t_asia"),
    ]:
        sub = deep_aux[key]
        if len(sub) > 0:
            res = pd.merge_asof(
                res,
                sub.sort_values(col),
                left_on="t_close",
                right_on=col,
                direction="backward",
            )
    return res


def add_econophysics_features(df: pd.DataFrame) -> pd.DataFrame:
    """Pillar C: 100% pure-OHLC causal statistical-physics & econophysics features (0 external data)."""
    df = df.copy()
    o = df["o"].astype(float)
    h = df["h"].astype(float)
    l = df["l"].astype(float)
    c = df["c"].astype(float)

    # 1. Garman-Klass Variance Ratio (GK5 / GK20)
    hl_log = np.log((h / l.replace(0.0, np.nan)).clip(lower=1.0))
    co_log = np.log((c / o.replace(0.0, np.nan)).clip(lower=1e-6))
    gk_var = (0.5 * (hl_log ** 2) - (2.0 * np.log(2.0) - 1.0) * (co_log ** 2)).clip(lower=0.0)
    gk5 = np.sqrt(gk_var.rolling(5, min_periods=5).mean())
    gk20 = np.sqrt(gk_var.rolling(20, min_periods=15).mean()).replace(0.0, np.nan)
    df["gk_ratio"] = gk5 / gk20

    # 2. Causal Lo-MacKinlay Variance Ratio VR(4) over 24-bar rolling window
    lr1 = np.log((c / c.shift(1).replace(0.0, np.nan)).clip(lower=1e-6))
    lr4 = np.log((c / c.shift(4).replace(0.0, np.nan)).clip(lower=1e-6))
    v1 = lr1.rolling(24, min_periods=18).var().replace(0.0, np.nan)
    v4 = lr4.rolling(24, min_periods=18).var()
    df["vr4"] = v4 / (4.0 * v1)

    # 3. Causal Lag-1 Return Autocorrelation AC1(20)
    df["ac1_20"] = lr1.rolling(20, min_periods=15).corr(lr1.shift(1))

    # 4. Causal Rolling Return Skewness (20-bar)
    df["skew20"] = lr1.rolling(20, min_periods=15).skew()

    # 5. Multi-Bar Asymmetric Lower-Wick Absorption
    rng = (h - l).replace(0.0, np.nan)
    lwick = (np.minimum(o, c) - l).clip(lower=0.0) / rng
    df["lwick_frac"] = lwick
    df["lwick_sum2"] = lwick + lwick.shift(1)
    df["ibs_ma2"] = 0.5 * (df["ibs"] + df["ibs"].shift(1))

    # 6. Calendar Berlin day-of-week & turn-of-month
    dts_b = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    df["berlin_dow"] = dts_b.dt.dayofweek.to_numpy(np.int8)
    dom = dts_b.dt.day.to_numpy(np.int8)
    df["is_tom"] = ((dom >= 28) | (dom <= 3)).astype(np.int8)
    return df


def _next_weekday_berlin_ts(t_close_arr: np.ndarray, n_weekdays: int, hour: int, minute: int) -> np.ndarray:
    """Strictly calendar-deterministic UTC timestamp of the N-th weekday after bar_t_close at Berlin HH:MM."""
    out = np.empty(len(t_close_arr), dtype=np.int64)
    for i, tc in enumerate(t_close_arr):
        d_b = dt.datetime.fromtimestamp(int(tc), tz=dt.timezone.utc).astimezone(BERLIN)
        cur_d = d_b.date()
        # Start from next calendar day if current time is already >= target - 1h
        rem = n_weekdays
        while rem > 0:
            cur_d = cur_d + dt.timedelta(days=1)
            if cur_d.weekday() < 5:  # Mon..Fri
                rem -= 1
        target_b = dt.datetime(cur_d.year, cur_d.month, cur_d.day, hour, minute, 0, tzinfo=BERLIN)
        out[i] = int(target_b.astimezone(dt.timezone.utc).timestamp())
    return out


def precompute_timed_exits(df: pd.DataFrame) -> dict[str, np.ndarray]:
    """Pillar D: Strictly causal calendar-deterministic overnight & fixed-session exit timestamps."""
    tc = df["t_close"].to_numpy(np.int64)
    return {
        "HOLD_OVN1": _next_weekday_berlin_ts(tc, 1, 9, 5),     # Next weekday 09:05 Berlin (~15.5h from Xetra close)
        "HOLD_OVN2": _next_weekday_berlin_ts(tc, 2, 9, 5),     # 2nd weekday 09:05 Berlin (~40h)
        "HOLD_24H_CL": _next_weekday_berlin_ts(tc, 1, 17, 25), # Next weekday 17:25 Berlin (~24h)
        "HOLD_48H_CL": _next_weekday_berlin_ts(tc, 2, 17, 25), # 2nd weekday 17:25 Berlin (~48h)
    }


def build_tf_ek11(
    m1: eng.M1Data,
    d1: pd.DataFrame,
    ndx: CrossM1,
    deep_aux: dict[str, pd.DataFrame],
    tf: str,
    ndx_extra_lag_sec: int = 0,
) -> pd.DataFrame:
    """Build any EK-11 clock with full Pillars A + B + C features attached strictly causally."""
    if tf in ("XETRA_D1", "XETRA_2B", "XETRA_3B", "NY1530_D1", "NY1630_D1") or tf.startswith("RB"):
        df = ck8.build_tf_ek8(m1, d1, tf)
    elif tf == "H4X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 14400, day_offset_sec=3600)), d1)
    elif tf == "H6X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 21600, day_offset_sec=7200)), d1)
    elif tf == "H8":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 28800, day_offset_sec=0)), d1)
    elif tf == "H8X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 28800, day_offset_sec=7200)), d1)
    else:
        raise ValueError(tf)
    df = add_econophysics_features(df)
    df = attach_nas100_causal(df, m1, ndx, extra_lag_sec=ndx_extra_lag_sec)
    df = attach_deep_aux(df, deep_aux)
    return df


if __name__ == "__main__":
    print("=== PHYSICAL HALF-PREFIX-CUT CAUSALITY SELF-TEST (ALL 4 PILLARS) ===")
    m1 = eng.load_dax_duka_m1(2023)
    cut = len(m1.t) // 2
    t_cut = int(m1.t[cut - 1]) + 60
    m1_h = eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[:cut]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
    d1_f = fe7.add_ek7_features(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    d1_h = fe7.add_ek7_features(eng.resample_causal(m1_h, 86400, day_offset_sec=7200))

    ndx_f = load_nas100_m1(t_cut=None)
    ndx_h = load_nas100_m1(t_cut=t_cut)
    aux_f = load_deep_aux(t_cut=None)
    aux_h = load_deep_aux(t_cut=t_cut)

    check_cols = [
        "ndx_c", "ndx_r_2h", "dax_r_2h", "nd_spr_2h", "nd_spr_24h", "nd_z_spr20", "nd_z_resid20",
        "xli_xlu_r5", "rsp_spy_r5", "smh_spy_r5", "fxy_r5", "move_r5", "vix_vix6m",
        "dfii10_d5", "dgs2_d5", "t10y2y_d10", "nfci_d4w", "netliq_d4w",
        "asia_semi_r1", "asia_all_r3", "gk_ratio", "vr4", "ac1_20", "skew20", "lwick_sum2",
    ]
    for tf in ("XETRA_D1", "XETRA_2B", "H6X", "H8", "RB50"):
        ff = build_tf_ek11(m1, d1_f, ndx_f, aux_f, tf)
        fh = build_tf_ek11(m1_h, d1_h, ndx_h, aux_h, tf)
        k = len(fh) - 2
        assert np.array_equal(ff["t_close"].iloc[:k].to_numpy(), fh["t_close"].iloc[:k].to_numpy()), f"t_close mismatch {tf}"
        max_d = 0.0
        for col in check_cols:
            a = ff[col].iloc[:k].to_numpy(float)
            b = fh[col].iloc[:k].to_numpy(float)
            m = np.isfinite(a) & np.isfinite(b)
            assert np.array_equal(np.isfinite(a), np.isfinite(b)), f"NaN mask mismatch {tf} {col}"
            if m.any():
                max_d = max(max_d, float(np.max(np.abs(a[m] - b[m]))))
        assert max_d < 1e-10, f"CAUSALITY LEAK in {tf}: {max_d}"

        # Timestamp causality proof on ALL bars
        tc = ff["t_close"].to_numpy(np.int64)
        for acol in ("ndx_bar_tc", "avail_t_us", "avail_t_fred_d", "avail_t_fred_w", "avail_t_asia"):
            av = ff[acol].to_numpy(np.float64)
            v = np.isfinite(av) & (av > 0)
            assert (av[v] <= tc[v]).all(), f"FUTURE TIMESTAMP VIOLATION {tf} {acol}"

        # Timed exits determinism check
        te_f = precompute_timed_exits(ff)
        te_h = precompute_timed_exits(fh)
        for ek in te_f:
            assert np.array_equal(te_f[ek][:k], te_h[ek][:k]), f"Timed exit mismatch {tf} {ek}"
            assert (te_f[ek] > tc).all(), f"Timed exit <= t_close {tf} {ek}"

        cov_ndx = 100.0 * np.mean(np.isfinite(ff["ndx_c"].to_numpy(float)))
        cov_us = 100.0 * np.mean(np.isfinite(ff["move_r5"].to_numpy(float)))
        cov_fr = 100.0 * np.mean(np.isfinite(ff["dfii10_d5"].to_numpy(float)))
        cov_as = 100.0 * np.mean(np.isfinite(ff["asia_semi_r1"].to_numpy(float)))
        print(f"PASS {tf:9s}: n={len(ff):4d} | max_diff={max_d:.2e} | cov NDX={cov_ndx:5.1f}% US={cov_us:5.1f}% FRED={cov_fr:5.1f}% ASIA={cov_as:5.1f}%")

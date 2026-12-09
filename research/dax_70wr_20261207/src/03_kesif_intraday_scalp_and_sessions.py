"""KEŞİF ONLY (< 2022-01-01): Families A (Scalping/Micro), F (US Spillover & Gaps), I (Existing DAX Evolution)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import engine as eng

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def slice_kesif_m1(m1: eng.M1Data) -> eng.M1Data:
    """Physically cut 1m data strictly before 2022-01-01 -> ZERO TEST leakage possible."""
    mask = (m1.t >= eng.T_KESIF_START) & (m1.t < eng.T_TEST_START)
    return eng.M1Data(
        t=np.ascontiguousarray(m1.t[mask]),
        o=np.ascontiguousarray(m1.o[mask]),
        h=np.ascontiguousarray(m1.h[mask]),
        l=np.ascontiguousarray(m1.l[mask]),
        c=np.ascontiguousarray(m1.c[mask]),
        v=np.ascontiguousarray(m1.v[mask]),
        spr_pts=np.ascontiguousarray(m1.spr_pts[mask]),
    )


def add_xetra_session_features(df: pd.DataFrame) -> pd.DataFrame:
    """Strictly causal Xetra (09:00 Berlin) session VWAP, day open, prior Xetra 17:30 close, overnight return, OR15."""
    df = df.copy()
    dts = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    dates = dts.dt.date.to_numpy()
    bh = dts.dt.hour.to_numpy()
    bm = dts.dt.minute.to_numpy()
    bmin = bh * 60 + bm

    n = len(df)
    c = df["c"].to_numpy(float)
    o = df["o"].to_numpy(float)
    h = df["h"].to_numpy(float)
    l = df["l"].to_numpy(float)
    v = df["v"].to_numpy(float)
    tp = (h + l + c) / 3.0

    svwap = np.full(n, np.nan)
    x_open = np.full(n, np.nan)
    prev_x_close = np.full(n, np.nan)
    or15_hi = np.full(n, np.nan)
    or15_lo = np.full(n, np.nan)
    day_hi_so_far = np.full(n, np.nan)
    day_lo_so_far = np.full(n, np.nan)

    cur_d = None
    cum_pv = 0.0
    cum_v = 0.0
    cur_xo = np.nan
    last_xc = np.nan
    cur_xc = np.nan
    c_or_h, c_or_l = np.nan, np.nan
    d_hi, d_lo = -1e18, 1e18

    for i in range(n):
        d = dates[i]
        if d != cur_d:
            if np.isfinite(cur_xc):
                last_xc = cur_xc
            cur_d = d
            cum_pv = 0.0
            cum_v = 0.0
            cur_xo = np.nan
            cur_xc = np.nan
            c_or_h, c_or_l = np.nan, np.nan
            d_hi, d_lo = -1e18, 1e18

        # Reset Xetra session VWAP & open at >= 09:00 Berlin
        if bmin[i] >= 9 * 60 and not np.isfinite(cur_xo):
            cur_xo = o[i]
            cum_pv = 0.0
            cum_v = 0.0
            d_hi, d_lo = h[i], l[i]

        if bmin[i] >= 9 * 60 and bmin[i] <= 22 * 60:
            cum_pv += tp[i] * v[i]
            cum_v += v[i]
            if h[i] > d_hi:
                d_hi = h[i]
            if l[i] < d_lo:
                d_lo = l[i]
            if cum_v > 0:
                svwap[i] = cum_pv / cum_v
            day_hi_so_far[i] = d_hi
            day_lo_so_far[i] = d_lo

        if 9 * 60 <= bmin[i] <= 9 * 60 + 15:
            c_or_h = h[i] if not np.isfinite(c_or_h) else max(c_or_h, h[i])
            c_or_l = l[i] if not np.isfinite(c_or_l) else min(c_or_l, l[i])

        if bmin[i] <= 17 * 60 + 30:
            cur_xc = c[i]

        x_open[i] = cur_xo
        prev_x_close[i] = last_xc
        if bmin[i] > 9 * 60 + 15:
            or15_hi[i] = c_or_h
            or15_lo[i] = c_or_l

    df["svwap"] = svwap
    df["x_open"] = x_open
    df["prev_x_close"] = prev_x_close
    df["or15_hi"] = or15_hi
    df["or15_lo"] = or15_lo
    df["day_hi"] = day_hi_so_far
    df["day_lo"] = day_lo_so_far
    d1a = df["d1_atr14"].replace(0.0, np.nan)
    df["gap_atr"] = (df["x_open"] - df["prev_x_close"]) / d1a
    df["day_ret_atr"] = (df["c"] - df["x_open"]) / d1a
    df["vs_vwap_atr"] = (df["c"] - df["svwap"]) / df["atr14"].replace(0.0, np.nan)
    df["day_pos"] = (df["c"] - df["day_lo"]) / (df["day_hi"] - df["day_lo"]).replace(0.0, np.nan)
    return df


def compute_dyn_exit_times(df: pd.DataFrame, exit_cond: np.ndarray, direction: int = 1) -> np.ndarray:
    """For each bar i, find the strictly causal t_close of the FIRST subsequent bar j > i where exit_cond[j] is True."""
    n = len(df)
    tc = df["t_close"].to_numpy(np.int64)
    idx_true = np.flatnonzero(exit_cond)
    out = np.full(n, -1, dtype=np.int64)
    if len(idx_true) == 0:
        return out
    pos = np.searchsorted(idx_true, np.arange(n), side="right")
    valid = pos < len(idx_true)
    out[valid] = tc[idx_true[pos[valid]]]
    return out


def eval_candidate_bracket(
    m1: eng.M1Data, df: pd.DataFrame, mask: np.ndarray, direction: int,
    sl_arr: np.ndarray, tp_r: float, lk_trig_r: float, lk_sl_r: float,
    max_hours: float, max_gap_s: int = 300, regime_mask: np.ndarray | None = None,
) -> dict | None:
    idx = np.flatnonzero(mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    if len(idx) < 40:
        return None
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sl_arr[idx]
    d_arr = np.full(len(idx), direction, np.int8)
    tp = sd * tp_r if tp_r > 0 else np.zeros(len(idx))
    lt = sd * lk_trig_r if lk_trig_r > 0 else np.zeros(len(idx))
    ls = sd * lk_sl_r if lk_trig_r > 0 else np.zeros(len(idx))
    ms = np.full(len(idx), int(max_hours * 3600), np.int64)

    tr = eng.run_bracket_sim(m1, tc, d_arr, sd, tp, lt, ls, ms, 1.0, 1.0, True, False, None, max_gap_s)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < 35 or st["wr"] < 0.68 or st["avg_r"] <= 0.02 or st["pf"] < 1.15:
        return None

    # Stress 1.5x spread + 1.5x swap
    tr_s = eng.run_bracket_sim(m1, tc, d_arr, sd, tp, lt, ls, ms, 1.5, 1.5, True, False, None, max_gap_s)
    st_s = eng.eval_trades(tr_s, n_boot=200)

    # E169 Regime vs Trigger placebo (deterministic stride sampling inside regime_mask & unconditionally)
    base_all_r = 0.0
    base_reg_r = 0.0
    if regime_mask is not None:
        # Unconditional same-TF random stride matching ~3x signal count
        valid_u = np.flatnonzero(np.isfinite(sl_arr) & (sl_arr > 5.0) & (df["berlin_h"].to_numpy() >= 9) & (df["berlin_h"].to_numpy() <= 17))
        if len(valid_u) > 200:
            step = max(1, len(valid_u) // 400)
            ui = valid_u[::step]
            tru = eng.run_bracket_sim(
                m1, df["t_close"].to_numpy(np.int64)[ui], np.full(len(ui), direction, np.int8),
                sl_arr[ui], sl_arr[ui] * tp_r, sl_arr[ui] * lk_trig_r, sl_arr[ui] * lk_sl_r,
                np.full(len(ui), int(max_hours * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap_s,
            )
            base_all_r = eng.eval_trades(tru, n_boot=100)["avg_r"]
        valid_r = np.flatnonzero(regime_mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
        if len(valid_r) > 80:
            step = max(1, len(valid_r) // 400)
            ri = valid_r[::step]
            trr = eng.run_bracket_sim(
                m1, df["t_close"].to_numpy(np.int64)[ri], np.full(len(ri), direction, np.int8),
                sl_arr[ri], sl_arr[ri] * tp_r, sl_arr[ri] * lk_trig_r, sl_arr[ri] * lk_sl_r,
                np.full(len(ri), int(max_hours * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap_s,
            )
            base_reg_r = eng.eval_trades(trr, n_boot=100)["avg_r"]

    st["stress_r"] = st_s["avg_r"]
    st["reg_pay"] = round(base_reg_r - base_all_r, 4)
    st["trig_pay"] = round(st["avg_r"] - base_reg_r, 4)
    return st


def eval_candidate_dyn(
    m1: eng.M1Data, df: pd.DataFrame, mask: np.ndarray, direction: int,
    sl_arr: np.ndarray, dyn_exit_t: np.ndarray, max_hours: float, max_gap_s: int = 300,
    regime_mask: np.ndarray | None = None,
) -> dict | None:
    idx = np.flatnonzero(mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    if len(idx) < 40:
        return None
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sl_arr[idx]
    d_arr = np.full(len(idx), direction, np.int8)
    tp = np.zeros(len(idx))
    de = dyn_exit_t[idx]
    ms = np.full(len(idx), int(max_hours * 3600), np.int64)

    tr = eng.run_dynamic_sim(m1, tc, d_arr, sd, tp, de, ms, 1.0, 1.0, True, False, None, max_gap_s)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < 35 or st["wr"] < 0.68 or st["avg_r"] <= 0.02 or st["pf"] < 1.15:
        return None
    tr_s = eng.run_dynamic_sim(m1, tc, d_arr, sd, tp, de, ms, 1.5, 1.5, True, False, None, max_gap_s)
    st["stress_r"] = eng.eval_trades(tr_s, n_boot=200)["avg_r"]
    base_reg_r = 0.0
    if regime_mask is not None:
        valid_r = np.flatnonzero(regime_mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
        if len(valid_r) > 80:
            step = max(1, len(valid_r) // 400)
            ri = valid_r[::step]
            trr = eng.run_dynamic_sim(
                m1, df["t_close"].to_numpy(np.int64)[ri], np.full(len(ri), direction, np.int8),
                sl_arr[ri], np.zeros(len(ri)), dyn_exit_t[ri],
                np.full(len(ri), int(max_hours * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap_s,
            )
            base_reg_r = eng.eval_trades(trr, n_boot=100)["avg_r"]
    st["reg_pay"] = 0.0
    st["trig_pay"] = round(st["avg_r"] - base_reg_r, 4)
    return st


def main() -> None:
    print("=== LOADING KEŞİF-ONLY (< 2022-01-01) DAX 1M DATA ===")
    m1_full = eng.load_dax_duka_m1(2018)
    m1 = slice_kesif_m1(m1_full)
    print(f"KEŞİF 1m bars: {len(m1.t):,} ({pd.to_datetime(m1.t[0], unit='s', utc=True)} -> {pd.to_datetime(m1.t[-1], unit='s', utc=True)})")

    d1 = eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    aux = eng.load_daily_aux()

    hits = []
    tested = 0

    for tf_name, tf_sec in [("M15", 900), ("M30", 1800), ("H1", 3600)]:
        print(f"\n--- Building {tf_name} features ---")
        df = eng.resample_causal(m1, tf_sec)
        df = eng.add_indicators(df)
        df = eng.attach_d1_context(df, d1)
        df = eng.attach_daily_aux(df, aux)
        df = add_xetra_session_features(df)

        bh = df["berlin_h"].to_numpy()
        bm = df["berlin_m"].to_numpy()
        bmin = bh * 60 + bm
        xetra_ok = (bmin >= 9 * 60 + 15) & (bmin <= 17 * 60)
        xetra_morn = (bmin >= 9 * 60 + 15) & (bmin <= 12 * 60)
        us_ovlp = (bmin >= 15 * 60 + 30) & (bmin <= 17 * 60 + 30)
        xetra_close_win = (bmin >= 17 * 60) & (bmin <= 17 * 60 + 30)

        bull = df["d1_bull200"].to_numpy() == 1
        bull50 = df["d1_bull50"].to_numpy() == 1
        c = df["c"].to_numpy(float)
        h = df["h"].to_numpy(float)
        l = df["l"].to_numpy(float)
        ema10 = df["ema10"].to_numpy(float)
        ema20 = df["ema20"].to_numpy(float)
        ema50 = df["ema50"].to_numpy(float)
        ema200 = df["ema200"].to_numpy(float)
        rsi2 = df["rsi2"].to_numpy(float)
        rsi5 = df["rsi5"].to_numpy(float)
        rsi14 = df["rsi14"].to_numpy(float)
        ibs = df["ibs"].to_numpy(float)
        rvol = df["rvol"].to_numpy(float)
        rvol4 = df["rvol4"].to_numpy(float)
        er14 = df["er14"].to_numpy(float)
        adx = df["adx14"].to_numpy(float)
        chop = df["chop14"].to_numpy(float)
        chop_prev = pd.Series(chop).shift(1).to_numpy()
        atr_rat = df["atr_ratio"].to_numpy(float)
        bbw_p = df["bbw_p60"].to_numpy(float)
        bb_z = df["bb_z"].to_numpy(float)
        ttm_sqz = df["ttm_sqz"].to_numpy() == 1
        ttm_mom = df["ttm_mom"].to_numpy(float)
        ttm_up = df["ttm_mom_up"].to_numpy() == 1
        r1 = df["r1_atr"].to_numpy(float)
        r2 = df["r2_atr"].to_numpy(float)
        r6 = df["r6_atr"].to_numpy(float)
        gap = df["gap_atr"].to_numpy(float)
        day_ret = df["day_ret_atr"].to_numpy(float)
        vs_vwap = df["vs_vwap_atr"].to_numpy(float)
        or15_hi = df["or15_hi"].to_numpy(float)
        or15_lo = df["or15_lo"].to_numpy(float)
        day_pos = df["day_pos"].to_numpy(float)
        vix = df["vix"].to_numpy(float)
        spy_r1 = df["spy_r1"].to_numpy(float)
        spy_m_dax = df["spy_minus_dax_r1"].to_numpy(float)
        eur_r3 = df["eurusd_r3"].to_numpy(float)
        d1_atr = df["d1_atr14"].to_numpy(float)
        tf_atr = df["atr14"].to_numpy(float)
        prev_h = pd.Series(h).shift(1).to_numpy()
        prev_ibs = pd.Series(ibs).shift(1).to_numpy()
        prev_rsi2 = pd.Series(rsi2).shift(1).to_numpy()
        prev_green = df["is_green"].to_numpy() == 1
        no_fri_late = ~((df["dow"].to_numpy() == 4) & (bh >= 16))

        # Family A + F + I signal definitions
        signals = {
            # A1: Xetra Opening Drive + First Pullback
            "A1_OD_PULL": xetra_morn & bull & (c > or15_hi) & (prev_ibs < 0.35) & (ibs > 0.60) & (c > ema20),
            "A1_OD_VWAP": xetra_morn & bull & (c > df["svwap"].to_numpy(float)) & (vs_vwap < 1.2) & (r1 > 0.25) & (rvol >= 1.1) & (er14 >= 0.25),
            "A1_OD_EMA20": xetra_morn & bull & (c > ema20) & (l <= ema20) & (ibs > 0.65) & (c > ema50),
            # A2: Xetra Compression -> Breakout Scalp
            "A2_SQZ_BRK": xetra_ok & bull & (atr_rat <= 0.85) & (r1 > 0.30) & (ibs > 0.65) & (c > ema50),
            "A2_SQZ_VDRY": xetra_ok & bull & (atr_rat <= 0.85) & (rvol4 <= 0.95) & (c > ema20) & (ibs > 0.60),
            "A2_CHOP_BRK": xetra_ok & bull & (chop_prev >= 56) & (chop < 54) & (c > ema20) & (r2 > 0.30),
            "A2_TTM_BRK": xetra_ok & bull & ttm_sqz & (ttm_mom > 0.15) & ttm_up & (c > ema50),
            "A2_BBW_BRK": xetra_ok & bull & (bbw_p <= 0.25) & (r1 > 0.35) & (rvol >= 1.15) & (c > ema20),
            # A3: US Overlap 15:30 Berlin Sweep / Alignment
            "A3_US_SWEEP_BUY": us_ovlp & bull & (day_pos < 0.25) & (ibs > 0.65) & (rvol >= 1.2),
            "A3_US_CONT_BUY": us_ovlp & bull & (c > ema20) & (c > df["svwap"].to_numpy(float)) & (er14 >= 0.30) & (ibs > 0.65),
            "A3_US_FADE_SELL": us_ovlp & (~bull) & (day_pos > 0.85) & (ibs < 0.30) & (rvol >= 1.2),
            # A4: Intraday Mean-Reversion Scalp (Low-ADX / Bull)
            "A4_MR_RSI2": xetra_ok & bull & (rsi2 < 10) & (ibs < 0.20) & (adx < 30),
            "A4_MR_RSI2_ALL": xetra_ok & bull & (rsi2 < 8) & (c > ema200),
            "A4_MR_BBZ": xetra_ok & bull & (bb_z < -1.8) & (ibs > 0.55) & (adx < 28),
            "A4_MR_HOOK": xetra_ok & bull & (prev_rsi2 < 15) & (rsi2 > prev_rsi2) & (ibs > 0.60) & (c > ema200),
            "A4_MR_3DN": xetra_ok & bull & (df["dn_streak"].to_numpy() >= 3) & (ibs < 0.25) & (rvol >= 1.0),
            # F1: Gap-Down Snapback
            "F1_GAP_DN_SNAP": xetra_morn & bull & (gap < -0.25) & (gap > -1.5) & (ibs > 0.60) & prev_green,
            "F1_GAP_DN_RAW": (bmin >= 9 * 60) & (bmin <= 9 * 60 + 30) & bull & (gap < -0.35),
            # F2: US Strong Close + DAX Catch-Up
            "F2_US_CATCHUP": xetra_morn & bull & (spy_r1 > 0.005) & (day_ret < 0.15) & (ibs > 0.55),
            "F2_US_LAG": xetra_morn & bull & (spy_m_dax > 0.004) & (c > ema50),
            # F3: Xetra Close Oversold -> Overnight / Next-Day Snapback (QS #31!)
            "F3_XCLOSE_OS_BULL": xetra_close_win & bull & (day_ret < -0.30) & (ibs < 0.30) & no_fri_late,
            "F3_XCLOSE_OS_ALL": xetra_close_win & (day_ret < -0.50) & (rsi2 < 20) & no_fri_late,
            "F3_XCLOSE_VIX": xetra_close_win & (vix >= 18.4) & (day_ret < -0.30) & no_fri_late,
            # I1: Evolved Existing DAX Ideas (PM-02 Pulse3 V3 ER + Cap, CHREV wide pullback)
            "I1_PM02_ER_CONT": xetra_ok & bull & (c > ema20) & (ema20 > ema50) & (er14 >= 0.28) & ((c - ema20) / np.maximum(tf_atr, 1e-6) <= 1.6) & (ibs > 0.60),
            "I1_CHREV_PULL": xetra_ok & bull50 & (df["pos20"].to_numpy(float) <= 0.25) & (ibs > 0.55) & (c > ema200),
            "I1_EUR_HIDDEN": xetra_ok & bull & (eur_r3 < -0.002) & (r6 > 0.50) & (rvol >= 1.1) & (c > ema50),
        }

        # Dynamic exits for MR strategies
        dyn_prev_h = compute_dyn_exit_times(df, c > prev_h, 1)
        dyn_ema5 = compute_dyn_exit_times(df, c > df["ema5"].to_numpy(float), 1)
        dyn_rsi70 = compute_dyn_exit_times(df, rsi2 > 70, 1)

        # Bracket configs (D1-ATR scaled + short-hold intraday scalp & multi-day lock)
        bracket_cfgs = [
            ("D1_08_L35_48h", d1_atr * 0.80, 0.85, 0.35, 0.30, 48.0),
            ("D1_10_L35_72h", d1_atr * 1.00, 0.85, 0.35, 0.30, 72.0),
            ("D1_12_L35_96h", d1_atr * 1.20, 0.85, 0.35, 0.30, 96.0),
            ("D1_06_L38_12h", d1_atr * 0.60, 0.75, 0.38, 0.32, 12.0),
            ("TF_25_L38_12h", tf_atr * 2.50, 0.75, 0.38, 0.32, 12.0),
        ]

        for sname, smask in signals.items():
            direction = -1 if "SELL" in sname else 1
            reg_m = (xetra_ok & bull) if direction == 1 else (xetra_ok & (~bull))
            for cname, sl_a, tp_r, lt_r, ls_r, mh in bracket_cfgs:
                tested += 1
                st = eval_candidate_bracket(m1, df, smask, direction, sl_a, tp_r, lt_r, ls_r, mh, 300, reg_m)
                if st and st["h1_r"] > 0 and st["h2_r"] > 0 and st["stress_r"] > 0 and st["ex5_r"] > 0 and st["p_ev"] >= 0.90:
                    hits.append({"tf": tf_name, "sig": sname, "exit": cname, "dir": direction, **st})

            # Also test dynamic exits for MR / Gap / Close-OS signals
            if direction == 1 and any(k in sname for k in ("MR", "GAP", "XCLOSE", "CHREV", "PULL")):
                for dname, de_t, sl_m, mh in [
                    ("DYN_PREVH_SL15", dyn_prev_h, 1.5, 96.0),
                    ("DYN_EMA5_SL15", dyn_ema5, 1.5, 96.0),
                    ("DYN_RSI70_SL15", dyn_rsi70, 1.5, 96.0),
                ]:
                    tested += 1
                    st = eval_candidate_dyn(m1, df, smask, 1, d1_atr * sl_m, de_t, mh, 300, reg_m)
                    if st and st["h1_r"] > 0 and st["h2_r"] > 0 and st["stress_r"] > 0 and st["ex5_r"] > 0 and st["p_ev"] >= 0.90:
                        hits.append({"tf": tf_name, "sig": sname, "exit": dname, "dir": 1, **st})

    hits.sort(key=lambda x: (-x["sharpe"], -x["avg_r"]))
    print(f"\n=== KEŞİF INTRADAY/SCALP/SESSION SCAN COMPLETE: tested={tested}, strong hits={len(hits)} ===")
    for r in hits[:30]:
        print(
            f"  {r['tf']:4s} {r['sig']:18s} {r['exit']:15s} n={r['n']:3d} WR={100*r['wr']:5.1f}% "
            f"avgR={r['avg_r']:+.4f} sumR={r['sum_r']:+6.1f} PF={r['pf']:.2f} P={r['p_ev']:.3f} "
            f"Sh={r['sharpe']:.2f} H1/H2={r['h1_r']:+.3f}/{r['h2_r']:+.3f} str={r['stress_r']:+.3f} "
            f"trig={r['trig_pay']:+.3f} yrs={r['by_yr']}"
        )
    (OUT / "kesif_intraday_hits.json").write_text(json.dumps({"tested": tested, "hits": hits}, indent=2))


if __name__ == "__main__":
    main()

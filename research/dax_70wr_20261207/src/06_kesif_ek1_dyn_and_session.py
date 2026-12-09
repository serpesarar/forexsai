"""EK-1 KEŞİF ONLY (< 2022-01-01): Families K (Dyn Exits Multi-TF/Event), L (Xetra Sessions Dyn), M (M30/H1 Scalp Dyn), N (Calendar Dyn), O (Cross-Asset Dyn), P (Two-Stage/Asym), Q (Bear Short Dyn)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import engine as eng

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def slice_kesif_m1(m1: eng.M1Data) -> eng.M1Data:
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


def compute_dyn_exit_times(df: pd.DataFrame, exit_cond: np.ndarray) -> np.ndarray:
    """First strictly subsequent bar j > i where exit_cond[j] is True."""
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


def compute_xp_exit_times(df: pd.DataFrame, direction: int = 1, max_bars: int = 12) -> np.ndarray:
    """First Higher Close (direction=+1: c[j] > c[i]) or Lower Close (dir=-1: c[j] < c[i]) for j in [i+1..i+max_bars]."""
    c = df["c"].to_numpy(float)
    tc = df["t_close"].to_numpy(np.int64)
    n = len(c)
    out = np.full(n, -1, dtype=np.int64)
    for step in range(1, max_bars + 1):
        rem = out < 0
        rem[n - step:] = False
        idx = np.flatnonzero(rem)
        if len(idx) == 0:
            break
        hit = (c[idx + step] > c[idx]) if direction == 1 else (c[idx + step] < c[idx])
        out[idx[hit]] = tc[idx[hit] + step]
    return out


def eval_dyn(
    m1: eng.M1Data, df: pd.DataFrame, mask: np.ndarray, direction: int,
    sl_arr: np.ndarray, dyn_exit_t: np.ndarray, max_h: float, max_gap: int,
    reg_mask: np.ndarray, min_n: int = 50,
) -> dict | None:
    idx = np.flatnonzero(mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    if len(idx) < min_n:
        return None
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sl_arr[idx]
    d_arr = np.full(len(idx), direction, np.int8)
    de = dyn_exit_t[idx]
    ms = np.full(len(idx), int(max_h * 3600), np.int64)

    tr = eng.run_dynamic_sim(m1, tc, d_arr, sd, np.zeros(len(idx)), de, ms, 1.0, 1.0, True, False, None, max_gap)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < min_n or st["wr"] < 0.70 or st["avg_r"] <= 0.03 or st["pf"] < 1.28:
        return None
    if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
        return None
    # Require >= 3/4 KEŞİF years positive!
    pos_yrs = sum(1 for v in st["by_yr"].values() if v > 0)
    if pos_yrs < max(3, len(st["by_yr"]) - 1):
        return None

    tr_s = eng.run_dynamic_sim(m1, tc, d_arr, sd, np.zeros(len(idx)), de, ms, 1.5, 1.5, True, False, None, max_gap)
    st_s = eng.eval_trades(tr_s, n_boot=200)
    if st_s["avg_r"] <= 0:
        return None

    # Regime-matched E169 trigger check
    valid_r = np.flatnonzero(reg_mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    reg_r = 0.0
    if len(valid_r) > 50:
        step = max(1, len(valid_r) // 400)
        ri = valid_r[::step]
        trr = eng.run_dynamic_sim(
            m1, df["t_close"].to_numpy(np.int64)[ri], np.full(len(ri), direction, np.int8),
            sl_arr[ri], np.zeros(len(ri)), dyn_exit_t[ri],
            np.full(len(ri), int(max_h * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap,
        )
        reg_r = eng.eval_trades(trr, n_boot=100)["avg_r"]

    st["stress_r"] = st_s["avg_r"]
    st["trig_pay"] = round(st["avg_r"] - reg_r, 4)
    if st["trig_pay"] <= 0.01:
        return None
    return st


def eval_asym_nolock(
    m1: eng.M1Data, df: pd.DataFrame, mask: np.ndarray, direction: int,
    sl_arr: np.ndarray, tp_r: float, max_h: float, max_gap: int,
    reg_mask: np.ndarray, min_n: int = 55,
) -> dict | None:
    """Clean No-Lock Asymmetric Bracket (SL = k*D1_ATR, TP = tp_r*SL) — avoids DAX chop lock-outs!"""
    idx = np.flatnonzero(mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    if len(idx) < min_n:
        return None
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sl_arr[idx]
    d_arr = np.full(len(idx), direction, np.int8)
    tp = sd * tp_r
    z = np.zeros(len(idx))
    ms = np.full(len(idx), int(max_h * 3600), np.int64)

    tr = eng.run_bracket_sim(m1, tc, d_arr, sd, tp, z, z, ms, 1.0, 1.0, True, False, None, max_gap)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < min_n or st["wr"] < 0.70 or st["avg_r"] <= 0.03 or st["pf"] < 1.28:
        return None
    if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
        return None
    pos_yrs = sum(1 for v in st["by_yr"].values() if v > 0)
    if pos_yrs < max(3, len(st["by_yr"]) - 1):
        return None

    tr_s = eng.run_bracket_sim(m1, tc, d_arr, sd, tp, z, z, ms, 1.5, 1.5, True, False, None, max_gap)
    st_s = eng.eval_trades(tr_s, n_boot=200)
    if st_s["avg_r"] <= 0:
        return None

    valid_r = np.flatnonzero(reg_mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    reg_r = 0.0
    if len(valid_r) > 50:
        step = max(1, len(valid_r) // 400)
        ri = valid_r[::step]
        zr = np.zeros(len(ri))
        trr = eng.run_bracket_sim(
            m1, df["t_close"].to_numpy(np.int64)[ri], np.full(len(ri), direction, np.int8),
            sl_arr[ri], sl_arr[ri] * tp_r, zr, zr,
            np.full(len(ri), int(max_h * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap,
        )
        reg_r = eng.eval_trades(trr, n_boot=100)["avg_r"]

    st["stress_r"] = st_s["avg_r"]
    st["trig_pay"] = round(st["avg_r"] - reg_r, 4)
    if st["trig_pay"] <= 0.01:
        return None
    return st


def build_xetra_daily_bars(m1: eng.M1Data, d1_22: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
    """Strictly causal Xetra Cash Session daily bars (09:00 -> 17:30 Berlin), closing at 17:30 Berlin!"""
    dts = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
    bmin = (dts.hour * 60 + dts.minute).to_numpy()
    dates = dts.date
    in_x = (bmin >= 9 * 60) & (bmin < 17 * 60 + 30)
    idx_x = np.flatnonzero(in_x)
    xd = dates[idx_x]
    uniq_d, starts = np.unique(xd, return_index=True)
    ends = np.r_[starts[1:], len(xd)]

    rows = []
    for i in range(len(uniq_d)):
        sl = idx_x[starts[i]:ends[i]]
        if len(sl) < 60:
            continue
        rows.append({
            "t": int(m1.t[sl[0]]),
            "t_close": int(m1.t[sl[-1]] + 60),  # Exact 17:30 Berlin bar close!
            "t_last_m1": int(m1.t[sl[-1]]),
            "o": float(m1.o[sl[0]]),
            "h": float(m1.h[sl].max()),
            "l": float(m1.l[sl].min()),
            "c": float(m1.c[sl[-1]]),
            "v": float(m1.v[sl].sum()),
            "n_m1": int(len(sl)),
        })
    xdf = pd.DataFrame(rows)
    xdf = eng.add_indicators(xdf)
    xdf = eng.attach_d1_context(xdf, d1_22)
    xdf = eng.attach_daily_aux(xdf, aux)
    xdf["x_ret"] = (xdf["c"] - xdf["o"]) / xdf["o"]
    xdf["x_gap"] = (xdf["o"] - xdf["c"].shift(1)) / xdf["d1_atr14"].replace(0.0, np.nan)
    return xdf


def main() -> None:
    print("=== EK-1 KEŞİF-ONLY (< 2022-01-01) MASSIVE DYNAMIC-EXIT & SESSION SCAN ===")
    m1_full = eng.load_dax_duka_m1(2018)
    m1 = slice_kesif_m1(m1_full)
    d1 = eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    aux = eng.load_daily_aux()
    d1_a = eng.attach_daily_aux(d1, aux)

    xetra_d1 = build_xetra_daily_bars(m1, d1, aux)

    tf_list: list[tuple[str, pd.DataFrame, bool, int, float, int]] = [
        # (name, df, is_d1, max_gap, def_mh, min_n_kesif)
        ("M30", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 1800)), d1), aux), False, 300, 48.0, 90),
        ("H1", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 3600)), d1), aux), False, 300, 72.0, 80),
        ("H2", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 7200)), d1), aux), False, 300, 96.0, 70),
        ("H3", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 10800)), d1), aux), False, 300, 120.0, 65),
        ("H4", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 14400)), d1), aux), False, 300, 120.0, 60),
        ("H6", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 21600)), d1), aux), False, 300, 144.0, 55),
        ("H8", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 28800)), d1), aux), False, 300, 168.0, 50),
        ("RB45", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.45)), d1), aux), False, 300, 96.0, 65),
        ("RB60", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.60)), d1), aux), False, 300, 120.0, 60),
        ("RB85", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.85)), d1), aux), False, 300, 144.0, 50),
        ("VB4", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "vol", 4.0)), d1), aux), False, 300, 120.0, 60),
        ("VB6", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "vol", 6.0)), d1), aux), False, 300, 96.0, 65),
        ("XETRA_D1", xetra_d1, True, 300, 168.0, 45),
        ("D1", d1_a, True, 36000, 168.0, 45),
    ]

    hits = []
    tested = 0

    for tf_name, df, is_d1, max_gap, def_mh, min_n in tf_list:
        print(f"Scanning EK-1 {tf_name:8s} (bars={len(df):6d}) ...")
        c = df["c"].to_numpy(float)
        h = df["h"].to_numpy(float)
        l = df["l"].to_numpy(float)
        o = df["o"].to_numpy(float)
        ema10 = df["ema10"].to_numpy(float)
        ema20 = df["ema20"].to_numpy(float)
        ema34 = df["ema34"].to_numpy(float)
        ema50 = df["ema50"].to_numpy(float)
        ema100 = df["ema100"].to_numpy(float)
        ema200 = df["ema200"].to_numpy(float)
        atr = df["atr14"].to_numpy(float)
        d1_atr = atr if tf_name == "D1" else df["d1_atr14"].to_numpy(float)
        ibs = df["ibs"].to_numpy(float)
        ibs_p1 = pd.Series(ibs).shift(1).to_numpy()
        rsi2 = df["rsi2"].to_numpy(float)
        rsi5 = df["rsi5"].to_numpy(float)
        rvol = df["rvol"].to_numpy(float)
        rvol4 = df["rvol4"].to_numpy(float)
        bb_z = df["bb_z"].to_numpy(float)
        bbw_p = df["bbw_p60"].to_numpy(float)
        pos20 = df["pos20"].to_numpy(float)
        wr14 = df["willr14"].to_numpy(float)
        wr14_p1 = pd.Series(wr14).shift(1).to_numpy()
        sk = df["stoch_k"].to_numpy(float)
        sd_s = df["stoch_d"].to_numpy(float)
        sk_p1 = pd.Series(sk).shift(1).to_numpy()
        sd_p1 = pd.Series(sd_s).shift(1).to_numpy()
        chop = df["chop14"].to_numpy(float)
        chop_p1 = pd.Series(chop).shift(1).to_numpy()
        adx = df["adx14"].to_numpy(float)
        pdi = df["pdi14"].to_numpy(float)
        mdi = df["mdi14"].to_numpy(float)
        lw = df["lower_wick"].to_numpy(float)
        r1 = df["r1_atr"].to_numpy(float)
        r2 = df["r2_atr"].to_numpy(float)
        dn_st = df["dn_streak"].to_numpy()
        up_st = df["up_streak"].to_numpy()
        st_dir = df["st_dir"].to_numpy()
        eg = df["elder_green"].to_numpy() == 1
        eg_p1 = pd.Series(eg.astype(int)).shift(1).fillna(1).to_numpy() == 0
        c_p1 = pd.Series(c).shift(1).to_numpy()
        h_p1 = pd.Series(h).shift(1).to_numpy()
        l_p1 = pd.Series(l).shift(1).to_numpy()
        kc_lo = ema20 - 1.5 * df["atr20"].to_numpy(float)
        bh = df["berlin_h"].to_numpy()
        dow = df["dow"].to_numpy()
        xetra_ok = ((bh >= 9) & (bh <= 17)) if tf_name in ("M30", "H1") else np.ones(len(df), bool)

        if tf_name == "D1":
            bull = (c > ema200)
            bull100 = (c > ema100)
            bear = (c < ema200) & (ema20 < ema50)
        else:
            bull = (df["d1_bull200"].to_numpy() == 1) & xetra_ok
            bull100 = (df["d1_c"].to_numpy(float) > df["d1_ema50"].to_numpy(float)) & xetra_ok
            bear = (df["d1_bear"].to_numpy() == 1) & xetra_ok

        # Macro aux
        vix = df["vix"].to_numpy(float)
        eur_r3 = df["eurusd_r3"].to_numpy(float)
        spy_r3 = df["spy_r3"].to_numpy(float)
        spy_m_dax = df["spy_minus_dax_r3"].to_numpy(float)
        ibgl_r5 = df["ibgl_r5"].to_numpy(float)
        tlt_r5 = df["tlt_r5"].to_numpy(float)
        sap_r5 = df["sap_r5"].to_numpy(float)
        n225_r3 = df["n225_r3"].to_numpy(float)
        dix = df["dix"].to_numpy(float)
        hyg_lqd = df["hyg_lqd_r5"].to_numpy(float)
        all_t = xetra_ok

        # Dynamic exits (strictly causal!)
        de_prevh = compute_dyn_exit_times(df, c > h_p1)
        de_ema5 = compute_dyn_exit_times(df, c > df["ema5"].to_numpy(float))
        de_rsi70 = compute_dyn_exit_times(df, rsi2 > 70)
        de_xp_up = compute_xp_exit_times(df, direction=1, max_bars=12)
        de_prevl = compute_dyn_exit_times(df, c < l_p1)
        de_ema5_dn = compute_dyn_exit_times(df, c < df["ema5"].to_numpy(float))
        de_xp_dn = compute_xp_exit_times(df, direction=-1, max_bars=12)

        # Build high-volume, clean institutional signal set
        sigs: dict[str, tuple[np.ndarray, int, np.ndarray]] = {
            # K1: BB Lower-Band Rejection & Oversold (generalized DX02!)
            "K1_BBZ_REJ_12": (bull & (bb_z < -1.2) & (ibs > 0.45), 1, bull),
            "K1_BBZ_REJ_15": (bull & (bb_z < -1.5) & (ibs > 0.45), 1, bull),
            "K1_BBZ_RAW_15": (bull & (bb_z < -1.5), 1, bull),
            "K1_KC_PIERCE": (bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.50), 1, bull),
            # K2: Equity Short-Term Mean-Reversion (IBS / RSI2 / RSI5 / WillR / Stoch / Streak)
            "K2_IBS_20": (bull & (ibs < 0.20), 1, bull),
            "K2_IBS_25_ALL": (all_t & (ibs < 0.20) & (rsi2 < 20), 1, all_t),
            "K2_RSI2_15": (bull & (rsi2 < 15), 1, bull),
            "K2_RSI2_10_ALL": (all_t & (rsi2 < 10), 1, all_t),
            "K2_RSI5_30_2DN": (bull & (rsi5 < 32) & (dn_st >= 2), 1, bull),
            "K2_DN3_BULL": (bull & (dn_st >= 3), 1, bull),
            "K2_WILLR_EXIT": (bull & (wr14_p1 < -80) & (wr14 > -75), 1, bull),
            "K2_STOCH_CROSS": (bull & (sk < 40) & (sk > sd_s) & (sk_p1 <= sd_p1), 1, bull),
            "K2_POS20_LOW": (bull & (pos20 < 0.15) & (ibs < 0.35), 1, bull),
            # K3: Volume-Climax Exhaustion Dip (VERİ KURALI relative volume!)
            "K3_VOL_FLUSH": (bull & (rvol >= 1.35) & (c < o) & (ibs < 0.30), 1, bull),
            "K3_VOL_WICK": (bull & (rvol >= 1.35) & (lw >= 0.40) & (ibs >= 0.55), 1, bull),
            "K3_VOL_RSI2": (bull & (rvol >= 1.25) & (rsi2 < 20), 1, bull),
            # K4: Trend Dynamic Support Pullback
            "K4_EMA20_DIP": (bull & (c < ema20) & (c > ema50) & (ibs < 0.30), 1, bull),
            "K4_EMA20_REJ": (bull & (l <= ema20) & (c > ema20) & (ibs > 0.60) & (c > ema50), 1, bull),
            "K4_ST_DIP": (bull & (st_dir == 1) & (ibs < 0.25), 1, bull),
            "K4_ST_TURN": (bull & (st_dir == 1) & (ibs_p1 < 0.35) & (ibs > 0.60), 1, bull),
            # P: Clean Compression / Structural Triggers (for No-Lock Asymmetric TP!)
            "P1_CHOP_BRK": (bull & (chop_p1 >= 55) & (chop < 54) & (c > ema20) & (r2 > 0.20), 1, bull),
            "P2_ELDER_GRN": (bull & eg & eg_p1 & (c > ema20), 1, bull),
            "P3_HL3_LADDER": (bull & (df["hl3"].to_numpy() == 1) & (c > c_p1) & (ibs > 0.55) & (c > ema20), 1, bull),
            "P4_ADX_PULL": (bull & (adx >= 22) & (pdi > mdi) & (ibs < 0.30), 1, bull),
            "P5_SQZ_VDRY": (bull & (df["atr_ratio"].to_numpy(float) <= 0.85) & (rvol4 <= 0.95) & (c > ema20), 1, bull),
            # O: Cross-Asset Institutional Pullbacks
            "O1_WEAKEUR_DIP": (bull & (eur_r3 < -0.002) & (ibs < 0.30), 1, bull),
            "O2_USLAG_DIP": (bull & (spy_m_dax > 0.004) & (ibs < 0.35), 1, bull),
            "O3_BONDUP_DIP": (bull & ((ibgl_r5 > 0.004) | (tlt_r5 > 0.006)) & (ibs < 0.30), 1, bull),
            "O4_VIX_FEAR_MR": (all_t & (vix >= 18.4) & (rsi2 < 15) & (ibs < 0.30), 1, all_t & (vix >= 18.4)),
            "O5_SAP_LEAD_DIP": (bull & (sap_r5 > 0.01) & (ibs < 0.30), 1, bull),
            "O6_DIX_DIP": (bull & (dix >= 0.45) & (ibs < 0.30), 1, bull),
            "O7_CREDIT_DIP": (bull & (hyg_lqd > 0.002) & (ibs < 0.30), 1, bull),
            # Q: Bear Regime SHORT Dynamic Exits
            "Q1_BEAR_RSI2_85": (bear & (rsi2 > 85) & (ibs > 0.75), -1, bear),
            "Q2_BEAR_IBS_80": (bear & (ibs > 0.80) & (rsi2 > 75), -1, bear),
            "Q3_BEAR_BBZ_HI": (bear & (bb_z > 1.3) & (ibs < 0.55), -1, bear),
            "Q4_BEAR_UP3": (bear & (up_st >= 3), -1, bear),
        }

        # Add Xetra-specific & Calendar-specific signals on XETRA_D1 and D1
        if is_d1:
            dts_b = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
            dom = dts_b.dt.day.to_numpy()
            sigs["N1_TTUE_RAW"] = ((dow == 0) & (c < c_p1), 1, all_t)
            sigs["N1_TTUE_EMA34"] = ((dow == 0) & (c < c_p1) & (c < ema34), 1, all_t)
            sigs["N1_TTUE_BULL"] = ((dow == 0) & (c < c_p1) & bull, 1, bull)
            sigs["N2_TOM_ALL"] = ((dom >= 28) | (dom <= 2), 1, all_t)
            sigs["N2_TOM_BULL"] = (bull & ((dom >= 28) | (dom <= 2)), 1, bull)
            if tf_name == "XETRA_D1":
                xr = df["x_ret"].to_numpy(float)
                sigs["L1_XCLOSE_RED_BULL"] = (bull & (xr < -0.004) & (ibs < 0.30), 1, bull)
                sigs["L1_XCLOSE_IBS20"] = (bull & (ibs < 0.25), 1, bull)
                sigs["L1_XCLOSE_RSI2"] = ((rsi2 < 15) & (ibs < 0.30), 1, all_t)

        # Evaluate dynamic exits (NO lock!) + clean asymmetric no-lock brackets
        for sname, (smask, direction, reg_m) in sigs.items():
            if direction == 1:
                dyn_list = [
                    ("DYN_PREVH_SL18", de_prevh, 1.8),
                    ("DYN_PREVH_SL24", de_prevh, 2.4),
                    ("DYN_EMA5_SL20", de_ema5, 2.0),
                    ("DYN_XP_SL20", de_xp_up, 2.0),
                    ("DYN_RSI70_SL20", de_rsi70, 2.0),
                ]
            else:
                dyn_list = [
                    ("DYN_PREVL_SL18", de_prevl, 1.8),
                    ("DYN_EMA5DN_SL20", de_ema5_dn, 2.0),
                    ("DYN_XPDN_SL20", de_xp_dn, 2.0),
                ]

            for ename, de_t, sl_m in dyn_list:
                tested += 1
                st = eval_dyn(m1, df, smask, direction, d1_atr * sl_m, de_t, max(def_mh, 144.0), max_gap, reg_m, min_n)
                if st:
                    hits.append({"tf": tf_name, "sig": sname, "exit": ename, "dir": direction, "max_gap": max_gap, **st})

            # Also test Clean Asymmetric No-Lock Bracket (TP = 0.55R or 0.70R, SL = 1.5..2.0*D1_ATR)
            for ename, sl_m, tp_r in [
                ("NOLOCK_SL15_TP60", 1.5, 0.60),
                ("NOLOCK_SL20_TP55", 2.0, 0.55),
                ("NOLOCK_SL15_TP75", 1.5, 0.75),
            ]:
                tested += 1
                st = eval_asym_nolock(m1, df, smask, direction, d1_atr * sl_m, tp_r, def_mh, max_gap, reg_m, min_n)
                if st:
                    hits.append({"tf": tf_name, "sig": sname, "exit": ename, "dir": direction, "max_gap": max_gap, **st})

    hits.sort(key=lambda x: (-x["sharpe"], -x["avg_r"]))
    print(f"\n=== EK-1 KEŞİF SCAN COMPLETE: tested={tested:,}, strong hits={len(hits)} ===")
    # Show diverse top hits (at most 1 per (tf, sig))
    seen_ts = set()
    shown = 0
    for r in hits:
        k = (r["tf"], r["sig"])
        if k in seen_ts:
            continue
        seen_ts.add(k)
        shown += 1
        print(
            f"  {shown:2d}. {r['tf']:8s} {r['sig']:18s} {r['exit']:16s} dir={r['dir']:+d} n={r['n']:3d} "
            f"WR={100*r['wr']:5.1f}% avgR={r['avg_r']:+.4f} sumR={r['sum_r']:+6.1f} PF={r['pf']:4.2f} "
            f"P={r['p_ev']:.3f} Sh={r['sharpe']:4.2f} H1/H2={r['h1_r']:+.3f}/{r['h2_r']:+.3f} "
            f"str={r['stress_r']:+.3f} trig={r['trig_pay']:+.3f} yrs={r['by_yr']}"
        )
        if shown >= 45:
            break
    (OUT / "kesif_ek1_hits.json").write_text(json.dumps({"tested": tested, "hits": hits}, indent=2))


if __name__ == "__main__":
    main()

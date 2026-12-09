"""KEŞİF ONLY (< 2022-01-01): Families B (MR), C (Vol Compression), D (Pullback/Ladder), E (Event-Clock RB/VB), G (Macro Triad), H (Calendar), J (Bear Short)."""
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


def eval_bracket(
    m1: eng.M1Data, df: pd.DataFrame, mask: np.ndarray, direction: int,
    sl_arr: np.ndarray, tp_r: float, lt_r: float, ls_r: float, max_h: float,
    max_gap_s: int, reg_mask: np.ndarray,
) -> dict | None:
    idx = np.flatnonzero(mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    if len(idx) < 28:
        return None
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sl_arr[idx]
    d_arr = np.full(len(idx), direction, np.int8)
    tp = sd * tp_r if tp_r > 0 else np.zeros(len(idx))
    lt = sd * lt_r if lt_r > 0 else np.zeros(len(idx))
    ls = sd * ls_r if lt_r > 0 else np.zeros(len(idx))
    ms = np.full(len(idx), int(max_h * 3600), np.int64)

    tr = eng.run_bracket_sim(m1, tc, d_arr, sd, tp, lt, ls, ms, 1.0, 1.0, True, False, None, max_gap_s)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < 25 or st["wr"] < 0.70 or st["avg_r"] <= 0.03 or st["pf"] < 1.25:
        return None
    if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.88 or st["ex5_r"] <= 0:
        return None

    tr_s = eng.run_bracket_sim(m1, tc, d_arr, sd, tp, lt, ls, ms, 1.5, 1.5, True, False, None, max_gap_s)
    st_s = eng.eval_trades(tr_s, n_boot=200)
    if st_s["avg_r"] <= 0:
        return None

    # Regime-matched placebo (E169)
    valid_r = np.flatnonzero(reg_mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    reg_r = 0.0
    if len(valid_r) > 50:
        step = max(1, len(valid_r) // 350)
        ri = valid_r[::step]
        trr = eng.run_bracket_sim(
            m1, df["t_close"].to_numpy(np.int64)[ri], np.full(len(ri), direction, np.int8),
            sl_arr[ri], sl_arr[ri] * tp_r, sl_arr[ri] * lt_r, sl_arr[ri] * ls_r,
            np.full(len(ri), int(max_h * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap_s,
        )
        reg_r = eng.eval_trades(trr, n_boot=100)["avg_r"]

    valid_u = np.flatnonzero(np.isfinite(sl_arr) & (sl_arr > 5.0))
    all_r = 0.0
    if len(valid_u) > 50:
        step = max(1, len(valid_u) // 350)
        ui = valid_u[::step]
        tru = eng.run_bracket_sim(
            m1, df["t_close"].to_numpy(np.int64)[ui], np.full(len(ui), direction, np.int8),
            sl_arr[ui], sl_arr[ui] * tp_r, sl_arr[ui] * lt_r, sl_arr[ui] * ls_r,
            np.full(len(ui), int(max_h * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap_s,
        )
        all_r = eng.eval_trades(tru, n_boot=100)["avg_r"]

    st["stress_r"] = st_s["avg_r"]
    st["reg_pay"] = round(reg_r - all_r, 4)
    st["trig_pay"] = round(st["avg_r"] - reg_r, 4)
    return st


def eval_dyn(
    m1: eng.M1Data, df: pd.DataFrame, mask: np.ndarray, direction: int,
    sl_arr: np.ndarray, dyn_exit_t: np.ndarray, max_h: float, max_gap_s: int,
    reg_mask: np.ndarray,
) -> dict | None:
    idx = np.flatnonzero(mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    if len(idx) < 28:
        return None
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sl_arr[idx]
    d_arr = np.full(len(idx), direction, np.int8)
    de = dyn_exit_t[idx]
    ms = np.full(len(idx), int(max_h * 3600), np.int64)

    tr = eng.run_dynamic_sim(m1, tc, d_arr, sd, np.zeros(len(idx)), de, ms, 1.0, 1.0, True, False, None, max_gap_s)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < 25 or st["wr"] < 0.70 or st["avg_r"] <= 0.03 or st["pf"] < 1.25:
        return None
    if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.88 or st["ex5_r"] <= 0:
        return None
    tr_s = eng.run_dynamic_sim(m1, tc, d_arr, sd, np.zeros(len(idx)), de, ms, 1.5, 1.5, True, False, None, max_gap_s)
    st_s = eng.eval_trades(tr_s, n_boot=200)
    if st_s["avg_r"] <= 0:
        return None

    valid_r = np.flatnonzero(reg_mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    reg_r = 0.0
    if len(valid_r) > 50:
        step = max(1, len(valid_r) // 350)
        ri = valid_r[::step]
        trr = eng.run_dynamic_sim(
            m1, df["t_close"].to_numpy(np.int64)[ri], np.full(len(ri), direction, np.int8),
            sl_arr[ri], np.zeros(len(ri)), dyn_exit_t[ri],
            np.full(len(ri), int(max_h * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap_s,
        )
        reg_r = eng.eval_trades(trr, n_boot=100)["avg_r"]
    st["stress_r"] = st_s["avg_r"]
    st["reg_pay"] = 0.0
    st["trig_pay"] = round(st["avg_r"] - reg_r, 4)
    return st


def build_signals_for_tf(df: pd.DataFrame, is_d1: bool = False) -> dict[str, tuple[np.ndarray, int, np.ndarray]]:
    """Return {name: (mask, direction, regime_mask)} for Families B, C, D, E, G, H, J."""
    c = df["c"].to_numpy(float)
    o = df["o"].to_numpy(float)
    h = df["h"].to_numpy(float)
    l = df["l"].to_numpy(float)
    ema10 = df["ema10"].to_numpy(float)
    ema20 = df["ema20"].to_numpy(float)
    ema34 = df["ema34"].to_numpy(float)
    ema50 = df["ema50"].to_numpy(float)
    ema200 = df["ema200"].to_numpy(float)
    atr = df["atr14"].to_numpy(float)
    rng = df["rng"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    ibs_p1 = pd.Series(ibs).shift(1).to_numpy()
    rsi2 = df["rsi2"].to_numpy(float)
    rsi5 = df["rsi5"].to_numpy(float)
    rsi14 = df["rsi14"].to_numpy(float)
    rvol = df["rvol"].to_numpy(float)
    rvol4 = df["rvol4"].to_numpy(float)
    r1 = df["r1_atr"].to_numpy(float)
    r2 = df["r2_atr"].to_numpy(float)
    r3 = df["r3_atr"].to_numpy(float)
    r6 = df["r6_atr"].to_numpy(float)
    chop = df["chop14"].to_numpy(float)
    chop_p1 = pd.Series(chop).shift(1).to_numpy()
    adx = df["adx14"].to_numpy(float)
    pdi = df["pdi14"].to_numpy(float)
    mdi = df["mdi14"].to_numpy(float)
    er14 = df["er14"].to_numpy(float)
    sk = df["stoch_k"].to_numpy(float)
    sd = df["stoch_d"].to_numpy(float)
    sk_p1 = pd.Series(sk).shift(1).to_numpy()
    sd_p1 = pd.Series(sd).shift(1).to_numpy()
    wr14 = df["willr14"].to_numpy(float)
    wr14_p1 = pd.Series(wr14).shift(1).to_numpy()
    bb_z = df["bb_z"].to_numpy(float)
    bbw_p = df["bbw_p60"].to_numpy(float)
    ttm_sqz = df["ttm_sqz"].to_numpy() == 1
    ttm_mom = df["ttm_mom"].to_numpy(float)
    ttm_up = df["ttm_mom_up"].to_numpy() == 1
    atr_rat = df["atr_ratio"].to_numpy(float)
    atr_p60 = df["atr_p60"].to_numpy(float)
    nr7 = df["nr7"].to_numpy() == 1
    nr4_id = (df["nr4"].to_numpy() == 1) & (df["inside_bar"].to_numpy() == 1)
    shrink3 = df["shrink3"].to_numpy() == 1
    hl3 = df["hl3"].to_numpy() == 1
    lh3 = df["lh3"].to_numpy() == 1
    st_dir = df["st_dir"].to_numpy()
    eg = df["elder_green"].to_numpy() == 1
    eg_p1 = pd.Series(eg.astype(int)).shift(1).fillna(1).to_numpy() == 0
    pwh = df["pwh"].to_numpy(float)
    pwh_p1 = pd.Series(pwh).shift(1).to_numpy()
    c_p1 = pd.Series(c).shift(1).to_numpy()
    h_p1 = pd.Series(h).shift(1).to_numpy()
    hh20 = df["hh20_prev"].to_numpy(float)
    dn_st = df["dn_streak"].to_numpy()
    up_st_p1 = pd.Series(df["up_streak"]).shift(1).fillna(0).to_numpy()
    is_red = df["is_red"].to_numpy() == 1
    is_grn = df["is_green"].to_numpy() == 1
    n_m1 = df["n_m1"].to_numpy(float)
    n_m1_med = pd.Series(n_m1).rolling(40, min_periods=10).median().shift(1).to_numpy()

    if is_d1:
        bull = (c > ema200)
        bull50 = (c > ema50)
        bear = (c < ema200) & (ema20 < ema50)
    else:
        bull = (df["d1_bull200"].to_numpy() == 1)
        bull50 = (df["d1_bull50"].to_numpy() == 1)
        bear = (df["d1_bear"].to_numpy() == 1)

    # Aux macro features (strictly backward lagged at 22:00 UTC!)
    vix = df["vix"].to_numpy(float)
    vix_rat = df["vix_ratio"].to_numpy(float) if "vix_ratio" in df else np.full(len(df), np.nan)
    vix_c5 = df["vix_chg5"].to_numpy(float) if "vix_chg5" in df else np.full(len(df), np.nan)
    eur_r3 = df["eurusd_r3"].to_numpy(float) if "eurusd_r3" in df else np.full(len(df), np.nan)
    eur_r5 = df["eurusd_r5"].to_numpy(float) if "eurusd_r5" in df else np.full(len(df), np.nan)
    dxy_r3 = df["dxy_r3"].to_numpy(float) if "dxy_r3" in df else np.full(len(df), np.nan)
    tlt_r5 = df["tlt_r5"].to_numpy(float) if "tlt_r5" in df else np.full(len(df), np.nan)
    ibgl_r5 = df["ibgl_r5"].to_numpy(float) if "ibgl_r5" in df else np.full(len(df), np.nan)
    spy_r5 = df["spy_r5"].to_numpy(float) if "spy_r5" in df else np.full(len(df), np.nan)
    spy_r3 = df["spy_r3"].to_numpy(float) if "spy_r3" in df else np.full(len(df), np.nan)
    sap_r5 = df["sap_r5"].to_numpy(float) if "sap_r5" in df else np.full(len(df), np.nan)
    n225_r3 = df["n225_r3"].to_numpy(float) if "n225_r3" in df else np.full(len(df), np.nan)
    hyg_lqd = df["hyg_lqd_r5"].to_numpy(float) if "hyg_lqd_r5" in df else np.full(len(df), np.nan)
    cl_r5 = df["cl_r5"].to_numpy(float) if "cl_r5" in df else np.full(len(df), np.nan)
    btc_r5 = df["btc_r5"].to_numpy(float) if "btc_r5" in df else np.full(len(df), np.nan)
    dix = df["dix"].to_numpy(float) if "dix" in df else np.full(len(df), np.nan)

    all_true = np.ones(len(df), dtype=bool)
    sigs: dict[str, tuple[np.ndarray, int, np.ndarray]] = {}

    # === FAMILY B: EQUITY MEAN-REVERSION HIGH-WR ===
    sigs["B1_IBS_LOW_BULL"] = (bull & (ibs < 0.20), 1, bull)
    sigs["B2_RSI2_LOW_BULL"] = (bull & (rsi2 < 15), 1, bull)
    sigs["B3_RSI2_ALL"] = ((rsi2 < 10) & (ibs < 0.25), 1, all_true)
    sigs["B4_RSI5_3DN_BULL"] = (bull & (rsi5 < 32) & (dn_st >= 2), 1, bull)
    sigs["B5_STOCH_REV_BULL"] = (bull & (sk < 40) & (sk > sd) & (sk_p1 <= sd_p1), 1, bull)
    sigs["B6_WILLR_EXIT_BULL"] = (bull & (wr14_p1 < -80) & (wr14 > -75), 1, bull)
    sigs["B7_BBZ_REV_BULL"] = (bull & (bb_z < -1.5) & (ibs > 0.50), 1, bull)
    sigs["B8_DN3_VOL_BULL"] = (bull & (dn_st >= 3) & (rvol >= 1.0), 1, bull)
    sigs["B9_RSI2_VIX_STRESS"] = ((vix >= 18.4) & (rsi2 < 15) & (ibs < 0.30), 1, vix >= 18.4)
    sigs["B10_IBS_TURN_BULL"] = (bull & (ibs_p1 < 0.25) & (ibs > 0.65) & (c > ema50), 1, bull)

    # === FAMILY C: VOLATILITY COMPRESSION -> EXPANSION (UNGER) ===
    sigs["C1_DON20_BULL"] = (bull & (c > hh20) & (ibs > 0.60), 1, bull)
    sigs["C2_NR7_BULL"] = (bull & bull50 & nr7 & (c > ema20), 1, bull)
    sigs["C3_NR4ID_BULL"] = (bull & nr4_id & (c > ema20), 1, bull)
    sigs["C4_SHRINK3_BULL"] = (bull & shrink3 & (c > ema20) & (ibs > 0.50), 1, bull)
    sigs["C5_CHOP_BRK_BULL"] = (bull & (chop_p1 >= 56) & (chop < 54) & (c > ema20) & (r2 > 0.25), 1, bull)
    sigs["C6_TTM_SQZ_BULL"] = (bull & ttm_sqz & (ttm_mom > 0.15) & ttm_up & (c > ema50), 1, bull)
    sigs["C7_ATRP20_BULL"] = (bull & (atr_p60 <= 0.25) & (c > ema20) & (r1 > 0.25), 1, bull)
    sigs["C8_SQZ_VDRY_BULL"] = (bull & (atr_rat <= 0.85) & (rvol4 <= 0.95) & (c > ema20) & (ibs > 0.55), 1, bull)
    sigs["C9_BBW_SQZ_BULL"] = (bull & (bbw_p <= 0.25) & (c > ema20) & (r1 > 0.30), 1, bull)

    # === FAMILY D: STRUCTURAL PULLBACK & LADDER ===
    sigs["D1_STPULL_BULL"] = (bull & (st_dir == 1) & (ibs_p1 < 0.35) & (ibs > 0.65) & (c > ema20), 1, bull)
    sigs["D2_HL3_LADDER"] = (bull & hl3 & (c > c_p1) & (ibs > 0.60) & (c > ema20), 1, bull)
    sigs["D3_FLAG1_BULL"] = (bull & (up_st_p1 >= 2) & is_red & (rng <= 0.90 * atr) & (c > ema20), 1, bull)
    sigs["D4_ADX_HGR_BULL"] = (bull & (adx >= 25) & (pdi > mdi) & (ibs_p1 < 0.35) & (ibs > 0.65), 1, bull)
    sigs["D5_ELDER_GRN_BULL"] = (bull & eg & eg_p1 & (c > ema20), 1, bull)
    sigs["D6_PWH_BRK_BULL"] = (bull & (c > pwh) & (c_p1 <= pwh_p1) & (ibs > 0.55), 1, bull)
    sigs["D7_EMA10_BOUNCE"] = (bull & (ema10 > ema20) & (ema20 > ema50) & (l <= ema10) & (c > ema10) & (ibs > 0.60), 1, bull)
    sigs["D8_ER_MOM_BULL"] = (bull & (er14 >= 0.35) & (c > ema20) & (r2 > 0.35) & (ibs > 0.65), 1, bull)

    # === FAMILY E: EVENT-CLOCK SPEED (valid especially on RB/VB!) ===
    sigs["E1_SPEED_UP"] = (bull & (n_m1 <= 0.50 * n_m1_med) & is_grn & (ibs > 0.65) & (c > ema20), 1, bull)
    sigs["E2_RB_2R1G"] = (bull & (pd.Series(is_red).shift(1).fillna(0).to_numpy() == 1) & (pd.Series(is_red).shift(2).fillna(0).to_numpy() == 1) & is_grn & (c > ema50), 1, bull)

    # === FAMILY G: MACRO TRIAD & CROSS-ASSET (DAX-EURUSD-BUND-VIX-SAP-N225-CL-DIX) ===
    sigs["G1_WEAK_EUR_STR"] = (bull & (eur_r3 < -0.002) & (r2 > 0.25) & (c > ema20), 1, bull)
    sigs["G2_STRONG_DXY_STR"] = (bull & (dxy_r3 > 0.002) & (r2 > 0.25) & (rvol >= 1.0) & (c > ema50), 1, bull)
    sigs["G3_BOND_UP_DAX"] = (bull & ((ibgl_r5 > 0.005) | (tlt_r5 > 0.008)) & (ibs < 0.35), 1, bull)
    sigs["G4_VIX_COOL_BULL"] = (bull & (vix_c5 < -0.08) & (c > ema20) & (ibs > 0.55), 1, bull)
    sigs["G5_VIX_INV_MR"] = ((vix_rat >= 0.98) & (ibs < 0.30) & (rsi5 < 35), 1, vix_rat >= 0.98)
    sigs["G6_SAP_LEAD_PULL"] = (bull & (sap_r5 > 0.015) & (ibs < 0.35) & (c > ema50), 1, bull)
    sigs["G7_N225_SPY_SYNC"] = (bull & (n225_r3 > 0.005) & (spy_r3 > 0.005) & (ibs < 0.35), 1, bull)
    sigs["G8_OIL_DROP_DAX"] = (bull & (cl_r5 < -0.03) & (c > ema20) & (ibs > 0.55), 1, bull)
    sigs["G9_CREDIT_RISK_ON"] = (bull & (hyg_lqd > 0.003) & (ibs < 0.30), 1, bull)
    sigs["G10_DIX_ACCUM"] = (bull & (dix >= 0.45) & (ibs < 0.35), 1, bull)
    sigs["G11_BTC_LIQ_DAX"] = (bull & (btc_r5 > 0.06) & (c > ema20) & (r2 > 0.20), 1, bull)

    # === FAMILY H: CALENDAR FLOWS (D1-specific + Intraday) ===
    dts_b = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    dow = dts_b.dt.weekday.to_numpy()
    dom = dts_b.dt.day.to_numpy()
    mon = dts_b.dt.month.to_numpy()
    if is_d1:
        # H1: André Stagge DAX Turnaround Tuesday (Mon close down -> enter Mon close / Tue open)
        sigs["H1_TTUE_RAW"] = ((dow == 0) & (c < c_p1), 1, all_true)
        sigs["H1_TTUE_EMA34"] = ((dow == 0) & (c < c_p1) & (c < ema34), 1, all_true)
        sigs["H1_TTUE_BULL"] = ((dow == 0) & (c < c_p1) & bull, 1, bull)
        sigs["H1_TTUE_IBS"] = ((dow == 0) & (ibs < 0.30), 1, all_true)
        # H2: Turn of Month (last 2 days or first 2 days of month)
        sigs["H2_TOM_ALL"] = (((dom >= 28) | (dom <= 2)) & (dow < 4), 1, all_true)
        sigs["H2_TOM_BULL"] = (bull & ((dom >= 28) | (dom <= 2)), 1, bull)
        # H3: Q4 / Spring Seasonal (Oct-Dec, Mar-Apr) + Bull
        sigs["H3_SEAS_Q4APR"] = (bull & np.isin(mon, [10, 11, 12, 3, 4]) & (dow == 0), 1, bull)

    # === FAMILY J: BEAR REGIME SHORT ===
    sigs["J1_BEAR_RSI2_FADE"] = (bear & (rsi2 > 85) & (ibs > 0.80), -1, bear)
    sigs["J2_BEAR_CHOP_DN"] = (bear & (chop_p1 >= 56) & (chop < 54) & (c < ema20) & (r2 < -0.25), -1, bear)
    sigs["J3_BEAR_LH3_DN"] = (bear & lh3 & (c < c_p1) & (ibs < 0.35) & (c < ema20), -1, bear)
    sigs["J4_BEAR_ST_PULL"] = (bear & (st_dir == -1) & (ibs_p1 > 0.65) & (ibs < 0.35) & (c < ema20), -1, bear)

    return sigs


def main() -> None:
    print("=== LOADING KEŞİF-ONLY (< 2022-01-01) DAX 1M DATA ===")
    m1_full = eng.load_dax_duka_m1(2018)
    m1 = slice_kesif_m1(m1_full)
    d1 = eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    aux = eng.load_daily_aux()
    d1_aux = eng.attach_daily_aux(d1, aux)

    # Build ALL Timeframes + Event-Clock Bars causally inside KEŞİF!
    tf_frames: list[tuple[str, pd.DataFrame, bool, int, float]] = [
        ("H2", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 7200)), d1), aux), False, 300, 72.0),
        ("H3", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 10800)), d1), aux), False, 300, 96.0),
        ("H4", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 14400)), d1), aux), False, 300, 96.0),
        ("H6", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 21600)), d1), aux), False, 300, 120.0),
        ("H8", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 28800)), d1), aux), False, 300, 120.0),
        ("D1", d1_aux, True, 36000, 168.0),
        ("RB60", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.60)), d1), aux), False, 300, 96.0),
        ("RB85", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.85)), d1), aux), False, 300, 120.0),
        ("VB3", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "vol", 3.0)), d1), aux), False, 300, 120.0),
        ("VB4", eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "vol", 4.0)), d1), aux), False, 300, 96.0),
    ]

    hits = []
    tested = 0

    for tf_name, df, is_d1, max_gap, def_mh in tf_frames:
        print(f"Scanning {tf_name:5s} (bars={len(df):6d}) ...")
        sigs = build_signals_for_tf(df, is_d1=is_d1)
        d1_atr = df["atr14"].to_numpy(float) if is_d1 else df["d1_atr14"].to_numpy(float)
        c = df["c"].to_numpy(float)
        h_p1 = pd.Series(df["h"]).shift(1).to_numpy(float)
        l_p1 = pd.Series(df["l"]).shift(1).to_numpy(float)

        # Dynamic exits
        dyn_prev_h = compute_dyn_exit_times(df, c > h_p1)
        dyn_ema5 = compute_dyn_exit_times(df, c > df["ema5"].to_numpy(float))
        dyn_rsi70 = compute_dyn_exit_times(df, df["rsi2"].to_numpy(float) > 70)
        dyn_prev_l = compute_dyn_exit_times(df, c < l_p1)

        # Bracket exit templates (D1-ATR scaled + profit lock)
        if is_d1:
            b_cfgs = [
                ("SL15_TP90_L35", 1.50, 0.90, 0.35, 0.30, 168.0),
                ("SL18_TP90_L35", 1.80, 0.90, 0.35, 0.30, 240.0),
                ("SL22_TP90_L35", 2.20, 0.90, 0.35, 0.30, 336.0),
            ]
        else:
            b_cfgs = [
                ("SL10_TP90_L35", 1.00, 0.90, 0.35, 0.30, def_mh),
                ("SL13_TP90_L35", 1.30, 0.90, 0.35, 0.30, def_mh),
                ("SL16_TP90_L35", 1.60, 0.90, 0.35, 0.30, def_mh * 1.25),
            ]

        for sname, (smask, direction, reg_m) in sigs.items():
            # Skip event-bar speed signals on non-event TFs
            if sname.startswith("E1_") and tf_name not in ("RB60", "RB85", "VB3", "VB4"):
                continue
            for cname, sl_m, tp_r, lt_r, ls_r, mh in b_cfgs:
                tested += 1
                st = eval_bracket(m1, df, smask, direction, d1_atr * sl_m, tp_r, lt_r, ls_r, mh, max_gap, reg_m)
                if st:
                    hits.append({"tf": tf_name, "sig": sname, "exit": cname, "dir": direction, "max_gap": max_gap, **st})

            # Dynamic exits for MR / Calendar / Macro-pullback / Bear-MR
            if direction == 1 and (sname.startswith(("B", "H", "G3", "G5", "G6", "G7", "G9", "G10")) or is_d1):
                for dname, de_t, sl_m, mh in [
                    ("DYN_PREVH_SL18", dyn_prev_h, 1.8, max(def_mh, 168.0)),
                    ("DYN_EMA5_SL18", dyn_ema5, 1.8, max(def_mh, 168.0)),
                    ("DYN_RSI70_SL20", dyn_rsi70, 2.0, max(def_mh, 168.0)),
                ]:
                    tested += 1
                    st = eval_dyn(m1, df, smask, 1, d1_atr * sl_m, de_t, mh, max_gap, reg_m)
                    if st:
                        hits.append({"tf": tf_name, "sig": sname, "exit": dname, "dir": 1, "max_gap": max_gap, **st})
            elif direction == -1 and "RSI2" in sname:
                tested += 1
                st = eval_dyn(m1, df, smask, -1, d1_atr * 1.8, dyn_prev_l, max(def_mh, 168.0), max_gap, reg_m)
                if st:
                    hits.append({"tf": tf_name, "sig": sname, "exit": "DYN_PREVL_SL18", "dir": -1, "max_gap": max_gap, **st})

    hits.sort(key=lambda x: (-x["sharpe"], -x["avg_r"]))
    print(f"\n=== KEŞİF MULTI-TF/EVENT/MACRO/CALENDAR SCAN COMPLETE: tested={tested}, strong hits={len(hits)} ===")
    # Group top hits by family+TF to see diverse winners
    for r in hits[:45]:
        print(
            f"  {r['tf']:4s} {r['sig']:18s} {r['exit']:15s} dir={r['dir']:+d} n={r['n']:3d} WR={100*r['wr']:5.1f}% "
            f"avgR={r['avg_r']:+.4f} sumR={r['sum_r']:+6.1f} PF={r['pf']:.2f} P={r['p_ev']:.3f} "
            f"Sh={r['sharpe']:.2f} H1/H2={r['h1_r']:+.3f}/{r['h2_r']:+.3f} str={r['stress_r']:+.3f} "
            f"trig={r['trig_pay']:+.3f} reg={r['reg_pay']:+.3f} yrs={r['by_yr']}"
        )
    (OUT / "kesif_multitf_hits.json").write_text(json.dumps({"tested": tested, "hits": hits}, indent=2))


if __name__ == "__main__":
    main()

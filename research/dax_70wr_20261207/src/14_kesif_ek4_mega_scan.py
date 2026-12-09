"""EK-4 KEŞİF ONLY (STRICTLY < 2022-01-01):
6 New Institutional Families (AA-AF) x 13 Broker-Invariant Clocks (H3X, H4X, H6X, H8, H12X, XETRA_D1, D1,
RB25, RB45, RB50, RB60, RB75, RB85) x 11 Exit Architectures (PREVH, HIGH2, XP, EMA5, MID20, RSI70, LRSI80,
WR30, TWOSTAGE, TWOSTAGE_W, ASYM_055, ASYM_065).
Pre-screened strictly inside KEŞİF (< 2022-01-01) across Dukascopy + Pepperstone GER40 + EUSTX50 + Clean FRA40,
and filtered for KEŞİF orthogonality (|rho| <= 0.26) against locked DX-01, DX-02, DX-03."""
from __future__ import annotations

import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng
import features_ek4 as fe4

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()
t9_mod = SourceFileLoader("t9_mod", str(Path(__file__).resolve().parent / "09_ek2_oneshot_blind_test.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def slice_kesif(m1: eng.M1Data) -> eng.M1Data:
    m = (m1.t >= eng.T_KESIF_START) & (m1.t < eng.T_TEST_START)
    return eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[m]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))


def run_twostage_custom(
    m1: eng.M1Data, tc: np.ndarray, d_arr: np.ndarray, sd: np.ndarray, opt_px: np.ndarray,
    mh: float, tp_m: float, t1_m: float, l1_m: float, pfrac: float, t2_m: float, l2_m: float,
    sp_m: float = 1.0, sw_m: float = 1.0, opt: int = 0, max_gap: int = 300,
) -> pd.DataFrame:
    n_s = len(tc)
    if n_s == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"])
    ei = np.searchsorted(m1.t, tc, side="left").astype(np.int32)
    valid = ei < len(m1.t) - 1
    safe = np.minimum(ei, len(m1.t) - 1)
    valid &= ((m1.t[safe] - tc) >= 0) & ((m1.t[safe] - tc) <= max_gap)
    ei = np.where(valid, ei, -1).astype(np.int32)
    o_si = np.empty(n_s, np.int32); o_et = np.empty(n_s, np.int64); o_xt = np.empty(n_s, np.int64)
    o_r = np.empty(n_s, np.float64); o_bp = np.empty(n_s, np.float64); o_hw = np.empty(n_s, np.int8)
    n_out = eng.LIB.sim_two_stage_lock(
        len(m1.t), m1.t, m1.o, m1.h, m1.l, m1.c, m1.spr_pts,
        n_s, np.ascontiguousarray(ei, np.int32), np.ascontiguousarray(d_arr, np.int8),
        np.ascontiguousarray(sd, np.float64), np.ascontiguousarray(sd * tp_m, np.float64),
        np.ascontiguousarray(sd * t1_m, np.float64), np.ascontiguousarray(sd * l1_m, np.float64), float(pfrac),
        np.ascontiguousarray(sd * t2_m, np.float64), np.ascontiguousarray(sd * l2_m, np.float64),
        np.full(n_s, int(mh * 3600), np.int64),
        float(sp_m), float(sw_m), float(eng.SWAP_LONG_BP), float(eng.SWAP_SHORT_BP),
        1, int(opt), np.ascontiguousarray(opt_px, np.float64),
        o_si, o_et, o_xt, o_r, o_bp, o_hw,
    )
    return pd.DataFrame({"sig_i": o_si[:n_out], "entry_t": o_et[:n_out], "exit_t": o_xt[:n_out], "R": o_r[:n_out], "bp": o_bp[:n_out], "how": o_hw[:n_out]})


def build_tf_frame(m1: eng.M1Data, d1: pd.DataFrame, aux: pd.DataFrame, tf: str) -> pd.DataFrame:
    if tf == "D1":
        return eng.attach_daily_aux(d1, aux)
    if tf == "XETRA_D1":
        return fe4.build_xetra_d1_ek4(m1, d1, aux)
    if tf == "D2":
        return fe4.build_d2_ek4(d1, aux)
    if tf == "H3X":
        raw = eng.resample_causal(m1, 10800, day_offset_sec=3600)     # closes 02/05/08/11/14/17/20/23 UTC
    elif tf == "H4X":
        raw = eng.resample_causal(m1, 14400, day_offset_sec=3600)     # closes 03/07/11/15/19/23 UTC (Xetra open/US open!)
    elif tf == "H6X":
        raw = eng.resample_causal(m1, 21600, day_offset_sec=7200)     # closes 04/10/16/22 UTC
    elif tf == "H8":
        raw = eng.resample_causal(m1, 28800, day_offset_sec=0)        # closes 00/08/16 UTC
    elif tf == "H12X":
        raw = eng.resample_causal(m1, 43200, day_offset_sec=8 * 3600) # closes 04/16 UTC
    elif tf.startswith("RB"):
        mult = int(tf[2:]) / 100.0
        raw = eng.build_event_bars_causal(m1, d1, "range", mult)
    else:
        raise ValueError(tf)
    return eng.attach_daily_aux(eng.attach_d1_context(fe4.add_ek4_features(raw), d1), aux)


def precompute_exit_times(df: pd.DataFrame) -> dict[str, np.ndarray]:
    c = df["c"].to_numpy(float)
    hp1 = pd.Series(df["h"]).shift(1).to_numpy(float)
    lp1 = pd.Series(df["l"]).shift(1).to_numpy(float)
    return {
        "DYN_PREVH": ek2_mod.compute_dyn_exit_times(df, c > hp1),
        "DYN_HIGH2": ek2_mod.compute_dyn_exit_times(df, c > df["h2_prev"].to_numpy(float)),
        "DYN_XP": ek2_mod.compute_xp_exit_times(df, max_bars=12),
        "DYN_EMA5": ek2_mod.compute_dyn_exit_times(df, c > df["ema5"].to_numpy(float)),
        "DYN_MID20": ek2_mod.compute_dyn_exit_times(df, c > df["sma20"].to_numpy(float)),
        "DYN_RSI70": ek2_mod.compute_dyn_exit_times(df, df["rsi2"].to_numpy(float) > 70.0),
        "DYN_LRSI80": ek2_mod.compute_dyn_exit_times(df, df["lrsi5"].to_numpy(float) > 0.80),
        "DYN_WR30": ek2_mod.compute_dyn_exit_times(df, df["willr3"].to_numpy(float) > -30.0),
        "DYN_HH7": ek2_mod.compute_dyn_exit_times(df, c >= pd.Series(df["hh_c7"]).shift(1).to_numpy(float)),
        # Short dynamic exits
        "SHORT_PREVL": ek2_mod.compute_dyn_exit_times(df, c < lp1),
        "SHORT_EMA5": ek2_mod.compute_dyn_exit_times(df, c < df["ema5"].to_numpy(float)),
    }


# Exit specs: (exit_id, direction, sl_m, mh_hours, kind, extra)
BUY_EXITS = [
    ("DYN_PREVH",  1, 1.8, 168.0, "DYN", None),
    ("DYN_HIGH2",  1, 1.8, 168.0, "DYN", None),
    ("DYN_XP",     1, 2.0, 144.0, "DYN", None),
    ("DYN_EMA5",   1, 1.8, 144.0, "DYN", None),
    ("DYN_MID20",  1, 2.0, 168.0, "DYN", None),
    ("DYN_RSI70",  1, 1.8, 144.0, "DYN", None),
    ("DYN_LRSI80", 1, 1.8, 144.0, "DYN", None),
    ("DYN_WR30",   1, 1.8, 144.0, "DYN", None),
    ("DYN_HH7",    1, 2.0, 168.0, "DYN", None),
    ("TWOSTAGE",   1, 1.4, 120.0, "2S",  (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
    ("TWOSTAGE_W", 1, 1.6, 144.0, "2S",  (1.00, 0.35, 0.10, 0.50, 0.65, 0.40)),
    ("ASYM_055",   1, 1.8, 168.0, "BRK", 0.55),
    ("ASYM_065",   1, 1.8, 168.0, "BRK", 0.65),
]
SHORT_EXITS = [
    ("SHORT_PREVL", -1, 1.8, 144.0, "DYN", None),
    ("SHORT_EMA5",  -1, 1.8, 144.0, "DYN", None),
    ("TWOSTAGE_S",  -1, 1.4, 120.0, "2S",  (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
    ("ASYM_055_S",  -1, 1.8, 144.0, "BRK", 0.55),
]


def get_signals_ek4(tf: str, df: pd.DataFrame) -> list[tuple[str, int, np.ndarray, np.ndarray]]:
    """Return list of (sig_id, dir, mask, regime_mask) across Families AA-AF."""
    is_d1 = (tf == "D1")
    bull = (df["c"].to_numpy(float) > df["ema200"].to_numpy(float)) if is_d1 else (df["d1_bull200"].to_numpy() == 1)
    bear = ((df["c"].to_numpy(float) < df["ema200"].to_numpy(float)) & (df["ema20"].to_numpy(float) < df["ema50"].to_numpy(float))) if is_d1 else (df["d1_bear"].to_numpy() == 1)
    all_r = np.ones(len(df), dtype=bool)

    c = df["c"].to_numpy(float); o = df["o"].to_numpy(float)
    h = df["h"].to_numpy(float); l = df["l"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float); lw = df["lower_wick"].to_numpy(float)
    rsi2 = df["rsi2"].to_numpy(float); rsi5 = df["rsi5"].to_numpy(float)
    wr3 = df["willr3"].to_numpy(float); wr5 = df["willr5"].to_numpy(float)
    crsi = df["crsi"].to_numpy(float)
    lrsi5 = df["lrsi5"].to_numpy(float); lrsi5_p1 = pd.Series(lrsi5).shift(1).to_numpy(float)
    r310 = df["r310"].to_numpy(float); r310_p1 = pd.Series(r310).shift(1).to_numpy(float)
    r310_s = df["r310_sig"].to_numpy(float)
    kama = df["kama10"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float); bbz_p1 = pd.Series(bbz).shift(1).to_numpy(float)
    kc_lo = df["kc_lo"].to_numpy(float); kc_hi = df["kc_hi"].to_numpy(float)
    ema20 = df["ema20"].to_numpy(float); ema50 = df["ema50"].to_numpy(float)
    ll5 = df["ll5_prev"].to_numpy(float); ll10 = df["ll10_prev"].to_numpy(float); ll20 = df["ll20_prev"].to_numpy(float)
    hh10 = df["hh10_prev"].to_numpy(float); hh20 = df["hh20_prev"].to_numpy(float)
    pwl = df["pwl"].to_numpy(float)
    adx = df["adx14"].to_numpy(float); pdi = df["pdi14"].to_numpy(float); mdi = df["mdi14"].to_numpy(float)
    chop = df["chop14"].to_numpy(float); chop_p1 = pd.Series(chop).shift(1).to_numpy(float)
    rng = df["rng"].to_numpy(float); atr = df["atr14"].to_numpy(float)
    up_st_p1 = pd.Series(df["up_streak"]).shift(1).to_numpy(float)
    dn_st = df["dn_streak"].to_numpy()
    ibs_p1 = pd.Series(ibs).shift(1).to_numpy(float)
    h_p1 = pd.Series(h).shift(1).to_numpy(float)
    st_dir = df["st_dir"].to_numpy()
    elder_g = df["elder_green"].to_numpy() == 1
    elder_g_p1 = pd.Series(df["elder_green"]).shift(1).to_numpy() == 1
    ll_c5 = pd.Series(df["ll_c5"]).shift(1).to_numpy(float)
    ll_c7 = pd.Series(df["ll_c7"]).shift(1).to_numpy(float)
    ll_c10 = pd.Series(df["ll_c10"]).shift(1).to_numpy(float)
    oops_b = df["oops_bull"].to_numpy() == 1
    eng_b = df["engulf_bull"].to_numpy() == 1
    ll3_dn = df["ll3_dn"].to_numpy() == 1
    hl3 = df["hl3"].to_numpy() == 1
    shrink3_p1 = pd.Series(df["shrink3"]).shift(1).to_numpy() == 1
    nr4_id_p1 = ((pd.Series(df["nr4"]).shift(1).to_numpy() == 1) & (pd.Series(df["inside_bar"]).shift(1).to_numpy() == 1))
    stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
    fish = df["fisher10"].to_numpy(float); fish_p1 = pd.Series(fish).shift(1).to_numpy(float)
    is_oct_apr = df["is_oct_apr"].to_numpy() == 1
    is_tom = df["is_tom"].to_numpy() == 1
    is_opex = df["is_opex_wk"].to_numpy() == 1
    vix = df["vix"].to_numpy(float)
    vix_rat = df["vix_ratio"].to_numpy(float) if "vix_ratio" in df.columns else np.full(len(df), np.nan)
    eur5 = df["eurusd_r5"].to_numpy(float) if "eurusd_r5" in df.columns else np.full(len(df), np.nan)
    tlt5 = df["tlt_r5"].to_numpy(float) if "tlt_r5" in df.columns else np.full(len(df), np.nan)
    ibgl5 = df["ibgl_r5"].to_numpy(float) if "ibgl_r5" in df.columns else np.full(len(df), np.nan)
    spy_dax3 = df["spy_minus_dax_r3"].to_numpy(float) if "spy_minus_dax_r3" in df.columns else np.full(len(df), np.nan)
    n225_r3 = df["n225_r3"].to_numpy(float) if "n225_r3" in df.columns else np.full(len(df), np.nan)
    cl5 = df["cl_r5"].to_numpy(float) if "cl_r5" in df.columns else np.full(len(df), np.nan)

    sigs: list[tuple[str, int, np.ndarray, np.ndarray]] = [
        # FAMILY AA: Connors Double-7s / Fast %R(3,5) / Full Connors RSI / BB Re-entry
        ("AA_DBL7_BULL",      1, bull & (c <= ll_c7), bull),
        ("AA_DBL5_BULL",      1, bull & (c <= ll_c5) & (ibs < 0.35), bull),
        ("AA_DBL10_BULL",     1, bull & (c <= ll_c10), bull),
        ("AA_WR3_90_BULL",    1, bull & (wr3 < -90.0), bull),
        ("AA_WR5_85_BULL",    1, bull & (wr5 < -85.0), bull),
        ("AA_CRSI15_BULL",    1, bull & (crsi < 15.0), bull),
        ("AA_CRSI20_BULL",    1, bull & (crsi < 20.0), bull),
        ("AA_BBREENT_BULL",   1, bull & (bbz_p1 < -1.8) & (bbz > -1.8), bull),
        # FAMILY AB: Ehlers Laguerre RSI / Raschke 3-10 / KAMA / ADX Holy-Grail / Fisher
        ("AB_LRSI15_BULL",    1, bull & (lrsi5 < 0.15), bull),
        ("AB_LRSI15_UP",      1, bull & (lrsi5_p1 < 0.15) & (lrsi5 > lrsi5_p1), bull),
        ("AB_R310_PULL",      1, bull & (r310_s > 0.0) & (r310 < 0.0) & (r310 > r310_p1), bull),
        ("AB_KAMA_DIP",       1, bull & (l < kama) & (c > kama) & (ibs > 0.50), bull),
        ("AB_ADXHGR_20",      1, bull & (adx >= 20.0) & (pdi > mdi) & (l <= ema20) & (c > ema20) & (ibs > 0.50), bull),
        ("AB_FISHER_TURN",    1, bull & (fish_p1 < -1.5) & (fish > fish_p1), bull),
        ("AB_STOCH25_X",      1, bull & (stk < 25.0) & (stk > std), bull),
        # FAMILY AC: Price Structure / Oops! / PWL / Turtle-Soup / Engulfing / Wick / Keltner
        ("AC_OOPS_BULL",      1, bull & oops_b & (ibs > 0.45), bull),
        ("AC_PWL_SWEEP",      1, bull & (l < pwl) & (c > pwl) & (ibs > 0.45), bull),
        ("AC_TSOUP5_BULL",    1, bull & (l < ll5) & (c > ll5) & (ibs > 0.50), bull),
        ("AC_TSOUP20_BULL",   1, bull & (l < ll20) & (c > ll20) & (ibs > 0.45), bull),
        ("AC_ENGULF_DIP",     1, bull & eng_b & (c < ema20), bull),
        ("AC_LL3_EXH",        1, bull & ll3_dn & (c > o) & (ibs > 0.55), bull),
        ("AC_EMA20_WICK",     1, bull & (l < ema20) & (c > ema20) & (lw > 0.35), bull),
        ("AC_EMA50_WICK",     1, bull & (l < ema50) & (c > ema50) & (lw > 0.30), bull),
        ("AC_KC_PIERCE",      1, bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.45), bull),
        # FAMILY AD: Trend Continuation / Consolidation Breakouts (ORTHOGONAL TO DIP-BUYING!)
        ("AD_HL3_LADDER",     1, bull & hl3 & (c > pd.Series(c).shift(1).to_numpy(float)) & (ibs > 0.60) & (c > ema20), bull),
        ("AD_SHRINK3_BRK",    1, bull & shrink3_p1 & (c > h_p1) & (c > ema20), bull),
        ("AD_NR4ID_BRK",      1, bull & nr4_id_p1 & (c > h_p1) & (c > ema20), bull),
        ("AD_CHOP_BRK",       1, bull & (chop_p1 >= 55.0) & (chop < 53.0) & (c > ema20) & (c > o), bull),
        ("AD_ELDER_GREEN",    1, bull & elder_g & (~elder_g_p1) & (ibs > 0.60) & (c > ema50), bull),
        ("AD_FLAG1_CALM",     1, bull & (up_st_p1 >= 2) & (c < o) & (rng <= 0.85 * atr) & (c > ema20), bull),
        ("AD_STPULL",         1, bull & (st_dir == 1) & (ibs_p1 < 0.30) & (ibs > 0.65) & (c > ema50), bull),
        ("AD_DON10_BRK",      1, bull & (c > hh10) & (ibs > 0.60), bull),
        # FAMILY AE: Macro / Cross-Asset / Calendar Seasonality (avail_t = 22:00 UTC)
        ("AE_OCTAPR_DIP",     1, bull & is_oct_apr & (rsi2 < 25.0), bull & is_oct_apr),
        ("AE_TOM_DIP",        1, bull & is_tom & (ibs < 0.45), bull & is_tom),
        ("AE_OPEX_DIP",       1, bull & is_opex & (rsi2 < 30.0), bull & is_opex),
        ("AE_WEAKEUR_DIP",    1, bull & (eur5 < -0.002) & (rsi2 < 30.0), bull & (eur5 < -0.002)),
        ("AE_BONDUP_DIP",     1, bull & ((ibgl5 > 0.002) | (tlt5 > 0.004)) & (rsi2 < 30.0), bull),
        ("AE_USLAG_DIP",      1, bull & (spy_dax3 > 0.002) & (rsi2 < 30.0), bull),
        ("AE_N225UP_DIP",     1, bull & (n225_r3 > 0.005) & (ibs < 0.35), bull),
        ("AE_OILDN_DIP",      1, bull & (cl5 < -0.01) & (rsi2 < 30.0), bull),
        ("AE_VIX16_WR3",      1, (vix >= 16.0) & (wr3 < -90.0), vix >= 16.0),
        ("AE_VIXINV_DIP",     1, (vix_rat >= 0.96) & (rsi2 < 20.0), vix_rat >= 0.96),
        # FAMILY AF: Regime-Agnostic Panic Reversal & Bear-Market SHORT
        ("AF_PANIC_CRSI10",   1, (crsi < 12.0), all_r),
        ("AF_PANIC_WR3_95",   1, (wr3 < -95.0) & (ibs < 0.15), all_r),
        ("AF_PANIC_BBZ20",    1, (bbz < -2.0) & (ibs > 0.45), all_r),
        ("AF_BEAR_RSI85_S",  -1, bear & (rsi2 > 85.0), bear),
        ("AF_BEAR_WR3_10_S", -1, bear & (wr3 > -10.0), bear),
        ("AF_BEAR_LRSI85_S", -1, bear & (lrsi5 > 0.85), bear),
        ("AF_BEAR_HH10_S",   -1, bear & (h > hh10) & (c < hh10) & (ibs < 0.50), bear),
        ("AF_BEAR_KC_S",     -1, bear & (h > kc_hi) & (c < kc_hi) & (ibs < 0.55), bear),
    ]
    return sigs


def run_exit(m1: eng.M1Data, df: pd.DataFrame, exit_cache: dict, idx: np.ndarray, ex_spec: tuple, sp_m: float = 1.0, sw_m: float = 1.0, max_gap: int = 300) -> pd.DataFrame:
    ex_id, direction, sl_m, mh, kind, extra = ex_spec
    is_d1 = "d1_atr14" not in df.columns
    sd_full = (df["atr14"] if is_d1 else df["d1_atr14"]).to_numpy(float) * sl_m
    if len(idx) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"])
    tc = df["t_close"].to_numpy(np.int64)[idx]
    da = np.full(len(idx), direction, np.int8)
    sd = sd_full[idx]
    op = df["c"].to_numpy(float)[idx]
    if kind == "DYN":
        de = exit_cache[ex_id][idx]
        return eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(idx)), de, np.full(len(idx), int(mh * 3600), np.int64), sp_m, sw_m, True, False, op, max_gap)
    elif kind == "2S":
        tp_m, t1_m, l1_m, pf, t2_m, l2_m = extra
        return run_twostage_custom(m1, tc, da, sd, op, mh, tp_m, t1_m, l1_m, pf, t2_m, l2_m, sp_m, sw_m, 0, max_gap)
    elif kind == "BRK":
        tp_m = float(extra)
        return eng.run_bracket_sim(m1, tc, da, sd, sd * tp_m, np.zeros(len(idx)), np.zeros(len(idx)), np.full(len(idx), int(mh * 3600), np.int64), sp_m, sw_m, True, False, op, max_gap)
    raise ValueError(kind)


def main() -> None:
    print("=== EK-4 DUAL-BROKER & CROSS-MARKET KEŞİF MEGA SCAN (STRICTLY < 2022-01-01) ===")
    aux = eng.load_daily_aux()
    m1_dk = slice_kesif(eng.load_dax_duka_m1(2018))
    m1_pep = slice_kesif(eng.load_mt5_eu_m1("GER40", 2020))
    m1_eu = slice_kesif(t12_mod.load_mt5_eu_clean("EUSTX50", 2018))
    m1_fr = slice_kesif(t12_mod.load_mt5_eu_clean("FRA40", 2018))
    for nm, mm in [("DUKA", m1_dk), ("PEP", m1_pep), ("EUSTX50", m1_eu), ("FRA40", m1_fr)]:
        assert int(mm.t[-1]) < eng.T_TEST_START, f"LEAK GUARD FAILED ON {nm}!"
    print(f"KEŞİF feeds loaded & verified < 2022-01-01: DUKA={len(m1_dk.t):,} PEP={len(m1_pep.t):,} EU={len(m1_eu.t):,} FR={len(m1_fr.t):,}")

    d1_dk = fe4.add_ek4_features(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    d1_pep = fe4.add_ek4_features(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    d1_eu = fe4.add_ek4_features(eng.resample_causal(m1_eu, 86400, day_offset_sec=7200))
    d1_fr = fe4.add_ek4_features(eng.resample_causal(m1_fr, 86400, day_offset_sec=7200))

    # Locked 3 champions' KEŞİF daily PnL series for strict orthogonality (< 2022-01-01!)
    locked_s = {}
    for cid in ("DX_H8_BBZ_PREVH", "DX_RB35_CCI_2S", "DX_H6X_TSOUP_PREVH"):
        tr_l, _ = a13_mod.run_final_3(m1_dk, cid, d1_override=d1_dk)
        locked_s[cid] = eng.daily_pnl_series(tr_l, eng.T_KESIF_START, eng.T_TEST_START)

    tfs = ["H3X", "H4X", "H6X", "H8", "H12X", "XETRA_D1", "D1", "RB25", "RB45", "RB50", "RB60", "RB75", "RB85"]
    tested = 0
    stage_a_pass = 0
    survivors = []

    for tf in tfs:
        max_gap = 36000 if tf == "D1" else 300
        df_dk = build_tf_frame(m1_dk, d1_dk, aux, tf)
        ec_dk = precompute_exit_times(df_dk)
        sigs_dk = get_signals_ek4(tf, df_dk)
        is_d1 = (tf == "D1")
        atr_dk = (df_dk["atr14"] if is_d1 else df_dk["d1_atr14"]).to_numpy(float)
        min_sd_dk = 0.0005 * df_dk["c"].to_numpy(float)

        # Lazy-build PEP/EU/FR frames for this TF ONLY if at least one signal passes Stage A+B!
        x_frames = None

        tf_hits = 0
        for sname, sdir, mask, reg_mask in sigs_dk:
            ex_list = BUY_EXITS if sdir == 1 else SHORT_EXITS
            valid_base = mask & np.isfinite(atr_dk) & (atr_dk > min_sd_dk)
            idx = np.flatnonzero(valid_base)
            min_n = 48 if sdir == 1 else 22
            if len(idx) < min_n:
                tested += len(ex_list)
                continue
            for ex_spec in ex_list:
                tested += 1
                tr = run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, max_gap)
                st = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=400)
                if st["n"] < min_n or st["wr"] < 0.71 or st["avg_r"] < 0.030 or st["pf"] < 1.32:
                    continue
                if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
                    continue
                # Stress check in KEŞİF
                tr_s = run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, max_gap)
                st_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)
                if st_s["avg_r"] <= 0.015:
                    continue
                stage_a_pass += 1

                # Stage B: KEŞİF orthogonality vs locked DX-01, DX-02, DX-03
                sk = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {k: round(eng.corr_active_days(sk, v), 3) for k, v in locked_s.items()}
                max_rho_locked = max(abs(x) for x in rhos.values())
                if max_rho_locked > 0.26:
                    continue

                # Stage C: Cross-Broker (Pepperstone GER40 < 2022) & Cross-Market (EUSTX50 + FRA40 < 2022) KEŞİF Guard!
                if x_frames is None:
                    x_frames = {}
                    for fn, fm, fd1 in [("PEP", m1_pep, d1_pep), ("EU", m1_eu, d1_eu), ("FR", m1_fr, d1_fr)]:
                        fdf = build_tf_frame(fm, fd1, aux, tf)
                        x_frames[fn] = (fm, fdf, precompute_exit_times(fdf), dict((s[0], s[2]) for s in get_signals_ek4(tf, fdf)))

                x_stats = {}
                for fn in ("PEP", "EU", "FR"):
                    fm, fdf, fec, fsigs = x_frames[fn]
                    fa = (fdf["atr14"] if is_d1 else fdf["d1_atr14"]).to_numpy(float)
                    fidx = np.flatnonzero(fsigs[sname] & np.isfinite(fa) & (fa > 0.0005 * fdf["c"].to_numpy(float)))
                    ftr = run_exit(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, max_gap)
                    x_stats[fn] = eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)

                pep_ok = (x_stats["PEP"]["n"] >= 12 and x_stats["PEP"]["avg_r"] > 0.0 and x_stats["PEP"]["wr"] >= 0.65) if sdir == 1 else True
                eu_r, fr_r = x_stats["EU"]["avg_r"], x_stats["FR"]["avg_r"]
                eu_n, fr_n = x_stats["EU"]["n"], x_stats["FR"]["n"]
                sib_ok = (max(eu_r, fr_r) >= 0.02 and 0.5 * (eu_r + fr_r) >= 0.015 and (eu_n + fr_n) >= 40)
                if not (pep_ok and sib_ok):
                    continue

                tf_hits += 1
                survivors.append({
                    "id": f"EK4_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "dir": sdir, "exit": ex_spec[0], "sl_m": ex_spec[2], "mh": ex_spec[3],
                    "n": st["n"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"], "pf": st["pf"],
                    "p_ev": st["p_ev"], "sharpe": st["sharpe"], "dd": st["max_dd_r"], "stress_r": st_s["avg_r"],
                    "h1_r": st["h1_r"], "h2_r": st["h2_r"], "by_yr": st["by_yr"],
                    "rhos_locked": rhos, "max_rho_locked": round(max_rho_locked, 3),
                    "pep_k": {"n": x_stats["PEP"]["n"], "wr": x_stats["PEP"]["wr"], "r": x_stats["PEP"]["avg_r"]},
                    "eu_k": {"n": eu_n, "wr": x_stats["EU"]["wr"], "r": eu_r},
                    "fr_k": {"n": fr_n, "wr": x_stats["FR"]["wr"], "r": fr_r},
                    "_series": sk,
                })
        print(f"  TF {tf:8s}: hits passing Duka + PEP + EU/FR + |rho|<=0.26 = {tf_hits}")

    # Rank by composite robustness score (KEŞİF Sharpe + cross-market mean R)
    survivors.sort(key=lambda x: -(x["sharpe"] + 4.0 * min(x["eu_k"]["r"], x["fr_k"]["r"]) + 2.0 * x["pep_k"]["r"]))

    # Greedy orthogonal shortlist (|rho_kesif| <= 0.25 among selected, max 28 frozen candidates, diverse TFs/families!)
    selected = []
    sel_series = []
    for cand in survivors:
        s_c = cand["_series"]
        if any(abs(eng.corr_active_days(s_c, s_o)) > 0.28 for s_o in sel_series):
            continue
        # Avoid exact same (sig) repeated > 2 times across different TFs
        if sum(1 for x in selected if x["sig"] == cand["sig"]) >= 2:
            continue
        selected.append({k: v for k, v in cand.items() if k != "_series"})
        sel_series.append(s_c)
        if len(selected) >= 28:
            break

    print(f"\nTotal EK-4 KEŞİF tested: {tested:,} | Stage-A Duka pass: {stage_a_pass} | Full Dual-Broker+Ortho survivors: {len(survivors)} | Frozen Greedy Shortlist: {len(selected)}")
    for i, c in enumerate(selected, 1):
        print(
            f"  {i:2d}. {c['id']:36s} | DK n={c['n']:3d} WR={100*c['wr']:5.1f}% R={c['avg_r']:+.4f} PF={c['pf']:4.2f} Sh={c['sharpe']:4.2f} "
            f"maxRho={c['max_rho_locked']:.2f} | PEP={c['pep_k']['r']:+.3f}({c['pep_k']['n']}) EU={c['eu_k']['r']:+.3f} FR={c['fr_k']['r']:+.3f}"
        )

    clean_all = [{k: v for k, v in x.items() if k != "_series"} for x in survivors]
    (OUT / "kesif_ek4_hits.json").write_text(json.dumps({"tested": tested, "stage_a_pass": stage_a_pass, "n_survivors": len(clean_all), "frozen_shortlist": selected, "all_survivors": clean_all[:120]}, indent=2))
    print("\nSaved kesif_ek4_hits.json")


if __name__ == "__main__":
    main()

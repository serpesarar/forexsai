"""EK-11 DEEP RESEARCH KEŞİF SCAN (STRICTLY < 2022-01-01, PHYSICALLY TRUNCATED!):
4 Genuinely Untapped Institutional Paradigms anchored strictly against ALL 9 locked strategies
(DX-01..07 + DX-S1..S2):
  Pillar A: Real-Time 1m Synchronized NAS100 <-> DAX Lead-Lag, US-Open Divergence & Beta Residual
  Pillar B: 18 Untouched Global Macro / Real-Rates (FRED +46h/+7d) / Bond-Vol (MOVE/OVX/VIX6M) /
            Sector-Ratio & Breadth (XLI/XLU, XLY/XLP, RSP/SPY, IWM/SPY, SMH/SPY, FXY Yen Carry) /
            Same-Morning Asia Export (KS11, TWII, HSI, AXJO)
  Pillar C: Statistical Physics / Econophysics (0 External Data: GK5/GK20, VR(4), AC1(20), Skew20, Lwick2)
  Pillar D: Academic Overnight & Fixed-Session Timed Exits (HOLD_OVN1 17:30->09:05, HOLD_OVN2,
            HOLD_24H_CL, HOLD_48H_CL, ASYM_060) + Proven DYN & TWOSTAGE_M/L exits.

STRICT ANTI-WINNER'S-CURSE KEŞİF GUARDS (100% < 2022-01-01 ONLY!):
  - Physically truncates ALL M1 feeds (Duka, Pep, EU, FR), NAS100 1m, AND all 4 deep_aux schedules to < 2022-01-01!
  - n_kesif >= 48, WR >= 72.0%, avgR >= +0.035, PF >= 1.35, H1>0 & H2>0, P >= 0.90, ex5 > 0,
    1.5x stress >= +0.018, 3/3 KEŞİF SL-plateau, KEŞİF E169 TriggerPay >= +0.022R,
    Dual-Broker KEŞİF (PEP >= +0.010R, (EU>0 | FR>0) & avg(EU,FR) >= +0.015R),
    Orthogonality: max|rho_core7| <= 0.28 & max|rho_all9| <= 0.30!
"""
from __future__ import annotations

import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng
import features_ek7 as fe7
import features_ek11_deep as fe11

t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
t15_mod = SourceFileLoader("t15_mod", str(Path(__file__).resolve().parent / "15_ek4_oneshot_blind_test.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
ek7_mod = SourceFileLoader("ek7_mod", str(Path(__file__).resolve().parent / "21_kesif_ek7_new_clocks_and_mechs.py")).load_module()
ek10_mod = SourceFileLoader("ek10_mod", str(Path(__file__).resolve().parent / "27_kesif_ek10_macro_and_tsml.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


# (name, dir, sl_m, mh_hours, kind, extra)
EXITS_EK11 = [
    ("HOLD_OVN1",   1, 1.6,  96.0, "TIMED", None),
    ("HOLD_OVN2",   1, 1.8, 120.0, "TIMED", None),
    ("HOLD_24H_CL", 1, 1.6,  96.0, "TIMED", None),
    ("HOLD_48H_CL", 1, 1.8, 144.0, "TIMED", None),
    ("ASYM_060",    1, 1.8, 144.0, "BRK",   0.60),
    ("DYN_PREVH",   1, 1.8, 168.0, "DYN",   None),
    ("DYN_HIGH2",   1, 1.8, 168.0, "DYN",   None),
    ("DYN_HH5",     1, 1.8, 168.0, "DYN",   None),
    ("DYN_EMA5",    1, 1.8, 144.0, "DYN",   None),
    ("DYN_RSI70",   1, 1.8, 144.0, "DYN",   None),
    ("TWOSTAGE",    1, 1.4, 120.0, "2S",    (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
    ("TWOSTAGE_M",  1, 1.6, 144.0, "2S",    (1.20, 0.45, 0.15, 0.50, 0.80, 0.50)),
    ("TWOSTAGE_L",  1, 1.8, 168.0, "2S",    (1.25, 0.45, 0.15, 0.50, 0.85, 0.55)),
]
EX_MAP_EK11 = {e[0]: e for e in EXITS_EK11}


def precompute_exits_ek11(df: pd.DataFrame) -> dict[str, np.ndarray]:
    ec = ek7_mod.precompute_exits_ek7(df)
    ec.update(fe11.precompute_timed_exits(df))
    return ec


def run_exit_ek11(
    m1: eng.M1Data,
    df: pd.DataFrame,
    ec: dict[str, np.ndarray],
    idx: np.ndarray,
    ex_spec: tuple,
    sp_m: float = 1.0,
    sw_m: float = 1.0,
    optimistic: bool = False,
    max_gap_s: int = 300,
) -> pd.DataFrame:
    name, direction, sl_m, mh, kind, extra = ex_spec
    if len(idx) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"])
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = df["d1_atr14"].to_numpy(np.float64)[idx] * float(sl_m)
    op = df["c"].to_numpy(np.float64)[idx]
    da = np.full(len(idx), int(direction), np.int8)

    if kind in ("DYN", "TIMED"):
        de = ec[name][idx]
        tp = np.full(len(idx), 1e12, np.float64)
        ms = np.full(len(idx), int(mh * 3600), np.int64)
        return eng.run_dynamic_sim(m1, tc, da, sd, tp, de, ms, sp_m, sw_m, True, optimistic, op, max_gap_s)
    elif kind == "BRK":
        tp = sd * float(extra)
        lt = np.full(len(idx), 1e12, np.float64)
        ls = np.full(len(idx), -1e12, np.float64)
        ms = np.full(len(idx), int(mh * 3600), np.int64)
        return eng.run_bracket_sim(m1, tc, da, sd, tp, lt, ls, ms, sp_m, sw_m, True, optimistic, op, max_gap_s)
    elif kind == "2S":
        return ek4_mod.run_twostage_custom(m1, tc, da, sd, op, mh, *extra, sp_m, sw_m, int(optimistic), max_gap_s)
    else:
        raise ValueError(kind)


def get_signals_ek11(tf: str, df: pd.DataFrame) -> list[tuple[str, str, bool, bool, np.ndarray, np.ndarray]]:
    """Return list of (sig_id, pillar, uses_ndx, uses_macro, mask, regime_mask)."""
    bull = df["d1_bull200"].to_numpy() == 1
    o = df["o"].to_numpy(float); c = df["c"].to_numpy(float)
    o_p1 = pd.Series(o).shift(1).to_numpy(float); c_p1 = pd.Series(c).shift(1).to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    r2 = df["rsi2"].to_numpy(float); r4 = df["rsi4"].to_numpy(float)
    wr5 = df["willr5"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float)
    e10 = df["ema10"].to_numpy(float); e20 = df["ema20"].to_numpy(float)
    r3a = df["r3_atr"].to_numpy(float)

    def _col(nm: str) -> np.ndarray:
        return df[nm].to_numpy(float) if nm in df.columns else np.full(len(df), np.nan)

    dip_fast = (r2 < 25.0) | (wr5 < -80.0)
    dip_rej = (bbz < -0.9) & (ibs > 0.45)

    # Pillar A columns (1m synchronized NAS100)
    ndx_r2h = _col("ndx_r_2h"); dax_r2h = _col("dax_r_2h"); spr2h = _col("nd_spr_2h")
    ndx_r4h = _col("ndx_r_4h"); spr4h = _col("nd_spr_4h")
    ndx_r8h = _col("ndx_r_8h"); dax_r8h = _col("dax_r_8h"); spr8h = _col("nd_spr_8h")
    ndx_r24 = _col("ndx_r_24h"); dax_r24 = _col("dax_r_24h"); spr24 = _col("nd_spr_24h")
    ndx_r5d = _col("ndx_r_120h"); spr5d = _col("nd_spr_120h")
    ndx_rb = _col("ndx_r_bar"); z_spr = _col("nd_z_spr20"); z_ndx = _col("nd_z_ndx20")
    z_res = _col("nd_z_resid20"); z_res2 = _col("nd_z_resid2_20")

    # Pillar B columns (18 untouched MANIFEST series)
    dfii_d5 = _col("dfii10_d5"); dfii_lt = _col("dfii10_lt_e20")
    dgs2_d5 = _col("dgs2_d5"); dgs2_lt = _col("dgs2_lt_e20")
    dgs10_d5 = _col("dgs10_d5")
    t102_d10 = _col("t10y2y_d10")
    nfci_d4 = _col("nfci_d4w")
    netl_gt = _col("netliq_gt_e20")
    move_r5 = _col("move_r5"); move_gt = _col("move_gt_e20")
    ovx_r5 = _col("ovx_r5"); ovx_gt = _col("ovx_gt_e20")
    vix6m_r = _col("vix_vix6m")
    skew_r5 = _col("skew_r5")
    xli_gt = _col("xli_xlu_gt_e20"); xly_gt = _col("xly_xlp_gt_e20")
    rsp_gt = _col("rsp_spy_gt_e20"); iwm_gt = _col("iwm_spy_gt_e20")
    smh_gt = _col("smh_spy_gt_e20"); smh_r5 = _col("smh_r5")
    xlf_gt = _col("xlf_xlu_gt_e20")
    fxy_gt = _col("fxy_gt_e20")
    gld_r5 = _col("gld_r5")
    as_s1 = _col("asia_semi_r1"); as_s3 = _col("asia_semi_r3")
    as_a1 = _col("asia_all_r1"); as_a3 = _col("asia_all_r3")
    hsi_r3 = _col("hsi_r3"); hsi_gt = _col("hsi_gt_e20")

    # Pillar C & D columns (Econophysics + Calendar)
    gk = _col("gk_ratio"); vr4 = _col("vr4"); ac1 = _col("ac1_20")
    sk20 = _col("skew20"); lw2 = _col("lwick_sum2")
    dow = df["berlin_dow"].to_numpy(np.int8)
    tom = df["is_tom"].to_numpy(np.int8)

    sigs = [
        # --- PILLAR A: REAL-TIME 1M SYNCHRONIZED NAS100 <-> DAX ---
        ("PA_USOPEN_DIV_DIP",  "A", True, False, bull & (spr2h > 0.004) & (dax_r2h < 0.0) & ((r2 < 35.0) | (ibs < 0.45)), bull),
        ("PA_USOPEN_DIV_PURE", "A", True, False, bull & (spr2h > 0.0055) & (ndx_r2h > 0.002) & (dax_r2h < 0.0), bull),
        ("PA_SPR4H_LAG",       "A", True, False, bull & (spr4h > 0.0065) & (ndx_r4h > 0.002) & ((ibs < 0.45) | (r2 < 35.0)), bull),
        ("PA_SPR8H_LAG",       "A", True, False, bull & (spr8h > 0.008) & (ndx_r8h > 0.003) & (dax_r8h < 0.001), bull),
        ("PA_SPR24H_DIP",      "A", True, False, bull & (spr24 > 0.007) & dip_fast, bull),
        ("PA_SPR24H_PURE",     "A", True, False, bull & (spr24 > 0.010) & (ndx_r24 > 0.004) & (dax_r24 < 0.0), bull),
        ("PA_SPR5D_CATCH",     "A", True, False, bull & (spr5d > 0.015) & (ndx_r5d > 0.005) & ((r2 < 30.0) | ((ibs > 0.50) & (dax_r24 < 0.0))), bull),
        ("PA_ZSPR20_12",       "A", True, False, bull & (z_spr > 1.20) & (ndx_rb > 0.0), bull),
        ("PA_BETA_RESID12",    "A", True, False, bull & (z_res < -1.20) & (ibs > 0.35), bull),
        ("PA_BETA_RESID15",    "A", True, False, bull & (z_res < -1.50), bull),
        ("PA_BETA_RES2_12",    "A", True, False, bull & (z_res2 < -1.20) & (ibs > 0.45), bull),
        ("PA_SYNC_FLUSH",      "A", True, False, bull & (z_ndx < -1.00) & (bbz < -0.80) & (ibs > 0.50), bull),
        ("PA_NDX_BULL_REJ",    "A", True, False, bull & (ndx_r24 > 0.005) & (bbz < -0.80) & (ibs > 0.45), bull),
        ("PA_NDX_LEAD_NOREG",  "A", True, False, (ndx_r24 > 0.006) & (spr24 > 0.008) & dip_fast, np.ones(len(df), dtype=bool)),

        # --- PILLAR B: 18 UNTOUCHED MACRO / FRED / VOL / SECTOR / BREADTH / ASIA ---
        ("PB_REALYLD_DN_DIP",  "B", False, True, bull & ((dfii_d5 < -0.04) | (dfii_lt == 1.0)) & dip_fast, bull),
        ("PB_DGS2_DN_DIP",     "B", False, True, bull & ((dgs2_d5 < -0.05) | (dgs2_lt == 1.0)) & dip_fast, bull),
        ("PB_DGS10_DN_REJ",    "B", False, True, bull & (dgs10_d5 < -0.05) & dip_rej, bull),
        ("PB_CURVE_STEEP_DIP", "B", False, True, bull & (t102_d10 > 0.03) & dip_fast, bull),
        ("PB_NFCI_EASE_DIP",   "B", False, True, bull & (nfci_d4 < -0.015) & dip_fast, bull),
        ("PB_NETLIQ_UP_DIP",   "B", False, True, bull & (netl_gt == 1.0) & dip_fast, bull & (netl_gt == 1.0)),
        ("PB_MOVE_DN_DIP",     "B", False, True, bull & ((move_r5 < -0.03) | (move_gt == 0.0)) & dip_fast, bull),
        ("PB_MOVE_DN_REJ",     "B", False, True, bull & (move_gt == 0.0) & dip_rej, bull & (move_gt == 0.0)),
        ("PB_OVX_DN_DIP",      "B", False, True, bull & ((ovx_r5 < -0.03) | (ovx_gt == 0.0)) & dip_fast, bull),
        ("PB_VIX6M_CONT_DIP",  "B", False, True, bull & (vix6m_r < 0.92) & dip_fast, bull & (vix6m_r < 0.92)),
        ("PB_SKEW_CALM_DIP",   "B", False, True, bull & (skew_r5 < -0.015) & dip_fast, bull),
        ("PB_XLI_XLU_DIP",     "B", False, True, bull & (xli_gt == 1.0) & dip_fast, bull & (xli_gt == 1.0)),
        ("PB_XLY_XLP_DIP",     "B", False, True, bull & (xly_gt == 1.0) & dip_fast, bull & (xly_gt == 1.0)),
        ("PB_RSP_BREADTH_DIP", "B", False, True, bull & (rsp_gt == 1.0) & dip_fast, bull & (rsp_gt == 1.0)),
        ("PB_RSP_BREADTH_REJ", "B", False, True, bull & (rsp_gt == 1.0) & dip_rej, bull & (rsp_gt == 1.0)),
        ("PB_IWM_RISK_DIP",    "B", False, True, bull & (iwm_gt == 1.0) & dip_fast, bull & (iwm_gt == 1.0)),
        ("PB_SMH_SEMI_DIP",    "B", False, True, bull & ((smh_gt == 1.0) | (smh_r5 > 0.015)) & dip_fast, bull),
        ("PB_XLF_XLU_DIP",     "B", False, True, bull & (xlf_gt == 1.0) & dip_fast, bull & (xlf_gt == 1.0)),
        ("PB_YEN_CARRY_DIP",   "B", False, True, bull & (fxy_gt == 0.0) & dip_fast, bull & (fxy_gt == 0.0)),
        ("PB_YEN_CARRY_REJ",   "B", False, True, bull & (fxy_gt == 0.0) & dip_rej, bull & (fxy_gt == 0.0)),
        ("PB_GLD_UP_DIP",      "B", False, True, bull & (gld_r5 > 0.005) & dip_fast, bull),
        ("PB_ASIA_SEMI_DIP",   "B", False, True, bull & ((as_s1 > 0.003) | (as_s3 > 0.008)) & dip_fast, bull),
        ("PB_ASIA_SEMI_RED",   "B", False, True, bull & (as_s1 > 0.004) & (ibs < 0.40), bull),
        ("PB_ASIA_ALL_DIP",    "B", False, True, bull & ((as_a1 > 0.003) | (as_a3 > 0.007)) & dip_fast, bull),
        ("PB_HSI_CHINA_DIP",   "B", False, True, bull & ((hsi_r3 > 0.010) | (hsi_gt == 1.0)) & dip_fast, bull),

        # --- PILLAR C: STATISTICAL PHYSICS / ECONOPHYSICS (0 EXTERNAL DATA!) ---
        ("PC_GK_CLIMAX_REJ",   "C", False, False, bull & (gk > 1.35) & (ibs > 0.55) & (c < e20), bull),
        ("PC_GK_CLIMAX_DEEP",  "C", False, False, bull & (gk > 1.45) & (r3a < -0.50) & (ibs > 0.50), bull),
        ("PC_GK_QUIET_PULL",   "C", False, False, bull & (gk < 0.75) & (r4 < 38.0), bull),
        ("PC_VR4_MR_DIP",      "C", False, False, bull & (vr4 < 0.80) & (bbz < -0.80), bull & (vr4 < 0.80)),
        ("PC_VR4_MR_FAST",     "C", False, False, bull & (vr4 < 0.82) & dip_fast, bull & (vr4 < 0.82)),
        ("PC_AC1_NEG_RED",     "C", False, False, bull & (ac1 < -0.15) & (ibs < 0.35), bull & (ac1 < -0.15)),
        ("PC_AC1_NEG_DIP",     "C", False, False, bull & (ac1 < -0.10) & dip_fast, bull & (ac1 < -0.10)),
        ("PC_SKEW_LEFT_REJ",   "C", False, False, bull & (sk20 < -0.55) & (ibs > 0.50) & (c < e20), bull),
        ("PC_SKEW_LEFT_DIP",   "C", False, False, bull & (sk20 < -0.55) & dip_fast, bull),
        ("PC_LWICK2_ABSORB",   "C", False, False, bull & (lw2 > 0.85) & (c < e10), bull),

        # --- PILLAR D: ACADEMIC OVERNIGHT & CALENDAR FLOWS ---
        ("PD_XETRA_RED_MT",    "D", False, False, bull & (c < o) & (ibs < 0.35) & (dow <= 3), bull),
        ("PD_TURN_TUE",        "D", False, False, bull & (dow == 1) & (c < o), bull),
        ("PD_TOM_PULL",        "D", False, False, bull & (tom == 1) & (r2 < 50.0), bull),
        ("PD_2RED_OVN",        "D", False, False, bull & (c < o) & (c_p1 < o_p1) & (dow <= 3), bull),
    ]
    return sigs


def _trunc_m1(m1: eng.M1Data, t_end: int) -> eng.M1Data:
    m = m1.t < t_end
    return eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[m]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))


def main() -> None:
    print("=== EK-11 DEEP RESEARCH KEŞİF SCAN (STRICTLY < 2022-01-01, PHYSICALLY TRUNCATED!) ===")
    t_cut = eng.T_TEST_START  # 2022-01-01 00:00:00 UTC

    # Physically truncate ALL feeds, NAS100 1m, AND all 4 deep_aux schedules BEFORE any feature build!
    m1_dk = _trunc_m1(eng.load_dax_duka_m1(2018), t_cut)
    m1_pep = _trunc_m1(eng.load_mt5_eu_m1("GER40", 2020), t_cut)
    m1_eu = _trunc_m1(t12_mod.load_mt5_eu_clean("EUSTX50", 2017), t_cut)
    m1_fr = _trunc_m1(t12_mod.load_mt5_eu_clean("FRA40", 2017), t_cut)
    ndx_k = fe11.load_nas100_m1(t_cut=t_cut)
    deep_aux_k = fe11.load_deep_aux(t_cut=t_cut)
    aux_legacy = eng.load_daily_aux()
    aux_legacy_k = aux_legacy[aux_legacy["avail_t"] < t_cut].reset_index(drop=True)

    assert int(m1_dk.t[-1]) < t_cut and int(m1_pep.t[-1]) < t_cut
    assert int(m1_eu.t[-1]) < t_cut and int(m1_fr.t[-1]) < t_cut
    assert int(ndx_k.t_close[-1]) <= t_cut
    for k, col in [("us", "avail_t_us"), ("fred_d", "avail_t_fred_d"), ("fred_w", "avail_t_fred_w"), ("asia", "avail_t_asia")]:
        assert int(deep_aux_k[k][col].max()) <= t_cut, f"LEAK in {k}"
    print(f"Physical truncation verified < 2022-01-01: DUKA={len(m1_dk.t):,} PEP={len(m1_pep.t):,} EU={len(m1_eu.t):,} FR={len(m1_fr.t):,} NDX={len(ndx_k.t_close):,}")

    d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, day_offset_sec=7200))
    d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, day_offset_sec=7200))

    # Build KEŞİF daily PnL anchors for ALL 9 locked strategies (DX-01..07 + DX-S1..S2)
    core7_ids = list(g20_mod.CORE6) + ["DX_XETRA_BOND_2SM"]
    locked9_ids = list(g20_mod.ALL8) + ["DX_XETRA_BOND_2SM"]
    locked_s: dict[str, pd.Series] = {}
    for sid in g20_mod.ALL8:
        tr_l, _ = g20_mod.run_dx(m1_dk, sid, d1_override=d1_dk)
        locked_s[sid] = eng.daily_pnl_series(tr_l, eng.T_KESIF_START, eng.T_TEST_START)
    tr_dx7 = ek10_mod.run_dx07(m1_dk, d1_dk, aux_legacy_k)
    locked_s["DX_XETRA_BOND_2SM"] = eng.daily_pnl_series(tr_dx7, eng.T_KESIF_START, eng.T_TEST_START)
    print(f"Locked 9 KEŞİF anchors built ({len(locked_s)} strategies, incl. DX-07 n_k={len(tr_dx7)}).")

    tfs = ["XETRA_D1", "XETRA_2B", "XETRA_3B", "NY1630_D1", "NY1530_D1", "H4X", "H6X", "H8", "H8X", "RB40", "RB50", "RB60"]
    session_tfs = {"XETRA_D1", "XETRA_2B", "NY1630_D1", "NY1530_D1"}

    candidates = []
    n_tested = 0
    for tf in tfs:
        df_dk = fe11.build_tf_ek11(m1_dk, d1_dk, ndx_k, deep_aux_k, tf)
        ec_dk = precompute_exits_ek11(df_dk)
        sigs_dk = get_signals_ek11(tf, df_dk)
        atr_dk = df_dk["d1_atr14"].to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        valid_atr = np.isfinite(atr_dk) & (atr_dk > min_sd)

        # Pick applicable exits per TF (TIMED overnight exits shine on session daily/2B clocks; also allow HOLD_24H_CL/48H_CL on intraday)
        exits_tf = [e for e in EXITS_EK11 if (e[4] != "TIMED") or (tf in session_tfs) or (e[0] in ("HOLD_24H_CL", "HOLD_48H_CL"))]

        # Cache regime baseline avgR per (regime_key, exit_name) for fast KEŞİF TriggerPay
        reg_cache: dict[tuple, float] = {}
        tf_hits = []
        for sname, pillar, u_ndx, u_mac, mask, reg_mask in sigs_dk:
            # Pillar D calendar-overnight signals belong on daily session clocks only
            if pillar == "D" and tf not in ("XETRA_D1", "NY1630_D1", "NY1530_D1"):
                continue
            idx = np.flatnonzero(mask & valid_atr)
            if len(idx) < 48:
                continue

            reg_key = (sname if (u_mac or pillar == "C") else ("NOREG" if sname.endswith("NOREG") else "BULL"))
            for ex_spec in exits_tf:
                n_tested += 1
                tr = run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, False, 300)
                if len(tr) < 48:
                    continue
                sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=600)
                if sk["n"] < 48 or sk["wr"] < 0.720 or sk["avg_r"] < 0.035 or sk["pf"] < 1.35:
                    continue
                if sk["h1_r"] <= 0.0 or sk["h2_r"] <= 0.0 or sk["p_ev"] < 0.90 or sk["ex5_r"] <= 0.0:
                    continue

                # 1.5x spread/swap stress on KEŞİF
                tr_s = run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, False, 300)
                sk_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=200)
                if sk_s["avg_r"] < 0.018:
                    continue

                # 3/3 KEŞİF SL-plateau (sl_m - 0.3, sl_m, sl_m + 0.3 ALL positive!)
                sl0 = ex_spec[2]
                ex_lo = (ex_spec[0], ex_spec[1], round(sl0 - 0.3, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                ex_hi = (ex_spec[0], ex_spec[1], round(sl0 + 0.3, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                r_lo = eng.eval_trades(run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_lo, 1.0, 1.0, False, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)["avg_r"]
                r_hi = eng.eval_trades(run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_hi, 1.0, 1.0, False, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)["avg_r"]
                if r_lo <= 0.015 or r_hi <= 0.015:
                    continue

                # KEŞİF E169 TriggerPay >= +0.022R
                rk = (reg_key, ex_spec[0])
                if rk not in reg_cache:
                    r_idx = np.flatnonzero(reg_mask & valid_atr)
                    r_idx = r_idx[::max(1, len(r_idx) // 600)]
                    reg_cache[rk] = eng.eval_trades(
                        run_exit_ek11(m1_dk, df_dk, ec_dk, r_idx, ex_spec, 1.0, 1.0, False, 300),
                        eng.T_KESIF_START, eng.T_TEST_START, n_boot=100,
                    )["avg_r"]
                trig_pay = sk["avg_r"] - reg_cache[rk]
                if trig_pay < 0.022:
                    continue

                # Orthogonality vs ALL 9 locked strategies (KEŞİF only!)
                s_k = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {lid: eng.corr_active_days(s_k, locked_s[lid]) for lid in locked9_ids}
                max_c7 = max(abs(rhos[lid]) for lid in core7_ids)
                max_a9 = max(abs(v) for v in rhos.values())
                if max_c7 > 0.28 or max_a9 > 0.30:
                    continue

                tf_hits.append({
                    "id": f"EK11_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "pillar": pillar, "uses_ndx": u_ndx, "uses_macro": u_mac,
                    "exit": ex_spec[0], "sl_m": sl0, "mh": ex_spec[3],
                    "k_n": sk["n"], "k_wr": sk["wr"], "k_r": sk["avg_r"], "k_pf": sk["pf"],
                    "k_p": sk["p_ev"], "k_sh": sk["sharpe"], "k_str": sk_s["avg_r"],
                    "k_plat_min": round(min(r_lo, sk["avg_r"], r_hi), 4),
                    "k_trig_pay": round(trig_pay, 4),
                    "max_rho_c7": round(max_c7, 3), "max_rho_a9": round(max_a9, 3),
                    "_ser": s_k,
                })

        if not tf_hits:
            print(f"  TF {tf:9s}: 0 pre-broker hits")
            continue

        # Dual-Broker + EU Sibling KEŞİF verification ONLY for surviving hits on this TF!
        df_pep = fe11.build_tf_ek11(m1_pep, d1_pep, ndx_k, deep_aux_k, tf)
        ec_pep = precompute_exits_ek11(df_pep)
        sm_pep = {s[0]: s[4] for s in get_signals_ek11(tf, df_pep)}

        df_eu = fe11.build_tf_ek11(m1_eu, d1_eu, ndx_k, deep_aux_k, tf)
        ec_eu = precompute_exits_ek11(df_eu)
        sm_eu = {s[0]: s[4] for s in get_signals_ek11(tf, df_eu)}

        df_fr = fe11.build_tf_ek11(m1_fr, d1_fr, ndx_k, deep_aux_k, tf)
        ec_fr = precompute_exits_ek11(df_fr)
        sm_fr = {s[0]: s[4] for s in get_signals_ek11(tf, df_fr)}

        def _ev_sub(fm, fdf, fec, fmask, ex_spec):
            fatr = fdf["d1_atr14"].to_numpy(float)
            fidx = np.flatnonzero(fmask & np.isfinite(fatr) & (fatr > 0.0005 * fdf["c"].to_numpy(float)))
            ftr = run_exit_ek11(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, False, 300)
            return eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)

        n_pass_tf = 0
        for h in tf_hits:
            ex_spec = EX_MAP_EK11[h["exit"]]
            sp = _ev_sub(m1_pep, df_pep, ec_pep, sm_pep[h["sig"]], ex_spec)
            se = _ev_sub(m1_eu, df_eu, ec_eu, sm_eu[h["sig"]], ex_spec)
            sf = _ev_sub(m1_fr, df_fr, ec_fr, sm_fr[h["sig"]], ex_spec)
            eu_avg = 0.5 * (se["avg_r"] + sf["avg_r"])
            if sp["avg_r"] < 0.010 or not ((se["avg_r"] > 0.0 or sf["avg_r"] > 0.0) and eu_avg >= 0.015):
                continue
            h["k_pep_n"] = sp["n"]; h["k_pep_r"] = sp["avg_r"]
            h["k_eu_r"] = se["avg_r"]; h["k_fr_r"] = sf["avg_r"]
            # Anti-winner's-curse composite score: worst-source robustness + TriggerPay + plateau floor!
            h["robust_score"] = round(
                min(h["k_str"], h["k_pep_r"], eu_avg, h["k_plat_min"]) + 0.5 * h["k_trig_pay"],
                5,
            )
            candidates.append(h)
            n_pass_tf += 1
        print(f"  TF {tf:9s}: pre-broker={len(tf_hits):3d} -> dual-broker KEŞİF PASS={n_pass_tf:3d}")

    print(f"\nTotal EK-11 KEŞİF evaluations: {n_tested:,} | Dual-Broker KEŞİF PASS: {len(candidates)}")

    # Greedy orthogonal shortlist (up to 24 diverse candidates across Pillars A, B, C, D; max 3 per (pillar, sig_group))
    candidates.sort(key=lambda x: (-x["robust_score"], -x["k_plat_min"], -x["k_n"]))
    shortlist = []
    sel_ser = []
    pillar_cnt = {"A": 0, "B": 0, "C": 0, "D": 0}
    sig_cnt: dict[str, int] = {}

    for h in candidates:
        if len(shortlist) >= 24:
            break
        if sig_cnt.get(h["sig"], 0) >= 2:
            continue
        if pillar_cnt[h["pillar"]] >= 8:
            continue
        if any(abs(eng.corr_active_days(h["_ser"], ss)) > 0.35 for ss in sel_ser):
            continue
        rec = {k: v for k, v in h.items() if k != "_ser"}
        shortlist.append(rec)
        sel_ser.append(h["_ser"])
        pillar_cnt[h["pillar"]] += 1
        sig_cnt[h["sig"]] = sig_cnt.get(h["sig"], 0) + 1

    print(f"\nFROZEN EK-11 SHORTLIST ({len(shortlist)} orthogonal candidates; pillars={pillar_cnt}):")
    for r in shortlist:
        print(
            f"  [{r['pillar']}] {r['id']:42s} n={r['k_n']:3d} WR={100*r['k_wr']:5.1f}% R={r['k_r']:+.3f} "
            f"PF={r['k_pf']:4.2f} P={r['k_p']:.3f} str={r['k_str']:+.3f} plat={r['k_plat_min']:+.3f} "
            f"tp={r['k_trig_pay']:+.3f} PEP={r['k_pep_r']:+.3f} EU/FR={r['k_eu_r']:+.3f}/{r['k_fr_r']:+.3f} r9={r['max_rho_a9']:.2f}"
        )

    out_payload = {
        "n_evaluated": n_tested,
        "n_dual_broker_pass": len(candidates),
        "pillar_counts": pillar_cnt,
        "frozen_shortlist": shortlist,
    }
    (OUT / "kesif_ek11_hits.json").write_text(json.dumps(out_payload, indent=2))
    print(f"\nSaved -> {OUT / 'kesif_ek11_hits.json'}")


if __name__ == "__main__":
    main()

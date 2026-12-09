"""EK-12 FINAL DEEP RESEARCH KEŞİF SCAN (STRICTLY < 2022-01-01, PHYSICALLY TRUNCATED!):
Anchored strictly against ALL 10 locked strategies (DX-01..07 + NEW DX-08 + DX-S1..S2):
  - Pillar A2: Calibrated Real-Time 1m Synchronized NAS100 <-> DAX Beta-Residual, 5d Catch-Up,
               24h/2h Dispersion & Strong-NDX Oscillator/Rejection triggers (n_kesif >= 48!)
  - Pillar B2: Remaining Untouched FRED/Vol/Breadth Macro Regimes (STLFSI4 +7d, ICSA +7d,
               T10Y3M +46h, DTWEXBGS +46h, NFCI +7d, MOVE, VXN, VIX/VXN, QQQE/QQQ, XLB/XLU,
               XLE, IEF/SHY) paired with NON-CLONE structural triggers (dip_rej, dip_osc, dip_tsoup, dip_pdl, dip_fast)!
  - Pillar E:  0-External-Data Session Gap-Down Traps, Outside Engulfing Reversals, NR4/Inside-Bar
               Pullbacks & Double-Trend (EMA50+EMA200) Pullbacks.

STRICT ANTI-WINNER'S-CURSE KEŞİF GUARDS (100% < 2022-01-01 ONLY!):
  - Physically truncates ALL M1 feeds, NAS100 1m, AND all 4 deep_aux schedules to < 2022-01-01!
  - n_kesif >= 48, WR >= 72.0%, avgR >= +0.035, PF >= 1.35, H1>0 & H2>0, P >= 0.90, ex5 > 0,
    1.5x stress >= +0.018, 3/3 KEŞİF SL-plateau, KEŞİF E169 TriggerPay >= +0.022R,
    Dual-Broker KEŞİF (PEP >= +0.010R, (EU>0 | FR>0) & avg(EU,FR) >= +0.015R),
    Orthogonality: max|rho_core8| <= 0.28 & max|rho_all10| <= 0.30!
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
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
ek10_mod = SourceFileLoader("ek10_mod", str(Path(__file__).resolve().parent / "27_kesif_ek10_macro_and_tsml.py")).load_module()
ek11_mod = SourceFileLoader("ek11_mod", str(Path(__file__).resolve().parent / "30_kesif_ek11_deep_paradigms.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def run_dx08(m1: eng.M1Data, d1: pd.DataFrame, ndx: fe11.CrossM1, deep_aux: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Canonical runner for newly locked DX-08 (EK11_XETRA_2B_PB_CURVE_STEEP_DIP_DYN_PREVH)."""
    df = fe11.build_tf_ek11(m1, d1, ndx, deep_aux, "XETRA_2B")
    ec = ek11_mod.precompute_exits_ek11(df)
    smap = {s[0]: s[4] for s in ek11_mod.get_signals_ek11("XETRA_2B", df)}
    atr = df["d1_atr14"].to_numpy(float)
    idx = np.flatnonzero(smap["PB_CURVE_STEEP_DIP"] & np.isfinite(atr) & (atr > 0.0005 * df["c"].to_numpy(float)))
    return ek11_mod.run_exit_ek11(m1, df, ec, idx, ek11_mod.EX_MAP_EK11["DYN_PREVH"], 1.0, 1.0, False, 300)


def get_signals_ek12(tf: str, df: pd.DataFrame) -> list[tuple[str, str, bool, bool, np.ndarray, np.ndarray]]:
    """Return list of (sig_id, pillar, uses_ndx, uses_macro, mask, regime_mask)."""
    bull = df["d1_bull200"].to_numpy() == 1
    o = df["o"].to_numpy(float); h = df["h"].to_numpy(float)
    l = df["l"].to_numpy(float); c = df["c"].to_numpy(float)
    o_p1 = pd.Series(o).shift(1).to_numpy(float); h_p1 = pd.Series(h).shift(1).to_numpy(float)
    l_p1 = pd.Series(l).shift(1).to_numpy(float); c_p1 = pd.Series(c).shift(1).to_numpy(float)
    o_p2 = pd.Series(o).shift(2).to_numpy(float); c_p2 = pd.Series(c).shift(2).to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    atr = df["d1_atr14"].to_numpy(float)
    r2 = df["rsi2"].to_numpy(float); r4 = df["rsi4"].to_numpy(float)
    wr5 = df["willr5"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float)
    e10 = df["ema10"].to_numpy(float)
    stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
    cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    ll10 = df["ll10_prev"].to_numpy(float); pdl = df["pdl"].to_numpy(float)
    nr4 = df["nr4"].to_numpy(np.int8); ins = df["inside_bar"].to_numpy(np.int8)

    def _col(nm: str) -> np.ndarray:
        return df[nm].to_numpy(float) if nm in df.columns else np.full(len(df), np.nan)

    d1_e50 = _col("d1_ema50")

    dip_fast = (r2 < 25.0) | (wr5 < -80.0)
    dip_rej = (bbz < -0.90) & (ibs > 0.45)
    dip_osc = ((stk < 28.0) & (stk > std)) | ((cci_p1 < -100.0) & (cci > -100.0))
    dip_tsoup = (l < ll10) & (c > ll10) & (ibs > 0.40)
    dip_pdl = (l < pdl) & (c > pdl) & (ibs > 0.45)

    # Pillar A2: Calibrated Real-Time 1m NAS100 <-> DAX
    ndx_r2h = _col("ndx_r_2h"); dax_r2h = _col("dax_r_2h"); spr2h = _col("nd_spr_2h")
    ndx_r24 = _col("ndx_r_24h"); dax_r24 = _col("dax_r_24h"); spr24 = _col("nd_spr_24h")
    ndx_r5d = _col("ndx_r_120h"); spr5d = _col("nd_spr_120h")
    z_res = _col("nd_z_resid20"); z_res2 = _col("nd_z_resid2_20")

    # Pillar B2: New Untouched FRED + Vol/Breadth Macro
    stl_d4 = _col("stlfsi4_d4w"); stl_lt0 = _col("stlfsi4_lt0")
    icsa_d4 = _col("icsa_d4w"); icsa_lt = _col("icsa_lt_e60")
    t103_d10 = _col("t10y3m_d10")
    usd_r10 = _col("dtwexbgs_r10")
    nfci_d4 = _col("nfci_d4w")
    move_r5 = _col("move_r5"); move_gt = _col("move_gt_e20")
    vxn_r5 = _col("vxn_r5"); vxn_gt = _col("vxn_gt_e20"); vix_vxn = _col("vix_vxn")
    qqqe_gt = _col("qqqe_qqq_gt_e20")
    xlb_gt = _col("xlb_xlu_gt_e20")
    xle_gt = _col("xle_gt_e20")
    ief_r5 = _col("ief_shy_r5"); ief_gt = _col("ief_shy_gt_e20")

    return [
        # --- PILLAR A2: CALIBRATED 1M REAL-TIME NAS100 <-> DAX (n_kesif >= 48!) ---
        ("PA2_BETA_RES2_09",   "A2", True, False, bull & (z_res2 < -0.90) & (ibs > 0.40), bull),
        ("PA2_BETA_RES1_10",   "A2", True, False, bull & (z_res < -1.00) & (ibs > 0.35), bull),
        ("PA2_SPR5D_10",       "A2", True, False, bull & (spr5d > 0.010) & (ndx_r5d > 0.003) & ((r2 < 35.0) | ((ibs > 0.45) & (dax_r24 < 0.0))), bull),
        ("PA2_SPR24H_05_REJ",  "A2", True, False, bull & (spr24 > 0.005) & (ndx_r24 > 0.002) & ((ibs < 0.40) | (r2 < 35.0)), bull),
        ("PA2_USOPEN_03_REJ",  "A2", True, False, bull & (spr2h > 0.003) & (ndx_r2h > 0.001) & (dax_r2h < 0.0), bull),
        ("PA2_NDX_STRONG_DIP", "A2", True, False, bull & (ndx_r24 > 0.004) & dip_fast, bull & (ndx_r24 > 0.004)),
        ("PA2_NDX_STRONG_OSC", "A2", True, False, bull & (ndx_r24 > 0.003) & dip_osc, bull & (ndx_r24 > 0.003)),
        ("PA2_NDX_STRONG_PDL", "A2", True, False, bull & (ndx_r24 > 0.000) & dip_pdl, bull),

        # --- PILLAR B2: NEW FRED / VOL / BREADTH x NON-CLONE STRUCTURAL TRIGGERS ---
        ("PB2_STLFSI_DN_DIP",  "B2", False, True, bull & ((stl_d4 < -0.05) | (stl_lt0 == 1.0)) & dip_fast, bull),
        ("PB2_STLFSI_DN_REJ",  "B2", False, True, bull & (stl_d4 < -0.04) & dip_rej, bull & (stl_d4 < -0.04)),
        ("PB2_STLFSI_DN_OSC",  "B2", False, True, bull & (stl_lt0 == 1.0) & dip_osc, bull & (stl_lt0 == 1.0)),
        ("PB2_ICSA_DN_DIP",    "B2", False, True, bull & ((icsa_d4 < -3000.0) | (icsa_lt == 1.0)) & dip_fast, bull),
        ("PB2_ICSA_DN_REJ",    "B2", False, True, bull & (icsa_lt == 1.0) & dip_rej, bull & (icsa_lt == 1.0)),
        ("PB2_ICSA_DN_OSC",    "B2", False, True, bull & (icsa_lt == 1.0) & dip_osc, bull & (icsa_lt == 1.0)),
        ("PB2_T10Y3M_STP_DIP", "B2", False, True, bull & (t103_d10 > 0.03) & dip_fast, bull),
        ("PB2_T10Y3M_STP_OSC", "B2", False, True, bull & (t103_d10 > 0.02) & dip_osc, bull & (t103_d10 > 0.02)),
        ("PB2_USD_BROAD_DIP",  "B2", False, True, bull & (usd_r10 > 0.003) & dip_fast, bull & (usd_r10 > 0.003)),
        ("PB2_USD_BROAD_OSC",  "B2", False, True, bull & (usd_r10 > 0.002) & dip_osc, bull & (usd_r10 > 0.002)),
        ("PB2_NFCI_REJ",       "B2", False, True, bull & (nfci_d4 < -0.015) & dip_rej, bull & (nfci_d4 < -0.015)),
        ("PB2_NFCI_OSC",       "B2", False, True, bull & (nfci_d4 < -0.015) & dip_osc, bull & (nfci_d4 < -0.015)),
        ("PB2_NFCI_TSOUP",     "B2", False, True, bull & (nfci_d4 < -0.010) & dip_tsoup, bull & (nfci_d4 < -0.010)),
        ("PB2_NFCI_PDL",       "B2", False, True, bull & (nfci_d4 < -0.010) & dip_pdl, bull & (nfci_d4 < -0.010)),
        ("PB2_MOVE_OSC",       "B2", False, True, bull & ((move_r5 < -0.03) | (move_gt == 0.0)) & dip_osc, bull),
        ("PB2_MOVE_PDL",       "B2", False, True, bull & (move_gt == 0.0) & dip_pdl, bull & (move_gt == 0.0)),
        ("PB2_VXN_DN_DIP",     "B2", False, True, bull & ((vxn_r5 < -0.03) | (vxn_gt == 0.0)) & dip_fast, bull),
        ("PB2_VXN_DN_OSC",     "B2", False, True, bull & (vxn_gt == 0.0) & dip_osc, bull & (vxn_gt == 0.0)),
        ("PB2_VIX_VXN_DIP",    "B2", False, True, bull & (vix_vxn < 0.80) & dip_fast, bull & (vix_vxn < 0.80)),
        ("PB2_QQQE_BR_DIP",    "B2", False, True, bull & (qqqe_gt == 1.0) & dip_fast, bull & (qqqe_gt == 1.0)),
        ("PB2_QQQE_BR_OSC",    "B2", False, True, bull & (qqqe_gt == 1.0) & dip_osc, bull & (qqqe_gt == 1.0)),
        ("PB2_XLB_XLU_DIP",    "B2", False, True, bull & (xlb_gt == 1.0) & dip_fast, bull & (xlb_gt == 1.0)),
        ("PB2_XLB_XLU_OSC",    "B2", False, True, bull & (xlb_gt == 1.0) & dip_osc, bull & (xlb_gt == 1.0)),
        ("PB2_XLE_DN_DIP",     "B2", False, True, bull & (xle_gt == 0.0) & dip_fast, bull & (xle_gt == 0.0)),
        ("PB2_XLE_DN_OSC",     "B2", False, True, bull & (xle_gt == 0.0) & dip_osc, bull & (xle_gt == 0.0)),
        ("PB2_IEF_SHY_OSC",    "B2", False, True, bull & ((ief_r5 > 0.002) | (ief_gt == 1.0)) & dip_osc, bull),

        # --- PILLAR E: 0 EXTERNAL DATA SESSION GAP-TRAP & STRUCTURAL PRICE ACTION ---
        ("PE_GAP_DN_REJ",      "E", False, False, bull & (o < c_p1 - 0.25 * atr) & (ibs > 0.55), bull),
        ("PE_GAP_DN_FILL",     "E", False, False, bull & (o < c_p1 - 0.20 * atr) & (c > o) & (r2 < 45.0), bull),
        ("PE_OUTSIDE_REV",     "E", False, False, bull & (l < l_p1) & (h > h_p1) & (c > o) & (ibs > 0.60) & (c_p1 < o_p1), bull),
        ("PE_NR4_PULL",        "E", False, False, bull & (nr4 == 1) & (c < e10) & (ibs > 0.45), bull),
        ("PE_INSIDE_REJ",      "E", False, False, bull & (ins == 1) & (c < e10) & (ibs > 0.55), bull),
        ("PE_DBL_TREND_R4",    "E", False, False, bull & (c > d1_e50) & (r4 < 25.0) & (ibs > 0.40), bull & (c > d1_e50)),
        ("PE_2RED_BULL_BAR",   "E", False, False, bull & (c_p1 < o_p1) & (c_p2 < o_p2) & (c > o) & (ibs > 0.55), bull),
    ]


def main() -> None:
    print("=== EK-12 FINAL DEEP KEŞİF SCAN (< 2022-01-01): ANCHORED vs ALL 10 (INCL. DX-08!) ===")
    t_cut = eng.T_TEST_START

    m1_dk = ek11_mod._trunc_m1(eng.load_dax_duka_m1(2018), t_cut)
    m1_pep = ek11_mod._trunc_m1(eng.load_mt5_eu_m1("GER40", 2020), t_cut)
    m1_eu = ek11_mod._trunc_m1(t12_mod.load_mt5_eu_clean("EUSTX50", 2017), t_cut)
    m1_fr = ek11_mod._trunc_m1(t12_mod.load_mt5_eu_clean("FRA40", 2017), t_cut)
    ndx_k = fe11.load_nas100_m1(t_cut=t_cut)
    deep_aux_k = fe11.load_deep_aux(t_cut=t_cut)
    aux_legacy = eng.load_daily_aux()
    aux_legacy_k = aux_legacy[aux_legacy["avail_t"] < t_cut].reset_index(drop=True)

    assert int(m1_dk.t[-1]) < t_cut and int(ndx_k.t_close[-1]) <= t_cut
    for k, col in [("us", "avail_t_us"), ("fred_d", "avail_t_fred_d"), ("fred_w", "avail_t_fred_w"), ("asia", "avail_t_asia")]:
        assert int(deep_aux_k[k][col].max()) <= t_cut

    d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, day_offset_sec=7200))
    d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, day_offset_sec=7200))

    # Build ALL 10 locked KEŞİF anchors (DX-01..08 + DX-S1..S2)
    core8_ids = list(g20_mod.CORE6) + ["DX_XETRA_BOND_2SM", "DX_XETRA2B_CURVE_PREVH"]
    locked10_ids = list(g20_mod.ALL8) + ["DX_XETRA_BOND_2SM", "DX_XETRA2B_CURVE_PREVH"]
    locked_s: dict[str, pd.Series] = {}
    for sid in g20_mod.ALL8:
        tr_l, _ = g20_mod.run_dx(m1_dk, sid, d1_override=d1_dk)
        locked_s[sid] = eng.daily_pnl_series(tr_l, eng.T_KESIF_START, eng.T_TEST_START)
    tr_dx7 = ek10_mod.run_dx07(m1_dk, d1_dk, aux_legacy_k)
    locked_s["DX_XETRA_BOND_2SM"] = eng.daily_pnl_series(tr_dx7, eng.T_KESIF_START, eng.T_TEST_START)
    tr_dx8 = run_dx08(m1_dk, d1_dk, ndx_k, deep_aux_k)
    locked_s["DX_XETRA2B_CURVE_PREVH"] = eng.daily_pnl_series(tr_dx8, eng.T_KESIF_START, eng.T_TEST_START)
    print(f"Locked 10 KEŞİF anchors built (incl. DX-07 n_k={len(tr_dx7)}, DX-08 n_k={len(tr_dx8)}).")

    tfs = ["XETRA_D1", "XETRA_2B", "XETRA_3B", "NY1630_D1", "NY1530_D1", "H4X", "H6X", "H8", "H8X", "RB40", "RB50", "RB60"]
    session_tfs = {"XETRA_D1", "XETRA_2B", "NY1630_D1", "NY1530_D1"}

    candidates = []
    n_tested = 0
    for tf in tfs:
        df_dk = fe11.build_tf_ek11(m1_dk, d1_dk, ndx_k, deep_aux_k, tf)
        ec_dk = ek11_mod.precompute_exits_ek11(df_dk)
        sigs_dk = get_signals_ek12(tf, df_dk)
        atr_dk = df_dk["d1_atr14"].to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        valid_atr = np.isfinite(atr_dk) & (atr_dk > min_sd)

        exits_tf = [e for e in ek11_mod.EXITS_EK11 if (e[4] != "TIMED") or (tf in session_tfs) or (e[0] in ("HOLD_24H_CL", "HOLD_48H_CL"))]
        reg_cache: dict[tuple, float] = {}
        tf_hits = []

        for sname, pillar, u_ndx, u_mac, mask, reg_mask in sigs_dk:
            idx = np.flatnonzero(mask & valid_atr)
            if len(idx) < 48:
                continue
            reg_key = (sname if (u_mac or sname in ("PA2_NDX_STRONG_DIP", "PA2_NDX_STRONG_OSC", "PE_DBL_TREND_R4")) else "BULL")
            for ex_spec in exits_tf:
                n_tested += 1
                tr = ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, False, 300)
                if len(tr) < 48:
                    continue
                sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=600)
                if sk["n"] < 48 or sk["wr"] < 0.720 or sk["avg_r"] < 0.035 or sk["pf"] < 1.35:
                    continue
                if sk["h1_r"] <= 0.0 or sk["h2_r"] <= 0.0 or sk["p_ev"] < 0.90 or sk["ex5_r"] <= 0.0:
                    continue

                tr_s = ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, False, 300)
                sk_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=200)
                if sk_s["avg_r"] < 0.018:
                    continue

                sl0 = ex_spec[2]
                ex_lo = (ex_spec[0], ex_spec[1], round(sl0 - 0.3, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                ex_hi = (ex_spec[0], ex_spec[1], round(sl0 + 0.3, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                r_lo = eng.eval_trades(ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_lo, 1.0, 1.0, False, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)["avg_r"]
                r_hi = eng.eval_trades(ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_hi, 1.0, 1.0, False, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)["avg_r"]
                if r_lo <= 0.015 or r_hi <= 0.015:
                    continue

                rk = (reg_key, ex_spec[0])
                if rk not in reg_cache:
                    r_idx = np.flatnonzero(reg_mask & valid_atr)
                    r_idx = r_idx[::max(1, len(r_idx) // 600)]
                    reg_cache[rk] = eng.eval_trades(
                        ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, r_idx, ex_spec, 1.0, 1.0, False, 300),
                        eng.T_KESIF_START, eng.T_TEST_START, n_boot=100,
                    )["avg_r"]
                trig_pay = sk["avg_r"] - reg_cache[rk]
                if trig_pay < 0.022:
                    continue

                s_k = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {lid: eng.corr_active_days(s_k, locked_s[lid]) for lid in locked10_ids}
                max_c8 = max(abs(rhos[lid]) for lid in core8_ids)
                max_a10 = max(abs(v) for v in rhos.values())
                if max_c8 > 0.28 or max_a10 > 0.30:
                    continue

                tf_hits.append({
                    "id": f"EK12_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "pillar": pillar, "uses_ndx": u_ndx, "uses_macro": u_mac,
                    "exit": ex_spec[0], "sl_m": sl0, "mh": ex_spec[3],
                    "k_n": sk["n"], "k_wr": sk["wr"], "k_r": sk["avg_r"], "k_pf": sk["pf"],
                    "k_p": sk["p_ev"], "k_sh": sk["sharpe"], "k_str": sk_s["avg_r"],
                    "k_plat_min": round(min(r_lo, sk["avg_r"], r_hi), 4),
                    "k_trig_pay": round(trig_pay, 4),
                    "max_rho_c8": round(max_c8, 3), "max_rho_a10": round(max_a10, 3),
                    "_ser": s_k,
                })

        if not tf_hits:
            print(f"  TF {tf:9s}: 0 pre-broker hits")
            continue

        df_pep = fe11.build_tf_ek11(m1_pep, d1_pep, ndx_k, deep_aux_k, tf)
        ec_pep = ek11_mod.precompute_exits_ek11(df_pep)
        sm_pep = {s[0]: s[4] for s in get_signals_ek12(tf, df_pep)}

        df_eu = fe11.build_tf_ek11(m1_eu, d1_eu, ndx_k, deep_aux_k, tf)
        ec_eu = ek11_mod.precompute_exits_ek11(df_eu)
        sm_eu = {s[0]: s[4] for s in get_signals_ek12(tf, df_eu)}

        df_fr = fe11.build_tf_ek11(m1_fr, d1_fr, ndx_k, deep_aux_k, tf)
        ec_fr = ek11_mod.precompute_exits_ek11(df_fr)
        sm_fr = {s[0]: s[4] for s in get_signals_ek12(tf, df_fr)}

        def _ev_sub(fm, fdf, fec, fmask, ex_spec):
            fatr = fdf["d1_atr14"].to_numpy(float)
            fidx = np.flatnonzero(fmask & np.isfinite(fatr) & (fatr > 0.0005 * fdf["c"].to_numpy(float)))
            ftr = ek11_mod.run_exit_ek11(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, False, 300)
            return eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)

        n_pass_tf = 0
        for h in tf_hits:
            ex_spec = ek11_mod.EX_MAP_EK11[h["exit"]]
            sp = _ev_sub(m1_pep, df_pep, ec_pep, sm_pep[h["sig"]], ex_spec)
            se = _ev_sub(m1_eu, df_eu, ec_eu, sm_eu[h["sig"]], ex_spec)
            sf = _ev_sub(m1_fr, df_fr, ec_fr, sm_fr[h["sig"]], ex_spec)
            eu_avg = 0.5 * (se["avg_r"] + sf["avg_r"])
            if sp["avg_r"] < 0.010 or not ((se["avg_r"] > 0.0 or sf["avg_r"] > 0.0) and eu_avg >= 0.015):
                continue
            h["k_pep_n"] = sp["n"]; h["k_pep_r"] = sp["avg_r"]
            h["k_eu_r"] = se["avg_r"]; h["k_fr_r"] = sf["avg_r"]
            h["robust_score"] = round(min(h["k_str"], h["k_pep_r"], eu_avg, h["k_plat_min"]) + 0.5 * h["k_trig_pay"], 5)
            candidates.append(h)
            n_pass_tf += 1
        print(f"  TF {tf:9s}: pre-broker={len(tf_hits):3d} -> dual-broker KEŞİF PASS={n_pass_tf:3d}")

    print(f"\nTotal EK-12 KEŞİF evaluations: {n_tested:,} | Dual-Broker KEŞİF PASS: {len(candidates)}")

    candidates.sort(key=lambda x: (-x["robust_score"], -x["k_plat_min"], -x["k_n"]))
    shortlist = []
    sel_ser = []
    pillar_cnt = {"A2": 0, "B2": 0, "E": 0}
    sig_cnt: dict[str, int] = {}

    for h in candidates:
        if len(shortlist) >= 24:
            break
        if sig_cnt.get(h["sig"], 0) >= 2:
            continue
        if pillar_cnt[h["pillar"]] >= 10:
            continue
        if any(abs(eng.corr_active_days(h["_ser"], ss)) > 0.35 for ss in sel_ser):
            continue
        rec = {k: v for k, v in h.items() if k != "_ser"}
        shortlist.append(rec)
        sel_ser.append(h["_ser"])
        pillar_cnt[h["pillar"]] += 1
        sig_cnt[h["sig"]] = sig_cnt.get(h["sig"], 0) + 1

    print(f"\nFROZEN EK-12 SHORTLIST ({len(shortlist)} orthogonal candidates; pillars={pillar_cnt}):")
    for r in shortlist:
        print(
            f"  [{r['pillar']:2s}] {r['id']:42s} n={r['k_n']:3d} WR={100*r['k_wr']:5.1f}% R={r['k_r']:+.3f} "
            f"PF={r['k_pf']:4.2f} P={r['k_p']:.3f} str={r['k_str']:+.3f} plat={r['k_plat_min']:+.3f} "
            f"tp={r['k_trig_pay']:+.3f} PEP={r['k_pep_r']:+.3f} EU/FR={r['k_eu_r']:+.3f}/{r['k_fr_r']:+.3f} r10={r['max_rho_a10']:.2f}"
        )

    out_payload = {
        "n_evaluated": n_tested,
        "n_dual_broker_pass": len(candidates),
        "pillar_counts": pillar_cnt,
        "frozen_shortlist": shortlist,
    }
    (OUT / "kesif_ek12_hits.json").write_text(json.dumps(out_payload, indent=2))
    print(f"\nSaved -> {OUT / 'kesif_ek12_hits.json'}")


if __name__ == "__main__":
    main()

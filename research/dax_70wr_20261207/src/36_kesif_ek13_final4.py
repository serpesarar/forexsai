"""EK-13 FINAL RESEARCH KEŞİF SCAN (STRICTLY < 2022-01-01, PHYSICALLY TRUNCATED!):
Hunt for 4 MORE highest-profitability orthogonal >= 70% WR DAX candidates anchored strictly
against ALL 12 locked strategies (DX-01..09 + DX-S1..S3):
  - Pillar F: Institutional Positioning & Dealer Gamma (CFTC TFF +7d, SqueezeMetrics Positive GEX)
  - Pillar G: Disaggregated Fed Liquidity (TGA drain +7d, RRP drain +46h, WALCL +7d, DFF +46h),
              SVXY Vol-Carry, 30Y-5Y Curve (TYX-FVX), JPY Carry, ZN_F/ZB_F Treasury Futures, XLK/XLP, XLV/XLU, XLRE/XLU
  - Pillar H: 0-External-Data Multi-Timeframe D1 Pullback + Intraday Reversal (MTF Dip-Inside-Dip) + Post-OPEX / Mon-Wed!

Strict < 2022-01-01 KEŞİF Guards:
  n_kesif >= 48, WR >= 72.0%, avgR >= +0.040, PF >= 1.40, H1>0 & H2>0, P >= 0.90, ex5 > 0,
  1.5x stress >= +0.020, 3/3 KEŞİF SL-plateau (> +0.015), E169 TriggerPay >= +0.025R,
  Dual-Broker KEŞİF (PEP >= +0.015R, (EU>0 | FR>0) & avg(EU,FR) >= +0.018R),
  Orthogonality vs ALL 12 locked: max|rho_core9| <= 0.28, max|rho_all12| <= 0.30!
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
import features_ek13_final4 as fe13

t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
ek7_mod = SourceFileLoader("ek7_mod", str(Path(__file__).resolve().parent / "21_kesif_ek7_new_clocks_and_mechs.py")).load_module()
a29_mod = SourceFileLoader("a29_mod", str(Path(__file__).resolve().parent / "29_zero_leakage_audit_dx9.py")).load_module()
ek11_mod = SourceFileLoader("ek11_mod", str(Path(__file__).resolve().parent / "30_kesif_ek11_deep_paradigms.py")).load_module()
a34_mod = SourceFileLoader("a34_mod", str(Path(__file__).resolve().parent / "34_zero_leakage_audit_final.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


EXITS_EK13 = [
    ("DYN_PREVH",   1, 1.8, 168.0, "DYN", None),
    ("DYN_HIGH2",   1, 1.8, 168.0, "DYN", None),
    ("DYN_HH3",     1, 1.8, 168.0, "DYN", None),
    ("DYN_HH5",     1, 1.8, 168.0, "DYN", None),
    ("DYN_HH7",     1, 2.0, 168.0, "DYN", None),
    ("DYN_EMA5",    1, 1.8, 144.0, "DYN", None),
    ("DYN_MID10",   1, 1.8, 168.0, "DYN", None),
    ("DYN_RSI70",   1, 1.8, 144.0, "DYN", None),
    ("TWOSTAGE",    1, 1.4, 120.0, "2S",  (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
    ("TWOSTAGE_M",  1, 1.6, 144.0, "2S",  (1.20, 0.45, 0.15, 0.50, 0.80, 0.50)),
    ("TWOSTAGE_L",  1, 1.8, 168.0, "2S",  (1.25, 0.45, 0.15, 0.50, 0.85, 0.55)),
    ("TWOSTAGE_XL", 1, 2.0, 168.0, "2S",  (1.40, 0.50, 0.15, 0.50, 0.90, 0.55)),
]
EX_MAP_EK13 = {e[0]: e for e in EXITS_EK13}


def get_signals_ek13(tf: str, df: pd.DataFrame) -> list[tuple[str, str, bool, np.ndarray, np.ndarray]]:
    """Return list of (sig_id, pillar, uses_macro, mask, regime_mask)."""
    bull = df["d1_bull200"].to_numpy() == 1
    o = df["o"].to_numpy(float); l = df["l"].to_numpy(float); c = df["c"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    r2 = df["rsi2"].to_numpy(float); r4 = df["rsi4"].to_numpy(float)
    wr5 = df["willr5"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float)
    stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
    cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    ll10 = df["ll10_prev"].to_numpy(float); pdl = df["pdl"].to_numpy(float)

    def _col(nm: str) -> np.ndarray:
        return df[nm].to_numpy(float) if nm in df.columns else np.full(len(df), np.nan)

    dip_fast = (r2 < 25.0) | (wr5 < -80.0)
    dip_rej = (bbz < -0.90) & (ibs > 0.45)
    dip_osc = ((stk < 28.0) & (stk > std)) | ((cci_p1 < -100.0) & (cci > -100.0))
    dip_tsoup = (l < ll10) & (c > ll10) & (ibs > 0.40)
    dip_pdl = (l < pdl) & (c > pdl) & (ibs > 0.45)

    # Pillar F: CFTC TFF & SqueezeMetrics GEX
    gex_pos = _col("gex_pos"); gex_gt = _col("gex_gt_e20"); dix13 = _col("dix13")
    am_gt = _col("cftc_am_gt_e12"); am_d4 = _col("cftc_am_d4w")
    lev_gt = _col("cftc_lev_gt_e12"); lev_d4 = _col("cftc_lev_d4w")
    dlr_lt = _col("cftc_dlr_lt_e12")

    # Pillar G: Disaggregated Fed Liquidity, Vol-Carry, Long Curve, JPY, Treasury Futures, Sectors
    tga_lt = _col("tga_lt_e10w"); tga_d4 = _col("tga_d4w")
    rrp_lt = _col("rrp_lt_e20"); rrp_d10 = _col("rrp_d10")
    wal_gt = _col("walcl_gt_e10w"); wal_d4 = _col("walcl_d4w")
    dff_nh = _col("dff_not_hiking")
    svxy_gt = _col("svxy_gt_e20"); svxy_r5 = _col("svxy_r5")
    c305_d10 = _col("c30y5y_d10"); c305_gt = _col("c30y5y_gt_e20")
    jpy_gt = _col("jpy_gt_e20"); jpy_r5 = _col("jpy_r5")
    zn_r5 = _col("zn_r5"); zb_r5 = _col("zb_r5")
    xlk_gt = _col("xlk_xlp_gt_e20"); xlv_gt = _col("xlv_xlu_gt_e20"); xlre_gt = _col("xlre_xlu_gt_e20")

    # Pillar H: 0-External-Data MTF D1 Pullback + Post-OPEX / Mon-Wed
    d1_r2 = _col("mtf_d1_rsi2"); d1_ibs = _col("mtf_d1_ibs"); d1_be10 = _col("mtf_d1_below_e10")
    d1_pull = (d1_r2 < 35.0) | (d1_ibs < 0.35) | (d1_be10 == 1.0)
    post_opex = df["is_post_opex"].to_numpy(np.int8) == 1
    mon_wed = df["is_mon_wed"].to_numpy(np.int8) == 1

    return [
        # --- PILLAR F: INSTITUTIONAL CFTC TFF & DEALER GAMMA (GEX) ---
        ("PF_GEX_POS_DIP",    "F", True, bull & (gex_pos == 1.0) & dip_fast, bull & (gex_pos == 1.0)),
        ("PF_GEX_POS_REJ",    "F", True, bull & (gex_pos == 1.0) & dip_rej,  bull & (gex_pos == 1.0)),
        ("PF_GEX_POS_OSC",    "F", True, bull & (gex_pos == 1.0) & dip_osc,  bull & (gex_pos == 1.0)),
        ("PF_GEX_GT20_DIP",   "F", True, bull & (gex_gt == 1.0) & dip_fast,  bull & (gex_gt == 1.0)),
        ("PF_GEX_GT20_REJ",   "F", True, bull & (gex_gt == 1.0) & dip_rej,   bull & (gex_gt == 1.0)),
        ("PF_GEX_DIX_DIP",    "F", True, bull & (gex_pos == 1.0) & (dix13 > 0.42) & dip_fast, bull & (gex_pos == 1.0)),
        ("PF_CFTC_AM_DIP",    "F", True, bull & ((am_gt == 1.0) | (am_d4 > 0.005)) & dip_fast, bull),
        ("PF_CFTC_AM_REJ",    "F", True, bull & (am_gt == 1.0) & dip_rej,    bull & (am_gt == 1.0)),
        ("PF_CFTC_AM_OSC",    "F", True, bull & (am_gt == 1.0) & dip_osc,    bull & (am_gt == 1.0)),
        ("PF_CFTC_LEV_DIP",   "F", True, bull & ((lev_gt == 1.0) | (lev_d4 > 0.005)) & dip_fast, bull),
        ("PF_CFTC_LEV_REJ",   "F", True, bull & (lev_gt == 1.0) & dip_rej,   bull & (lev_gt == 1.0)),
        ("PF_CFTC_LEV_OSC",   "F", True, bull & (lev_gt == 1.0) & dip_osc,   bull & (lev_gt == 1.0)),
        ("PF_CFTC_DLR_DIP",   "F", True, bull & (dlr_lt == 1.0) & dip_fast,  bull & (dlr_lt == 1.0)),

        # --- PILLAR G: DISAGGREGATED FED LIQUIDITY, VOL-CARRY, LONG CURVE, JPY, ZN/ZB ---
        ("PG_TGA_DRAIN_DIP",  "G", True, bull & ((tga_lt == 1.0) | (tga_d4 < -10000.0)) & dip_fast, bull),
        ("PG_TGA_DRAIN_REJ",  "G", True, bull & (tga_lt == 1.0) & dip_rej,   bull & (tga_lt == 1.0)),
        ("PG_TGA_DRAIN_OSC",  "G", True, bull & (tga_lt == 1.0) & dip_osc,   bull & (tga_lt == 1.0)),
        ("PG_RRP_DRAIN_DIP",  "G", True, bull & ((rrp_lt == 1.0) | (rrp_d10 < -10.0)) & dip_fast, bull),
        ("PG_RRP_DRAIN_REJ",  "G", True, bull & (rrp_lt == 1.0) & dip_rej,   bull & (rrp_lt == 1.0)),
        ("PG_WALCL_UP_DIP",   "G", True, bull & ((wal_gt == 1.0) | (wal_d4 > 0.0)) & dip_fast, bull),
        ("PG_WALCL_UP_REJ",   "G", True, bull & (wal_gt == 1.0) & dip_rej,   bull & (wal_gt == 1.0)),
        ("PG_DFF_PAUSE_REJ",  "G", True, bull & (dff_nh == 1.0) & dip_rej,   bull & (dff_nh == 1.0)),
        ("PG_DFF_PAUSE_OSC",  "G", True, bull & (dff_nh == 1.0) & dip_osc,   bull & (dff_nh == 1.0)),
        ("PG_SVXY_CARRY_DIP", "G", True, bull & ((svxy_gt == 1.0) | (svxy_r5 > 0.01)) & dip_fast, bull),
        ("PG_SVXY_CARRY_REJ", "G", True, bull & (svxy_gt == 1.0) & dip_rej,  bull & (svxy_gt == 1.0)),
        ("PG_SVXY_CARRY_OSC", "G", True, bull & (svxy_gt == 1.0) & dip_osc,  bull & (svxy_gt == 1.0)),
        ("PG_C30Y5Y_STP_DIP", "G", True, bull & ((c305_d10 > 0.03) | (c305_gt == 1.0)) & dip_fast, bull),
        ("PG_C30Y5Y_STP_REJ", "G", True, bull & (c305_d10 > 0.03) & dip_rej, bull & (c305_d10 > 0.03)),
        ("PG_JPY_CARRY_DIP",  "G", True, bull & ((jpy_gt == 1.0) | (jpy_r5 > 0.004)) & dip_fast, bull),
        ("PG_JPY_CARRY_REJ",  "G", True, bull & (jpy_gt == 1.0) & dip_rej,   bull & (jpy_gt == 1.0)),
        ("PG_ZNF_BOND_REJ",   "G", True, bull & ((zn_r5 > 0.002) | (zb_r5 > 0.004)) & dip_rej, bull),
        ("PG_ZNF_BOND_OSC",   "G", True, bull & ((zn_r5 > 0.002) | (zb_r5 > 0.004)) & dip_osc, bull),
        ("PG_XLK_XLP_REJ",    "G", True, bull & (xlk_gt == 1.0) & dip_rej,   bull & (xlk_gt == 1.0)),
        ("PG_XLV_XLU_DIP",    "G", True, bull & (xlv_gt == 1.0) & dip_fast,  bull & (xlv_gt == 1.0)),
        ("PG_XLRE_XLU_DIP",   "G", True, bull & (xlre_gt == 1.0) & dip_fast, bull & (xlre_gt == 1.0)),

        # --- PILLAR H: 0 EXTERNAL DATA MTF DIP-INSIDE-DIP & POST-OPEX ---
        ("PH_MTF_D1P_GREEN",  "H", False, bull & d1_pull & (c > o) & (ibs > 0.55) & (r4 < 45.0), bull & d1_pull),
        ("PH_MTF_D1P_REJ",    "H", False, bull & d1_pull & dip_rej,  bull & d1_pull),
        ("PH_MTF_D1P_OSC",    "H", False, bull & d1_pull & dip_osc,  bull & d1_pull),
        ("PH_MTF_D1P_TSOUP",  "H", False, bull & d1_pull & dip_tsoup, bull & d1_pull),
        ("PH_MTF_D1P_PDL",    "H", False, bull & d1_pull & dip_pdl,  bull & d1_pull),
        ("PH_POSTOPEX_DIP",   "H", False, bull & post_opex & dip_fast, bull & post_opex),
        ("PH_POSTOPEX_REJ",   "H", False, bull & post_opex & dip_rej,  bull & post_opex),
        ("PH_MONWED_REJ",     "H", False, bull & mon_wed & dip_rej,    bull & mon_wed),
        ("PH_MONWED_PDL",     "H", False, bull & mon_wed & dip_pdl,    bull & mon_wed),
    ]


def main() -> None:
    print("=== EK-13 FINAL DEEP KEŞİF SCAN (< 2022-01-01): ANCHORED vs ALL 12 LOCKED STRATEGIES ===")
    t_cut = eng.T_TEST_START

    m1_dk = ek11_mod._trunc_m1(eng.load_dax_duka_m1(2018), t_cut)
    m1_pep = ek11_mod._trunc_m1(eng.load_mt5_eu_m1("GER40", 2020), t_cut)
    m1_eu = ek11_mod._trunc_m1(t12_mod.load_mt5_eu_clean("EUSTX50", 2017), t_cut)
    m1_fr = ek11_mod._trunc_m1(t12_mod.load_mt5_eu_clean("FRA40", 2017), t_cut)
    aux13_k = fe13.load_ek13_aux(t_cut=t_cut)
    deep_aux_k = fe11.load_deep_aux(t_cut=t_cut)
    aux_legacy = eng.load_daily_aux()
    aux_legacy_k = aux_legacy[aux_legacy["avail_t"] < t_cut].reset_index(drop=True)

    assert int(m1_dk.t[-1]) < t_cut
    for k, col in [("us13", "avail_t_us13"), ("fd13", "avail_t_fd13"), ("fw13", "avail_t_fw13")]:
        assert int(aux13_k[k][col].max()) <= t_cut

    d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, 7200))
    d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, 7200))
    d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, 7200))
    d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, 7200))

    # Build ALL 12 locked KEŞİF anchors (DX-01..09 + DX-S1..S3)
    core9_ids = list(a29_mod.CORE7) + ["DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5"]
    locked12_ids = core9_ids + list(a29_mod.SNIPERS2) + ["DX_H8_ICSA_REJ_RSI70"]
    locked_s: dict[str, pd.Series] = {}
    for sid in a29_mod.FULL9:
        tr_l, _ = a29_mod.run_any_dx(m1_dk, sid, aux_legacy_k, d1_override=d1_dk)
        locked_s[sid] = eng.daily_pnl_series(tr_l, eng.T_KESIF_START, eng.T_TEST_START)
    for sid in ("DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5", "DX_H8_ICSA_REJ_RSI70"):
        tr_l, _ = a34_mod.run_ek11_dx(m1_dk, sid, deep_aux_k, d1_override=d1_dk)
        locked_s[sid] = eng.daily_pnl_series(tr_l, eng.T_KESIF_START, eng.T_TEST_START)
    print(f"Locked 12 KEŞİF anchors built ({len(locked_s)} strategies).")

    tfs = ["XETRA_D1", "XETRA_2B", "XETRA_3B", "NY1630_D1", "NY1530_D1", "H4X", "H6X", "H8", "H8X", "RB40", "RB50", "RB60"]
    candidates = []
    n_tested = 0

    for tf in tfs:
        df_dk = fe13.build_tf_ek13(m1_dk, d1_dk, aux13_k, tf)
        ec_dk = ek7_mod.precompute_exits_ek7(df_dk)
        sigs_dk = get_signals_ek13(tf, df_dk)
        atr_dk = df_dk["d1_atr14"].to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        valid_atr = np.isfinite(atr_dk) & (atr_dk > min_sd)

        reg_cache: dict[tuple, float] = {}
        tf_hits = []
        for sname, pillar, u_mac, mask, reg_mask in sigs_dk:
            if sname.startswith("PH_MTF") and tf in ("XETRA_D1", "NY1630_D1", "NY1530_D1"):
                continue  # MTF Dip-Inside-Dip is for intraday clocks!
            idx = np.flatnonzero(mask & valid_atr)
            if len(idx) < 48:
                continue
            for ex_spec in EXITS_EK13:
                n_tested += 1
                tr = ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, False, 300)
                if len(tr) < 48:
                    continue
                sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=500)
                if sk["n"] < 48 or sk["wr"] < 0.720 or sk["avg_r"] < 0.040 or sk["pf"] < 1.40:
                    continue
                if sk["h1_r"] <= 0.0 or sk["h2_r"] <= 0.0 or sk["p_ev"] < 0.90 or sk["ex5_r"] <= 0.0:
                    continue

                tr_s = ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, False, 300)
                sk_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=150)
                if sk_s["avg_r"] < 0.020:
                    continue

                sl0 = ex_spec[2]
                ex_lo = (ex_spec[0], ex_spec[1], round(sl0 - 0.3, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                ex_hi = (ex_spec[0], ex_spec[1], round(sl0 + 0.3, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                r_lo = eng.eval_trades(ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_lo, 1.0, 1.0, False, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)["avg_r"]
                r_hi = eng.eval_trades(ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, idx, ex_hi, 1.0, 1.0, False, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)["avg_r"]
                if r_lo <= 0.015 or r_hi <= 0.015:
                    continue

                rk = (sname, ex_spec[0])
                if rk not in reg_cache:
                    r_idx = np.flatnonzero(reg_mask & valid_atr)
                    r_idx = r_idx[::max(1, len(r_idx) // 600)]
                    reg_cache[rk] = eng.eval_trades(
                        ek11_mod.run_exit_ek11(m1_dk, df_dk, ec_dk, r_idx, ex_spec, 1.0, 1.0, False, 300),
                        eng.T_KESIF_START, eng.T_TEST_START, n_boot=100,
                    )["avg_r"]
                trig_pay = sk["avg_r"] - reg_cache[rk]
                if trig_pay < 0.025:
                    continue

                s_k = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {lid: eng.corr_active_days(s_k, locked_s[lid]) for lid in locked12_ids}
                max_c9 = max(abs(rhos[lid]) for lid in core9_ids)
                max_a12 = max(abs(v) for v in rhos.values())
                if max_c9 > 0.28 or max_a12 > 0.30:
                    continue

                tf_hits.append({
                    "id": f"EK13_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "pillar": pillar, "uses_macro": u_mac,
                    "exit": ex_spec[0], "sl_m": sl0, "mh": ex_spec[3],
                    "k_n": sk["n"], "k_wr": sk["wr"], "k_r": sk["avg_r"], "k_sum_r": sk["sum_r"],
                    "k_pf": sk["pf"], "k_p": sk["p_ev"], "k_sh": sk["sharpe"], "k_str": sk_s["avg_r"],
                    "k_plat_min": round(min(r_lo, sk["avg_r"], r_hi), 4),
                    "k_trig_pay": round(trig_pay, 4),
                    "max_rho_c9": round(max_c9, 3), "max_rho_a12": round(max_a12, 3),
                    "_ser": s_k,
                })

        if not tf_hits:
            print(f"  TF {tf:9s}: 0 pre-broker hits")
            continue

        df_pep = fe13.build_tf_ek13(m1_pep, d1_pep, aux13_k, tf)
        ec_pep = ek7_mod.precompute_exits_ek7(df_pep)
        sm_pep = {s[0]: s[3] for s in get_signals_ek13(tf, df_pep)}

        df_eu = fe13.build_tf_ek13(m1_eu, d1_eu, aux13_k, tf)
        ec_eu = ek7_mod.precompute_exits_ek7(df_eu)
        sm_eu = {s[0]: s[3] for s in get_signals_ek13(tf, df_eu)}

        df_fr = fe13.build_tf_ek13(m1_fr, d1_fr, aux13_k, tf)
        ec_fr = ek7_mod.precompute_exits_ek7(df_fr)
        sm_fr = {s[0]: s[3] for s in get_signals_ek13(tf, df_fr)}

        def _ev_sub(fm, fdf, fec, fmask, ex_spec):
            fatr = fdf["d1_atr14"].to_numpy(float)
            fidx = np.flatnonzero(fmask & np.isfinite(fatr) & (fatr > 0.0005 * fdf["c"].to_numpy(float)))
            ftr = ek11_mod.run_exit_ek11(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, False, 300)
            return eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)

        n_pass_tf = 0
        for h in tf_hits:
            ex_spec = EX_MAP_EK13[h["exit"]]
            sp = _ev_sub(m1_pep, df_pep, ec_pep, sm_pep[h["sig"]], ex_spec)
            se = _ev_sub(m1_eu, df_eu, ec_eu, sm_eu[h["sig"]], ex_spec)
            sf = _ev_sub(m1_fr, df_fr, ec_fr, sm_fr[h["sig"]], ex_spec)
            eu_avg = 0.5 * (se["avg_r"] + sf["avg_r"])
            if sp["avg_r"] < 0.015 or not ((se["avg_r"] > 0.0 or sf["avg_r"] > 0.0) and eu_avg >= 0.018):
                continue
            h["k_pep_n"] = sp["n"]; h["k_pep_r"] = sp["avg_r"]
            h["k_eu_r"] = se["avg_r"]; h["k_fr_r"] = sf["avg_r"]
            # Highest profitability x multi-source robustness score!
            h["robust_score"] = round(
                min(h["k_str"], h["k_pep_r"], eu_avg, h["k_plat_min"]) + 0.5 * h["k_r"] + 0.4 * h["k_trig_pay"],
                5,
            )
            candidates.append(h)
            n_pass_tf += 1
        print(f"  TF {tf:9s}: pre-broker={len(tf_hits):3d} -> dual-broker KEŞİF PASS={n_pass_tf:3d}")

    print(f"\nTotal EK-13 KEŞİF evaluations: {n_tested:,} | Dual-Broker KEŞİF PASS: {len(candidates)}")
    candidates.sort(key=lambda x: (-x["robust_score"], -x["k_sum_r"], -x["k_plat_min"]))

    shortlist = []
    sel_ser = []
    pillar_cnt = {"F": 0, "G": 0, "H": 0}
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

    print(f"\nFROZEN EK-13 SHORTLIST ({len(shortlist)} orthogonal candidates; pillars={pillar_cnt}):")
    for r in shortlist:
        print(
            f"  [{r['pillar']}] {r['id']:44s} n={r['k_n']:3d} WR={100*r['k_wr']:5.1f}% R={r['k_r']:+.3f}({r['k_sum_r']:+5.1f}R) "
            f"PF={r['k_pf']:4.2f} P={r['k_p']:.3f} plat={r['k_plat_min']:+.3f} tp={r['k_trig_pay']:+.3f} "
            f"PEP={r['k_pep_r']:+.3f} EU/FR={r['k_eu_r']:+.3f}/{r['k_fr_r']:+.3f} r12={r['max_rho_a12']:.2f}"
        )

    out_payload = {
        "n_evaluated": n_tested,
        "n_dual_broker_pass": len(candidates),
        "pillar_counts": pillar_cnt,
        "frozen_shortlist": shortlist,
    }
    (OUT / "kesif_ek13_hits.json").write_text(json.dumps(out_payload, indent=2))
    print(f"\nSaved -> {OUT / 'kesif_ek13_hits.json'}")


if __name__ == "__main__":
    main()

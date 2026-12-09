"""EK-9 KEŞİF ONLY (STRICTLY < 2022-01-01):
Three Orthogonal Pillars for 3 Extra Full 6/6 Champions (DX-07, DX-08, DX-09):
  - Pillar 1 (Macro/Cross-Asset, avail_t=22:00 UTC): VIX contango/drop, Bund/TLT rally, Weak EUR, US Lead, Oil relief, Credit risk-on, SAP lead, Oct-Apr
  - Pillar 2 (Pure Price-Action, 0 External Data): Liquid session clocks (NY1630_D1, D1_2100, XETRA_D1, XETRA_2B, H4X, H8X, H12X, RB42, RB58, RB85)
  - Pillar 3 (All-Regime, NO D1>EMA200): Unconditional Panic V-Bounce & Parabolic Overbought SHORT
Strict KEŞİF Guards (< 2022-01-01 ONLY): n_kesif >= 48, 3/3 SL-plateau, E169 TriggerPay >= +0.020R,
Dual-Broker KEŞİF (PEP + EU/FR), and Orthogonality (max|rho_core6| <= 0.30, max|rho_all8| <= 0.33)."""
from __future__ import annotations

import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng
import features_ek7 as fe7
import clocks_ek8 as ck8

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
ek7_mod = SourceFileLoader("ek7_mod", str(Path(__file__).resolve().parent / "21_kesif_ek7_new_clocks_and_mechs.py")).load_module()
ek8_mod = SourceFileLoader("ek8_mod", str(Path(__file__).resolve().parent / "23_kesif_ek8_xetra_cash_clocks.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def build_tf_ek9(m1: eng.M1Data, d1: pd.DataFrame, aux: pd.DataFrame, tf: str) -> pd.DataFrame:
    if tf in ("NY1630_D1", "D1_2100", "XETRA_D1", "XETRA_2B") or tf.startswith("RB"):
        df = ck8.build_tf_ek8(m1, d1, tf)
    elif tf == "H4X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 14400, day_offset_sec=3600)), d1)
    elif tf == "H8X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 28800, day_offset_sec=7200)), d1)
    elif tf == "H12X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 43200, day_offset_sec=8 * 3600)), d1)
    else:
        raise ValueError(tf)
    return eng.attach_daily_aux(df, aux)


def precompute_exits_ek9(df: pd.DataFrame) -> dict[str, np.ndarray]:
    ec = ek7_mod.precompute_exits_ek7(df)
    c = df["c"].to_numpy(float)
    lp1 = pd.Series(df["l"]).shift(1).to_numpy(float)
    ec["SHORT_PREVL"] = ek2_mod.compute_dyn_exit_times(df, c < lp1)
    ec["SHORT_EMA5"] = ek2_mod.compute_dyn_exit_times(df, c < df["ema5"].to_numpy(float))
    return ec


BUY_EXITS_EK9 = [
    ("DYN_PREVH",   1, 1.8, 168.0, "DYN", None),
    ("DYN_HIGH2",   1, 1.8, 168.0, "DYN", None),
    ("DYN_HH5",     1, 1.8, 168.0, "DYN", None),
    ("DYN_HH7",     1, 2.0, 168.0, "DYN", None),
    ("DYN_EMA5",    1, 1.8, 144.0, "DYN", None),
    ("DYN_MID10",   1, 1.8, 168.0, "DYN", None),
    ("DYN_MID20",   1, 2.0, 168.0, "DYN", None),
    ("DYN_RSI70",   1, 1.8, 144.0, "DYN", None),
    ("DYN_XP",      1, 2.0, 144.0, "DYN", None),
    ("TWOSTAGE",    1, 1.4, 120.0, "2S",  (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
    ("TWOSTAGE_M",  1, 1.6, 144.0, "2S",  (1.20, 0.45, 0.15, 0.50, 0.80, 0.50)),
]
SHORT_EXITS_EK9 = [
    ("SHORT_PREVL", -1, 1.8, 144.0, "DYN", None),
    ("SHORT_EMA5",  -1, 1.8, 144.0, "DYN", None),
    ("TWOSTAGE_S",  -1, 1.4, 120.0, "2S",  (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
]


def get_signals_ek9(tf: str, df: pd.DataFrame) -> list[tuple[str, int, bool, np.ndarray, np.ndarray]]:
    """Return (sig_id, dir, uses_macro, mask, regime_mask)."""
    bull = df["d1_bull200"].to_numpy() == 1
    all_r = np.ones(len(df), dtype=bool)
    c = df["c"].to_numpy(float); h = df["h"].to_numpy(float); l = df["l"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    r2 = df["rsi2"].to_numpy(float); r4 = df["rsi4"].to_numpy(float); r4_p1 = pd.Series(r4).shift(1).to_numpy(float)
    r7 = df["rsi7"].to_numpy(float); r7_p1 = pd.Series(r7).shift(1).to_numpy(float)
    wr3 = df["willr3"].to_numpy(float); wr5 = df["willr5"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float); bbz_p1 = pd.Series(bbz).shift(1).to_numpy(float)
    kc_lo = df["kc_lo"].to_numpy(float); kc_p1 = pd.Series(kc_lo).shift(1).to_numpy(float); c_p1 = pd.Series(c).shift(1).to_numpy(float)
    lrz = df["linreg_z20"].to_numpy(float); lrz_p1 = pd.Series(lrz).shift(1).to_numpy(float)
    cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
    uo = df["ultosc"].to_numpy(float); uo_p1 = pd.Series(uo).shift(1).to_numpy(float)
    dem = df["demarker14"].to_numpy(float); dem_p1 = pd.Series(dem).shift(1).to_numpy(float)
    srsi = df["stoch_rsi"].to_numpy(float); srsi_p1 = pd.Series(srsi).shift(1).to_numpy(float)
    crsi = df["crsi"].to_numpy(float)
    lrsi5 = df["lrsi5"].to_numpy(float); lrsi5_p1 = pd.Series(lrsi5).shift(1).to_numpy(float)
    cr2_2 = df["cum_rsi2_2"].to_numpy(float)
    ll5 = df["ll5_prev"].to_numpy(float); ll10 = df["ll10_prev"].to_numpy(float); ll20 = df["ll20_prev"].to_numpy(float)
    hh20 = df["hh20_prev"].to_numpy(float)
    pdl = df["pdl"].to_numpy(float); p2dl = df["p2dl"].to_numpy(float); pwl = df["pwl"].to_numpy(float)
    ll_c7 = pd.Series(df["ll_c7"]).shift(1).to_numpy(float)
    is_oct = df["is_oct_apr"].to_numpy() == 1

    def _col(nm):
        return df[nm].to_numpy(float) if nm in df.columns else np.full(len(df), np.nan)

    vix_rat = _col("vix_ratio"); vix_c1 = _col("vix_chg1")
    ibgl5 = _col("ibgl_r5"); tlt5 = _col("tlt_r5")
    eur5 = _col("eurusd_r5"); cl5 = _col("cl_r5")
    spy_dax3 = _col("spy_minus_dax_r3"); hql5 = _col("hyg_lqd_r5")
    sap5 = _col("sap_r5"); gd5 = _col("gdaxi_r5")

    dip_a = (r2 < 25.0) | (wr5 < -80.0)
    dip_b = (bbz < -1.0) & (ibs > 0.45)

    return [
        # PILLAR 2 (Pure Price-Action — 0 external data!)
        ("P2_PDL_SWEEP",   1, False, bull & (l < pdl) & (c > pdl) & (ibs > 0.45), bull),
        ("P2_P2DL_SWEEP",  1, False, bull & (l < p2dl) & (c > p2dl) & (ibs > 0.45), bull),
        ("P2_PWL_SWEEP",   1, False, bull & (l < pwl) & (c > pwl) & (ibs > 0.45), bull),
        ("P2_TSOUP10",     1, False, bull & (l < ll10) & (c > ll10) & (ibs > 0.45), bull),
        ("P2_TSOUP20",     1, False, bull & (l < ll20) & (c > ll20) & (ibs > 0.45), bull),
        ("P2_LINREG_REJ",  1, False, bull & (lrz < -1.4) & (ibs > 0.45), bull),
        ("P2_LINREG_RE",   1, False, bull & (lrz_p1 < -1.5) & (lrz > -1.5), bull),
        ("P2_KC_PIERCE",   1, False, bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.45), bull),
        ("P2_KC_REENT",    1, False, bull & (c_p1 < kc_p1) & (c > kc_lo), bull),
        ("P2_BBZ12_REJ",   1, False, bull & (bbz < -1.2) & (ibs > 0.45), bull),
        ("P2_BBRE18",      1, False, bull & (bbz_p1 < -1.8) & (bbz > -1.8), bull),
        ("P2_CCI100_UP",   1, False, bull & (cci_p1 < -100.0) & (cci > -100.0), bull),
        ("P2_STOCH25_X",   1, False, bull & (stk < 25.0) & (stk > std), bull),
        ("P2_ULT38_UP",    1, False, bull & (uo_p1 < 38.0) & (uo > 38.0), bull),
        ("P2_DEMARK35_UP", 1, False, bull & (dem_p1 < 0.35) & (dem > 0.35), bull),
        ("P2_STOCHRSI_UP", 1, False, bull & (srsi_p1 < 0.15) & (srsi > 0.15), bull),
        ("P2_RSI4_25_UP",  1, False, bull & (r4_p1 < 25.0) & (r4 > 25.0), bull),
        ("P2_RSI7_30_UP",  1, False, bull & (r7_p1 < 30.0) & (r7 > 30.0), bull),
        ("P2_CRSI2_25",    1, False, bull & (cr2_2 < 25.0), bull),
        ("P2_WR3_90",      1, False, bull & (wr3 < -90.0), bull),
        ("P2_WR5_85",      1, False, bull & (wr5 < -85.0), bull),
        ("P2_CRSI20",      1, False, bull & (crsi < 20.0), bull),
        ("P2_LRSI20_UP",   1, False, bull & (lrsi5_p1 < 0.20) & (lrsi5 > lrsi5_p1), bull),
        ("P2_DBL7",        1, False, bull & (c <= ll_c7), bull),
        ("P2_OCTAPR_WR5",  1, False, bull & is_oct & (wr5 < -80.0), bull & is_oct),
        # PILLAR 1 (Macro / Cross-Asset Catalysts — strictly avail_t = 22:00 UTC)
        ("P1_VIXCONT_DIP", 1, True,  bull & (vix_rat < 0.96) & dip_a, bull & (vix_rat < 0.96)),
        ("P1_VIXDN_DIP",   1, True,  bull & (vix_c1 < -0.02) & dip_a, bull),
        ("P1_BONDUP_DIP",  1, True,  bull & ((ibgl5 > 0.002) | (tlt5 > 0.004)) & dip_a, bull),
        ("P1_WEAKEUR_DIP", 1, True,  bull & (eur5 < -0.002) & dip_a, bull),
        ("P1_USLEAD_DIP",  1, True,  bull & (spy_dax3 > 0.003) & dip_a, bull),
        ("P1_OILDN_DIP",   1, True,  bull & (cl5 < -0.015) & dip_a, bull),
        ("P1_CREDIT_DIP",  1, True,  bull & (hql5 > 0.002) & dip_a, bull),
        ("P1_SAPLEAD_DIP", 1, True,  bull & ((sap5 - gd5) > 0.005) & dip_a, bull),
        ("P1_BONDUP_BBZ",  1, True,  bull & ((ibgl5 > 0.0) | (tlt5 > 0.0)) & dip_b, bull),
        ("P1_WEAKEUR_BBZ", 1, True,  bull & (eur5 < 0.0) & dip_b, bull),
        # PILLAR 3 (All-Regime — NO D1>EMA200! — Panic V-Bounce & Parabolic SHORT)
        ("P3_PANIC_RSI2",  1, False, (r2 < 8.0) & (ibs < 0.35), all_r),
        ("P3_PANIC_WR3",   1, False, (wr3 < -95.0), all_r),
        ("P3_PANIC_BBZ",   1, False, (bbz < -2.0) & (ibs > 0.45), all_r),
        ("P3_PANIC_CRSI",  1, False, (crsi < 12.0), all_r),
        ("P3_SHORT_RSI2", -1, False, (r2 > 94.0), all_r),
        ("P3_SHORT_BBZ",  -1, False, (bbz > 2.1) & (ibs < 0.35), all_r),
        ("P3_SHORT_HH20", -1, False, (h > hh20) & (c < hh20) & (ibs < 0.40), all_r),
    ]


def main() -> None:
    print("=== EK-9 THREE-PILLAR KEŞİF SCAN (STRICTLY < 2022-01-01) ===")
    aux = eng.load_daily_aux()
    m1_dk = ek4_mod.slice_kesif(eng.load_dax_duka_m1(2018))
    m1_pep = ek4_mod.slice_kesif(eng.load_mt5_eu_m1("GER40", 2020))
    m1_eu = ek4_mod.slice_kesif(t12_mod.load_mt5_eu_clean("EUSTX50", 2018))
    m1_fr = ek4_mod.slice_kesif(t12_mod.load_mt5_eu_clean("FRA40", 2018))
    for nm, mm in [("DUKA", m1_dk), ("PEP", m1_pep), ("EUSTX50", m1_eu), ("FRA40", m1_fr)]:
        assert int(mm.t[-1]) < eng.T_TEST_START, f"LEAK GUARD FAILED ON {nm}!"

    d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, day_offset_sec=7200))
    d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, day_offset_sec=7200))

    locked8_s = {}
    for sid in g20_mod.ALL8:
        tr_l, _ = g20_mod.run_dx(m1_dk, sid, d1_override=d1_dk)
        locked8_s[sid] = eng.daily_pnl_series(tr_l, eng.T_KESIF_START, eng.T_TEST_START)
    core6_ids = list(g20_mod.CORE6)

    tfs = ["NY1630_D1", "D1_2100", "XETRA_D1", "XETRA_2B", "H4X", "H8X", "H12X", "RB42", "RB58", "RB85"]
    tested = 0
    stage_a = 0
    survivors = []

    for tf in tfs:
        df_dk = build_tf_ek9(m1_dk, d1_dk, aux, tf)
        ec_dk = precompute_exits_ek9(df_dk)
        sigs_dk = get_signals_ek9(tf, df_dk)
        atr_dk = df_dk["d1_atr14"].to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        bull_dk = df_dk["d1_bull200"].to_numpy() == 1
        r_idx_bull = np.flatnonzero(bull_dk & np.isfinite(atr_dk) & (atr_dk > min_sd))
        r_idx_bull = r_idx_bull[::max(1, len(r_idx_bull) // 500)]
        r_idx_all = np.flatnonzero(np.isfinite(atr_dk) & (atr_dk > min_sd))
        r_idx_all = r_idx_all[::max(1, len(r_idx_all) // 500)]
        reg_cache: dict[tuple[str, int], float] = {}
        x_frames = None
        tf_hits = 0

        for sname, sdir, uses_macro, mask, reg_mask in sigs_dk:
            ex_list = BUY_EXITS_EK9 if sdir == 1 else SHORT_EXITS_EK9
            idx = np.flatnonzero(mask & np.isfinite(atr_dk) & (atr_dk > min_sd))
            if len(idx) < 48:
                tested += len(ex_list)
                continue
            for ex_spec in ex_list:
                tested += 1
                tr = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, 300)
                st = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=300)
                if st["n"] < 48 or st["wr"] < 0.72 or st["avg_r"] < 0.032 or st["pf"] < 1.32:
                    continue
                if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
                    continue
                tr_s = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, 300)
                st_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=80)
                if st_s["avg_r"] < 0.015:
                    continue

                # 3/3 KEŞİF SL-plateau check
                sl_ok = True
                for d_sl in (-0.3, +0.3):
                    alt_spec = (ex_spec[0], ex_spec[1], round(ex_spec[2] + d_sl, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                    st_alt = eng.eval_trades(ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, alt_spec, 1.0, 1.0, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=60)
                    if st_alt["avg_r"] <= 0.010 or st_alt["wr"] < 0.70:
                        sl_ok = False
                        break
                if not sl_ok:
                    continue

                # KEŞİF E169 TriggerPay
                rk = (ex_spec[0], 0 if sname.startswith("P3_") else 1)
                if rk not in reg_cache:
                    rix = r_idx_all if rk[1] == 0 else r_idx_bull
                    reg_cache[rk] = eng.eval_trades(
                        ek4_mod.run_exit(m1_dk, df_dk, ec_dk, rix, ex_spec, 1.0, 1.0, 300),
                        eng.T_KESIF_START, eng.T_TEST_START, n_boot=60,
                    )["avg_r"]
                trig_k = round(st["avg_r"] - reg_cache[rk], 4)
                if trig_k < 0.020:
                    continue
                stage_a += 1

                sk = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {k: round(eng.corr_active_days(sk, v), 3) for k, v in locked8_s.items()}
                max_rho6 = max(abs(rhos[k]) for k in core6_ids)
                max_rho8 = max(abs(v) for v in rhos.values())
                if max_rho6 > 0.30 or max_rho8 > 0.33:
                    continue

                if x_frames is None:
                    x_frames = {}
                    for fn, fm, fd1 in [("PEP", m1_pep, d1_pep), ("EU", m1_eu, d1_eu), ("FR", m1_fr, d1_fr)]:
                        fdf = build_tf_ek9(fm, fd1, aux, tf)
                        x_frames[fn] = (fm, fdf, precompute_exits_ek9(fdf), dict((s[0], s[3]) for s in get_signals_ek9(tf, fdf)))

                x_stats = {}
                for fn in ("PEP", "EU", "FR"):
                    fm, fdf, fec, fsigs = x_frames[fn]
                    fa = fdf["d1_atr14"].to_numpy(float)
                    fidx = np.flatnonzero(fsigs[sname] & np.isfinite(fa) & (fa > 0.0005 * fdf["c"].to_numpy(float)))
                    ftr = ek4_mod.run_exit(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, 300)
                    x_stats[fn] = eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=60)

                pep_r = x_stats["PEP"]["avg_r"]
                eu_r = x_stats["EU"]["avg_r"]
                fr_r = x_stats["FR"]["avg_r"]
                pep_ok = (x_stats["PEP"]["n"] >= 14 and pep_r >= 0.008 and x_stats["PEP"]["wr"] >= 0.66)
                sib_ok = ((eu_r > 0.0 or fr_r > 0.0) and 0.5 * (eu_r + fr_r) >= 0.015)
                if not (pep_ok and sib_ok):
                    continue

                tf_hits += 1
                pure_bonus = 0.025 if not uses_macro else 0.0
                both_eu = 0.015 if (eu_r > 0.0 and fr_r > 0.0) else 0.0
                rob_score = min(st_s["avg_r"], pep_r, 0.5 * (eu_r + fr_r)) + 0.5 * trig_k + pure_bonus + both_eu + 0.0005 * st["n"] - 0.12 * max_rho6
                survivors.append({
                    "id": f"EK9_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "dir": sdir, "uses_macro": uses_macro, "exit": ex_spec[0], "sl_m": ex_spec[2], "mh": ex_spec[3],
                    "n": st["n"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"], "pf": st["pf"],
                    "p_ev": st["p_ev"], "sharpe": st["sharpe"], "stress_r": st_s["avg_r"], "trig_k": trig_k,
                    "rob_score": round(rob_score, 4),
                    "rhos_locked8": rhos, "max_rho_core6": round(max_rho6, 3), "max_rho_locked8": round(max_rho8, 3),
                    "pep_k": {"n": x_stats["PEP"]["n"], "wr": x_stats["PEP"]["wr"], "r": pep_r},
                    "eu_k": {"n": x_stats["EU"]["n"], "wr": x_stats["EU"]["wr"], "r": eu_r},
                    "fr_k": {"n": x_stats["FR"]["n"], "wr": x_stats["FR"]["wr"], "r": fr_r},
                    "_series": sk,
                })
        print(f"  TF {tf:10s} (bars={len(df_dk):5d}): Three-Pillar Dual-Broker + Ortho hits = {tf_hits}")

    survivors.sort(key=lambda x: -x["rob_score"])
    selected = []
    sel_s = []
    for cand in survivors:
        sc = cand["_series"]
        if any(abs(eng.corr_active_days(sc, so)) > 0.25 for so in sel_s):
            continue
        if sum(1 for x in selected if x["sig"] == cand["sig"]) >= 2:
            continue
        if sum(1 for x in selected if x["tf"] == cand["tf"]) >= 4:
            continue
        selected.append({k: v for k, v in cand.items() if k != "_series"})
        sel_s.append(sc)
        if len(selected) >= 24:
            break

    print(f"\nTotal EK-9 KEŞİF tested: {tested:,} | Stage-A pass: {stage_a} | Dual-Broker+Ortho survivors: {len(survivors)} | Frozen Shortlist: {len(selected)}")
    for i, c in enumerate(selected, 1):
        mac = "[MAC]" if c["uses_macro"] else "[PUR]"
        print(
            f"  {i:2d}. {mac} {c['id']:38s} | DK n={c['n']:3d} WR={100*c['wr']:5.1f}% R={c['avg_r']:+.4f} trK={c['trig_k']:+.3f} PF={c['pf']:4.2f} "
            f"rho6/8={c['max_rho_core6']:.2f}/{c['max_rho_locked8']:.2f} | PEP={c['pep_k']['r']:+.3f}({c['pep_k']['n']}) EU={c['eu_k']['r']:+.3f} FR={c['fr_k']['r']:+.3f}"
        )

    clean_all = [{k: v for k, v in x.items() if k != "_series"} for x in survivors]
    (OUT / "kesif_ek9_hits.json").write_text(json.dumps({
        "tested": tested, "stage_a_pass": stage_a, "n_survivors": len(clean_all),
        "frozen_shortlist": selected, "all_survivors": clean_all[:200],
    }, indent=2))
    print("\nSaved kesif_ek9_hits.json")


if __name__ == "__main__":
    main()

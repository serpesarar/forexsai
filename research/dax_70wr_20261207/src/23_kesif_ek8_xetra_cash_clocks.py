"""EK-8 KEŞİF ONLY (STRICTLY < 2022-01-01):
Pure Xetra Cash-Session Clocks (XETRA_2B, XETRA_3B, XETRA_4B, XETRA_D1, NY1530_D1)
+ Unused Adaptive Range-Bar Scales (RB28, RB42, RB58, RB85) + Phase-Shifted (H4X, H8X, H12X).
Two Orthogonal Families:
  - AP: Pure Cash-Session & New-Indicator Mean-Reversion / Liquidity Sweeps
  - AQ: Orthogonal Trend-Continuation / Volatility-Compression Breakouts (with ASYM_055 / TWOSTAGE / DYN_IBS75)
Anti-Winner's-Curse KEŞİF Selection (< 2022-01-01 ONLY):
  1) High-N (n_kesif >= 48 -> 9y n >= 120 guaranteed)
  2) KEŞİF-ONLY 3-point SL Plateau (sl-0.3, sl, sl+0.3 ALL positive & WR >= 70%)
  3) KEŞİF-ONLY E169 TriggerPay >= +0.020R
  4) Strict Orthogonality (max|rho_kesif| <= 0.28 vs CORE-6, <= 0.30 vs ALL-8)
  5) Dual-Broker + Cross-Market KEŞİF Guard (PEP > +0.005R & (EU>0 or FR>0) & avg(EU,FR)>=+0.010R)
  6) Ranked by cross-source robustness (NOT extreme single-point KEŞİF Sharpe!)."""
from __future__ import annotations

import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng
import features_ek7 as fe7
import clocks_ek8 as ck8

t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
ek7_mod = SourceFileLoader("ek7_mod", str(Path(__file__).resolve().parent / "21_kesif_ek7_new_clocks_and_mechs.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def build_tf_ek8_all(m1: eng.M1Data, d1: pd.DataFrame, tf: str) -> pd.DataFrame:
    if tf in ("XETRA_2B", "XETRA_3B", "XETRA_4B", "XETRA_D1", "NY1530_D1") or tf.startswith("RB"):
        return ck8.build_tf_ek8(m1, d1, tf)
    if tf == "H4X":
        raw = eng.resample_causal(m1, 14400, day_offset_sec=3600)
    elif tf == "H8X":
        raw = eng.resample_causal(m1, 28800, day_offset_sec=7200)
    elif tf == "H12X":
        raw = eng.resample_causal(m1, 43200, day_offset_sec=8 * 3600)
    else:
        raise ValueError(tf)
    return eng.attach_d1_context(fe7.add_ek7_features(raw), d1)


def get_signals_ek8(tf: str, df: pd.DataFrame) -> list[tuple[str, np.ndarray, np.ndarray]]:
    bull = df["d1_bull200"].to_numpy() == 1
    c = df["c"].to_numpy(float); o = df["o"].to_numpy(float)
    h = df["h"].to_numpy(float); l = df["l"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float); ibs_p1 = pd.Series(ibs).shift(1).to_numpy(float)
    ema20 = df["ema20"].to_numpy(float); ema50 = df["ema50"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float); bbz_p1 = pd.Series(bbz).shift(1).to_numpy(float)
    kc_lo = df["kc_lo"].to_numpy(float); kc_p1 = pd.Series(kc_lo).shift(1).to_numpy(float)
    c_p1 = pd.Series(c).shift(1).to_numpy(float); h_p1 = pd.Series(h).shift(1).to_numpy(float)
    lrz = df["linreg_z20"].to_numpy(float); lrz_p1 = pd.Series(lrz).shift(1).to_numpy(float)
    cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
    uo = df["ultosc"].to_numpy(float); uo_p1 = pd.Series(uo).shift(1).to_numpy(float)
    dem = df["demarker14"].to_numpy(float); dem_p1 = pd.Series(dem).shift(1).to_numpy(float)
    srsi = df["stoch_rsi"].to_numpy(float); srsi_p1 = pd.Series(srsi).shift(1).to_numpy(float)
    r2 = df["rsi2"].to_numpy(float); r4 = df["rsi4"].to_numpy(float); r4_p1 = pd.Series(r4).shift(1).to_numpy(float)
    r7 = df["rsi7"].to_numpy(float); r7_p1 = pd.Series(r7).shift(1).to_numpy(float)
    cr2_2 = df["cum_rsi2_2"].to_numpy(float); cr2_3 = df["cum_rsi2_3"].to_numpy(float)
    wr3 = df["willr3"].to_numpy(float); wr5 = df["willr5"].to_numpy(float)
    crsi = df["crsi"].to_numpy(float)
    lrsi5 = df["lrsi5"].to_numpy(float); lrsi5_p1 = pd.Series(lrsi5).shift(1).to_numpy(float)
    dema = df["dist_ema20_atr"].to_numpy(float)
    pdl = df["pdl"].to_numpy(float); p2dl = df["p2dl"].to_numpy(float); pwl = df["pwl"].to_numpy(float)
    ll5 = df["ll5_prev"].to_numpy(float); ll10 = df["ll10_prev"].to_numpy(float); ll20 = df["ll20_prev"].to_numpy(float)
    hh10 = df["hh10_prev"].to_numpy(float); hh20 = df["hh20_prev"].to_numpy(float)
    dn_p1 = pd.Series(df["dn_streak"]).shift(1).to_numpy(float)
    up_p1 = pd.Series(df["up_streak"]).shift(1).to_numpy(float)
    ll_c5 = pd.Series(df["ll_c5"]).shift(1).to_numpy(float)
    ll_c7 = pd.Series(df["ll_c7"]).shift(1).to_numpy(float)
    bp = df["bear_pow13"].to_numpy(float); bp_p1 = pd.Series(bp).shift(1).to_numpy(float)
    # Trend-continuation features (AQ)
    shrink3_p1 = pd.Series(df["shrink3"]).shift(1).to_numpy() == 1
    nr4_p1 = pd.Series(df["nr4"]).shift(1).to_numpy() == 1
    inside_p1 = pd.Series(df["inside_bar"]).shift(1).to_numpy() == 1
    chop = df["chop14"].to_numpy(float); chop_p1 = pd.Series(chop).shift(1).to_numpy(float)
    elder_g = df["elder_green"].to_numpy() == 1
    elder_g_p1 = pd.Series(df["elder_green"]).shift(1).to_numpy() == 1
    rng = df["rng"].to_numpy(float); atr = df["atr14"].to_numpy(float)
    st_dir = df["st_dir"].to_numpy()
    hl3 = df["hl3"].to_numpy() == 1

    return [
        # AP: Mean-Reversion / Liquidity Sweeps / Oscillators
        ("AP_PDL_SWEEP",   bull & (l < pdl) & (c > pdl) & (ibs > 0.45), bull),
        ("AP_P2DL_SWEEP",  bull & (l < p2dl) & (c > p2dl) & (ibs > 0.45), bull),
        ("AP_PWL_SWEEP",   bull & (l < pwl) & (c > pwl) & (ibs > 0.45), bull),
        ("AP_TSOUP5",      bull & (l < ll5) & (c > ll5) & (ibs > 0.45), bull),
        ("AP_TSOUP10",     bull & (l < ll10) & (c > ll10) & (ibs > 0.45), bull),
        ("AP_TSOUP20",     bull & (l < ll20) & (c > ll20) & (ibs > 0.45), bull),
        ("AP_BBZ12_REJ",   bull & (bbz < -1.2) & (ibs > 0.45), bull),
        ("AP_BBRE18",      bull & (bbz_p1 < -1.8) & (bbz > -1.8), bull),
        ("AP_KC_PIERCE",   bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.45), bull),
        ("AP_KC_REENT",    bull & (c_p1 < kc_p1) & (c > kc_lo), bull),
        ("AP_LINREG_REJ",  bull & (lrz < -1.4) & (ibs > 0.45), bull),
        ("AP_LINREG_RE",   bull & (lrz_p1 < -1.5) & (lrz > -1.5), bull),
        ("AP_RUBBER12",    bull & (dema < -1.2) & (ibs > 0.45), bull),
        ("AP_CCI100_UP",   bull & (cci_p1 < -100.0) & (cci > -100.0), bull),
        ("AP_STOCH25_X",   bull & (stk < 25.0) & (stk > std), bull),
        ("AP_ULT38_UP",    bull & (uo_p1 < 38.0) & (uo > 38.0), bull),
        ("AP_DEMARK35_UP", bull & (dem_p1 < 0.35) & (dem > 0.35), bull),
        ("AP_STOCHRSI_UP", bull & (srsi_p1 < 0.15) & (srsi > 0.15), bull),
        ("AP_RSI2_20",     bull & (r2 < 20.0), bull),
        ("AP_RSI4_25_UP",  bull & (r4_p1 < 25.0) & (r4 > 25.0), bull),
        ("AP_RSI7_30_UP",  bull & (r7_p1 < 30.0) & (r7 > 30.0), bull),
        ("AP_CRSI2_25",    bull & (cr2_2 < 25.0), bull),
        ("AP_CRSI3_30",    bull & (cr2_3 < 30.0), bull),
        ("AP_WR3_90",      bull & (wr3 < -90.0), bull),
        ("AP_WR5_85",      bull & (wr5 < -85.0), bull),
        ("AP_CRSI20",      bull & (crsi < 20.0), bull),
        ("AP_LRSI15",      bull & (lrsi5 < 0.15), bull),
        ("AP_LRSI20_UP",   bull & (lrsi5_p1 < 0.20) & (lrsi5 > lrsi5_p1), bull),
        ("AP_DBL5",        bull & (c <= ll_c5) & (ibs < 0.40), bull),
        ("AP_DBL7",        bull & (c <= ll_c7), bull),
        ("AP_DN2_GRN",     bull & (dn_p1 >= 2) & (c > o) & (ibs > 0.50), bull),
        ("AP_ELDER_BEAR",  bull & (bp < -0.5) & (bp > bp_p1) & (ibs > 0.50), bull),
        # AQ: Orthogonal Trend-Continuation / Breakouts / Volatility Compression
        ("AQ_DON10_BRK",   bull & (c > hh10) & (ibs > 0.55), bull),
        ("AQ_DON20_BRK",   bull & (c > hh20) & (ibs > 0.55), bull),
        ("AQ_SHRINK3_BRK", bull & shrink3_p1 & (c > h_p1) & (c > ema20), bull),
        ("AQ_NR4ID_BRK",   bull & nr4_p1 & inside_p1 & (c > h_p1) & (c > ema20), bull),
        ("AQ_CHOP_BRK",    bull & (chop_p1 >= 55.0) & (chop < 53.0) & (c > ema20) & (c > o), bull),
        ("AQ_ELDER_GRN",   bull & elder_g & (~elder_g_p1) & (ibs > 0.55) & (c > ema50), bull),
        ("AQ_FLAG1_CALM",  bull & (up_p1 >= 2) & (c < o) & (rng <= 0.85 * atr) & (c > ema20), bull),
        ("AQ_STPULL",      bull & (st_dir == 1) & (ibs_p1 < 0.30) & (ibs > 0.60) & (c > ema50), bull),
        ("AQ_HL3_LADDER",  bull & hl3 & (c > c_p1) & (ibs > 0.55) & (c > ema20), bull),
        ("AQ_EMA20_XUP",   bull & (c_p1 < ema20) & (c > ema20) & (ibs > 0.55) & (c > ema50), bull),
    ]


EXITS_EK8 = [
    ("DYN_PREVH",   1, 1.8, 168.0, "DYN", None),
    ("DYN_HIGH2",   1, 1.8, 168.0, "DYN", None),
    ("DYN_HH5",     1, 1.8, 168.0, "DYN", None),
    ("DYN_HH7",     1, 2.0, 168.0, "DYN", None),
    ("DYN_EMA5",    1, 1.8, 144.0, "DYN", None),
    ("DYN_MID10",   1, 1.8, 168.0, "DYN", None),
    ("DYN_MID20",   1, 2.0, 168.0, "DYN", None),
    ("DYN_RSI70",   1, 1.8, 144.0, "DYN", None),
    ("DYN_IBS75",   1, 1.8, 144.0, "DYN", None),
    ("DYN_XP",      1, 2.0, 144.0, "DYN", None),
    ("TWOSTAGE",    1, 1.4, 120.0, "2S",  (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
    ("TWOSTAGE_M",  1, 1.6, 144.0, "2S",  (1.20, 0.45, 0.15, 0.50, 0.80, 0.50)),
    ("ASYM_055",    1, 1.8, 168.0, "BRK", 0.55),
]


def main() -> None:
    print("=== EK-8 PURE XETRA CASH + TREND-CONTINUATION (AQ) + UNUSED-RB KEŞİF SCAN (STRICTLY < 2022-01-01) ===")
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

    tfs = ["XETRA_2B", "XETRA_3B", "XETRA_4B", "XETRA_D1", "NY1530_D1", "RB28", "RB42", "RB58", "RB85", "H4X", "H8X", "H12X"]
    tested = 0
    stage_a = 0
    survivors = []

    for tf in tfs:
        df_dk = build_tf_ek8_all(m1_dk, d1_dk, tf)
        ec_dk = ek7_mod.precompute_exits_ek7(df_dk)
        sigs_dk = get_signals_ek8(tf, df_dk)
        atr_dk = df_dk["d1_atr14"].to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        bull_dk = df_dk["d1_bull200"].to_numpy() == 1
        r_idx_base = np.flatnonzero(bull_dk & np.isfinite(atr_dk) & (atr_dk > min_sd))
        r_idx_base = r_idx_base[::max(1, len(r_idx_base) // 600)]
        reg_cache: dict[str, float] = {}
        x_frames = None
        tf_hits = 0

        for sname, mask, reg_mask in sigs_dk:
            idx = np.flatnonzero(mask & np.isfinite(atr_dk) & (atr_dk > min_sd))
            if len(idx) < 48:
                tested += len(EXITS_EK8)
                continue
            for ex_spec in EXITS_EK8:
                tested += 1
                tr = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, 300)
                st = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=300)
                if st["n"] < 48 or st["wr"] < 0.72 or st["avg_r"] < 0.032 or st["pf"] < 1.32:
                    continue
                if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
                    continue
                tr_s = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, 300)
                st_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)
                if st_s["avg_r"] < 0.015:
                    continue

                # KEŞİF-ONLY Anti-Winner's-Curse Check 1: 3-point SL plateau
                sl_ok = True
                for d_sl in (-0.3, +0.3):
                    alt_spec = (ex_spec[0], ex_spec[1], round(ex_spec[2] + d_sl, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                    st_alt = eng.eval_trades(ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, alt_spec, 1.0, 1.0, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=80)
                    if st_alt["avg_r"] <= 0.010 or st_alt["wr"] < 0.70:
                        sl_ok = False
                        break
                if not sl_ok:
                    continue

                # KEŞİF-ONLY Anti-Winner's-Curse Check 2: E169 TriggerPay >= +0.020R
                ek_name = ex_spec[0]
                if ek_name not in reg_cache:
                    reg_cache[ek_name] = eng.eval_trades(
                        ek4_mod.run_exit(m1_dk, df_dk, ec_dk, r_idx_base, ex_spec, 1.0, 1.0, 300),
                        eng.T_KESIF_START, eng.T_TEST_START, n_boot=80,
                    )["avg_r"]
                trig_k = round(st["avg_r"] - reg_cache[ek_name], 4)
                if trig_k < 0.020:
                    continue
                stage_a += 1

                # Orthogonality vs CORE-6 (<= 0.28) and ALL-8 (<= 0.30)
                sk = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {k: round(eng.corr_active_days(sk, v), 3) for k, v in locked8_s.items()}
                max_rho6 = max(abs(rhos[k]) for k in core6_ids)
                max_rho8 = max(abs(v) for v in rhos.values())
                if max_rho6 > 0.28 or max_rho8 > 0.30:
                    continue

                if x_frames is None:
                    x_frames = {}
                    for fn, fm, fd1 in [("PEP", m1_pep, d1_pep), ("EU", m1_eu, d1_eu), ("FR", m1_fr, d1_fr)]:
                        fdf = build_tf_ek8_all(fm, fd1, tf)
                        x_frames[fn] = (fm, fdf, ek7_mod.precompute_exits_ek7(fdf), dict((s[0], s[1]) for s in get_signals_ek8(tf, fdf)))

                x_stats = {}
                for fn in ("PEP", "EU", "FR"):
                    fm, fdf, fec, fsigs = x_frames[fn]
                    fa = fdf["d1_atr14"].to_numpy(float)
                    fidx = np.flatnonzero(fsigs[sname] & np.isfinite(fa) & (fa > 0.0005 * fdf["c"].to_numpy(float)))
                    ftr = ek4_mod.run_exit(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, 300)
                    x_stats[fn] = eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=80)

                pep_r = x_stats["PEP"]["avg_r"]
                eu_r = x_stats["EU"]["avg_r"]
                fr_r = x_stats["FR"]["avg_r"]
                pep_ok = (x_stats["PEP"]["n"] >= 14 and pep_r >= 0.005 and x_stats["PEP"]["wr"] >= 0.66)
                sib_ok = ((eu_r > 0.0 or fr_r > 0.0) and 0.5 * (eu_r + fr_r) >= 0.010)
                if not (pep_ok and sib_ok):
                    continue

                tf_hits += 1
                rob_score = min(st_s["avg_r"], pep_r, 0.5 * (eu_r + fr_r)) + 0.5 * trig_k + 0.25 * (eu_r > 0 and fr_r > 0) * 0.05 + 0.0006 * st["n"] - 0.15 * max_rho8
                survivors.append({
                    "id": f"EK8_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "exit": ex_spec[0], "sl_m": ex_spec[2], "mh": ex_spec[3],
                    "n": st["n"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"], "pf": st["pf"],
                    "p_ev": st["p_ev"], "sharpe": st["sharpe"], "stress_r": st_s["avg_r"], "trig_k": trig_k,
                    "rob_score": round(rob_score, 4),
                    "rhos_locked8": rhos, "max_rho_core6": round(max_rho6, 3), "max_rho_locked8": round(max_rho8, 3),
                    "pep_k": {"n": x_stats["PEP"]["n"], "wr": x_stats["PEP"]["wr"], "r": pep_r},
                    "eu_k": {"n": x_stats["EU"]["n"], "wr": x_stats["EU"]["wr"], "r": eu_r},
                    "fr_k": {"n": x_stats["FR"]["n"], "wr": x_stats["FR"]["wr"], "r": fr_r},
                    "_series": sk,
                })
        print(f"  TF {tf:10s} (bars={len(df_dk):5d}): Plateau+TrigPay+DualBroker+Ortho hits = {tf_hits}")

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
        if len(selected) >= 20:
            break

    print(f"\nTotal EK-8 KEŞİF tested: {tested:,} | Stage-A (Plateau+TrigPay) pass: {stage_a} | Dual-Broker+Ortho survivors: {len(survivors)} | Frozen Shortlist: {len(selected)}")
    for i, c in enumerate(selected, 1):
        print(
            f"  {i:2d}. {c['id']:38s} | DK n={c['n']:3d} WR={100*c['wr']:5.1f}% R={c['avg_r']:+.4f} trK={c['trig_k']:+.3f} PF={c['pf']:4.2f} "
            f"rho6/8={c['max_rho_core6']:.2f}/{c['max_rho_locked8']:.2f} | PEP={c['pep_k']['r']:+.3f}({c['pep_k']['n']}) EU={c['eu_k']['r']:+.3f} FR={c['fr_k']['r']:+.3f}"
        )

    clean_all = [{k: v for k, v in x.items() if k != "_series"} for x in survivors]
    (OUT / "kesif_ek8_hits.json").write_text(json.dumps({
        "tested": tested, "stage_a_pass": stage_a, "n_survivors": len(clean_all),
        "frozen_shortlist": selected, "all_survivors": clean_all[:150],
    }, indent=2))
    print("\nSaved kesif_ek8_hits.json")


if __name__ == "__main__":
    main()

"""EK-10 KEŞİF ONLY (STRICTLY < 2022-01-01):
Final targeted hunt for DX-08 & DX-09 (2 more full 6/6 champions) anchored strictly against ALL 9
existing strategies (DX-01..07 + DX-S1..S2):
  - Territory A: Rich Macro/Cross-Asset Regimes (N225 lead, DXY>EMA20, EURUSD<EMA20, VIX9D<VIX,
    VVIX drop, BTC>EMA20, DIX>0.43, CL<EMA20, QQQ>EMA20, HYG>EMA20, IBGL>EMA20) x DAX dips
  - Territory B: Pure Price-Action (0 External Data!) with TWOSTAGE_M / TWOSTAGE_L + dynamic exits
    across unused clocks (H3X, H4B, H6, H8X, H12, XETRA_2B, XETRA_3B, RB30, RB45, RB60, RB70, RB80).
Strict KEŞİF Guards (< 2022-01-01 ONLY): n_kesif >= 50, 3/3 SL-plateau, TriggerPay >= +0.025R,
Dual-Broker KEŞİF (PEP >= +0.010R, EU/FR >= +0.015R), max|rho_core7| <= 0.28, max|rho_all9| <= 0.30."""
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
ek9_mod = SourceFileLoader("ek9_mod", str(Path(__file__).resolve().parent / "25_kesif_ek9_three_pillars.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def build_tf_ek10(m1: eng.M1Data, d1: pd.DataFrame, aux: pd.DataFrame, tf: str) -> pd.DataFrame:
    if tf in ("XETRA_D1", "XETRA_2B", "XETRA_3B") or tf.startswith("RB"):
        df = ck8.build_tf_ek8(m1, d1, tf)
    elif tf == "H3X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 10800, day_offset_sec=3600)), d1)
    elif tf == "H4B":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 14400, day_offset_sec=7200)), d1)
    elif tf == "H6":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 21600, day_offset_sec=0)), d1)
    elif tf == "H8X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 28800, day_offset_sec=7200)), d1)
    elif tf == "H12":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 43200, day_offset_sec=0)), d1)
    else:
        raise ValueError(tf)
    return eng.attach_daily_aux(df, aux)


def run_dx07(m1: eng.M1Data, d1: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
    """Canonical runner for newly locked DX-07 (EK9_XETRA_D1_P1_BONDUP_DIP_TWOSTAGE_M)."""
    df = ek9_mod.build_tf_ek9(m1, d1, aux, "XETRA_D1")
    ec = ek9_mod.precompute_exits_ek9(df)
    smap = {s[0]: s[3] for s in ek9_mod.get_signals_ek9("XETRA_D1", df)}
    atr = df["d1_atr14"].to_numpy(float)
    idx = np.flatnonzero(smap["P1_BONDUP_DIP"] & np.isfinite(atr) & (atr > 0.0005 * df["c"].to_numpy(float)))
    ex_spec = ("TWOSTAGE_M", 1, 1.6, 144.0, "2S", (1.20, 0.45, 0.15, 0.50, 0.80, 0.50))
    return ek4_mod.run_exit(m1, df, ec, idx, ex_spec, 1.0, 1.0, 300)


EXITS_EK10 = [
    ("DYN_PREVH",  1, 1.8, 168.0, "DYN", None),
    ("DYN_HIGH2",  1, 1.8, 168.0, "DYN", None),
    ("DYN_HH5",    1, 1.8, 168.0, "DYN", None),
    ("DYN_HH7",    1, 2.0, 168.0, "DYN", None),
    ("DYN_EMA5",   1, 1.8, 144.0, "DYN", None),
    ("DYN_MID10",  1, 1.8, 168.0, "DYN", None),
    ("DYN_RSI70",  1, 1.8, 144.0, "DYN", None),
    ("TWOSTAGE",   1, 1.4, 120.0, "2S",  (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
    ("TWOSTAGE_M", 1, 1.6, 144.0, "2S",  (1.20, 0.45, 0.15, 0.50, 0.80, 0.50)),
    ("TWOSTAGE_L", 1, 1.8, 168.0, "2S",  (1.25, 0.45, 0.15, 0.50, 0.85, 0.55)),
]


def get_signals_ek10(tf: str, df: pd.DataFrame) -> list[tuple[str, bool, np.ndarray, np.ndarray]]:
    """Return (sig_id, uses_macro, mask, regime_mask)."""
    bull = df["d1_bull200"].to_numpy() == 1
    c = df["c"].to_numpy(float); l = df["l"].to_numpy(float)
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
    ll10 = df["ll10_prev"].to_numpy(float); ll20 = df["ll20_prev"].to_numpy(float)
    pdl = df["pdl"].to_numpy(float); p2dl = df["p2dl"].to_numpy(float); pwl = df["pwl"].to_numpy(float)
    ll_c7 = pd.Series(df["ll_c7"]).shift(1).to_numpy(float)

    def _col(nm):
        return df[nm].to_numpy(float) if nm in df.columns else np.full(len(df), np.nan)

    n225_r3 = _col("n225_r3")
    dxy_c = _col("dxy_c"); dxy_e20 = _col("dxy_ema20")
    eur_c = _col("eurusd_c"); eur_e20 = _col("eurusd_ema20")
    vix = _col("vix"); vix9d = _col("vix9d"); vvix_c5 = _col("vvix_chg5")
    btc_c = _col("btc_c"); btc_e20 = _col("btc_ema20")
    dix = _col("dix")
    cl_c = _col("cl_c"); cl_e20 = _col("cl_ema20")
    qqq_c = _col("qqq_c"); qqq_e20 = _col("qqq_ema20")
    hyg_c = _col("hyg_c"); hyg_e20 = _col("hyg_ema20")
    ibgl_c = _col("ibgl_c"); ibgl_e20 = _col("ibgl_ema20")

    dip_fast = (r2 < 25.0) | (wr5 < -80.0)
    dip_rej = (bbz < -1.0) & (ibs > 0.45)
    dip_osc = ((stk < 28.0) & (stk > std)) | ((cci_p1 < -100.0) & (cci > -100.0))

    return [
        # Territory B: Pure Price-Action (0 external data!)
        ("TB_PDL_SWEEP",   False, bull & (l < pdl) & (c > pdl) & (ibs > 0.45), bull),
        ("TB_P2DL_SWEEP",  False, bull & (l < p2dl) & (c > p2dl) & (ibs > 0.45), bull),
        ("TB_PWL_SWEEP",   False, bull & (l < pwl) & (c > pwl) & (ibs > 0.45), bull),
        ("TB_TSOUP10",     False, bull & (l < ll10) & (c > ll10) & (ibs > 0.45), bull),
        ("TB_TSOUP20",     False, bull & (l < ll20) & (c > ll20) & (ibs > 0.45), bull),
        ("TB_LINREG_REJ",  False, bull & (lrz < -1.4) & (ibs > 0.45), bull),
        ("TB_LINREG_RE",   False, bull & (lrz_p1 < -1.5) & (lrz > -1.5), bull),
        ("TB_KC_PIERCE",   False, bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.45), bull),
        ("TB_KC_REENT",    False, bull & (c_p1 < kc_p1) & (c > kc_lo), bull),
        ("TB_BBZ12_REJ",   False, bull & (bbz < -1.2) & (ibs > 0.45), bull),
        ("TB_BBRE18",      False, bull & (bbz_p1 < -1.8) & (bbz > -1.8), bull),
        ("TB_CCI100_UP",   False, bull & (cci_p1 < -100.0) & (cci > -100.0), bull),
        ("TB_STOCH25_X",   False, bull & (stk < 25.0) & (stk > std), bull),
        ("TB_ULT38_UP",    False, bull & (uo_p1 < 38.0) & (uo > 38.0), bull),
        ("TB_DEMARK35_UP", False, bull & (dem_p1 < 0.35) & (dem > 0.35), bull),
        ("TB_STOCHRSI_UP", False, bull & (srsi_p1 < 0.15) & (srsi > 0.15), bull),
        ("TB_RSI4_25_UP",  False, bull & (r4_p1 < 25.0) & (r4 > 25.0), bull),
        ("TB_RSI7_30_UP",  False, bull & (r7_p1 < 30.0) & (r7 > 30.0), bull),
        ("TB_WR3_90",      False, bull & (wr3 < -90.0), bull),
        ("TB_WR5_85",      False, bull & (wr5 < -85.0), bull),
        ("TB_CRSI20",      False, bull & (crsi < 20.0), bull),
        ("TB_LRSI20_UP",   False, bull & (lrsi5_p1 < 0.20) & (lrsi5 > lrsi5_p1), bull),
        ("TB_DBL7",        False, bull & (c <= ll_c7), bull),
        # Territory A: New Macro / Cross-Asset Catalysts (avail_t = 22:00 UTC)
        ("TA_N225_DIP",    True,  bull & (n225_r3 > 0.003) & dip_fast, bull),
        ("TA_DXYBULL_DIP", True,  bull & (dxy_c > dxy_e20) & dip_fast, bull & (dxy_c > dxy_e20)),
        ("TA_EURBEAR_DIP", True,  bull & (eur_c < eur_e20) & dip_fast, bull & (eur_c < eur_e20)),
        ("TA_VIX9D_DIP",   True,  bull & (vix9d < 0.96 * vix) & dip_fast, bull),
        ("TA_VVIXDN_DIP",  True,  bull & (vvix_c5 < -0.02) & dip_fast, bull),
        ("TA_BTCBULL_DIP", True,  bull & (btc_c > btc_e20) & dip_fast, bull & (btc_c > btc_e20)),
        ("TA_DIX43_DIP",   True,  bull & (dix > 0.43) & dip_fast, bull & (dix > 0.43)),
        ("TA_OILBEAR_DIP", True,  bull & (cl_c < cl_e20) & dip_fast, bull & (cl_c < cl_e20)),
        ("TA_QQQBULL_DIP", True,  bull & (qqq_c > qqq_e20) & dip_fast, bull & (qqq_c > qqq_e20)),
        ("TA_HYGBULL_DIP", True,  bull & (hyg_c > hyg_e20) & dip_fast, bull & (hyg_c > hyg_e20)),
        ("TA_IBGL_OSC",    True,  bull & (ibgl_c > ibgl_e20) & dip_osc, bull & (ibgl_c > ibgl_e20)),
        ("TA_EURBEAR_OSC", True,  bull & (eur_c < eur_e20) & dip_osc, bull & (eur_c < eur_e20)),
        ("TA_OILBEAR_REJ", True,  bull & (cl_c < cl_e20) & dip_rej, bull & (cl_c < cl_e20)),
        ("TA_DIX43_REJ",   True,  bull & (dix > 0.43) & dip_rej, bull & (dix > 0.43)),
    ]


def main() -> None:
    print("=== EK-10 KEŞİF SCAN (STRICTLY < 2022-01-01): ANCHORED vs ALL 9 (INCLUDING DX-07!) ===")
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

    locked9_s = {}
    for sid in g20_mod.ALL8:
        tr_l, _ = g20_mod.run_dx(m1_dk, sid, d1_override=d1_dk)
        locked9_s[sid] = eng.daily_pnl_series(tr_l, eng.T_KESIF_START, eng.T_TEST_START)
    locked9_s["DX_XETRA_BOND_2SM"] = eng.daily_pnl_series(run_dx07(m1_dk, d1_dk, aux), eng.T_KESIF_START, eng.T_TEST_START)
    core7_ids = list(g20_mod.CORE6) + ["DX_XETRA_BOND_2SM"]
    print(f"Anchored KEŞİF orthogonality vs ALL {len(locked9_s)} strategies (7 Core + 2 Snipers).")

    tfs = ["H3X", "H4B", "H6", "H8X", "H12", "XETRA_2B", "XETRA_3B", "RB30", "RB45", "RB60", "RB70", "RB80"]
    tested = 0
    stage_a = 0
    survivors = []

    for tf in tfs:
        df_dk = build_tf_ek10(m1_dk, d1_dk, aux, tf)
        ec_dk = ek7_mod.precompute_exits_ek7(df_dk)
        sigs_dk = get_signals_ek10(tf, df_dk)
        atr_dk = df_dk["d1_atr14"].to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        bull_dk = df_dk["d1_bull200"].to_numpy() == 1
        r_idx_bull = np.flatnonzero(bull_dk & np.isfinite(atr_dk) & (atr_dk > min_sd))
        r_idx_bull = r_idx_bull[::max(1, len(r_idx_bull) // 500)]
        reg_cache: dict[str, float] = {}
        x_frames = None
        tf_hits = 0

        for sname, uses_macro, mask, reg_mask in sigs_dk:
            idx = np.flatnonzero(mask & np.isfinite(atr_dk) & (atr_dk > min_sd))
            if len(idx) < 50:
                tested += len(EXITS_EK10)
                continue
            for ex_spec in EXITS_EK10:
                tested += 1
                tr = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, 300)
                st = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=300)
                if st["n"] < 50 or st["wr"] < 0.725 or st["avg_r"] < 0.035 or st["pf"] < 1.35:
                    continue
                if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
                    continue
                tr_s = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, 300)
                st_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=80)
                if st_s["avg_r"] < 0.018:
                    continue

                # 3/3 KEŞİF SL-plateau
                sl_ok = True
                for d_sl in (-0.3, +0.3):
                    alt_spec = (ex_spec[0], ex_spec[1], round(ex_spec[2] + d_sl, 2), ex_spec[3], ex_spec[4], ex_spec[5])
                    st_alt = eng.eval_trades(ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, alt_spec, 1.0, 1.0, 300), eng.T_KESIF_START, eng.T_TEST_START, n_boot=60)
                    if st_alt["avg_r"] <= 0.010 or st_alt["wr"] < 0.70:
                        sl_ok = False
                        break
                if not sl_ok:
                    continue

                # KEŞİF E169 TriggerPay >= +0.025R
                ekn = ex_spec[0]
                if ekn not in reg_cache:
                    reg_cache[ekn] = eng.eval_trades(
                        ek4_mod.run_exit(m1_dk, df_dk, ec_dk, r_idx_bull, ex_spec, 1.0, 1.0, 300),
                        eng.T_KESIF_START, eng.T_TEST_START, n_boot=60,
                    )["avg_r"]
                trig_k = round(st["avg_r"] - reg_cache[ekn], 4)
                if trig_k < 0.025:
                    continue
                stage_a += 1

                sk = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {k: round(eng.corr_active_days(sk, v), 3) for k, v in locked9_s.items()}
                max_rho7 = max(abs(rhos[k]) for k in core7_ids)
                max_rho9 = max(abs(v) for v in rhos.values())
                if max_rho7 > 0.28 or max_rho9 > 0.30:
                    continue

                if x_frames is None:
                    x_frames = {}
                    for fn, fm, fd1 in [("PEP", m1_pep, d1_pep), ("EU", m1_eu, d1_eu), ("FR", m1_fr, d1_fr)]:
                        fdf = build_tf_ek10(fm, fd1, aux, tf)
                        x_frames[fn] = (fm, fdf, ek7_mod.precompute_exits_ek7(fdf), dict((s[0], s[2]) for s in get_signals_ek10(tf, fdf)))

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
                pep_ok = (x_stats["PEP"]["n"] >= 15 and pep_r >= 0.010 and x_stats["PEP"]["wr"] >= 0.68)
                sib_ok = ((eu_r > 0.0 or fr_r > 0.0) and 0.5 * (eu_r + fr_r) >= 0.015)
                if not (pep_ok and sib_ok):
                    continue

                tf_hits += 1
                pure_b = 0.020 if not uses_macro else 0.0
                both_b = 0.015 if (eu_r > 0.0 and fr_r > 0.0) else 0.0
                rob_score = min(st_s["avg_r"], pep_r, 0.5 * (eu_r + fr_r)) + 0.5 * trig_k + pure_b + both_b + 0.0005 * st["n"] - 0.12 * max_rho7
                survivors.append({
                    "id": f"EK10_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "uses_macro": uses_macro, "exit": ex_spec[0], "sl_m": ex_spec[2], "mh": ex_spec[3],
                    "n": st["n"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"], "pf": st["pf"],
                    "p_ev": st["p_ev"], "sharpe": st["sharpe"], "stress_r": st_s["avg_r"], "trig_k": trig_k,
                    "rob_score": round(rob_score, 4),
                    "rhos_locked9": rhos, "max_rho_core7": round(max_rho7, 3), "max_rho_locked9": round(max_rho9, 3),
                    "pep_k": {"n": x_stats["PEP"]["n"], "wr": x_stats["PEP"]["wr"], "r": pep_r},
                    "eu_k": {"n": x_stats["EU"]["n"], "wr": x_stats["EU"]["wr"], "r": eu_r},
                    "fr_k": {"n": x_stats["FR"]["n"], "wr": x_stats["FR"]["wr"], "r": fr_r},
                    "_series": sk,
                })
        print(f"  TF {tf:10s} (bars={len(df_dk):5d}): Dual-Broker + Ortho9 hits = {tf_hits}")

    survivors.sort(key=lambda x: -x["rob_score"])
    selected = []
    sel_s = []
    for cand in survivors:
        sc = cand["_series"]
        if any(abs(eng.corr_active_days(sc, so)) > 0.24 for so in sel_s):
            continue
        if sum(1 for x in selected if x["sig"] == cand["sig"]) >= 2:
            continue
        if sum(1 for x in selected if x["tf"] == cand["tf"]) >= 4:
            continue
        selected.append({k: v for k, v in cand.items() if k != "_series"})
        sel_s.append(sc)
        if len(selected) >= 20:
            break

    print(f"\nTotal EK-10 KEŞİF tested: {tested:,} | Stage-A pass: {stage_a} | Dual-Broker+Ortho9 survivors: {len(survivors)} | Frozen Shortlist: {len(selected)}")
    for i, c in enumerate(selected, 1):
        mac = "[MAC]" if c["uses_macro"] else "[PUR]"
        print(
            f"  {i:2d}. {mac} {c['id']:38s} | DK n={c['n']:3d} WR={100*c['wr']:5.1f}% R={c['avg_r']:+.4f} trK={c['trig_k']:+.3f} PF={c['pf']:4.2f} "
            f"rho7/9={c['max_rho_core7']:.2f}/{c['max_rho_locked9']:.2f} | PEP={c['pep_k']['r']:+.3f}({c['pep_k']['n']}) EU={c['eu_k']['r']:+.3f} FR={c['fr_k']['r']:+.3f}"
        )

    clean_all = [{k: v for k, v in x.items() if k != "_series"} for x in survivors]
    (OUT / "kesif_ek10_hits.json").write_text(json.dumps({
        "tested": tested, "stage_a_pass": stage_a, "n_survivors": len(clean_all),
        "frozen_shortlist": selected, "all_survivors": clean_all[:200],
    }, indent=2))
    print("\nSaved kesif_ek10_hits.json")


if __name__ == "__main__":
    main()

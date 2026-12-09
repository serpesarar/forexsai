"""EK-5 KEŞİF ONLY (STRICTLY < 2022-01-01):
New Institutional Oscillators (DeMarker14, UltOsc, StochRSI, CMO14, ROC3_Z, Rubber-Band EMA20, Climax Hammer, PML)
+ Wider Swing TFs (H4X, H6X, H8, H12X, XETRA_D1, D1, RB30, RB40, RB45, RB65, RB75, RB85) with n_kesif >= 34
+ German Export Macro & Calendar Flows.
Dual-Broker KEŞİF Guard (Duka + Pepperstone GER40 + EUSTX50 + Clean FRA40 strictly < 2022-01-01)
& Strict Orthogonality (max|rho| <= 0.25) against ALL 6 Locked Champions (DX-01..06)."""
from __future__ import annotations

import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng
import features_ek4 as fe4
import features_ek5 as fe5

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def build_tf_ek5(m1: eng.M1Data, d1: pd.DataFrame, aux: pd.DataFrame, tf: str) -> pd.DataFrame:
    if tf == "D1":
        return eng.attach_daily_aux(d1, aux)
    if tf == "XETRA_D1":
        return fe5.build_xetra_d1_ek5(m1, d1, aux)
    if tf == "H4X":
        raw = eng.resample_causal(m1, 14400, day_offset_sec=3600)
    elif tf == "H6X":
        raw = eng.resample_causal(m1, 21600, day_offset_sec=7200)
    elif tf == "H8":
        raw = eng.resample_causal(m1, 28800, day_offset_sec=0)
    elif tf == "H12X":
        raw = eng.resample_causal(m1, 43200, day_offset_sec=8 * 3600)
    elif tf.startswith("RB"):
        raw = eng.build_event_bars_causal(m1, d1, "range", int(tf[2:]) / 100.0)
    else:
        raise ValueError(tf)
    return eng.attach_daily_aux(eng.attach_d1_context(fe5.add_ek5_features(raw), d1), aux)


def precompute_exits_ek5(df: pd.DataFrame) -> dict[str, np.ndarray]:
    ec = ek4_mod.precompute_exit_times(df)
    ec["DYN_EMA8"] = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["ema8"].to_numpy(float))
    return ec


EXITS_EK5 = ek4_mod.BUY_EXITS + [("DYN_EMA8", 1, 1.8, 168.0, "DYN", None)]


def get_signals_ek5(tf: str, df: pd.DataFrame) -> list[tuple[str, np.ndarray, np.ndarray]]:
    is_d1 = (tf == "D1")
    bull = (df["c"].to_numpy(float) > df["ema200"].to_numpy(float)) if is_d1 else (df["d1_bull200"].to_numpy() == 1)
    c = df["c"].to_numpy(float); l = df["l"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    rsi2 = df["rsi2"].to_numpy(float)
    dem = df["demarker14"].to_numpy(float); dem_p1 = pd.Series(dem).shift(1).to_numpy(float)
    uo = df["ultosc"].to_numpy(float); uo_p1 = pd.Series(uo).shift(1).to_numpy(float)
    srsi = df["stoch_rsi"].to_numpy(float); srsi_p1 = pd.Series(srsi).shift(1).to_numpy(float)
    cmo = df["cmo14"].to_numpy(float); cmo_p1 = pd.Series(cmo).shift(1).to_numpy(float)
    r3z = df["roc3_z"].to_numpy(float)
    dema = df["dist_ema20_atr"].to_numpy(float)
    trr = df["tr_ratio"].to_numpy(float)
    ema20 = df["ema20"].to_numpy(float); ema50 = df["ema50"].to_numpy(float)
    pwl = df["pwl"].to_numpy(float); pml = df["pml"].to_numpy(float)
    ll10 = df["ll10_prev"].to_numpy(float); ll20 = df["ll20_prev"].to_numpy(float)
    kc_lo = df["kc_lo"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float)
    ll_c7 = pd.Series(df["ll_c7"]).shift(1).to_numpy(float)
    ll_c5 = pd.Series(df["ll_c5"]).shift(1).to_numpy(float)
    wr3 = df["willr3"].to_numpy(float); wr5 = df["willr5"].to_numpy(float)
    crsi = df["crsi"].to_numpy(float)
    lrsi5 = df["lrsi5"].to_numpy(float); lrsi5_p1 = pd.Series(lrsi5).shift(1).to_numpy(float)
    r310 = df["r310"].to_numpy(float); r310_p1 = pd.Series(r310).shift(1).to_numpy(float)
    r310_s = df["r310_sig"].to_numpy(float)
    is_oct = df["is_oct_apr"].to_numpy() == 1
    is_tom = df["is_tom"].to_numpy() == 1
    is_opex = df["is_opex_wk"].to_numpy() == 1

    def _col(name):
        return df[name].to_numpy(float) if name in df.columns else np.full(len(df), np.nan)

    eur5 = _col("eurusd_r5"); ibgl5 = _col("ibgl_r5"); tlt5 = _col("tlt_r5")
    spy_dax3 = _col("spy_minus_dax_r3"); sap5 = _col("sap_r5"); gd5 = _col("gdaxi_r5")
    cl5 = _col("cl_r5"); hql5 = _col("hyg_lqd_r5")
    dip_gen = (rsi2 < 30.0) | (ibs < 0.35)

    return [
        # AG: Brand-new institutional oscillators & microstructure
        ("AG_DEMARK30_UP",  bull & (dem_p1 < 0.30) & (dem > 0.30), bull),
        ("AG_DEMARK35_IBS", bull & (dem < 0.35) & (ibs > 0.45), bull),
        ("AG_ULT35_UP",     bull & (uo_p1 < 35.0) & (uo > 35.0), bull),
        ("AG_ULT40_IBS",    bull & (uo < 40.0) & (ibs > 0.50), bull),
        ("AG_STOCHRSI_UP",  bull & (srsi_p1 < 0.15) & (srsi > 0.15), bull),
        ("AG_STOCHRSI_20",  bull & (srsi < 0.20) & (ibs > 0.45), bull),
        ("AG_CMO40_UP",     bull & (cmo_p1 < -40.0) & (cmo > -40.0), bull),
        ("AG_CMO30_IBS",    bull & (cmo < -30.0) & (ibs > 0.50), bull),
        ("AG_ROC3Z_REJ",    bull & (r3z < -1.5) & (ibs > 0.45), bull),
        ("AG_RUBBER15",     bull & (dema < -1.5) & (ibs > 0.45), bull),
        ("AG_RUBBER12",     bull & (dema < -1.2) & (ibs > 0.50), bull),
        ("AG_CLIMAX_HAM",   bull & (trr > 1.4) & (ibs > 0.60) & (c < ema20), bull),
        ("AG_PML_SWEEP",    bull & (l < pml) & (c > pml) & (ibs > 0.40), bull),
        ("AG_PWL_SWEEP",    bull & (l < pwl) & (c > pwl) & (ibs > 0.45), bull),
        # AH: Classic high-WR setups now enabled on wider swing TFs (n_kesif >= 34)
        ("AH_DBL7",         bull & (c <= ll_c7), bull),
        ("AH_DBL5",         bull & (c <= ll_c5) & (ibs < 0.40), bull),
        ("AH_WR3_90",       bull & (wr3 < -90.0), bull),
        ("AH_WR5_85",       bull & (wr5 < -85.0), bull),
        ("AH_CRSI20",       bull & (crsi < 20.0), bull),
        ("AH_LRSI15",       bull & (lrsi5 < 0.15), bull),
        ("AH_LRSI20_UP",    bull & (lrsi5_p1 < 0.20) & (lrsi5 > lrsi5_p1), bull),
        ("AH_R310_PULL",    bull & (r310_s > 0.0) & (r310 < 0.0) & (r310 > r310_p1), bull),
        ("AH_KC_PIERCE",    bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.45), bull),
        ("AH_TSOUP10",      bull & (l < ll10) & (c > ll10) & (ibs > 0.45), bull),
        ("AH_TSOUP20",      bull & (l < ll20) & (c > ll20) & (ibs > 0.45), bull),
        ("AH_BBZ15",        bull & (bbz < -1.5) & (ibs > 0.45), bull),
        ("AH_EMA50_REJ",    bull & (l < ema50) & (c > ema50) & (ibs > 0.50), bull),
        # AI: German Export Macro & Cross-Asset
        ("AI_WEAKEUR_DIP",  bull & (eur5 < 0.0) & dip_gen, bull & (eur5 < 0.0)),
        ("AI_BONDUP_DIP",   bull & ((ibgl5 > 0.002) | (tlt5 > 0.004)) & dip_gen, bull),
        ("AI_USLAG_DIP",    bull & (spy_dax3 > 0.002) & dip_gen, bull),
        ("AI_SAP_LEAD",     bull & (sap5 > gd5) & dip_gen, bull),
        ("AI_OIL_RELIEF",   bull & (cl5 < -0.015) & dip_gen, bull),
        ("AI_CRED_UP",      bull & (hql5 > 0.0) & dip_gen, bull),
        # AJ: Calendar & Institutional Flows
        ("AJ_OCTAPR_DIP",   bull & is_oct & ((rsi2 < 25.0) | (ibs < 0.30)), bull & is_oct),
        ("AJ_TOM_DIP",      bull & is_tom & ((ibs < 0.45) | (rsi2 < 35.0)), bull & is_tom),
        ("AJ_OPEX_DIP",     bull & is_opex & ((ibs < 0.40) | (rsi2 < 30.0)), bull & is_opex),
    ]


def compute_locked6_kesif(m1_dk: eng.M1Data, d1_dk: pd.DataFrame, aux: pd.DataFrame) -> dict[str, pd.Series]:
    locked = {}
    for cid in ("DX_H8_BBZ_PREVH", "DX_RB35_CCI_2S", "DX_H6X_TSOUP_PREVH"):
        tr, _ = a13_mod.run_final_3(m1_dk, cid, d1_override=d1_dk)
        locked[cid] = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
    # Add DX-04, DX-05, DX-06
    ex_map = {e[0]: e for e in ek4_mod.BUY_EXITS}
    for cid, tf, sname, ex_name in [
        ("DX_RB50_PWL_HH7", "RB50", "AC_PWL_SWEEP", "DYN_HH7"),
        ("DX_H6X_STOCH_H2", "H6X", "AB_STOCH25_X", "DYN_HIGH2"),
        ("DX_H6X_BBRE_RSI70", "H6X", "AA_BBREENT_BULL", "DYN_RSI70"),
    ]:
        df = ek4_mod.build_tf_frame(m1_dk, d1_dk, aux, tf)
        ec = ek4_mod.precompute_exit_times(df)
        smap = {s[0]: s[2] for s in ek4_mod.get_signals_ek4(tf, df)}
        atr = df["d1_atr14"].to_numpy(float)
        idx = np.flatnonzero(smap[sname] & np.isfinite(atr) & (atr > 0.0005 * df["c"].to_numpy(float)))
        tr = ek4_mod.run_exit(m1_dk, df, ec, idx, ex_map[ex_name], 1.0, 1.0, 300)
        locked[cid] = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
    return locked


def main() -> None:
    print("=== EK-5 DUAL-BROKER & CROSS-MARKET KEŞİF SCAN (STRICTLY < 2022-01-01, vs 6 LOCKED) ===")
    aux = eng.load_daily_aux()
    m1_dk = ek4_mod.slice_kesif(eng.load_dax_duka_m1(2018))
    m1_pep = ek4_mod.slice_kesif(eng.load_mt5_eu_m1("GER40", 2020))
    m1_eu = ek4_mod.slice_kesif(t12_mod.load_mt5_eu_clean("EUSTX50", 2018))
    m1_fr = ek4_mod.slice_kesif(t12_mod.load_mt5_eu_clean("FRA40", 2018))
    for nm, mm in [("DUKA", m1_dk), ("PEP", m1_pep), ("EUSTX50", m1_eu), ("FRA40", m1_fr)]:
        assert int(mm.t[-1]) < eng.T_TEST_START, f"LEAK GUARD FAILED ON {nm}!"

    d1_dk = fe5.add_ek5_features(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    d1_pep = fe5.add_ek5_features(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    d1_eu = fe5.add_ek5_features(eng.resample_causal(m1_eu, 86400, day_offset_sec=7200))
    d1_fr = fe5.add_ek5_features(eng.resample_causal(m1_fr, 86400, day_offset_sec=7200))

    locked_s = compute_locked6_kesif(m1_dk, d1_dk, aux)
    print(f"Locked 6 champions KEŞİF anchors ready: {list(locked_s.keys())}")

    tfs = ["H4X", "H6X", "H8", "H12X", "XETRA_D1", "D1", "RB30", "RB40", "RB45", "RB65", "RB75", "RB85"]
    tested = 0
    stage_a = 0
    survivors = []

    for tf in tfs:
        max_gap = 36000 if tf == "D1" else 300
        is_d1 = (tf == "D1")
        df_dk = build_tf_ek5(m1_dk, d1_dk, aux, tf)
        ec_dk = precompute_exits_ek5(df_dk)
        sigs_dk = get_signals_ek5(tf, df_dk)
        atr_dk = (df_dk["atr14"] if is_d1 else df_dk["d1_atr14"]).to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        x_frames = None
        tf_hits = 0

        for sname, mask, reg_mask in sigs_dk:
            idx = np.flatnonzero(mask & np.isfinite(atr_dk) & (atr_dk > min_sd))
            if len(idx) < 34:
                tested += len(EXITS_EK5)
                continue
            for ex_spec in EXITS_EK5:
                tested += 1
                tr = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, max_gap)
                st = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=400)
                if st["n"] < 34 or st["wr"] < 0.72 or st["avg_r"] < 0.035 or st["pf"] < 1.35:
                    continue
                if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
                    continue
                tr_s = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, max_gap)
                st_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)
                if st_s["avg_r"] <= 0.020:
                    continue
                stage_a += 1

                # Orthogonality vs ALL 6 locked champions in KEŞİF
                sk = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {k: round(eng.corr_active_days(sk, v), 3) for k, v in locked_s.items()}
                max_rho = max(abs(x) for x in rhos.values())
                if max_rho > 0.25:
                    continue

                # Cross-broker & Cross-market KEŞİF guard (< 2022-01-01)
                if x_frames is None:
                    x_frames = {}
                    for fn, fm, fd1 in [("PEP", m1_pep, d1_pep), ("EU", m1_eu, d1_eu), ("FR", m1_fr, d1_fr)]:
                        fdf = build_tf_ek5(fm, fd1, aux, tf)
                        x_frames[fn] = (fm, fdf, precompute_exits_ek5(fdf), dict((s[0], s[1]) for s in get_signals_ek5(tf, fdf)))

                x_stats = {}
                for fn in ("PEP", "EU", "FR"):
                    fm, fdf, fec, fsigs = x_frames[fn]
                    fa = (fdf["atr14"] if is_d1 else fdf["d1_atr14"]).to_numpy(float)
                    fidx = np.flatnonzero(fsigs[sname] & np.isfinite(fa) & (fa > 0.0005 * fdf["c"].to_numpy(float)))
                    ftr = ek4_mod.run_exit(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, max_gap)
                    x_stats[fn] = eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)

                pep_ok = (x_stats["PEP"]["n"] >= 10 and x_stats["PEP"]["avg_r"] > 0.0 and x_stats["PEP"]["wr"] >= 0.65)
                eu_r, fr_r = x_stats["EU"]["avg_r"], x_stats["FR"]["avg_r"]
                sib_ok = (max(eu_r, fr_r) >= 0.02 and 0.5 * (eu_r + fr_r) >= 0.015 and (x_stats["EU"]["n"] + x_stats["FR"]["n"]) >= 30)
                if not (pep_ok and sib_ok):
                    continue

                tf_hits += 1
                survivors.append({
                    "id": f"EK5_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "exit": ex_spec[0], "sl_m": ex_spec[2], "mh": ex_spec[3],
                    "n": st["n"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"], "pf": st["pf"],
                    "p_ev": st["p_ev"], "sharpe": st["sharpe"], "stress_r": st_s["avg_r"],
                    "rhos_locked6": rhos, "max_rho_locked6": round(max_rho, 3),
                    "pep_k": {"n": x_stats["PEP"]["n"], "wr": x_stats["PEP"]["wr"], "r": x_stats["PEP"]["avg_r"]},
                    "eu_k": {"n": x_stats["EU"]["n"], "wr": x_stats["EU"]["wr"], "r": eu_r},
                    "fr_k": {"n": x_stats["FR"]["n"], "wr": x_stats["FR"]["wr"], "r": fr_r},
                    "_series": sk,
                })
        print(f"  TF {tf:8s}: Dual-Broker + Ortho vs 6 hits = {tf_hits}")

    survivors.sort(key=lambda x: -(x["sharpe"] + 4.0 * min(x["eu_k"]["r"], x["fr_k"]["r"]) + 2.0 * x["pep_k"]["r"]))
    selected = []
    sel_s = []
    for cand in survivors:
        sc = cand["_series"]
        if any(abs(eng.corr_active_days(sc, so)) > 0.25 for so in sel_s):
            continue
        if sum(1 for x in selected if x["sig"] == cand["sig"]) >= 2:
            continue
        selected.append({k: v for k, v in cand.items() if k != "_series"})
        sel_s.append(sc)
        if len(selected) >= 20:
            break

    print(f"\nTotal EK-5 KEŞİF tested: {tested:,} | Stage-A Duka pass: {stage_a} | Dual-Broker+Ortho survivors: {len(survivors)} | Frozen Shortlist: {len(selected)}")
    for i, c in enumerate(selected, 1):
        print(
            f"  {i:2d}. {c['id']:35s} | DK n={c['n']:3d} WR={100*c['wr']:5.1f}% R={c['avg_r']:+.4f} PF={c['pf']:4.2f} Sh={c['sharpe']:4.2f} "
            f"maxRho6={c['max_rho_locked6']:.2f} | PEP={c['pep_k']['r']:+.3f}({c['pep_k']['n']}) EU={c['eu_k']['r']:+.3f} FR={c['fr_k']['r']:+.3f}"
        )

    clean_all = [{k: v for k, v in x.items() if k != "_series"} for x in survivors]
    (OUT / "kesif_ek5_hits.json").write_text(json.dumps({"tested": tested, "stage_a_pass": stage_a, "n_survivors": len(clean_all), "frozen_shortlist": selected, "all_survivors": clean_all[:100]}, indent=2))
    print("\nSaved kesif_ek5_hits.json")


if __name__ == "__main__":
    main()

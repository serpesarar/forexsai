"""EK-6 KEŞİF ONLY (STRICTLY < 2022-01-01): High-N (n_kesif >= 52 -> 9y n >= 120 guaranteed!)
new institutional mechanisms: MTF D1-RSI2 + LTF green turn, MACD-Hist turn below zero, Strong-Trend
1-bar pullback, Donchian-20 Midline reclaim, 2-bar exhaustion turn, CumRSI2_2/3, high-N UltOsc/DeMarker/RSI5/CMO,
Low-ADX MR + new exits DYN_SMA5 / DYN_EMA10 / TWOSTAGE_FAST.
Dual-broker KEŞİF guard (Duka + Pep + EU + FR < 2022) & orthogonality vs DX-01..06 (max|rho| <= 0.25)."""
from __future__ import annotations

import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng
import features_ek5 as fe5

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
ek5_mod = SourceFileLoader("ek5_mod", str(Path(__file__).resolve().parent / "16_kesif_ek5_new_osc_and_swing.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def precompute_exits_ek6(df: pd.DataFrame) -> dict[str, np.ndarray]:
    ec = ek5_mod.precompute_exits_ek5(df)
    c = df["c"].to_numpy(float)
    ec["DYN_SMA5"] = ek2_mod.compute_dyn_exit_times(df, c > df["sma5"].to_numpy(float))
    ec["DYN_EMA10"] = ek2_mod.compute_dyn_exit_times(df, c > df["ema10"].to_numpy(float))
    return ec


EXITS_EK6 = ek5_mod.EXITS_EK5 + [
    ("DYN_SMA5",      1, 1.8, 144.0, "DYN", None),
    ("DYN_EMA10",     1, 1.8, 168.0, "DYN", None),
    ("TWOSTAGE_FAST", 1, 1.5, 120.0, "2S",  (0.95, 0.30, 0.08, 0.50, 0.60, 0.35)),
]


def get_signals_ek6(tf: str, df: pd.DataFrame) -> list[tuple[str, np.ndarray, np.ndarray]]:
    bull = df["d1_bull200"].to_numpy() == 1
    strong_bull = bull & (df["d1_ema20"].to_numpy(float) > df["d1_ema50"].to_numpy(float))
    c = df["c"].to_numpy(float); o = df["o"].to_numpy(float)
    h = df["h"].to_numpy(float); l = df["l"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    ema20 = df["ema20"].to_numpy(float); ema50 = df["ema50"].to_numpy(float)
    mh = df["macd_hist"].to_numpy(float); mh_p1 = pd.Series(mh).shift(1).to_numpy(float)
    d1_rsi2 = df["d1_rsi2"].to_numpy(float)
    d1_ibs = df["d1_ibs"].to_numpy(float)
    mid_don20 = 0.5 * (df["h"].rolling(20).max() + df["l"].rolling(20).min()).to_numpy(float)
    dn_p1 = pd.Series(df["dn_streak"]).shift(1).to_numpy(float)
    cr2_2 = df["cum_rsi2_2"].to_numpy(float)
    cr2_3 = df["cum_rsi2_3"].to_numpy(float)
    rsi5 = df["rsi5"].to_numpy(float); rsi5_p1 = pd.Series(rsi5).shift(1).to_numpy(float)
    uo = df["ultosc"].to_numpy(float); uo_p1 = pd.Series(uo).shift(1).to_numpy(float)
    dem = df["demarker14"].to_numpy(float); dem_p1 = pd.Series(dem).shift(1).to_numpy(float)
    cmo = df["cmo14"].to_numpy(float); cmo_p1 = pd.Series(cmo).shift(1).to_numpy(float)
    adx = df["adx14"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float)
    r1 = df["r1_atr"].to_numpy(float)
    ll5 = df["ll5_prev"].to_numpy(float)

    return [
        ("AK_MACDH_TURN",   bull & (mh < 0.0) & (mh > mh_p1) & (c > ema50) & (ibs > 0.50), bull),
        ("AK_MTF_D1RSI35",  bull & (d1_rsi2 < 35.0) & (c > o) & (ibs > 0.55), bull),
        ("AK_MTF_D1IBS30",  bull & (d1_ibs < 0.30) & (c > o) & (ibs > 0.55), bull),
        ("AK_STR_RED1",     strong_bull & (c < o) & (ibs < 0.35), strong_bull),
        ("AK_STR_RED_DIP",  strong_bull & (r1 < -0.5) & (ibs < 0.30), strong_bull),
        ("AK_MIDDON_REJ",   bull & (l < mid_don20) & (c > mid_don20) & (ibs > 0.50), bull),
        ("AK_EMA20_REJ",    bull & (l < ema20) & (c > ema20) & (ibs > 0.55), bull),
        ("AK_DN2_GREEN",    bull & (dn_p1 >= 2) & (c > o) & (ibs > 0.50), bull),
        ("AK_CRSI2_30",     bull & (cr2_2 < 30.0), bull),
        ("AK_CRSI3_35",     bull & (cr2_3 < 35.0), bull),
        ("AK_RSI5_35_UP",   bull & (rsi5_p1 < 35.0) & (rsi5 > 35.0), bull),
        ("AK_ULT42_UP",     bull & (uo_p1 < 42.0) & (uo > 42.0), bull),
        ("AK_DEMARK40_UP",  bull & (dem_p1 < 0.40) & (dem > 0.40), bull),
        ("AK_CMO20_UP",     bull & (cmo_p1 < -20.0) & (cmo > -20.0), bull),
        ("AK_LOWADX_IBS25", bull & (adx < 22.0) & (ibs < 0.25), bull),
        ("AK_BBZ08_REJ",    bull & (bbz < -0.8) & (ibs > 0.55) & (c > ema50), bull),
        ("AK_TSOUP5_45",    bull & (l < ll5) & (c > ll5) & (ibs > 0.45), bull),
    ]


def main() -> None:
    print("=== EK-6 HIGH-N (n_kesif >= 52) DUAL-BROKER KEŞİF SCAN (STRICTLY < 2022-01-01) ===")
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

    locked_s = ek5_mod.compute_locked6_kesif(m1_dk, d1_dk, aux)
    tfs = ["H4X", "H6X", "H8", "H12X", "XETRA_D1", "RB40", "RB45", "RB50", "RB60", "RB65", "RB75"]

    tested = 0
    stage_a = 0
    survivors = []

    for tf in tfs:
        df_dk = ek5_mod.build_tf_ek5(m1_dk, d1_dk, aux, tf)
        ec_dk = precompute_exits_ek6(df_dk)
        sigs_dk = get_signals_ek6(tf, df_dk)
        atr_dk = df_dk["d1_atr14"].to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        x_frames = None
        tf_hits = 0

        for sname, mask, reg_mask in sigs_dk:
            idx = np.flatnonzero(mask & np.isfinite(atr_dk) & (atr_dk > min_sd))
            if len(idx) < 52:
                tested += len(EXITS_EK6)
                continue
            for ex_spec in EXITS_EK6:
                tested += 1
                tr = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, 300)
                st = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=400)
                if st["n"] < 52 or st["wr"] < 0.72 or st["avg_r"] < 0.032 or st["pf"] < 1.35:
                    continue
                if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
                    continue
                tr_s = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, 300)
                st_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)
                if st_s["avg_r"] <= 0.018:
                    continue
                stage_a += 1

                sk = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {k: round(eng.corr_active_days(sk, v), 3) for k, v in locked_s.items()}
                max_rho = max(abs(x) for x in rhos.values())
                if max_rho > 0.25:
                    continue

                if x_frames is None:
                    x_frames = {}
                    for fn, fm, fd1 in [("PEP", m1_pep, d1_pep), ("EU", m1_eu, d1_eu), ("FR", m1_fr, d1_fr)]:
                        fdf = ek5_mod.build_tf_ek5(fm, fd1, aux, tf)
                        x_frames[fn] = (fm, fdf, precompute_exits_ek6(fdf), dict((s[0], s[1]) for s in get_signals_ek6(tf, fdf)))

                x_stats = {}
                for fn in ("PEP", "EU", "FR"):
                    fm, fdf, fec, fsigs = x_frames[fn]
                    fa = fdf["d1_atr14"].to_numpy(float)
                    fidx = np.flatnonzero(fsigs[sname] & np.isfinite(fa) & (fa > 0.0005 * fdf["c"].to_numpy(float)))
                    ftr = ek4_mod.run_exit(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, 300)
                    x_stats[fn] = eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)

                pep_ok = (x_stats["PEP"]["n"] >= 18 and x_stats["PEP"]["avg_r"] > 0.01 and x_stats["PEP"]["wr"] >= 0.68)
                eu_r, fr_r = x_stats["EU"]["avg_r"], x_stats["FR"]["avg_r"]
                sib_ok = (eu_r > 0.005 and fr_r > 0.005 and 0.5 * (eu_r + fr_r) >= 0.020)
                if not (pep_ok and sib_ok):
                    continue

                tf_hits += 1
                survivors.append({
                    "id": f"EK6_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "exit": ex_spec[0], "sl_m": ex_spec[2], "mh": ex_spec[3],
                    "n": st["n"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"], "pf": st["pf"],
                    "p_ev": st["p_ev"], "sharpe": st["sharpe"], "stress_r": st_s["avg_r"],
                    "rhos_locked6": rhos, "max_rho_locked6": round(max_rho, 3),
                    "pep_k": {"n": x_stats["PEP"]["n"], "wr": x_stats["PEP"]["wr"], "r": x_stats["PEP"]["avg_r"]},
                    "eu_k": {"n": x_stats["EU"]["n"], "wr": x_stats["EU"]["wr"], "r": eu_r},
                    "fr_k": {"n": x_stats["FR"]["n"], "wr": x_stats["FR"]["wr"], "r": fr_r},
                    "_series": sk,
                })
        print(f"  TF {tf:8s}: High-N Dual-Broker + Ortho vs 6 hits = {tf_hits}")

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
        if len(selected) >= 18:
            break

    print(f"\nTotal EK-6 KEŞİF tested: {tested:,} | Stage-A Duka pass: {stage_a} | Dual-Broker+Ortho survivors: {len(survivors)} | Frozen Shortlist: {len(selected)}")
    for i, c in enumerate(selected, 1):
        print(
            f"  {i:2d}. {c['id']:35s} | DK n={c['n']:3d} WR={100*c['wr']:5.1f}% R={c['avg_r']:+.4f} PF={c['pf']:4.2f} Sh={c['sharpe']:4.2f} "
            f"maxRho6={c['max_rho_locked6']:.2f} | PEP={c['pep_k']['r']:+.3f}({c['pep_k']['n']}) EU={c['eu_k']['r']:+.3f} FR={c['fr_k']['r']:+.3f}"
        )

    clean_all = [{k: v for k, v in x.items() if k != "_series"} for x in survivors]
    (OUT / "kesif_ek6_hits.json").write_text(json.dumps({"tested": tested, "stage_a_pass": stage_a, "n_survivors": len(clean_all), "frozen_shortlist": selected, "all_survivors": clean_all[:100]}, indent=2))
    print("\nSaved kesif_ek6_hits.json")


if __name__ == "__main__":
    main()

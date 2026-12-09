"""EK-7 KEŞİF ONLY (STRICTLY < 2022-01-01):
Brand-new 100% broker-invariant clocks (Causal Renko RK45/60/80/100, Path-Length Information Bars
PB450/700/1000/1400, Phase-Shifted Time H4/H4B/H6/H8X/H12/H12B/D2, RB40/RB55)
x Brand-new Institutional Mechanisms (PDL/P2DL Liquidity Sweeps, LinReg(20) OLS Z-Score,
Hull MA(16), Elder Ray Bear Power, Awesome Oscillator, DPO(20), Wilder RSI(4/7/14), Vortex,
Aroon, Keltner Re-entry, Range-Pos20 Reclaim, Post-Shock Absorption, Pure Renko Structure)
x New & Proven Dynamic/TwoStage Exits.
Strict Dual-Broker KEŞİF Guard (Duka + Pepperstone GER40 + EUSTX50 + Clean FRA40 < 2022-01-01)
& Strict Orthogonality (max|rho_kesif| <= 0.24) against ALL 8 Existing Strategies (DX-01..06 + DX-S1..S2)."""
from __future__ import annotations

import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng
import features_ek7 as fe7

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def precompute_exits_ek7(df: pd.DataFrame) -> dict[str, np.ndarray]:
    c = df["c"].to_numpy(float)
    hp1 = pd.Series(df["h"]).shift(1).to_numpy(float)
    return {
        "DYN_PREVH":   ek2_mod.compute_dyn_exit_times(df, c > hp1),
        "DYN_HIGH2":   ek2_mod.compute_dyn_exit_times(df, c > df["h2_prev"].to_numpy(float)),
        "DYN_HH3":     ek2_mod.compute_dyn_exit_times(df, c >= pd.Series(df["hh_c3"]).shift(1).to_numpy(float)),
        "DYN_HH5":     ek2_mod.compute_dyn_exit_times(df, c >= pd.Series(df["hh_c5"]).shift(1).to_numpy(float)),
        "DYN_HH7":     ek2_mod.compute_dyn_exit_times(df, c >= pd.Series(df["hh_c7"]).shift(1).to_numpy(float)),
        "DYN_EMA5":    ek2_mod.compute_dyn_exit_times(df, c > df["ema5"].to_numpy(float)),
        "DYN_MID10":   ek2_mod.compute_dyn_exit_times(df, c > df["sma10"].to_numpy(float)),
        "DYN_MID20":   ek2_mod.compute_dyn_exit_times(df, c > df["sma20"].to_numpy(float)),
        "DYN_RSI70":   ek2_mod.compute_dyn_exit_times(df, df["rsi2"].to_numpy(float) > 70.0),
        "DYN_IBS75":   ek2_mod.compute_dyn_exit_times(df, df["ibs"].to_numpy(float) > 0.75),
        "DYN_STOCH70": ek2_mod.compute_dyn_exit_times(df, df["stoch_k"].to_numpy(float) > 70.0),
        "DYN_WR20":    ek2_mod.compute_dyn_exit_times(df, df["willr5"].to_numpy(float) > -20.0),
        "DYN_XP":      ek2_mod.compute_xp_exit_times(df, max_bars=12),
    }


EXITS_EK7 = [
    ("DYN_PREVH",   1, 1.8, 168.0, "DYN", None),
    ("DYN_HIGH2",   1, 1.8, 168.0, "DYN", None),
    ("DYN_HH3",     1, 1.8, 144.0, "DYN", None),
    ("DYN_HH5",     1, 1.8, 168.0, "DYN", None),
    ("DYN_HH7",     1, 2.0, 168.0, "DYN", None),
    ("DYN_EMA5",    1, 1.8, 144.0, "DYN", None),
    ("DYN_MID10",   1, 1.8, 168.0, "DYN", None),
    ("DYN_MID20",   1, 2.0, 168.0, "DYN", None),
    ("DYN_RSI70",   1, 1.8, 144.0, "DYN", None),
    ("DYN_IBS75",   1, 1.8, 144.0, "DYN", None),
    ("DYN_STOCH70", 1, 1.8, 168.0, "DYN", None),
    ("DYN_WR20",    1, 1.8, 144.0, "DYN", None),
    ("DYN_XP",      1, 2.0, 144.0, "DYN", None),
    ("TWOSTAGE",    1, 1.4, 120.0, "2S",  (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)),
    ("TWOSTAGE_M",  1, 1.6, 144.0, "2S",  (1.20, 0.45, 0.15, 0.50, 0.80, 0.50)),
]


def get_signals_ek7(tf: str, df: pd.DataFrame) -> list[tuple[str, np.ndarray, np.ndarray]]:
    bull = df["d1_bull200"].to_numpy() == 1
    c = df["c"].to_numpy(float); o = df["o"].to_numpy(float)
    h = df["h"].to_numpy(float); l = df["l"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    ema20 = df["ema20"].to_numpy(float)
    pdl = df["pdl"].to_numpy(float); p2dl = df["p2dl"].to_numpy(float)
    lrz = df["linreg_z20"].to_numpy(float); lrz_p1 = pd.Series(lrz).shift(1).to_numpy(float)
    kc_lo = df["kc_lo"].to_numpy(float)
    c_p1 = pd.Series(c).shift(1).to_numpy(float); o_p1 = pd.Series(o).shift(1).to_numpy(float)
    kc_p1 = pd.Series(kc_lo).shift(1).to_numpy(float)
    dema = df["dist_ema20_atr"].to_numpy(float)
    hs = df["hma16_slope"].to_numpy(float); hs_p1 = pd.Series(hs).shift(1).to_numpy(float)
    bp = df["bear_pow13"].to_numpy(float); bp_p1 = pd.Series(bp).shift(1).to_numpy(float)
    ao = df["ao"].to_numpy(float); ao_p1 = pd.Series(ao).shift(1).to_numpy(float)
    dpo = df["dpo20"].to_numpy(float); dpo_p1 = pd.Series(dpo).shift(1).to_numpy(float)
    r4 = df["rsi4"].to_numpy(float); r4_p1 = pd.Series(r4).shift(1).to_numpy(float)
    r7 = df["rsi7"].to_numpy(float); r7_p1 = pd.Series(r7).shift(1).to_numpy(float)
    r14 = df["rsi14"].to_numpy(float); r14_p1 = pd.Series(r14).shift(1).to_numpy(float)
    vip = df["vi_plus"].to_numpy(float); vim = df["vi_minus"].to_numpy(float)
    vip_p1 = pd.Series(vip).shift(1).to_numpy(float); vim_p1 = pd.Series(vim).shift(1).to_numpy(float)
    ar = df["aroon_osc"].to_numpy(float); ar_p1 = pd.Series(ar).shift(1).to_numpy(float)
    pos20 = df["pos20"].to_numpy(float); pos20_p1 = pd.Series(pos20).shift(1).to_numpy(float)
    trr_p1 = pd.Series(df["tr_ratio"]).shift(1).to_numpy(float)
    dn_p1 = pd.Series(df["dn_streak"]).shift(1).to_numpy(float)
    cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    bbz = df["bb_z"].to_numpy(float); bbz_p1 = pd.Series(bbz).shift(1).to_numpy(float)
    stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
    uo = df["ultosc"].to_numpy(float); uo_p1 = pd.Series(uo).shift(1).to_numpy(float)
    ll10 = df["ll10_prev"].to_numpy(float)
    pwl = df["pwl"].to_numpy(float)

    sigs = [
        # AL: Daily Liquidity Sweeps & Causal LinReg(20) Channel & Keltner Re-entry
        ("AL_PDL_SWEEP",    bull & (l < pdl) & (c > pdl) & (ibs > 0.45), bull),
        ("AL_P2DL_SWEEP",   bull & (l < p2dl) & (c > p2dl) & (ibs > 0.45), bull),
        ("AL_PWL_SWEEP",    bull & (l < pwl) & (c > pwl) & (ibs > 0.45), bull),
        ("AL_LINREG_REJ",   bull & (lrz < -1.4) & (ibs > 0.45), bull),
        ("AL_LINREG_REENT", bull & (lrz_p1 < -1.5) & (lrz > -1.5), bull),
        ("AL_KC_REENT",     bull & (c_p1 < kc_p1) & (c > kc_lo), bull),
        ("AL_RUBBER12",     bull & (dema < -1.2) & (ibs > 0.45), bull),
        # AM: Hull MA(16), Elder Ray Bear Power, Awesome Oscillator, Causal DPO(20)
        ("AM_HMA16_TURN",   bull & (c < ema20) & (hs_p1 < 0.0) & (hs > 0.0), bull),
        ("AM_ELDER_BEAR",   bull & (bp < -0.5) & (bp > bp_p1) & (ibs > 0.50), bull),
        ("AM_AO_DIP_TURN",  bull & (ao < -0.3) & (ao > ao_p1) & (ibs > 0.45), bull),
        ("AM_DPO20_TURN",   bull & (dpo_p1 < -1.0) & (dpo > dpo_p1) & (ibs > 0.45), bull),
        # AN: Wilder RSI(4/7/14), Vortex, Aroon, Range-Pos20 Reclaim, Post-Shock Absorption
        ("AN_RSI4_25_UP",   bull & (r4_p1 < 25.0) & (r4 > 25.0), bull),
        ("AN_RSI7_30_UP",   bull & (r7_p1 < 30.0) & (r7 > 30.0), bull),
        ("AN_RSI14_38_UP",  bull & (r14_p1 < 38.0) & (r14 > 38.0), bull),
        ("AN_VORTEX_X",     bull & (vip_p1 <= vim_p1) & (vip > vim) & (c < ema20), bull),
        ("AN_AROON50_UP",   bull & (ar_p1 < -50.0) & (ar > -50.0), bull),
        ("AN_POS20_RECL",   bull & (pos20_p1 < 0.15) & (pos20 > 0.25), bull),
        ("AN_SHOCK_ABS",    bull & (trr_p1 > 1.4) & (c_p1 < o_p1) & (c > o) & (ibs > 0.55), bull),
        # Also test proven clean triggers ONLY on brand-new clocks (RK*, PB*, H4B, H6, H8X, H12B)
        ("AN_TSOUP10",      bull & (l < ll10) & (c > ll10) & (ibs > 0.45), bull),
        ("AN_STOCH25_X",    bull & (stk < 25.0) & (stk > std), bull),
        ("AN_CCI100_UP",    bull & (cci_p1 < -100.0) & (cci > -100.0), bull),
        ("AN_BBRE18",       bull & (bbz_p1 < -1.8) & (bbz > -1.8), bull),
        ("AN_ULT38_UP",     bull & (uo_p1 < 38.0) & (uo > 38.0), bull),
    ]
    if tf.startswith("RK"):
        # AO: Pure Renko reversal brick structure (2-red or 3-red -> first green brick!)
        sigs.extend([
            ("AO_RK_2RED_GRN", bull & (dn_p1 >= 2) & (c > o), bull),
            ("AO_RK_3RED_GRN", bull & (dn_p1 >= 3) & (c > o), bull),
            ("AO_RK_RSI4_20",  bull & (r4 < 20.0) & (c > o), bull),
            ("AO_RK_BBZ12",    bull & (bbz < -1.2) & (c > o), bull),
        ])
    return sigs


def main() -> None:
    print("=== EK-7 KEŞİF SCAN (STRICTLY < 2022-01-01): NEW CLOCKS (RK/PB/PHASE) + NEW MECHS + ORTHO vs ALL 8 ===")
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

    # Build KEŞİF daily PnL series for ALL 8 locked strategies (DX-01..06 + DX-S1..S2)
    locked8_s = {}
    for sid in g20_mod.ALL8:
        tr_l, _ = g20_mod.run_dx(m1_dk, sid, d1_override=d1_dk)
        locked8_s[sid] = eng.daily_pnl_series(tr_l, eng.T_KESIF_START, eng.T_TEST_START)
    print(f"Computed KEŞİF orthogonality anchor for ALL {len(locked8_s)} existing strategies.")

    tfs = [
        "RK45", "RK60", "RK80", "RK100",
        "PB450", "PB700", "PB1000", "PB1400",
        "H4", "H4B", "H6", "H8X", "H12", "H12B",
        "RB40", "RB55",
    ]

    tested = 0
    stage_a = 0
    survivors = []

    for tf in tfs:
        df_dk = fe7.build_tf_ek7(m1_dk, d1_dk, tf)
        ec_dk = precompute_exits_ek7(df_dk)
        sigs_dk = get_signals_ek7(tf, df_dk)
        atr_dk = df_dk["d1_atr14"].to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        x_frames = None
        tf_hits = 0

        for sname, mask, reg_mask in sigs_dk:
            idx = np.flatnonzero(mask & np.isfinite(atr_dk) & (atr_dk > min_sd))
            if len(idx) < 48:
                tested += len(EXITS_EK7)
                continue
            for ex_spec in EXITS_EK7:
                tested += 1
                tr = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, 300)
                st = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=400)
                if st["n"] < 48 or st["wr"] < 0.72 or st["avg_r"] < 0.035 or st["pf"] < 1.38:
                    continue
                if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
                    continue
                tr_s = ek4_mod.run_exit(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, 300)
                st_s = eng.eval_trades(tr_s, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)
                if st_s["avg_r"] <= 0.020:
                    continue
                stage_a += 1

                sk = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_START)
                rhos = {k: round(eng.corr_active_days(sk, v), 3) for k, v in locked8_s.items()}
                max_rho = max(abs(x) for x in rhos.values())
                if max_rho > 0.24:
                    continue

                if x_frames is None:
                    x_frames = {}
                    for fn, fm, fd1 in [("PEP", m1_pep, d1_pep), ("EU", m1_eu, d1_eu), ("FR", m1_fr, d1_fr)]:
                        fdf = fe7.build_tf_ek7(fm, fd1, tf)
                        x_frames[fn] = (fm, fdf, precompute_exits_ek7(fdf), dict((s[0], s[1]) for s in get_signals_ek7(tf, fdf)))

                x_stats = {}
                for fn in ("PEP", "EU", "FR"):
                    fm, fdf, fec, fsigs = x_frames[fn]
                    fa = fdf["d1_atr14"].to_numpy(float)
                    fidx = np.flatnonzero(fsigs[sname] & np.isfinite(fa) & (fa > 0.0005 * fdf["c"].to_numpy(float)))
                    ftr = ek4_mod.run_exit(fm, fdf, fec, fidx, ex_spec, 1.0, 1.0, 300)
                    x_stats[fn] = eng.eval_trades(ftr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=100)

                pep_ok = (x_stats["PEP"]["n"] >= 16 and x_stats["PEP"]["avg_r"] >= 0.015 and x_stats["PEP"]["wr"] >= 0.68)
                eu_r, fr_r = x_stats["EU"]["avg_r"], x_stats["FR"]["avg_r"]
                sib_ok = (eu_r > 0.010 and fr_r > 0.010 and 0.5 * (eu_r + fr_r) >= 0.025)
                if not (pep_ok and sib_ok):
                    continue

                tf_hits += 1
                survivors.append({
                    "id": f"EK7_{tf}_{sname}_{ex_spec[0]}",
                    "tf": tf, "sig": sname, "exit": ex_spec[0], "sl_m": ex_spec[2], "mh": ex_spec[3],
                    "n": st["n"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"], "pf": st["pf"],
                    "p_ev": st["p_ev"], "sharpe": st["sharpe"], "stress_r": st_s["avg_r"],
                    "rhos_locked8": rhos, "max_rho_locked8": round(max_rho, 3),
                    "pep_k": {"n": x_stats["PEP"]["n"], "wr": x_stats["PEP"]["wr"], "r": x_stats["PEP"]["avg_r"]},
                    "eu_k": {"n": x_stats["EU"]["n"], "wr": x_stats["EU"]["wr"], "r": eu_r},
                    "fr_k": {"n": x_stats["FR"]["n"], "wr": x_stats["FR"]["wr"], "r": fr_r},
                    "_series": sk,
                })
        print(f"  TF {tf:7s} (bars={len(df_dk):5d}): Dual-Broker + Ortho vs 8 hits = {tf_hits}")

    survivors.sort(key=lambda x: -(x["sharpe"] + 4.0 * min(x["eu_k"]["r"], x["fr_k"]["r"]) + 2.5 * x["pep_k"]["r"]))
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
        if len(selected) >= 18:
            break

    print(f"\nTotal EK-7 KEŞİF tested: {tested:,} | Stage-A Duka pass: {stage_a} | Dual-Broker+Ortho8 survivors: {len(survivors)} | Frozen Shortlist: {len(selected)}")
    for i, c in enumerate(selected, 1):
        print(
            f"  {i:2d}. {c['id']:38s} | DK n={c['n']:3d} WR={100*c['wr']:5.1f}% R={c['avg_r']:+.4f} PF={c['pf']:4.2f} Sh={c['sharpe']:4.2f} "
            f"maxRho8={c['max_rho_locked8']:.2f} | PEP={c['pep_k']['r']:+.3f}({c['pep_k']['n']}) EU={c['eu_k']['r']:+.3f} FR={c['fr_k']['r']:+.3f}"
        )

    clean_all = [{k: v for k, v in x.items() if k != "_series"} for x in survivors]
    (OUT / "kesif_ek7_hits.json").write_text(json.dumps({
        "tested": tested, "stage_a_pass": stage_a, "n_survivors": len(clean_all),
        "frozen_shortlist": selected, "all_survivors": clean_all[:150],
    }, indent=2))
    print("\nSaved kesif_ek7_hits.json")


if __name__ == "__main__":
    main()

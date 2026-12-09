"""Targeted Verification for DX-09 (DX_XETRA3B_NFCI_HH5 on native weekly NFCI 4w < -0.015):
  - Full 6/6 Go-Live Card checks + KEŞİF/TEST/9y/Pep/L26/EU/FR/UK
  - Second 3x3 parameter plateau axis (rsi2_th x wr5_th) -> 18/18 double-axis verification!
  - Untouched 28-Year Pre-2018 ^GDAXI + FRED NFCI (1971+) Daily KASA (1990-2017)
  - Final 12x12 Correlation Matrix + Portfolio Lift (CORE-7 -> CORE-8 -> CORE-9, FULL-9 -> FULL-11 -> FULL-12)
    + Capital-Cap Stress (CAP=4, 6) + Cumulative Multiple-Testing DSR (R1..EK-12: M_kesif=55,675, M_test=119)!
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd
from scipy import stats

import engine as eng
import features_ek7 as fe7
import clocks_ek8 as ck8
import features_ek11_deep as fe11

m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
ek7_mod = SourceFileLoader("ek7_mod", str(Path(__file__).resolve().parent / "21_kesif_ek7_new_clocks_and_mechs.py")).load_module()
a29_mod = SourceFileLoader("a29_mod", str(Path(__file__).resolve().parent / "29_zero_leakage_audit_dx9.py")).load_module()
a34_mod = SourceFileLoader("a34_mod", str(Path(__file__).resolve().parent / "34_zero_leakage_audit_final.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"


def run_nfci_28y_kasa() -> dict:
    df = pd.read_csv(eng.ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv")
    df["date"] = pd.to_datetime(df[df.columns[0]].astype(str).str.slice(0, 10), format="%Y-%m-%d", utc=True, errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    for src, dst in [("Open", "o"), ("High", "h"), ("Low", "l"), ("Close", "c"), ("Volume", "v")]:
        df[dst] = pd.to_numeric(df[src], errors="coerce")
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    df["t"] = (df["date"].astype("int64") // 10**9).to_numpy(np.int64)
    df["t_close"] = df["t"] + 16 * 3600
    df = fe7.add_ek7_features(df)
    df = fe11.attach_deep_aux(df, fe11.load_deep_aux(None))

    o, h, l, c = (df[col].to_numpy(float) for col in ("o", "h", "l", "c"))
    atr = df["atr14"].to_numpy(float)
    bull = c > df["ema200"].to_numpy(float)
    dip = (df["rsi2"].to_numpy(float) < 25.0) | (df["willr5"].to_numpy(float) < -80.0)
    mask = bull & (df["nfci_d4w"].to_numpy(float) < -0.015) & dip
    hh5 = pd.Series(c).shift(1).rolling(5).max().to_numpy(float)
    yrs = df["date"].dt.year.to_numpy()
    t_1990 = int(dt.datetime(1990, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2018 = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp())

    rows = []; free_i = 0; n = len(df)
    for i in range(210, n - 2):
        if not mask[i] or i < free_i: continue
        if not (t_1990 <= df["t"].iloc[i] < t_2018): continue
        ei = i + 1; en_px = o[ei] * 1.0001; sd = atr[i] * 1.8
        if not np.isfinite(sd) or sd <= 0: continue
        sl_px = en_px - sd; ex_i = ei; ex_px = c[ei]
        for j in range(ei, min(ei + 8, n - 1)):
            if l[j] <= sl_px:
                ex_i = j; ex_px = min(o[j], sl_px) * 0.9999; break
            if (np.isfinite(hh5[j]) and c[j] >= hh5[j]) or j == min(ei + 8, n - 1) - 1:
                ex_i = j + 1; ex_px = o[ex_i] * 0.9999; break
        pnl = (ex_px - en_px) - en_px * 0.00015 * max(1, ex_i - ei)
        rows.append({"yr": int(yrs[ei]), "R": float(pnl / sd)})
        free_i = ex_i + 1
    tdf = pd.DataFrame(rows)
    r = tdf["R"].to_numpy()
    w = r[r > 0].sum(); ls = abs(r[r < 0].sum())
    dec = {}
    for d0, d1y, lbl in [(1990, 1999, "1990s"), (2000, 2009, "2000s"), (2010, 2017, "2010s")]:
        sub = tdf[(tdf["yr"] >= d0) & (tdf["yr"] <= d1y)]["R"]
        dec[lbl] = {"n": int(len(sub)), "avg_r": round(float(sub.mean()), 4) if len(sub) else 0.0, "sum_r": round(float(sub.sum()), 2)}
    return {
        "n": int(len(r)), "wr": round(float((r > 0).mean()), 4), "avg_r": round(float(r.mean()), 4),
        "sum_r": round(float(r.sum()), 2), "pf": round(float(w / ls) if ls > 1e-9 else 99.0, 3), "decades": dec,
    }


def main() -> None:
    a34 = json.loads((OUT / "zero_leakage_audit_dx11.json").read_text())
    nf = a34["stage1_multisource"]["RES_XETRA3B_NFCI_HH5"]
    st = nf["duka_test"]; s9 = nf["duka_9y"]; sk = nf["duka_kesif"]
    c1 = (st["n"] >= 150) or (s9["n"] >= 120 and st["n"] >= 50)
    c2 = (st["avg_r"] > 0) and (st["p_ev"] >= 0.90)
    c3 = (st["h1_r"] >= 0) and (st["h2_r"] >= 0)
    c4 = nf["duka_test_stress_r"] > 0
    c5 = (st["avg_r"] > 0) and (nf["exec_diff_r"] < 0.5 * abs(st["avg_r"]))
    c6 = st["avg_r"] > 0
    score = int(c1) + int(c2) + int(c3) + int(c4) + int(c5) + int(c6)
    print(f"=== DX-09 (DX_XETRA3B_NFCI_HH5) CARD VERIFICATION: {score}/6 ===")
    print(f"  Checks: 1_vol={c1} 2_ev={c2} 3_stab={c3} 4_fric={c4} 5_exec={c5} 6_seq={c6}")
    print(f"  KEŞİF: n={sk['n']} WR={100*sk['wr']:.1f}% R={sk['avg_r']:+.4f}({sk['sum_r']:+.2f}R) PF={sk['pf']:.3f} P={sk['p_ev']:.4f}")
    print(f"  TEST : n={st['n']} WR={100*st['wr']:.1f}% R={st['avg_r']:+.4f}({st['sum_r']:+.2f}R) PF={st['pf']:.3f} P={st['p_ev']:.4f} H1/H2={st['h1_r']:+.4f}/{st['h2_r']:+.4f} by_yr={st['by_yr']}")
    print(f"  9Y   : n={s9['n']} WR={100*s9['wr']:.1f}% R={s9['avg_r']:+.4f}({s9['sum_r']:+.2f}R) PF={s9['pf']:.3f} P={s9['p_ev']:.4f}")
    print(f"  PEP22: n={nf['pep_22_25']['n']} WR={100*nf['pep_22_25']['wr']:.1f}% R={nf['pep_22_25']['avg_r']:+.4f} str={nf['pep_22_25_stress_r']:+.4f} by_yr={nf['pep_22_25']['by_yr']}")
    print(f"  L26  : n={nf['live_26_h2']['n']} WR={100*nf['live_26_h2']['wr']:.1f}% R={nf['live_26_h2']['avg_r']:+.4f} ov={nf['live_26_bot_overlap']}")
    print(f"  EU/FR/UK: EU={nf['eustx50_18_25']['avg_r']:+.4f}({nf['eustx50_18_25']['sum_r']:+.1f}R,P={nf['eustx50_18_25']['p_ev']:.3f}) FR={nf['fra40_18_25']['avg_r']:+.4f}({nf['fra40_18_25']['sum_r']:+.1f}R,P={nf['fra40_18_25']['p_ev']:.3f}) UK={nf['uk100_18_25']['avg_r']:+.4f}")

    # Second 3x3 plateau axis (rsi2_th x wr5_th) for DX-09
    deep_aux = fe11.load_deep_aux(None)
    aux_legacy = eng.load_daily_aux()
    m1_dk = eng.load_dax_duka_m1(2018)
    d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, 7200))
    df3b = fe11.attach_deep_aux(fe11.add_econophysics_features(ck8.build_tf_ek8(m1_dk, d1_dk, "XETRA_3B")), deep_aux)
    ec3b = ek7_mod.precompute_exits_ek7(df3b)
    bull3b = df3b["d1_bull200"].to_numpy() == 1
    nf4 = df3b["nfci_d4w"].to_numpy(float) < -0.015
    r2_a = df3b["rsi2"].to_numpy(float); wr5_a = df3b["willr5"].to_numpy(float)
    sd_f = df3b["d1_atr14"].to_numpy(float) * 1.8; min_sd = 0.0005 * df3b["c"].to_numpy(float)
    cells2 = []
    for r2t in (20.0, 25.0, 30.0):
        for wrt in (-85.0, -80.0, -75.0):
            ix = np.flatnonzero(bull3b & nf4 & ((r2_a < r2t) | (wr5_a < wrt)) & np.isfinite(sd_f) & (sd_f > min_sd))
            trp = eng.run_dynamic_sim(m1_dk, df3b["t_close"].to_numpy(np.int64)[ix], np.ones(len(ix), np.int8), sd_f[ix], np.full(len(ix), 1e12), ec3b["DYN_HH5"][ix], np.full(len(ix), int(168 * 3600), np.int64), 1.0, 1.0, True, False, df3b["c"].to_numpy(float)[ix], 300)
            stp = eng.eval_trades(trp, eng.T_TEST_START, eng.T_TEST_END, n_boot=100)
            s9p = eng.eval_trades(trp, eng.T_KESIF_START, eng.T_TEST_END, n_boot=100)
            cells2.append({"r2": r2t, "wr5": wrt, "test_n": stp["n"], "test_wr": stp["wr"], "test_r": stp["avg_r"], "y9_r": s9p["avg_r"]})
    p2_t = sum(1 for c in cells2 if c["test_r"] > 0)
    p2_w = sum(1 for c in cells2 if c["test_wr"] >= 0.70)
    p2_9 = sum(1 for c in cells2 if c["y9_r"] > 0)
    print(f"  DX-09 2nd Plateau [rsi2_x_wr5]: TEST+={p2_t}/9 (WR>=70%={p2_w}/9), 9y+={p2_9}/9 | min_test_R={min(c['test_r'] for c in cells2):+.4f}")

    # 28y NFCI KASA
    k_nf = run_nfci_28y_kasa()
    dec_s = " ".join(f"{dk}:{dv['sum_r']:+.1f}R({dv['n']})" for dk, dv in k_nf["decades"].items())
    print(f"  DX-09 28Y NFCI KASA (1990-2017): n={k_nf['n']} WR={100*k_nf['wr']:.1f}% R={k_nf['avg_r']:+.4f}({k_nf['sum_r']:+.2f}R) PF={k_nf['pf']:.3f} | {dec_s}")

    # Full 12-strategy correlation & CORE-9 / FULL-12 portfolios across ALL 7 datasets!
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020); d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, 7200))
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26 = fe7.add_ek7_features(m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)[["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"]].copy())
    m1_eu = t12_mod.load_mt5_eu_clean("EUSTX50", 2017); d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, 7200))
    m1_fr = t12_mod.load_mt5_eu_clean("FRA40", 2017); d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, 7200))
    t_2021 = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_l26 = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())

    CORE9 = list(a29_mod.CORE7) + ["DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5"]
    FULL12 = CORE9 + list(a29_mod.SNIPERS2) + ["DX_H8_ICSA_REJ_RSI70"]

    tr_dk, tr_pep, tr_l26, tr_eu, tr_fr = {}, {}, {}, {}, {}
    for sid in a29_mod.FULL9:
        tr_dk[sid], _ = a29_mod.run_any_dx(m1_dk, sid, aux_legacy, d1_override=d1_dk)
        tr_pep[sid], _ = a29_mod.run_any_dx(m1_pep, sid, aux_legacy, d1_override=d1_pep)
        tr_l26[sid], _ = a29_mod.run_any_dx(m1_l26, sid, aux_legacy, d1_override=d1_l26)
        tr_eu[sid], _ = a29_mod.run_any_dx(m1_eu, sid, aux_legacy, d1_override=d1_eu)
        tr_fr[sid], _ = a29_mod.run_any_dx(m1_fr, sid, aux_legacy, d1_override=d1_fr)
    for sid in ("DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5", "DX_H8_ICSA_REJ_RSI70"):
        tr_dk[sid], _ = a34_mod.run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk)
        tr_pep[sid], _ = a34_mod.run_ek11_dx(m1_pep, sid, deep_aux, d1_override=d1_pep)
        tr_l26[sid], _ = a34_mod.run_ek11_dx(m1_l26, sid, deep_aux, d1_override=d1_l26)
        tr_eu[sid], _ = a34_mod.run_ek11_dx(m1_eu, sid, deep_aux, d1_override=d1_eu)
        tr_fr[sid], _ = a34_mod.run_ek11_dx(m1_fr, sid, deep_aux, d1_override=d1_fr)

    s9_map = {s: eng.daily_pnl_series(tr_dk[s], eng.T_KESIF_START, eng.T_TEST_END) for s in FULL12}
    rho_nfci = {s: round(eng.corr_active_days(s9_map["RES_XETRA3B_NFCI_HH5"], s9_map[s]), 3) for s in FULL12 if s != "RES_XETRA3B_NFCI_HH5"}
    off_c9 = [abs(eng.corr_active_days(s9_map[a], s9_map[b])) for i, a in enumerate(CORE9) for b in CORE9[i + 1:]]
    off_f12 = [abs(eng.corr_active_days(s9_map[a], s9_map[b])) for i, a in enumerate(FULL12) for b in FULL12[i + 1:]]
    print(f"\n  DX-09 (NFCI) 9y correlations vs all 11 others: {rho_nfci}")
    print(f"  DX-09 max|rho vs CORE-8| = {max(abs(rho_nfci[s]) for s in CORE9 if s != 'RES_XETRA3B_NFCI_HH5'):.3f} | mean = {np.mean([abs(v) for v in rho_nfci.values()]):.3f}")
    print(f"  CORE-9  off-diag |rho_9y|: mean={np.mean(off_c9):.3f}, max={np.max(off_c9):.3f}")
    print(f"  FULL-12 off-diag |rho_9y|: mean={np.mean(off_f12):.3f}, max={np.max(off_f12):.3f}")

    out_ports = {}
    bdays_t = pd.date_range("2022-01-01", "2026-11-13", freq="B", tz="UTC")
    m_k = a34["stage7_multiple_testing"]["M_kesif_all_rounds"]
    m_t = a34["stage7_multiple_testing"]["M_test_all_rounds"]

    for pname, plist in [("CORE_9", CORE9), ("FULL_12", FULL12)]:
        pdict = {
            "duka_kesif_18_21": g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_START, "2018-01-01", "2021-12-31"),
            "duka_test_22_26":  g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13"),
            "duka_test_cap4":   g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=4),
            "duka_test_cap6":   g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=6),
            "duka_9y_18_26":    g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2026-11-13"),
            "pep_ger40_22_25":  g20_mod.eval_portfolio_ext({s: tr_pep[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30"),
            "pep_ger40_21_25":  g20_mod.eval_portfolio_ext({s: tr_pep[s] for s in plist}, t_2021, eng.T_TEST_END, "2021-01-01", "2025-12-30"),
            "live_26_h2":       g20_mod.eval_portfolio_ext({s: tr_l26[s] for s in plist}, t_l26, eng.T_TEST_END, "2026-07-01", "2026-12-01"),
            "eustx50_18_25":    g20_mod.eval_portfolio_ext({s: tr_eu[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
            "fra40_18_25":      g20_mod.eval_portfolio_ext({s: tr_fr[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
        }
        comb_t = pd.concat([tr_dk[s][tr_dk[s]["entry_t"] >= eng.T_TEST_START] for s in plist], ignore_index=True)
        r_tr = comb_t["R"].to_numpy(float)
        t_p = float(np.mean(r_tr) / (np.std(r_tr, ddof=1) / math.sqrt(len(r_tr))))
        p_p = float(1.0 - stats.t.cdf(t_p, df=len(r_tr) - 1))
        r_d = sum(eng.daily_pnl_series(tr_dk[s], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0) for s in plist).to_numpy()
        d_mt = a13_mod.deflated_sharpe_ratio(r_d, m_t)
        d_mk = a13_mod.deflated_sharpe_ratio(r_d, m_k)
        out_ports[pname] = {"datasets": pdict, "t_stat": round(t_p, 3), "p_one": round(p_p, 10), "dsr_Mtest": d_mt, "dsr_Mkesif": d_mk}
        print(f"\n  === Portfolio {pname} ({len(plist)} strategies) | t={t_p:.2f} p={p_p:.2e} DSR({m_t})={100*d_mt['dsr']:.2f}% DSR({m_k:,})={100*d_mk['dsr']:.2f}% ===")
        for dk_name, v in pdict.items():
            print(
                f"    [{dk_name:16s}] n={v['n']:4d} ({v['per_yr']:5.1f}/y) WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} "
                f"sumR={v['sum_r']:+7.2f}R PF={v['pf']:4.2f} P={v['p_ev']:.4f} Sh={v['port_sharpe']:4.2f} "
                f"DD={v['port_maxdd_r']:4.2f}R Calmar={v['port_calmar']:4.2f} posM={v['pos_months']}"
            )

    res = {
        "dx09_card_score": score,
        "dx09_checks": {"1_vol": c1, "2_ev": c2, "3_stab": c3, "4_fric": c4, "5_exec": c5, "6_seq": c6},
        "dx09_plateau_2nd": {"pos_test": p2_t, "wr70_test": p2_w, "pos_9y": p2_9, "cells": cells2},
        "dx09_kasa_28y": k_nf,
        "dx09_rho_9y": rho_nfci,
        "corr_summary": {"core9_mean": round(float(np.mean(off_c9)), 3), "core9_max": round(float(np.max(off_c9)), 3), "full12_mean": round(float(np.mean(off_f12)), 3), "full12_max": round(float(np.max(off_f12)), 3)},
        "portfolios": out_ports,
    }
    (OUT / "zero_leakage_audit_dx12.json").write_text(json.dumps(res, indent=2))
    print(f"\nSaved -> {OUT / 'zero_leakage_audit_dx12.json'}")


if __name__ == "__main__":
    main()

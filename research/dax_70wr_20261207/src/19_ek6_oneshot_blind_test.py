"""ONE-SHOT BLIND TEST (2022-01-01 -> 2026-11-13) + Pepperstone GER40 + Live 2026 H2 +
EUSTX50 / Clean FRA40 / UK100 + Pairwise Correlation Matrix vs ALL 6 Locked Champions (DX-01..06)
for ALL frozen EK-6 High-N KEŞİF shortlist candidates."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng
import features_ek5 as fe5

m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
t15_mod = SourceFileLoader("t15_mod", str(Path(__file__).resolve().parent / "15_ek4_oneshot_blind_test.py")).load_module()
ek5_mod = SourceFileLoader("ek5_mod", str(Path(__file__).resolve().parent / "16_kesif_ek5_new_osc_and_swing.py")).load_module()
ek6_mod = SourceFileLoader("ek6_mod", str(Path(__file__).resolve().parent / "18_kesif_ek6_high_n.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)
EX_MAP = {e[0]: e for e in ek6_mod.EXITS_EK6}


def main() -> None:
    print("=== EK-6 HIGH-N ONE-SHOT BLIND TEST (2022-01-01 -> 2026-11-13) + DUAL-BROKER + EU SIBLINGS ===")
    kdata = json.loads((OUT / "kesif_ek6_hits.json").read_text())
    shortlist = kdata["frozen_shortlist"]
    print(f"Loaded {len(shortlist)} frozen EK-6 KEŞİF candidates.")
    needed_tfs = sorted({c["tf"] for c in shortlist})

    aux = eng.load_daily_aux()
    m1_dk = eng.load_dax_duka_m1(2018)
    d1_dk = fe5.add_ek5_features(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020)
    d1_pep = fe5.add_ek5_features(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26_raw = m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)
    d1_l26 = fe5.add_ek5_features(d1_l26_raw[["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"]].copy())

    t_l26_eval = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2021 = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp())

    feeds = {"DUKA": (m1_dk, d1_dk), "PEP": (m1_pep, d1_pep), "L26": (m1_l26, d1_l26)}
    for sym in ("EUSTX50", "FRA40", "UK100"):
        m_eu = t12_mod.load_mt5_eu_clean(sym, 2017)
        feeds[sym] = (m_eu, fe5.add_ek5_features(eng.resample_causal(m_eu, 86400, day_offset_sec=7200)))

    cache = {}
    for fn, (fm, fd1) in feeds.items():
        for tf in needed_tfs:
            df = ek5_mod.build_tf_ek5(fm, fd1, aux, tf)
            ec = ek6_mod.precompute_exits_ek6(df)
            smap = {s[0]: (s[1], s[2]) for s in ek6_mod.get_signals_ek6(tf, df)}
            cache[(fn, tf)] = (df, ec, smap)

    # Locked 6 champions (DX-01..06) TEST & 9y series
    locked_ids = ["DX_H8_BBZ_PREVH", "DX_RB35_CCI_2S", "DX_H6X_TSOUP_PREVH", "DX_RB50_PWL_HH7", "DX_H6X_STOCH_H2", "DX_H6X_BBRE_RSI70"]
    locked_tr = {}
    for cid in locked_ids[:3]:
        locked_tr[cid] = a13_mod.run_final_3(m1_dk, cid, d1_override=d1_dk)[0]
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
        locked_tr[cid] = ek4_mod.run_exit(m1_dk, df, ec, idx, EX_MAP[ex_name], 1.0, 1.0, 300)

    locked_st = {cid: eng.daily_pnl_series(tr, eng.T_TEST_START, eng.T_TEST_END) for cid, tr in locked_tr.items()}
    locked_s9 = {cid: eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_END) for cid, tr in locked_tr.items()}

    results = []
    tr_map = {}
    for c in shortlist:
        cid = c["id"]; tf = c["tf"]; sname = c["sig"]; ex_spec = EX_MAP[c["exit"]]
        max_gap = 36000 if tf == "D1" else 300
        is_d1 = (tf == "D1")

        df_dk, ec_dk, sm_dk = cache[("DUKA", tf)]
        mask_dk, reg_dk = sm_dk[sname]
        atr_dk = (df_dk["atr14"] if is_d1 else df_dk["d1_atr14"]).to_numpy(float)
        min_sd = 0.0005 * df_dk["c"].to_numpy(float)
        idx = np.flatnonzero(mask_dk & np.isfinite(atr_dk) & (atr_dk > min_sd))

        tr = t15_mod.run_exit_opt(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, False, max_gap)
        tr_s = t15_mod.run_exit_opt(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.5, 1.5, False, max_gap)
        tr_o = t15_mod.run_exit_opt(m1_dk, df_dk, ec_dk, idx, ex_spec, 1.0, 1.0, True, max_gap)
        tr_map[cid] = tr

        sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=1000)
        st = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        s9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
        sts = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        sto = eng.eval_trades(tr_o, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

        r_idx = np.flatnonzero(reg_dk & np.isfinite(atr_dk) & (atr_dk > min_sd))
        r_idx = r_idx[::max(1, len(r_idx) // 700)]
        a_idx = np.flatnonzero(np.isfinite(atr_dk) & (atr_dk > min_sd))
        a_idx = a_idx[::max(1, len(a_idx) // 700)]
        reg_r = eng.eval_trades(t15_mod.run_exit_opt(m1_dk, df_dk, ec_dk, r_idx, ex_spec, 1.0, 1.0, False, max_gap), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
        all_r = eng.eval_trades(t15_mod.run_exit_opt(m1_dk, df_dk, ec_dk, a_idx, ex_spec, 1.0, 1.0, False, max_gap), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
        reg_pay = round(reg_r - all_r, 4)
        trig_pay = round(st["avg_r"] - reg_r, 4)

        c1 = (st["n"] >= 150) or (s9["n"] >= 120 and st["n"] >= 50)
        c2 = (st["avg_r"] > 0) and (st["p_ev"] >= 0.90)
        c3 = (st["h1_r"] >= 0) and (st["h2_r"] >= 0)
        c4 = sts["avg_r"] > 0
        ed = abs(sto["avg_r"] - st["avg_r"])
        c5 = (st["avg_r"] > 0) and (ed < 0.5 * abs(st["avg_r"]))
        c6 = st["avg_r"] > 0
        score = int(c1) + int(c2) + int(c3) + int(c4) + int(c5) + int(c6)

        def _ef(fn, t0, t1, sp_m=1.0, sw_m=1.0):
            fm, _ = feeds[fn]
            fdf, fec, fsm = cache[(fn, tf)]
            fmask, _ = fsm[sname]
            fatr = (fdf["atr14"] if is_d1 else fdf["d1_atr14"]).to_numpy(float)
            fidx = np.flatnonzero(fmask & np.isfinite(fatr) & (fatr > 0.0005 * fdf["c"].to_numpy(float)))
            ftr = t15_mod.run_exit_opt(fm, fdf, fec, fidx, ex_spec, sp_m, sw_m, False, max_gap)
            return eng.eval_trades(ftr, t0, t1, n_boot=500)

        pep_22 = _ef("PEP", eng.T_TEST_START, eng.T_TEST_END)
        pep_21 = _ef("PEP", t_2021, eng.T_TEST_END)
        pep_str = _ef("PEP", eng.T_TEST_START, eng.T_TEST_END, 1.5, 1.5)["avg_r"]
        l26_st = _ef("L26", t_l26_eval, eng.T_TEST_END)
        eu_18 = _ef("EUSTX50", eng.T_KESIF_START, eng.T_TEST_END)
        eu_22 = _ef("EUSTX50", eng.T_TEST_START, eng.T_TEST_END)
        fr_18 = _ef("FRA40", eng.T_KESIF_START, eng.T_TEST_END)
        fr_22 = _ef("FRA40", eng.T_TEST_START, eng.T_TEST_END)
        uk_18 = _ef("UK100", eng.T_KESIF_START, eng.T_TEST_END)

        st_ser = eng.daily_pnl_series(tr, eng.T_TEST_START, eng.T_TEST_END)
        s9_ser = eng.daily_pnl_series(tr, eng.T_KESIF_START, eng.T_TEST_END)
        rho_t = {lid: round(eng.corr_active_days(st_ser, locked_st[lid]), 3) for lid in locked_ids}
        rho_9 = {lid: round(eng.corr_active_days(s9_ser, locked_s9[lid]), 3) for lid in locked_ids}

        dual_pass = (
            score == 6 and st["wr"] >= 0.70 and st["pf"] >= 1.25 and trig_pay > 0
            and pep_22["avg_r"] > 0 and pep_str > 0
            and (eu_18["avg_r"] > 0 or fr_18["avg_r"] > 0)
        )
        results.append({
            "id": cid, "tf": tf, "sig": sname, "exit": c["exit"], "sl_m": ex_spec[2], "mh": ex_spec[3],
            "card_score": score, "dual_broker_pass": dual_pass,
            "checks": {"1_vol": c1, "2_ev": c2, "3_stab": c3, "4_fric": c4, "5_exec": c5, "6_seq": c6},
            "kesif": sk, "test": st, "all9y": s9,
            "test_stress_r": sts["avg_r"], "test_opt_r": sto["avg_r"], "exec_diff": round(ed, 4),
            "reg_pay": reg_pay, "trig_pay": trig_pay,
            "rho_locked6_test": rho_t, "rho_locked6_9y": rho_9,
            "max_rho_locked6_test": round(max(abs(v) for v in rho_t.values()), 3),
            "max_rho_locked6_9y": round(max(abs(v) for v in rho_9.values()), 3),
            "pep_22_25": pep_22, "pep_21_25": pep_21, "pep_stress_r": pep_str,
            "live_26_h2": l26_st,
            "eustx50_18_25": eu_18, "eustx50_22_25": eu_22,
            "fra40_18_25": fr_18, "fra40_22_25": fr_22,
            "uk100_18_25": uk_18,
        })

    results.sort(key=lambda x: (-int(x["dual_broker_pass"]), -x["card_score"], -x["test"]["sharpe"]))
    print("\n================ EK-6 HIGH-N ONE-SHOT BLIND TEST RESULTS (SORTED) ================")
    for r in results:
        t = r["test"]; p = r["pep_22_25"]; l26 = r["live_26_h2"]; eu = r["eustx50_18_25"]; fr = r["fra40_18_25"]
        flag = "★DUAL-6/6★" if r["dual_broker_pass"] else f"[{r['card_score']}/6]     "
        print(
            f"  {flag} {r['id']:35s} | 9y={r['all9y']['n']:3d} TEST n={t['n']:3d} WR={100*t['wr']:5.1f}% R={t['avg_r']:+.4f} ({t['sum_r']:+5.1f}R) "
            f"PF={t['pf']:4.2f} P={t['p_ev']:.3f} Sh={t['sharpe']:4.2f} H1/2={t['h1_r']:+.2f}/{t['h2_r']:+.2f} "
            f"tr={r['trig_pay']:+.3f} L4={t['last4_pos']}/4 | PEP={p['avg_r']:+.4f}(str={r['pep_stress_r']:+.3f},WR={100*p['wr']:4.1f}%) "
            f"L26={l26['avg_r']:+.3f}({l26['n']:2d}) | EU={eu['avg_r']:+.3f} FR={fr['avg_r']:+.3f} | maxRho6(T/9y)={r['max_rho_locked6_test']:.2f}/{r['max_rho_locked6_9y']:.2f}"
        )

    winners = [r for r in results if r["dual_broker_pass"]]
    print(f"\n=== EK-6 DUAL-BROKER 6/6 WINNERS: {len(winners)} ===")
    if winners:
        w_ids = locked_ids + [w["id"] for w in winners]
        s_all = {cid: locked_s9[cid] for cid in locked_ids}
        for w in winners:
            s_all[w["id"]] = eng.daily_pnl_series(tr_map[w["id"]], eng.T_KESIF_START, eng.T_TEST_END)
        hdr = " " * 28 + " ".join(f"{x[-8:]:>8s}" for x in w_ids)
        print(hdr)
        for a in w_ids:
            print(f"{a[:27]:28s}" + " ".join(f"{eng.corr_active_days(s_all[a], s_all[b]):+8.3f}" for b in w_ids))

    (OUT / "oneshot_blind_test_ek6.json").write_text(json.dumps(results, indent=2))
    print("\nSaved oneshot_blind_test_ek6.json")


if __name__ == "__main__":
    main()

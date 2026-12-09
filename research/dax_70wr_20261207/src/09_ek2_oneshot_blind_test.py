"""ONE-SHOT BLIND TEST (2022-01-01 -> 2026-11-13) for all 9 frozen EK-2 KEŞİF candidates + correlation with EK-1 6/6 winners."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import engine as eng
from importlib.machinery import SourceFileLoader

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def run_2s_full(m1, tc, d_arr, sd, opt_px, mh, sp_m, sw_m, opt, max_gap):
    n_s = len(tc)
    ei = np.searchsorted(m1.t, tc, side="left").astype(np.int32)
    valid = ei < len(m1.t) - 1
    safe = np.minimum(ei, len(m1.t) - 1)
    valid &= ((m1.t[safe] - tc) >= 0) & ((m1.t[safe] - tc) <= max_gap)
    ei = np.where(valid, ei, -1).astype(np.int32)
    o_si = np.empty(n_s, np.int32); o_et = np.empty(n_s, np.int64); o_xt = np.empty(n_s, np.int64)
    o_r = np.empty(n_s, np.float64); o_bp = np.empty(n_s, np.float64); o_hw = np.empty(n_s, np.int8)
    n_out = eng.LIB.sim_two_stage_lock(
        len(m1.t), m1.t, m1.o, m1.h, m1.l, m1.c, m1.spr_pts,
        n_s, np.ascontiguousarray(ei, np.int32), np.ascontiguousarray(d_arr, np.int8),
        np.ascontiguousarray(sd, np.float64), np.ascontiguousarray(sd * 1.10, np.float64),
        np.ascontiguousarray(sd * 0.38, np.float64), np.ascontiguousarray(sd * 0.12, np.float64), 0.50,
        np.ascontiguousarray(sd * 0.70, np.float64), np.ascontiguousarray(sd * 0.45, np.float64),
        np.full(n_s, int(mh * 3600), np.int64),
        float(sp_m), float(sw_m), float(eng.SWAP_LONG_BP), float(eng.SWAP_SHORT_BP),
        1, int(opt), np.ascontiguousarray(opt_px, np.float64),
        o_si, o_et, o_xt, o_r, o_bp, o_hw,
    )
    return pd.DataFrame({"sig_i": o_si[:n_out], "entry_t": o_et[:n_out], "exit_t": o_xt[:n_out], "R": o_r[:n_out], "bp": o_bp[:n_out], "how": o_hw[:n_out]})


def eval_ek2_card(cid, tf_name, m1, df, mask, sl_m, exit_kind, mh, max_gap, reg_mask):
    is_d1 = (tf_name == "D1")
    d1_atr = df["atr14"].to_numpy(float) if is_d1 else df["d1_atr14"].to_numpy(float)
    sd_full = d1_atr * sl_m
    idx = np.flatnonzero(mask & np.isfinite(sd_full) & (sd_full > 5.0))
    c = df["c"].to_numpy(float)
    h_p1 = pd.Series(df["h"]).shift(1).to_numpy(float)

    de_all = None
    if exit_kind == "DYN_XP":
        de_all = ek2_mod.compute_xp_exit_times(df, max_bars=12)
    elif exit_kind == "DYN_PREVH":
        de_all = ek2_mod.compute_dyn_exit_times(df, c > h_p1)
    elif exit_kind == "DYN_MID20":
        de_all = ek2_mod.compute_dyn_exit_times(df, c > df["sma20"].to_numpy(float))

    def _run(sp_m, sw_m, opt, idx_use=idx):
        tc_ = df["t_close"].to_numpy(np.int64)[idx_use]
        da_ = np.ones(len(idx_use), np.int8)
        sd_ = sd_full[idx_use]
        op_ = df["c"].to_numpy(float)[idx_use]
        if exit_kind == "TWOSTAGE":
            return run_2s_full(m1, tc_, da_, sd_, op_, mh, sp_m, sw_m, opt, max_gap)
        else:
            ms_ = np.full(len(idx_use), int(mh * 3600), np.int64)
            return eng.run_dynamic_sim(m1, tc_, da_, sd_, np.zeros(len(idx_use)), de_all[idx_use], ms_, sp_m, sw_m, True, opt, op_, max_gap)

    tr = _run(1.0, 1.0, False)
    tr_s = _run(1.5, 1.5, False)
    tr_o = _run(1.0, 1.0, True)

    st_k = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=1000)
    st_t = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
    st_9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
    st_ts = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
    st_to = eng.eval_trades(tr_o, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

    r_idx = np.flatnonzero(reg_mask & np.isfinite(sd_full) & (sd_full > 5.0))
    r_idx = r_idx[::max(1, len(r_idx) // 700)]
    a_idx = np.flatnonzero(np.isfinite(sd_full) & (sd_full > 5.0))
    a_idx = a_idx[::max(1, len(a_idx) // 700)]
    reg_r = eng.eval_trades(_run(1.0, 1.0, False, r_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
    all_r = eng.eval_trades(_run(1.0, 1.0, False, a_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]

    c1 = (st_t["n"] >= 150) or (st_9["n"] >= 120 and st_t["n"] >= 50)
    c2 = (st_t["avg_r"] > 0) and (st_t["p_ev"] >= 0.90)
    c3 = (st_t["h1_r"] >= 0) and (st_t["h2_r"] >= 0)
    c4 = st_ts["avg_r"] > 0
    ed = abs(st_to["avg_r"] - st_t["avg_r"])
    c5 = (st_t["avg_r"] > 0) and (ed < 0.5 * abs(st_t["avg_r"]))
    c6 = st_t["avg_r"] > 0
    score = int(c1) + int(c2) + int(c3) + int(c4) + int(c5) + int(c6)

    return {
        "id": cid, "tf": tf_name, "exit": f"{exit_kind}_SL{sl_m}",
        "kesif": st_k, "test": st_t, "all9y": st_9,
        "test_stress_r": st_ts["avg_r"], "test_opt_r": st_to["avg_r"], "exec_diff": round(ed, 4),
        "reg_pay": round(reg_r - all_r, 4), "trig_pay": round(st_t["avg_r"] - reg_r, 4),
        "checks": {"1_vol": c1, "2_ev": c2, "3_stab": c3, "4_fric": c4, "5_exec": c5, "6_seq": c6},
        "card_score": score,
    }, tr


def main() -> None:
    print("=== EK-2 ONE-SHOT BLIND TEST (2022-01-01 -> 2026-11-13) ===")
    m1 = eng.load_dax_duka_m1(2018)
    d1 = ek2_mod.add_ek2_features(eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200)))
    aux = eng.load_daily_aux()
    d1_a = eng.attach_daily_aux(d1, aux)
    xetra_d1 = ek2_mod.build_xetra_daily(m1, d1, aux)

    def _prep(raw_df):
        return eng.attach_daily_aux(eng.attach_d1_context(ek2_mod.add_ek2_features(eng.add_indicators(raw_df)), d1), aux)

    frames = {
        "H4": _prep(eng.resample_causal(m1, 14400)),
        "H8": _prep(eng.resample_causal(m1, 28800)),
        "RB35": _prep(eng.build_event_bars_causal(m1, d1, "range", 0.35)),
        "VB3": _prep(eng.build_event_bars_causal(m1, d1, "vol", 3.0)),
        "VB4": _prep(eng.build_event_bars_causal(m1, d1, "vol", 4.0)),
        "XETRA_D1": xetra_d1,
        "D1": d1_a,
    }

    def _b(tf):
        df = frames[tf]
        return df, ((df["c"] > df["ema200"]).to_numpy() if tf == "D1" else (df["d1_bull200"].to_numpy() == 1))

    specs = []
    # Include the 2 EK-1 6/6 winners as correlation anchors
    df, bull = _b("VB4")
    kc_lo = df["ema20"].to_numpy(float) - 1.5 * df["atr20"].to_numpy(float)
    specs.append(("EK1_VB4_KC_XP", "VB4", bull & (df["l"].to_numpy(float) < kc_lo) & (df["c"].to_numpy(float) > kc_lo) & (df["ibs"].to_numpy(float) > 0.50), 2.0, "DYN_XP", 144.0, 300, bull))

    df, bull = _b("H8")
    specs.append(("EK1_H8_BBZ12_PREVH", "H8", bull & (df["bb_z"].to_numpy(float) < -1.2) & (df["ibs"].to_numpy(float) > 0.45), 1.8, "DYN_PREVH", 168.0, 300, bull))

    # 9 EK-2 frozen KEŞİF candidates:
    df, bull = _b("VB3")
    kc_lo = df["ema20"].to_numpy(float) - 1.5 * df["atr20"].to_numpy(float)
    specs.append(("EK2_VB3_KC_XP", "VB3", bull & (df["l"].to_numpy(float) < kc_lo) & (df["c"].to_numpy(float) > kc_lo) & (df["ibs"].to_numpy(float) > 0.45), 2.0, "DYN_XP", 144.0, 300, bull))

    df, bull = _b("H4")
    cci = df["cci20"].to_numpy(float)
    specs.append(("EK2_H4_CCI_MID20", "H4", bull & (pd.Series(cci).shift(1).to_numpy() < -100) & (cci > -100), 2.0, "DYN_MID20", 144.0, 300, bull))

    df, bull = _b("XETRA_D1")
    specs.append(("EK2_XETRA_RSI25_2S", "XETRA_D1", bull & (df["rsi2"].to_numpy(float) < 25), 1.4, "TWOSTAGE", 168.0, 300, bull))
    specs.append(("EK2_XETRA_BOND_PREVH", "XETRA_D1", bull & ((df["ibgl_r5"].to_numpy(float) > 0.003) | (df["tlt_r5"].to_numpy(float) > 0.005)) & (df["rsi2"].to_numpy(float) < 30), 1.8, "DYN_PREVH", 168.0, 300, bull))
    specs.append(("EK2_XETRA_USLAG_2S", "XETRA_D1", bull & (df["spy_minus_dax_r3"].to_numpy(float) > 0.002) & (df["rsi2"].to_numpy(float) < 30), 1.4, "TWOSTAGE", 168.0, 300, bull))
    vix_x = df["vix"].to_numpy(float)
    specs.append(("EK2_XETRA_VIX16_2S", "XETRA_D1", (vix_x >= 16.0) & (df["rsi2"].to_numpy(float) < 20), 1.4, "TWOSTAGE", 168.0, 300, vix_x >= 16.0))

    df, bull = _b("D1")
    vix_d = df["vix"].to_numpy(float)
    specs.append(("EK2_D1_VIX16_XP", "D1", (vix_d >= 16.0) & (df["rsi2"].to_numpy(float) < 20), 2.0, "DYN_XP", 168.0, 36000, vix_d >= 16.0))

    df, bull = _b("RB35")
    cci = df["cci20"].to_numpy(float)
    specs.append(("EK2_RB35_CCI_2S", "RB35", bull & (pd.Series(cci).shift(1).to_numpy() < -100) & (cci > -100), 1.4, "TWOSTAGE", 96.0, 300, bull))
    fish = df["fisher10"].to_numpy(float)
    fish_p1 = pd.Series(fish).shift(1).to_numpy()
    specs.append(("EK2_RB35_FISHER_XP", "RB35", bull & (fish_p1 < -1.5) & (fish > fish_p1), 2.0, "DYN_XP", 144.0, 300, bull))

    results = []
    tr_map = {}
    for cid, tf, mask, sl_m, ek, mh, mg, rm in specs:
        r, tr = eval_ek2_card(cid, tf, m1, frames[tf], mask, sl_m, ek, mh, mg, rm)
        results.append(r)
        tr_map[cid] = tr

    print("\n================ EK-2 ONE-SHOT BLIND TEST RESULTS (2022-01 -> 2026-11) ================")
    for r in sorted(results, key=lambda x: (-x["card_score"], -x["test"]["sharpe"])):
        t = r["test"]
        a = r["all9y"]
        print(
            f"  {r['id']:22s} [{r['card_score']}/6] TEST n={t['n']:3d} WR={100*t['wr']:5.1f}% "
            f"avgR={t['avg_r']:+.4f} ({t['avg_bp']:+5.1f}bp) sumR={t['sum_r']:+6.1f} PF={t['pf']:4.2f} "
            f"P={t['p_ev']:.3f} Sh={t['sharpe']:4.2f} DD={t['max_dd_r']:4.1f} H1/H2={t['h1_r']:+.3f}/{t['h2_r']:+.3f} "
            f"str={r['test_stress_r']:+.3f} trig={r['trig_pay']:+.3f} L4={t['last4_pos']}/4 | "
            f"9y n={a['n']:3d} WR={100*a['wr']:5.1f}% avgR={a['avg_r']:+.4f} | yrs={t['by_yr']}"
        )

    good = [r["id"] for r in results if r["card_score"] == 6 and r["test"]["wr"] >= 0.70]
    print(f"\n=== ALL 6/6 WINNERS WITH WR >= 70%: {len(good)} -> {good} ===")
    if len(good) >= 2:
        s_map = {cid: eng.daily_pnl_series(tr_map[cid], eng.T_TEST_START, eng.T_TEST_END) for cid in good}
        hdr = " " * 22 + " ".join(f"{c[4:13]:>9s}" for c in good)
        print(hdr)
        for c1 in good:
            row_s = f"{c1:22s}" + " ".join(f"{eng.corr_active_days(s_map[c1], s_map[c2]):+9.3f}" for c2 in good)
            print(row_s)

    (OUT / "oneshot_blind_test_ek2.json").write_text(json.dumps(results, indent=2))
    print("\nSaved oneshot_blind_test_ek2.json")


if __name__ == "__main__":
    main()

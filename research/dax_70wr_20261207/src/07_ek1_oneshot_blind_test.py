"""ONE-SHOT BLIND TEST (2022-01-01 -> 2026-11-13) for all 16 strictly frozen EK-1 KEŞİF candidates."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import engine as eng

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def compute_dyn_exit_times(df: pd.DataFrame, exit_cond: np.ndarray) -> np.ndarray:
    n = len(df)
    tc = df["t_close"].to_numpy(np.int64)
    idx_true = np.flatnonzero(exit_cond)
    out = np.full(n, -1, dtype=np.int64)
    if len(idx_true) == 0:
        return out
    pos = np.searchsorted(idx_true, np.arange(n), side="right")
    valid = pos < len(idx_true)
    out[valid] = tc[idx_true[pos[valid]]]
    return out


def compute_xp_exit_times(df: pd.DataFrame, direction: int = 1, max_bars: int = 12) -> np.ndarray:
    c = df["c"].to_numpy(float)
    tc = df["t_close"].to_numpy(np.int64)
    n = len(c)
    out = np.full(n, -1, dtype=np.int64)
    for step in range(1, max_bars + 1):
        rem = out < 0
        rem[n - step:] = False
        idx = np.flatnonzero(rem)
        if len(idx) == 0:
            break
        hit = (c[idx + step] > c[idx]) if direction == 1 else (c[idx + step] < c[idx])
        out[idx[hit]] = tc[idx[hit] + step]
    return out


def build_xetra_daily_bars(m1: eng.M1Data, d1_22: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
    dts = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
    bmin = (dts.hour * 60 + dts.minute).to_numpy()
    dates = dts.date
    in_x = (bmin >= 9 * 60) & (bmin < 17 * 60 + 30)
    idx_x = np.flatnonzero(in_x)
    xd = dates[idx_x]
    uniq_d, starts = np.unique(xd, return_index=True)
    ends = np.r_[starts[1:], len(xd)]
    rows = []
    for i in range(len(uniq_d)):
        sl = idx_x[starts[i]:ends[i]]
        if len(sl) < 60:
            continue
        rows.append({
            "t": int(m1.t[sl[0]]),
            "t_close": int(m1.t[sl[-1]] + 60),
            "t_last_m1": int(m1.t[sl[-1]]),
            "o": float(m1.o[sl[0]]),
            "h": float(m1.h[sl].max()),
            "l": float(m1.l[sl].min()),
            "c": float(m1.c[sl[-1]]),
            "v": float(m1.v[sl].sum()),
            "n_m1": int(len(sl)),
        })
    xdf = pd.DataFrame(rows)
    xdf = eng.add_indicators(xdf)
    xdf = eng.attach_d1_context(xdf, d1_22)
    xdf = eng.attach_daily_aux(xdf, aux)
    return xdf


def eval_card(
    cid: str, tf_name: str, m1: eng.M1Data, df: pd.DataFrame, mask: np.ndarray,
    direction: int, sl_m: float, exit_kind: str, max_h: float, max_gap: int,
    reg_mask: np.ndarray, tp_r: float = 0.0,
) -> tuple[dict, pd.DataFrame]:
    is_d1 = (tf_name == "D1")
    d1_atr = df["atr14"].to_numpy(float) if is_d1 else df["d1_atr14"].to_numpy(float)
    sd_full = d1_atr * sl_m
    idx = np.flatnonzero(mask & np.isfinite(sd_full) & (sd_full > 5.0))
    tc = df["t_close"].to_numpy(np.int64)[idx]
    d_arr = np.full(len(idx), direction, np.int8)
    sd = sd_full[idx]
    opt_px = df["c"].to_numpy(float)[idx]

    c = df["c"].to_numpy(float)
    h_p1 = pd.Series(df["h"]).shift(1).to_numpy(float)
    de_all = None
    if exit_kind == "DYN_PREVH":
        de_all = compute_dyn_exit_times(df, c > h_p1)
    elif exit_kind == "DYN_EMA5":
        de_all = compute_dyn_exit_times(df, c > df["ema5"].to_numpy(float))
    elif exit_kind == "DYN_RSI70":
        de_all = compute_dyn_exit_times(df, df["rsi2"].to_numpy(float) > 70)
    elif exit_kind == "DYN_XP":
        de_all = compute_xp_exit_times(df, direction=1, max_bars=12)

    def _run(sp_m: float, sw_m: float, opt: bool, idx_use=idx):
        tc_ = df["t_close"].to_numpy(np.int64)[idx_use]
        d_ = np.full(len(idx_use), direction, np.int8)
        sd_ = sd_full[idx_use]
        opt_ = df["c"].to_numpy(float)[idx_use]
        ms_ = np.full(len(idx_use), int(max_h * 3600), np.int64)
        if exit_kind == "NOLOCK":
            z = np.zeros(len(idx_use))
            return eng.run_bracket_sim(m1, tc_, d_, sd_, sd_ * tp_r, z, z, ms_, sp_m, sw_m, True, opt, opt_, max_gap)
        else:
            return eng.run_dynamic_sim(m1, tc_, d_, sd_, np.zeros(len(idx_use)), de_all[idx_use], ms_, sp_m, sw_m, True, opt, opt_, max_gap)

    tr = _run(1.0, 1.0, False)
    tr_s = _run(1.5, 1.5, False)
    tr_o = _run(1.0, 1.0, True)

    st_k = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=1000)
    st_t = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
    st_9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
    st_ts = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
    st_to = eng.eval_trades(tr_o, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

    # E169 RegimePay & TriggerPay in TEST
    r_idx = np.flatnonzero(reg_mask & np.isfinite(sd_full) & (sd_full > 5.0))
    r_idx = r_idx[::max(1, len(r_idx) // 700)]
    a_idx = np.flatnonzero(np.isfinite(sd_full) & (sd_full > 5.0))
    a_idx = a_idx[::max(1, len(a_idx) // 700)]
    reg_t_r = eng.eval_trades(_run(1.0, 1.0, False, r_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
    all_t_r = eng.eval_trades(_run(1.0, 1.0, False, a_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
    reg_pay = round(reg_t_r - all_t_r, 4)
    trig_pay = round(st_t["avg_r"] - reg_t_r, 4)

    # 6/6 Go-Live Card checks
    c1_vol = (st_t["n"] >= 150) or (st_9["n"] >= 120 and st_t["n"] >= 50)
    c2_ev = (st_t["avg_r"] > 0) and (st_t["p_ev"] >= 0.90)
    c3_stab = (st_t["h1_r"] >= 0) and (st_t["h2_r"] >= 0)
    c4_fric = st_ts["avg_r"] > 0
    exec_diff = abs(st_to["avg_r"] - st_t["avg_r"])
    c5_exec = (st_t["avg_r"] > 0) and (exec_diff < 0.5 * abs(st_t["avg_r"]))
    c6_seq = st_t["avg_r"] > 0
    score = int(c1_vol) + int(c2_ev) + int(c3_stab) + int(c4_fric) + int(c5_exec) + int(c6_seq)

    return {
        "id": cid, "tf": tf_name, "exit": f"{exit_kind}_SL{sl_m}" + (f"_TP{tp_r}" if tp_r else ""),
        "kesif": st_k, "test": st_t, "all9y": st_9,
        "test_stress_r": st_ts["avg_r"], "test_opt_r": st_to["avg_r"], "exec_diff": round(exec_diff, 4),
        "reg_pay": reg_pay, "trig_pay": trig_pay,
        "checks": {"1_vol": c1_vol, "2_ev": c2_ev, "3_stab": c3_stab, "4_fric": c4_fric, "5_exec": c5_exec, "6_seq": c6_seq},
        "card_score": score,
    }, tr


def main() -> None:
    print("=== EK-1 ONE-SHOT BLIND TEST (2022-01-01 -> 2026-11-13) ===")
    m1 = eng.load_dax_duka_m1(2018)
    d1 = eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    aux = eng.load_daily_aux()
    d1_a = eng.attach_daily_aux(d1, aux)
    xetra_d1 = build_xetra_daily_bars(m1, d1, aux)

    frames = {
        "H8": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 28800)), d1), aux),
        "RB45": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.45)), d1), aux),
        "RB60": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.60)), d1), aux),
        "RB85": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.85)), d1), aux),
        "VB4": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "vol", 4.0)), d1), aux),
        "VB6": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "vol", 6.0)), d1), aux),
        "XETRA_D1": xetra_d1,
        "D1": d1_a,
    }

    def _mask_helpers(tf: str):
        df = frames[tf]
        bull = (df["c"] > df["ema200"]).to_numpy() if tf == "D1" else (df["d1_bull200"].to_numpy() == 1)
        kc_lo = df["ema20"].to_numpy(float) - 1.5 * df["atr20"].to_numpy(float)
        return df, bull, kc_lo

    specs = []
    # 1. VB4 K1_KC_PIERCE DYN_XP_SL20
    df, bull, kc_lo = _mask_helpers("VB4")
    specs.append(("EK1_VB4_KC_XP", "VB4", bull & (df["l"].to_numpy(float) < kc_lo) & (df["c"].to_numpy(float) > kc_lo) & (df["ibs"].to_numpy(float) > 0.50), 1, 2.0, "DYN_XP", 144.0, 300, bull, 0.0))

    # 2. H8 K1_BBZ_REJ_12 DYN_PREVH_SL18
    df, bull, _ = _mask_helpers("H8")
    specs.append(("EK1_H8_BBZ12_PREVH", "H8", bull & (df["bb_z"].to_numpy(float) < -1.2) & (df["ibs"].to_numpy(float) > 0.45), 1, 1.8, "DYN_PREVH", 168.0, 300, bull, 0.0))

    # 3. RB60 K2_STOCH_CROSS DYN_PREVH_SL18
    df, bull, _ = _mask_helpers("RB60")
    sk, sd_s = df["stoch_k"].to_numpy(float), df["stoch_d"].to_numpy(float)
    specs.append(("EK1_RB60_STOCH_PREVH", "RB60", bull & (sk < 40) & (sk > sd_s) & (pd.Series(sk).shift(1).to_numpy() <= pd.Series(sd_s).shift(1).to_numpy()), 1, 1.8, "DYN_PREVH", 144.0, 300, bull, 0.0))

    # 4. RB85 K3_VOL_FLUSH DYN_EMA5_SL20
    df, bull, _ = _mask_helpers("RB85")
    specs.append(("EK1_RB85_VFLUSH_EMA5", "RB85", bull & (df["rvol"].to_numpy(float) >= 1.35) & (df["c"].to_numpy(float) < df["o"].to_numpy(float)) & (df["ibs"].to_numpy(float) < 0.30), 1, 2.0, "DYN_EMA5", 144.0, 300, bull, 0.0))

    # 5. VB6 K1_KC_PIERCE DYN_XP_SL20
    df, bull, kc_lo = _mask_helpers("VB6")
    specs.append(("EK1_VB6_KC_XP", "VB6", bull & (df["l"].to_numpy(float) < kc_lo) & (df["c"].to_numpy(float) > kc_lo) & (df["ibs"].to_numpy(float) > 0.50), 1, 2.0, "DYN_XP", 144.0, 300, bull, 0.0))

    # 6. RB85 K4_EMA20_DIP DYN_PREVH_SL24
    df, bull, _ = _mask_helpers("RB85")
    specs.append(("EK1_RB85_EMA20_PREVH", "RB85", bull & (df["c"].to_numpy(float) < df["ema20"].to_numpy(float)) & (df["c"].to_numpy(float) > df["ema50"].to_numpy(float)) & (df["ibs"].to_numpy(float) < 0.30), 1, 2.4, "DYN_PREVH", 144.0, 300, bull, 0.0))

    # 7. RB45 K1_KC_PIERCE DYN_PREVH_SL18
    df, bull, kc_lo = _mask_helpers("RB45")
    specs.append(("EK1_RB45_KC_PREVH", "RB45", bull & (df["l"].to_numpy(float) < kc_lo) & (df["c"].to_numpy(float) > kc_lo) & (df["ibs"].to_numpy(float) > 0.50), 1, 1.8, "DYN_PREVH", 144.0, 300, bull, 0.0))

    # 8. XETRA_D1 K3_VOL_RSI2 DYN_XP_SL20
    df, bull, _ = _mask_helpers("XETRA_D1")
    specs.append(("EK1_XETRA_VRSI2_XP", "XETRA_D1", bull & (df["rvol"].to_numpy(float) >= 1.25) & (df["rsi2"].to_numpy(float) < 20), 1, 2.0, "DYN_XP", 168.0, 300, bull, 0.0))

    # 9. VB6 K1_BBZ_REJ_12 DYN_XP_SL20
    df, bull, _ = _mask_helpers("VB6")
    specs.append(("EK1_VB6_BBZ12_XP", "VB6", bull & (df["bb_z"].to_numpy(float) < -1.2) & (df["ibs"].to_numpy(float) > 0.45), 1, 2.0, "DYN_XP", 144.0, 300, bull, 0.0))

    # 10. H8 K1_KC_PIERCE DYN_XP_SL20
    df, bull, kc_lo = _mask_helpers("H8")
    specs.append(("EK1_H8_KC_XP", "H8", bull & (df["l"].to_numpy(float) < kc_lo) & (df["c"].to_numpy(float) > kc_lo) & (df["ibs"].to_numpy(float) > 0.50), 1, 2.0, "DYN_XP", 168.0, 300, bull, 0.0))

    # 11. H8 K2_DN3_BULL NOLOCK_SL20_TP55
    df, bull, _ = _mask_helpers("H8")
    specs.append(("EK1_H8_DN3_TP55", "H8", bull & (df["dn_streak"].to_numpy() >= 3), 1, 2.0, "NOLOCK", 168.0, 300, bull, 0.55))

    # 12. H8 K2_WILLR_EXIT DYN_PREVH_SL18
    df, bull, _ = _mask_helpers("H8")
    wr = df["willr14"].to_numpy(float)
    specs.append(("EK1_H8_WILLR_PREVH", "H8", bull & (pd.Series(wr).shift(1).to_numpy() < -80) & (wr > -75), 1, 1.8, "DYN_PREVH", 168.0, 300, bull, 0.0))

    # 13. XETRA_D1 K2_IBS_25_ALL NOLOCK_SL15_TP60
    df, _, _ = _mask_helpers("XETRA_D1")
    all_t = np.ones(len(df), bool)
    specs.append(("EK1_XETRA_IBS_TP60", "XETRA_D1", (df["ibs"].to_numpy(float) < 0.20) & (df["rsi2"].to_numpy(float) < 20), 1, 1.5, "NOLOCK", 168.0, 300, all_t, 0.60))

    # 14. D1 O3_BONDUP_DIP NOLOCK_SL15_TP60
    df, bull, _ = _mask_helpers("D1")
    specs.append(("EK1_D1_BOND_DIP", "D1", bull & ((df["ibgl_r5"].to_numpy(float) > 0.004) | (df["tlt_r5"].to_numpy(float) > 0.006)) & (df["ibs"].to_numpy(float) < 0.30), 1, 1.5, "NOLOCK", 168.0, 36000, bull, 0.60))

    # 15. RB45 K2_WILLR_EXIT DYN_RSI70_SL20
    df, bull, _ = _mask_helpers("RB45")
    wr = df["willr14"].to_numpy(float)
    specs.append(("EK1_RB45_WILLR_RSI70", "RB45", bull & (pd.Series(wr).shift(1).to_numpy() < -80) & (wr > -75), 1, 2.0, "DYN_RSI70", 144.0, 300, bull, 0.0))

    # 16. RB45 K1_BBZ_REJ_12 DYN_RSI70_SL20
    df, bull, _ = _mask_helpers("RB45")
    specs.append(("EK1_RB45_BBZ12_RSI70", "RB45", bull & (df["bb_z"].to_numpy(float) < -1.2) & (df["ibs"].to_numpy(float) > 0.45), 1, 2.0, "DYN_RSI70", 144.0, 300, bull, 0.0))

    results = []
    trades_map = {}
    for cid, tf, mask, d, sl_m, ek, mh, mg, rm, tpr in specs:
        r, tr = eval_card(cid, tf, m1, frames[tf], mask, d, sl_m, ek, mh, mg, rm, tpr)
        results.append(r)
        trades_map[cid] = tr

    print("\n================ EK-1 ONE-SHOT BLIND TEST RESULTS (2022-01 -> 2026-11) ================")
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
    print(f"\n=== 6/6 WINNERS WITH WR >= 70%: {len(good)} -> {good} ===")
    if len(good) >= 2:
        s_map = {cid: eng.daily_pnl_series(trades_map[cid], eng.T_TEST_START, eng.T_TEST_END) for cid in good}
        hdr = " " * 22 + " ".join(f"{c[4:13]:>9s}" for c in good)
        print(hdr)
        for c1 in good:
            row_s = f"{c1:22s}" + " ".join(f"{eng.corr_active_days(s_map[c1], s_map[c2]):+9.3f}" for c2 in good)
            print(row_s)

    (OUT / "oneshot_blind_test_ek1.json").write_text(json.dumps(results, indent=2))
    print("\nSaved oneshot_blind_test_ek1.json")


if __name__ == "__main__":
    main()

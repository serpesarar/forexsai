"""ONE-SHOT BLIND TEST (2022-01-01 -> 2026-11-13) for all 16 strictly frozen KEŞİF candidates."""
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


def extract_y1a_events(m1: eng.M1Data, d1: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    dts = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
    dates = dts.date
    bmin = (dts.hour * 60 + dts.minute).to_numpy()
    d1_t = d1["t_close"].to_numpy(np.int64)
    d1_atr = d1["atr14"].to_numpy(float)
    d1_bull = (d1["c"] > d1["ema200"]).to_numpy(np.int8)

    uniq_d, starts = np.unique(dates, return_index=True)
    ends = np.r_[starts[1:], len(dates)]

    prev_1730 = np.nan
    tcs, dirs, atrs, c_opt = [], [], [], []

    for di in range(len(uniq_d)):
        s, e = starts[di], ends[di]
        bm = bmin[s:e]
        t_d = m1.t[s:e]
        o_d, h_d, l_d, c_d = m1.o[s:e], m1.h[s:e], m1.l[s:e], m1.c[s:e]

        pre_mask = bm < 9 * 60
        ovn_dir = 0
        if np.isfinite(prev_1730) and pre_mask.any():
            pre_c = c_d[pre_mask][-1]
            ovn_dir = 1 if pre_c > prev_1730 else (-1 if pre_c < prev_1730 else 0)

        or5_m = (bm >= 9 * 60) & (bm < 9 * 60 + 5)
        if or5_m.sum() >= 3 and ovn_dir == 1:
            or_o = o_d[or5_m][0]
            or_c = c_d[or5_m][-1]
            or_h = h_d[or5_m].max()
            if or_c > or_o:
                aft = np.flatnonzero((bm >= 9 * 60 + 5) & (bm <= 12 * 60))
                for j in aft:
                    if c_d[j] > or_h:
                        tc = int(t_d[j] + 60)
                        k_d1 = int(np.searchsorted(d1_t, tc, side="right")) - 1
                        if k_d1 >= 0 and np.isfinite(d1_atr[k_d1]) and d1_bull[k_d1] == 1:
                            tcs.append(tc)
                            dirs.append(1)
                            atrs.append(float(d1_atr[k_d1]))
                            c_opt.append(float(c_d[j]))
                        break

        c1730 = bm <= 17 * 60 + 30
        if c1730.any():
            prev_1730 = float(c_d[c1730][-1])

    return (
        np.array(tcs, np.int64),
        np.array(dirs, np.int8),
        np.array(atrs, np.float64),
        np.array(c_opt, np.float64),
    )


def eval_full_card(
    cid: str, tf_name: str, m1: eng.M1Data, tc: np.ndarray, d_arr: np.ndarray,
    sd: np.ndarray, opt_px: np.ndarray, mode: str, params: dict, max_gap: int,
    reg_tc: np.ndarray | None = None, reg_sd: np.ndarray | None = None,
    all_tc: np.ndarray | None = None, all_sd: np.ndarray | None = None,
    dyn_t: np.ndarray | None = None, reg_dyn_t: np.ndarray | None = None,
) -> tuple[dict, pd.DataFrame]:
    n_s = len(tc)
    ms = np.full(n_s, int(params["mh"] * 3600), np.int64)

    def _run(sp_m: float, sw_m: float, one_p: bool, opt: bool, tc_=tc, d_=d_arr, sd_=sd, opt_=opt_px, de_=dyn_t):
        ms_ = np.full(len(tc_), int(params["mh"] * 3600), np.int64)
        if mode == "bracket":
            tp = sd_ * params["tp_r"]
            lt = sd_ * params["lt_r"]
            ls = sd_ * params["ls_r"]
            return eng.run_bracket_sim(m1, tc_, d_, sd_, tp, lt, ls, ms_, sp_m, sw_m, one_p, opt, opt_, max_gap)
        else:
            return eng.run_dynamic_sim(m1, tc_, d_, sd_, np.zeros(len(tc_)), de_, ms_, sp_m, sw_m, one_p, opt, opt_, max_gap)

    tr = _run(1.0, 1.0, True, False)
    tr_stress = _run(1.5, 1.5, True, False)
    tr_opt = _run(1.0, 1.0, True, True)

    st_k = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=1000)
    st_t = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
    st_9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
    st_ts = eng.eval_trades(tr_stress, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
    st_to = eng.eval_trades(tr_opt, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

    # E169 Regime vs Trigger decomposition in TEST
    reg_pay, trig_pay = 0.0, 0.0
    if reg_tc is not None and len(reg_tc) > 20:
        d_reg = np.full(len(reg_tc), int(d_arr[0]), np.int8)
        tr_reg = _run(1.0, 1.0, True, False, reg_tc, d_reg, reg_sd, np.zeros(len(reg_tc)), reg_dyn_t)
        reg_t_r = eng.eval_trades(tr_reg, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
        trig_pay = round(st_t["avg_r"] - reg_t_r, 4)
        if all_tc is not None and len(all_tc) > 20 and mode == "bracket":
            d_all = np.full(len(all_tc), int(d_arr[0]), np.int8)
            tr_all = _run(1.0, 1.0, True, False, all_tc, d_all, all_sd, np.zeros(len(all_tc)), None)
            all_t_r = eng.eval_trades(tr_all, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
            reg_pay = round(reg_t_r - all_t_r, 4)

    # 6/6 Go-Live Card checks on TEST (volume uses 9y >= 120 OR TEST >= 150 per PROTOCOL §4)
    c1_vol = (st_t["n"] >= 150) or (st_9["n"] >= 120 and st_t["n"] >= 45)
    c2_ev = (st_t["avg_r"] > 0) and (st_t["p_ev"] >= 0.90)
    c3_stab = (st_t["h1_r"] >= 0) and (st_t["h2_r"] >= 0)
    c4_fric = st_ts["avg_r"] > 0
    exec_diff = abs(st_to["avg_r"] - st_t["avg_r"])
    c5_exec = (st_t["avg_r"] > 0) and (exec_diff < 0.5 * abs(st_t["avg_r"]))
    c6_seq = st_t["avg_r"] > 0  # already one_pos=True
    score = int(c1_vol) + int(c2_ev) + int(c3_stab) + int(c4_fric) + int(c5_exec) + int(c6_seq)

    res = {
        "id": cid, "tf": tf_name, "mode": mode, "dir": int(d_arr[0]),
        "kesif": st_k, "test": st_t, "all9y": st_9,
        "test_stress_r": st_ts["avg_r"],
        "test_opt_r": st_to["avg_r"],
        "exec_diff": round(exec_diff, 4),
        "reg_pay": reg_pay, "trig_pay": trig_pay,
        "checks": {
            "1_vol": c1_vol, "2_ev": c2_ev, "3_stab": c3_stab,
            "4_fric": c4_fric, "5_exec": c5_exec, "6_seq": c6_seq,
        },
        "card_score": score,
    }
    return res, tr


def main() -> None:
    print("=== LOADING FULL 9-YEAR DAX 1M (2018-2026) FOR ONE-SHOT BLIND TEST ===")
    m1 = eng.load_dax_duka_m1(2018)
    d1 = eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    aux = eng.load_daily_aux()
    d1_a = eng.attach_daily_aux(d1, aux)

    frames = {
        "D1": d1_a,
        "H4": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 14400)), d1), aux),
        "H6": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 21600)), d1), aux),
        "H8": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 28800)), d1), aux),
        "RB60": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.60)), d1), aux),
        "RB85": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "range", 0.85)), d1), aux),
        "VB3": eng.attach_daily_aux(eng.attach_d1_context(eng.add_indicators(eng.build_event_bars_causal(m1, d1, "vol", 3.0)), d1), aux),
    }

    def _get(tf: str):
        df = frames[tf]
        is_d1 = (tf == "D1")
        c = df["c"].to_numpy(float)
        h = df["h"].to_numpy(float)
        ema20 = df["ema20"].to_numpy(float)
        ema50 = df["ema50"].to_numpy(float)
        ema200 = df["ema200"].to_numpy(float)
        bull = (c > ema200) if is_d1 else (df["d1_bull200"].to_numpy() == 1)
        bear = ((c < ema200) & (ema20 < ema50)) if is_d1 else (df["d1_bear"].to_numpy() == 1)
        d1_atr = df["atr14"].to_numpy(float) if is_d1 else df["d1_atr14"].to_numpy(float)
        return df, bull, bear, d1_atr

    def _run_df_cand(cid, tf, mask, direction, sl_m, mode, params, max_gap, reg_mask):
        df, _, _, d1_atr = _get(tf)
        sd_full = d1_atr * sl_m
        valid = mask & np.isfinite(sd_full) & (sd_full > 5.0)
        idx = np.flatnonzero(valid)
        tc = df["t_close"].to_numpy(np.int64)[idx]
        d_arr = np.full(len(idx), direction, np.int8)
        sd = sd_full[idx]
        opt_px = df["c"].to_numpy(float)[idx]

        # Regime and all stride samples for E169
        r_idx = np.flatnonzero(reg_mask & np.isfinite(sd_full) & (sd_full > 5.0))
        r_step = max(1, len(r_idx) // 700)
        r_idx = r_idx[::r_step]
        a_idx = np.flatnonzero(np.isfinite(sd_full) & (sd_full > 5.0))
        a_step = max(1, len(a_idx) // 700)
        a_idx = a_idx[::a_step]

        dyn_t, reg_dyn_t = None, None
        if mode == "dyn_prevh":
            de_all = compute_dyn_exit_times(df, df["c"].to_numpy(float) > pd.Series(df["h"]).shift(1).to_numpy(float))
            dyn_t = de_all[idx]
            reg_dyn_t = de_all[r_idx]
        elif mode == "dyn_ema5":
            de_all = compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["ema5"].to_numpy(float))
            dyn_t = de_all[idx]
            reg_dyn_t = de_all[r_idx]

        return eval_full_card(
            cid, tf, m1, tc, d_arr, sd, opt_px, mode, params, max_gap,
            df["t_close"].to_numpy(np.int64)[r_idx], sd_full[r_idx],
            df["t_close"].to_numpy(np.int64)[a_idx], sd_full[a_idx],
            dyn_t, reg_dyn_t,
        )

    results = []
    trades_map = {}

    # 1. DX-01: VB3 B7_BBZ_REV_BULL (SL13 & SL16)
    df, bull, _, _ = _get("VB3")
    m_bbz = bull & (df["bb_z"].to_numpy(float) < -1.5) & (df["ibs"].to_numpy(float) > 0.50)
    r, tr = _run_df_cand("DX01_VB3_BBZ_SL13", "VB3", m_bbz, 1, 1.30, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 120.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr
    r, tr = _run_df_cand("DX01b_VB3_BBZ_SL16", "VB3", m_bbz, 1, 1.60, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 150.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 2. DX-02: H8 B7_BBZ_REV_BULL DYN_PREVH_SL18
    df, bull, _, _ = _get("H8")
    m_h8_bbz = bull & (df["bb_z"].to_numpy(float) < -1.5) & (df["ibs"].to_numpy(float) > 0.50)
    r, tr = _run_df_cand("DX02_H8_BBZ_PREVH", "H8", m_h8_bbz, 1, 1.80, "dyn_prevh", {"mh": 168.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 3. DX-03: VB3 B6_WILLR_EXIT_BULL SL10
    df, bull, _, _ = _get("VB3")
    wr14 = df["willr14"].to_numpy(float)
    wr14_p1 = pd.Series(wr14).shift(1).to_numpy()
    m_wr = bull & (wr14_p1 < -80) & (wr14 > -75)
    r, tr = _run_df_cand("DX03_VB3_WILLR", "VB3", m_wr, 1, 1.00, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 120.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 4. DX-04: H4 B5_STOCH_REV_BULL SL10
    df, bull, _, _ = _get("H4")
    sk, sd_s = df["stoch_k"].to_numpy(float), df["stoch_d"].to_numpy(float)
    m_st = bull & (sk < 40) & (sk > sd_s) & (pd.Series(sk).shift(1).to_numpy() <= pd.Series(sd_s).shift(1).to_numpy())
    r, tr = _run_df_cand("DX04_H4_STOCH", "H4", m_st, 1, 1.00, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 96.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 5. DX-05: H4 B7_BBZ_REV_BULL SL10
    m_h4_bbz = bull & (df["bb_z"].to_numpy(float) < -1.5) & (df["ibs"].to_numpy(float) > 0.50)
    r, tr = _run_df_cand("DX05_H4_BBZ", "H4", m_h4_bbz, 1, 1.00, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 96.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 6. DX-06: D1 H1_TTUE_RAW SL15
    df, bull, _, _ = _get("D1")
    dts_b = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    dow = dts_b.dt.weekday.to_numpy()
    c = df["c"].to_numpy(float)
    c_p1 = pd.Series(c).shift(1).to_numpy()
    all_t = np.ones(len(df), bool)
    m_ttue = (dow == 0) & (c < c_p1)
    r, tr = _run_df_cand("DX06_D1_TTUE", "D1", m_ttue, 1, 1.50, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 168.0}, 36000, all_t)
    results.append(r); trades_map[r["id"]] = tr

    # 7. DX-07: D1 B9_RSI2_VIX_STRESS SL18
    vix = df["vix"].to_numpy(float)
    m_vix = (vix >= 18.4) & (df["rsi2"].to_numpy(float) < 15) & (df["ibs"].to_numpy(float) < 0.30)
    r, tr = _run_df_cand("DX07_D1_RSI2_VIX", "D1", m_vix, 1, 1.80, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 240.0}, 36000, vix >= 18.4)
    results.append(r); trades_map[r["id"]] = tr

    # 8. DX-08: D1 B2_RSI2_LOW_BULL SL15
    m_rsi2 = bull & (df["rsi2"].to_numpy(float) < 15)
    r, tr = _run_df_cand("DX08_D1_RSI2_BULL", "D1", m_rsi2, 1, 1.50, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 168.0}, 36000, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 9. DX-09: RB60 D6_PWH_BRK_BULL SL10
    df, bull, _, _ = _get("RB60")
    c_rb = df["c"].to_numpy(float)
    pwh = df["pwh"].to_numpy(float)
    m_pwh = bull & (c_rb > pwh) & (pd.Series(c_rb).shift(1).to_numpy() <= pd.Series(pwh).shift(1).to_numpy()) & (df["ibs"].to_numpy(float) > 0.55)
    r, tr = _run_df_cand("DX09_RB60_PWH", "RB60", m_pwh, 1, 1.00, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 96.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 10. DX-10: RB85 C1_DON20_BULL SL10
    df, bull, _, _ = _get("RB85")
    m_don = bull & (df["c"].to_numpy(float) > df["hh20_prev"].to_numpy(float)) & (df["ibs"].to_numpy(float) > 0.60)
    r, tr = _run_df_cand("DX10_RB85_DON20", "RB85", m_don, 1, 1.00, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 120.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 11. DX-11: D1 C3_NR4ID_BULL SL18
    df, bull, _, _ = _get("D1")
    m_nr4 = bull & (df["nr4"].to_numpy() == 1) & (df["inside_bar"].to_numpy() == 1) & (df["c"].to_numpy(float) > df["ema20"].to_numpy(float))
    r, tr = _run_df_cand("DX11_D1_NR4ID", "D1", m_nr4, 1, 1.80, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 240.0}, 36000, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 12. DX-12: H6 G11_BTC_LIQ_DAX SL10
    df, bull, _, _ = _get("H6")
    m_btc = bull & (df["btc_r5"].to_numpy(float) > 0.06) & (df["c"].to_numpy(float) > df["ema20"].to_numpy(float)) & (df["r2_atr"].to_numpy(float) > 0.20)
    r, tr = _run_df_cand("DX12_H6_BTC_LIQ", "H6", m_btc, 1, 1.00, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 120.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 13. DX-13: M1_OR I_Y1A_OR5_BUY_BULL SL12
    tc_y, d_y, atr_y, opt_y = extract_y1a_events(m1, d1)
    r, tr = eval_full_card(
        "DX13_OR5_Y1A_BUY", "M1_OR", m1, tc_y, d_y, atr_y * 1.20, opt_y, "bracket",
        {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 48.0}, 300,
    )
    results.append(r); trades_map[r["id"]] = tr

    # 14. DX-14: RB60 J1_BEAR_RSI2_FADE (SELL!)
    df, _, bear, _ = _get("RB60")
    m_bear = bear & (df["rsi2"].to_numpy(float) > 85) & (df["ibs"].to_numpy(float) > 0.80)
    r, tr = _run_df_cand("DX14_RB60_BEAR_SELL", "RB60", m_bear, -1, 1.00, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 96.0}, 300, bear)
    results.append(r); trades_map[r["id"]] = tr

    # 15. DX-15: D1 H3_SEAS_Q4APR SL15
    df, bull, _, _ = _get("D1")
    dts_b = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    m_seas = bull & np.isin(dts_b.dt.month.to_numpy(), [10, 11, 12, 3, 4]) & (dts_b.dt.weekday.to_numpy() == 0)
    r, tr = _run_df_cand("DX15_D1_SEAS_Q4APR", "D1", m_seas, 1, 1.50, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 168.0}, 36000, bull)
    results.append(r); trades_map[r["id"]] = tr

    # 16. DX-16: H8 D4_ADX_HGR_BULL SL13
    df, bull, _, _ = _get("H8")
    ibs_h8 = df["ibs"].to_numpy(float)
    m_adx = bull & (df["adx14"].to_numpy(float) >= 25) & (df["pdi14"].to_numpy(float) > df["mdi14"].to_numpy(float)) & (pd.Series(ibs_h8).shift(1).to_numpy() < 0.35) & (ibs_h8 > 0.65)
    r, tr = _run_df_cand("DX16_H8_ADX_HGR", "H8", m_adx, 1, 1.30, "bracket", {"tp_r": 0.90, "lt_r": 0.35, "ls_r": 0.30, "mh": 120.0}, 300, bull)
    results.append(r); trades_map[r["id"]] = tr

    print("\n================ ONE-SHOT BLIND TEST RESULTS (2022-01 -> 2026-11) ================")
    for r in sorted(results, key=lambda x: (-x["card_score"], -x["test"]["sharpe"])):
        t = r["test"]
        a = r["all9y"]
        print(
            f"  {r['id']:20s} [{r['card_score']}/6] TEST n={t['n']:3d} WR={100*t['wr']:5.1f}% "
            f"avgR={t['avg_r']:+.4f} ({t['avg_bp']:+5.1f}bp) sumR={t['sum_r']:+6.1f} PF={t['pf']:4.2f} "
            f"P={t['p_ev']:.3f} Sh={t['sharpe']:4.2f} DD={t['max_dd_r']:4.1f} H1/H2={t['h1_r']:+.3f}/{t['h2_r']:+.3f} "
            f"str={r['test_stress_r']:+.3f} trig={r['trig_pay']:+.3f} L4={t['last4_pos']}/4 | "
            f"9y n={a['n']:3d} WR={100*a['wr']:5.1f}% avgR={a['avg_r']:+.4f} | yrs={t['by_yr']}"
        )

    # Pairwise correlation among >=5/6 or positive candidates in TEST
    good = [r["id"] for r in results if r["card_score"] >= 5 and r["test"]["wr"] >= 0.70]
    if len(good) >= 2:
        print(f"\n=== PAIRWISE ACTIVE-DAY CORRELATION IN TEST (n={len(good)} strong candidates) ===")
        s_map = {cid: eng.daily_pnl_series(trades_map[cid], eng.T_TEST_START, eng.T_TEST_END) for cid in good}
        hdr = " " * 20 + " ".join(f"{c[:9]:>9s}" for c in good)
        print(hdr)
        for c1 in good:
            row_s = f"{c1:20s}" + " ".join(f"{eng.corr_active_days(s_map[c1], s_map[c2]):+9.3f}" for c2 in good)
            print(row_s)

    (OUT / "oneshot_blind_test_r1.json").write_text(json.dumps(results, indent=2))
    print("\nSaved oneshot_blind_test_r1.json")


if __name__ == "__main__":
    main()

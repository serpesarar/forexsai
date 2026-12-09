"""EK-2 KEŞİF ONLY (< 2022-01-01): Families R (Xetra 17:30 High-N), S (MFI/CCI/CumRSI2/W_VWAP/Fisher/D2/H12/TwoStage), T (Calendar Dyn), U (M30/H1 Xetra XP/MID20)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import engine as eng

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def slice_kesif_m1(m1: eng.M1Data) -> eng.M1Data:
    mask = (m1.t >= eng.T_KESIF_START) & (m1.t < eng.T_TEST_START)
    return eng.M1Data(
        t=np.ascontiguousarray(m1.t[mask]),
        o=np.ascontiguousarray(m1.o[mask]),
        h=np.ascontiguousarray(m1.h[mask]),
        l=np.ascontiguousarray(m1.l[mask]),
        c=np.ascontiguousarray(m1.c[mask]),
        v=np.ascontiguousarray(m1.v[mask]),
        spr_pts=np.ascontiguousarray(m1.spr_pts[mask]),
    )


def add_ek2_features(df: pd.DataFrame) -> pd.DataFrame:
    """Strictly causal new indicators: MFI(14), CCI(20), CumRSI2, Weekly Anchored VWAP, Ehlers Fisher(10), SMA20."""
    df = df.copy()
    c = df["c"].astype(float)
    h = df["h"].astype(float)
    l = df["l"].astype(float)
    v = df["v"].astype(float)
    tp = (h + l + c) / 3.0

    # SMA20 (Bollinger Middle Band)
    df["sma20"] = c.rolling(20).mean()

    # CCI(20)
    tp_ma = tp.rolling(20).mean()
    md = (tp - tp_ma).abs().rolling(20).mean().replace(0.0, np.nan)
    df["cci20"] = (tp - tp_ma) / (0.015 * md)

    # MFI(14) using relative volume (VERİ KURALI #4 compliant: scale-invariant!)
    rvol_s = df["rvol"].clip(lower=0.05, upper=5.0).fillna(1.0)
    mf = tp * rvol_s
    pos_mf = np.where(tp > tp.shift(1), mf, 0.0)
    neg_mf = np.where(tp < tp.shift(1), mf, 0.0)
    p14 = pd.Series(pos_mf, index=df.index).rolling(14).sum()
    n14 = pd.Series(neg_mf, index=df.index).rolling(14).sum().replace(0.0, np.nan)
    df["mfi14"] = 100.0 - 100.0 / (1.0 + p14 / n14)

    # Connors Cumulative 2-bar RSI(2) & 3-bar RSI(2)
    df["cum_rsi2_2"] = 0.5 * (df["rsi2"] + df["rsi2"].shift(1))
    df["cum_rsi2_3"] = (df["rsi2"] + df["rsi2"].shift(1) + df["rsi2"].shift(2)) / 3.0

    # Ehlers Fisher Transform (10)
    hh10 = h.rolling(10).max()
    ll10 = l.rolling(10).min()
    raw = (2.0 * ((0.5 * (h + l) - ll10) / (hh10 - ll10).replace(0.0, np.nan) - 0.5)).fillna(0.0).to_numpy()
    val = np.zeros(len(df))
    fish = np.zeros(len(df))
    for i in range(1, len(df)):
        x = 0.33 * raw[i] + 0.67 * val[i - 1]
        x = max(-0.999, min(0.999, x))
        val[i] = x
        fish[i] = 0.5 * np.log((1.0 + x) / (1.0 - x)) + 0.5 * fish[i - 1]
    df["fisher10"] = fish

    # Strictly causal Weekly Anchored VWAP (resets at ISO week boundary!)
    dts = pd.to_datetime(df["t_close"], unit="s", utc=True)
    iso = dts.dt.isocalendar()
    wk = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
    tp_a = tp.to_numpy(float)
    rv_a = rvol_s.to_numpy(float)
    wvwap = np.full(len(df), np.nan)
    cw = wk[0]
    cpv, cv = 0.0, 0.0
    for i in range(len(df)):
        if wk[i] != cw:
            cw = wk[i]
            cpv, cv = 0.0, 0.0
        cpv += tp_a[i] * rv_a[i]
        cv += rv_a[i]
        if cv > 0:
            wvwap[i] = cpv / cv
    df["w_vwap"] = wvwap
    return df


def build_xetra_daily(m1: eng.M1Data, d1_22: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
    dts = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
    bmin = (dts.hour * 60 + dts.minute).to_numpy()
    dates = dts.date
    idx_x = np.flatnonzero((bmin >= 9 * 60) & (bmin < 17 * 60 + 30))
    xd = dates[idx_x]
    uniq_d, starts = np.unique(xd, return_index=True)
    ends = np.r_[starts[1:], len(xd)]
    rows = []
    for i in range(len(uniq_d)):
        sl = idx_x[starts[i]:ends[i]]
        if len(sl) < 60:
            continue
        rows.append({
            "t": int(m1.t[sl[0]]), "t_close": int(m1.t[sl[-1]] + 60), "t_last_m1": int(m1.t[sl[-1]]),
            "o": float(m1.o[sl[0]]), "h": float(m1.h[sl].max()), "l": float(m1.l[sl].min()),
            "c": float(m1.c[sl[-1]]), "v": float(m1.v[sl].sum()), "n_m1": int(len(sl)),
        })
    xdf = pd.DataFrame(rows)
    xdf = add_ek2_features(eng.add_indicators(xdf))
    xdf = eng.attach_d1_context(xdf, d1_22)
    xdf = eng.attach_daily_aux(xdf, aux)
    xdf["x_ret"] = (xdf["c"] - xdf["o"]) / xdf["o"]
    return xdf


def build_d2_bars(d1: pd.DataFrame, aux: pd.DataFrame) -> pd.DataFrame:
    """Strictly causal 2-day non-overlapping bars from completed D1 bars."""
    rows = []
    for i in range(0, len(d1) - 1, 2):
        g = d1.iloc[i:i + 2]
        rows.append({
            "t": int(g["t"].iloc[0]), "t_close": int(g["t_close"].iloc[-1]), "t_last_m1": int(g["t_last_m1"].iloc[-1]),
            "o": float(g["o"].iloc[0]), "h": float(g["h"].max()), "l": float(g["l"].min()),
            "c": float(g["c"].iloc[-1]), "v": float(g["v"].sum()), "n_m1": int(g["n_m1"].sum()),
        })
    df = add_ek2_features(eng.add_indicators(pd.DataFrame(rows)))
    df = eng.attach_d1_context(df, d1)
    df = eng.attach_daily_aux(df, aux)
    return df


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


def compute_xp_exit_times(df: pd.DataFrame, max_bars: int = 12) -> np.ndarray:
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
        hit = c[idx + step] > c[idx]
        out[idx[hit]] = tc[idx[hit] + step]
    return out


def run_two_stage(m1, tc, d_arr, sd, tp_r, t1_r, l1_r, pf, t2_r, l2_r, mh, sp_m, sw_m, max_gap):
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
        np.ascontiguousarray(sd, np.float64), np.ascontiguousarray(sd * tp_r, np.float64),
        np.ascontiguousarray(sd * t1_r, np.float64), np.ascontiguousarray(sd * l1_r, np.float64), float(pf),
        np.ascontiguousarray(sd * t2_r, np.float64), np.ascontiguousarray(sd * l2_r, np.float64),
        np.full(n_s, int(mh * 3600), np.int64),
        float(sp_m), float(sw_m), float(eng.SWAP_LONG_BP), float(eng.SWAP_SHORT_BP),
        1, 0, np.zeros(n_s, np.float64),
        o_si, o_et, o_xt, o_r, o_bp, o_hw,
    )
    return pd.DataFrame({"sig_i": o_si[:n_out], "entry_t": o_et[:n_out], "exit_t": o_xt[:n_out], "R": o_r[:n_out], "bp": o_bp[:n_out], "how": o_hw[:n_out]})


def eval_dyn(m1, df, mask, sl_arr, de_t, mh, max_gap, reg_mask, min_n=55):
    idx = np.flatnonzero(mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    if len(idx) < min_n:
        return None
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sl_arr[idx]
    da = np.ones(len(idx), np.int8)
    ms = np.full(len(idx), int(mh * 3600), np.int64)
    tr = eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(idx)), de_t[idx], ms, 1.0, 1.0, True, False, None, max_gap)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < min_n or st["wr"] < 0.70 or st["avg_r"] <= 0.035 or st["pf"] < 1.30:
        return None
    if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
        return None
    if sum(1 for v in st["by_yr"].values() if v > 0) < max(3, len(st["by_yr"]) - 1):
        return None
    tr_s = eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(idx)), de_t[idx], ms, 1.5, 1.5, True, False, None, max_gap)
    st_s = eng.eval_trades(tr_s, n_boot=200)
    if st_s["avg_r"] <= 0:
        return None
    # TriggerPay
    r_idx = np.flatnonzero(reg_mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    r_idx = r_idx[::max(1, len(r_idx) // 400)]
    trr = eng.run_dynamic_sim(m1, df["t_close"].to_numpy(np.int64)[r_idx], np.ones(len(r_idx), np.int8), sl_arr[r_idx], np.zeros(len(r_idx)), de_t[r_idx], np.full(len(r_idx), int(mh * 3600), np.int64), 1.0, 1.0, True, False, None, max_gap)
    reg_r = eng.eval_trades(trr, n_boot=100)["avg_r"]
    st["stress_r"] = st_s["avg_r"]
    st["trig_pay"] = round(st["avg_r"] - reg_r, 4)
    if st["trig_pay"] <= 0.015:
        return None
    return st


def eval_2s(m1, df, mask, sl_arr, mh, max_gap, reg_mask, min_n=55):
    idx = np.flatnonzero(mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    if len(idx) < min_n:
        return None
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sl_arr[idx]
    da = np.ones(len(idx), np.int8)
    tr = run_two_stage(m1, tc, da, sd, 1.10, 0.38, 0.12, 0.50, 0.70, 0.45, mh, 1.0, 1.0, max_gap)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < min_n or st["wr"] < 0.70 or st["avg_r"] <= 0.035 or st["pf"] < 1.30:
        return None
    if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.90 or st["ex5_r"] <= 0:
        return None
    if sum(1 for v in st["by_yr"].values() if v > 0) < max(3, len(st["by_yr"]) - 1):
        return None
    tr_s = run_two_stage(m1, tc, da, sd, 1.10, 0.38, 0.12, 0.50, 0.70, 0.45, mh, 1.5, 1.5, max_gap)
    st_s = eng.eval_trades(tr_s, n_boot=200)
    if st_s["avg_r"] <= 0:
        return None
    r_idx = np.flatnonzero(reg_mask & np.isfinite(sl_arr) & (sl_arr > 5.0))
    r_idx = r_idx[::max(1, len(r_idx) // 400)]
    trr = run_two_stage(m1, df["t_close"].to_numpy(np.int64)[r_idx], np.ones(len(r_idx), np.int8), sl_arr[r_idx], 1.10, 0.38, 0.12, 0.50, 0.70, 0.45, mh, 1.0, 1.0, max_gap)
    reg_r = eng.eval_trades(trr, n_boot=100)["avg_r"]
    st["stress_r"] = st_s["avg_r"]
    st["trig_pay"] = round(st["avg_r"] - reg_r, 4)
    if st["trig_pay"] <= 0.015:
        return None
    return st


def main() -> None:
    print("=== EK-2 KEŞİF-ONLY (< 2022-01-01) NEW PARADIGMS SCAN ===")
    m1 = slice_kesif_m1(eng.load_dax_duka_m1(2018))
    d1 = add_ek2_features(eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200)))
    aux = eng.load_daily_aux()
    d1_a = eng.attach_daily_aux(d1, aux)
    xetra_d1 = build_xetra_daily(m1, d1, aux)
    d2 = build_d2_bars(d1, aux)

    def _prep(raw_df):
        return eng.attach_daily_aux(eng.attach_d1_context(add_ek2_features(eng.add_indicators(raw_df)), d1), aux)

    tf_list = [
        ("H1", _prep(eng.resample_causal(m1, 3600)), False, 300, 72.0, 80),
        ("H4", _prep(eng.resample_causal(m1, 14400)), False, 300, 120.0, 65),
        ("H6", _prep(eng.resample_causal(m1, 21600)), False, 300, 144.0, 60),
        ("H12", _prep(eng.resample_causal(m1, 43200)), False, 300, 168.0, 55),
        ("RB35", _prep(eng.build_event_bars_causal(m1, d1, "range", 0.35)), False, 300, 96.0, 75),
        ("RB60", _prep(eng.build_event_bars_causal(m1, d1, "range", 0.60)), False, 300, 120.0, 65),
        ("RB100", _prep(eng.build_event_bars_causal(m1, d1, "range", 1.00)), False, 300, 168.0, 50),
        ("VB2", _prep(eng.build_event_bars_causal(m1, d1, "vol", 2.0)), False, 300, 168.0, 55),
        ("VB3", _prep(eng.build_event_bars_causal(m1, d1, "vol", 3.0)), False, 300, 144.0, 60),
        ("XETRA_D1", xetra_d1, True, 300, 168.0, 55),
        ("D1", d1_a, True, 36000, 168.0, 55),
        ("D2", d2, True, 36000, 240.0, 45),
    ]

    hits = []
    tested = 0

    for tf_name, df, is_d1, max_gap, def_mh, min_n in tf_list:
        print(f"Scanning EK-2 {tf_name:8s} (bars={len(df):6d}) ...")
        c = df["c"].to_numpy(float)
        h = df["h"].to_numpy(float)
        l = df["l"].to_numpy(float)
        o = df["o"].to_numpy(float)
        ema20 = df["ema20"].to_numpy(float)
        ema50 = df["ema50"].to_numpy(float)
        ema200 = df["ema200"].to_numpy(float)
        sma20 = df["sma20"].to_numpy(float)
        d1_atr = df["atr14"].to_numpy(float) if tf_name == "D1" else df["d1_atr14"].to_numpy(float)
        ibs = df["ibs"].to_numpy(float)
        rsi2 = df["rsi2"].to_numpy(float)
        crsi2 = df["cum_rsi2_2"].to_numpy(float)
        crsi3 = df["cum_rsi2_3"].to_numpy(float)
        cci = df["cci20"].to_numpy(float)
        cci_p1 = pd.Series(cci).shift(1).to_numpy()
        mfi = df["mfi14"].to_numpy(float)
        fish = df["fisher10"].to_numpy(float)
        fish_p1 = pd.Series(fish).shift(1).to_numpy()
        wvwap = df["w_vwap"].to_numpy(float)
        rvol = df["rvol"].to_numpy(float)
        lw = df["lower_wick"].to_numpy(float)
        dn_st = df["dn_streak"].to_numpy()
        c_p1 = pd.Series(c).shift(1).to_numpy()
        h_p1 = pd.Series(h).shift(1).to_numpy()
        l_p1 = pd.Series(l).shift(1).to_numpy()
        kc_lo = ema20 - 1.5 * df["atr20"].to_numpy(float)
        bh = df["berlin_h"].to_numpy()
        dow = df["dow"].to_numpy()
        xok = ((bh >= 9) & (bh <= 17)) if tf_name == "H1" else np.ones(len(df), bool)
        bull = (c > ema200) if tf_name == "D1" else ((df["d1_bull200"].to_numpy() == 1) & xok)
        all_t = xok

        eur_r3 = df["eurusd_r3"].to_numpy(float)
        spy_m = df["spy_minus_dax_r3"].to_numpy(float)
        ibgl_r5 = df["ibgl_r5"].to_numpy(float)
        tlt_r5 = df["tlt_r5"].to_numpy(float)
        vix = df["vix"].to_numpy(float)
        dix = df["dix"].to_numpy(float)

        de_xp = compute_xp_exit_times(df, max_bars=12)
        de_prevh = compute_dyn_exit_times(df, c > h_p1)
        de_ema5 = compute_dyn_exit_times(df, c > df["ema5"].to_numpy(float))
        de_mid20 = compute_dyn_exit_times(df, c > sma20)

        sigs = {
            "S1_CCI_CROSS": (bull & (cci_p1 < -100) & (cci > -100), bull),
            "S1_CCI_DEEP": (bull & (cci < -120) & (ibs > 0.40), bull),
            "S2_CUMRSI2_25": (bull & (crsi2 < 25), bull),
            "S2_CUMRSI3_30": (bull & (crsi3 < 30), bull),
            "S3_DN2_LL_BULL": (bull & (dn_st >= 2) & (l < l_p1) & (ibs < 0.35), bull),
            "S3_DN2_WICK": (bull & (dn_st >= 1) & (lw >= 0.45) & (ibs >= 0.55), bull),
            "S4_MFI_LOW": (bull & (mfi < 30) & (ibs < 0.40), bull),
            "S4_MFI_TURN": (bull & (pd.Series(mfi).shift(1).to_numpy() < 30) & (mfi > pd.Series(mfi).shift(1).to_numpy()), bull),
            "S5_WVWAP_RECL": (bull & (l < wvwap) & (c > wvwap) & (ibs > 0.55), bull),
            "S5_WVWAP_DIP": (bull & (c < wvwap) & (ibs < 0.25), bull),
            "S6_FISHER_TURN": (bull & (fish_p1 < -1.5) & (fish > fish_p1), bull),
            "S7_KC_PIERCE": (bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.45), bull),
            "S8_VOL_DIP": (bull & (rvol >= 1.15) & (ibs < 0.30), bull),
            "S9_EUR_CUMRSI": (bull & (eur_r3 < -0.001) & (crsi2 < 35), bull),
            "S10_USLAG_RSI": (bull & (spy_m > 0.002) & (rsi2 < 30), bull),
            "S11_BOND_RSI": (bull & ((ibgl_r5 > 0.003) | (tlt_r5 > 0.005)) & (rsi2 < 30), bull),
            "S12_DIX_RSI": (bull & (dix >= 0.44) & (rsi2 < 30), bull),
        }

        if tf_name in ("XETRA_D1", "D1"):
            dts_b = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
            dom = dts_b.dt.day.to_numpy()
            sigs["R1_XETRA_RSI2_25"] = (bull & (rsi2 < 25), bull)
            sigs["R2_XETRA_IBS_30"] = (bull & (ibs < 0.30), bull)
            sigs["R3_XETRA_C_LT_EMA5"] = (bull & (c < df["ema5"].to_numpy(float)) & (ibs < 0.40), bull)
            sigs["R4_XETRA_VIX_DIP"] = (all_t & (vix >= 16.0) & (rsi2 < 20), all_t & (vix >= 16.0))
            sigs["T1_TTUE_RED_ALL"] = ((dow == 0) & (c < c_p1), all_t)
            sigs["T2_TOM_ALL"] = ((dom >= 27) | (dom <= 2), all_t)
            sigs["T3_WEDTHU_DIP"] = (bull & np.isin(dow, [2, 3]) & (ibs < 0.35), bull)

        for sname, (smask, reg_m) in sigs.items():
            for ename, de_t, sl_m in [
                ("DYN_XP_SL20", de_xp, 2.0),
                ("DYN_PREVH_SL18", de_prevh, 1.8),
                ("DYN_EMA5_SL20", de_ema5, 2.0),
                ("DYN_MID20_SL20", de_mid20, 2.0),
            ]:
                tested += 1
                st = eval_dyn(m1, df, smask, d1_atr * sl_m, de_t, max(def_mh, 144.0), max_gap, reg_m, min_n)
                if st:
                    hits.append({"tf": tf_name, "sig": sname, "exit": ename, "max_gap": max_gap, **st})

            # Also Two-Stage Partial+BE (50% @ +0.38R, BE +0.12R, TP 1.10R)
            tested += 1
            st2 = eval_2s(m1, df, smask, d1_atr * 1.40, def_mh, max_gap, reg_m, min_n)
            if st2:
                hits.append({"tf": tf_name, "sig": sname, "exit": "TWOSTAGE_SL14", "max_gap": max_gap, **st2})

    hits.sort(key=lambda x: (-x["sharpe"], -x["avg_r"]))
    print(f"\n=== EK-2 KEŞİF SCAN COMPLETE: tested={tested:,}, strong hits={len(hits)} ===")
    seen = set()
    shown = 0
    for r in hits:
        k = (r["tf"], r["sig"])
        if k in seen:
            continue
        seen.add(k)
        shown += 1
        print(
            f"  {shown:2d}. {r['tf']:8s} {r['sig']:18s} {r['exit']:15s} n={r['n']:3d} "
            f"WR={100*r['wr']:5.1f}% avgR={r['avg_r']:+.4f} sumR={r['sum_r']:+6.1f} PF={r['pf']:4.2f} "
            f"P={r['p_ev']:.3f} Sh={r['sharpe']:4.2f} H1/H2={r['h1_r']:+.3f}/{r['h2_r']:+.3f} "
            f"str={r['stress_r']:+.3f} trig={r['trig_pay']:+.3f} yrs={r['by_yr']}"
        )
        if shown >= 40:
            break
    (OUT / "kesif_ek2_hits.json").write_text(json.dumps({"tested": tested, "hits": hits}, indent=2))


if __name__ == "__main__":
    main()

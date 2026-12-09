"""EK-3 KEŞİF ONLY (< 2022-01-01): Broker-invariant Families V-Z (Xetra 17:30 Overnight/Dyn,
RB50/60/75/85 Turtle-Soup/KC/CumRSI2/Stoch, Xetra-Aligned H6/H12, Calendar/Macro/09:15 Gap,
H1 Xetra Cash Liquidity Sweep). Strictly zero 2022-2026 data loaded; pre-screened on EUSTX50 KEŞİF (<2022)
and KEŞİF active-day correlation against locked champions EK1_H8_BBZ12_PREVH & EK2_RB35_CCI_2S."""
from __future__ import annotations

import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd

import engine as eng

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()
t9_mod = SourceFileLoader("t9_mod", str(Path(__file__).resolve().parent / "09_ek2_oneshot_blind_test.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def slice_kesif_m1(m1: eng.M1Data) -> eng.M1Data:
    m = (m1.t >= eng.T_KESIF_START) & (m1.t < eng.T_TEST_START)
    return eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[m]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))


def add_ek3_extra(df: pd.DataFrame) -> pd.DataFrame:
    df = ek2_mod.add_ek2_features(eng.add_indicators(df))
    df["ll10_prev"] = df["l"].shift(1).rolling(10).min()
    df["hh10_prev"] = df["h"].shift(1).rolling(10).max()
    # Turn-of-Month (last 2 business days or first 2 business days of calendar month)
    dts = pd.to_datetime(df["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    dom = dts.dt.day.to_numpy()
    dim = dts.dt.days_in_month.to_numpy()
    df["is_tom"] = ((dom <= 3) | (dom >= dim - 2)).astype(np.int8)
    return df


_EXIT_TS_CACHE: dict[tuple[int, int, int], np.ndarray] = {}


def compute_fixed_berlin_exit_times(m1: eng.M1Data, entry_close_t: np.ndarray, target_h: int, target_m: int, next_day: bool = True) -> np.ndarray:
    """For each signal close timestamp, find the first 1m bar at/after target Berlin HH:MM (next day if next_day)."""
    key = (id(m1), target_h, target_m)
    if key not in _EXIT_TS_CACHE:
        dts_m1 = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
        m1_hm = (dts_m1.hour * 60 + dts_m1.minute).to_numpy()
        target_min = target_h * 60 + target_m
        cand_idx = np.flatnonzero((m1_hm >= target_min) & (m1_hm <= target_min + 15))
        cand_dates = dts_m1.date[cand_idx]
        _, first_pos = np.unique(cand_dates, return_index=True)
        exit_ts = m1.t[cand_idx[first_pos]].copy()
        exit_ts.sort()
        _EXIT_TS_CACHE[key] = exit_ts
    exit_ts = _EXIT_TS_CACHE[key]

    out = np.full(len(entry_close_t), -1, dtype=np.int64)
    min_wait = 3600 * 6 if next_day else 3600 * 1
    pos = np.searchsorted(exit_ts, entry_close_t + min_wait, side="left")
    ok = pos < len(exit_ts)
    safe = np.minimum(pos, max(len(exit_ts) - 1, 0))
    ok &= (exit_ts[safe] - entry_close_t) <= 5 * 86400
    out[ok] = exit_ts[safe[ok]]
    return out


def build_xetra_open_bars(m1: eng.M1Data, d1: pd.DataFrame, aux: pd.DataFrame, open_end_min: int = 9 * 60 + 30) -> pd.DataFrame:
    """Daily bar representing Xetra opening window 09:00 -> open_end_min Berlin (e.g. 09:30), plus prev Xetra 17:30 close."""
    dts = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
    bmin = (dts.hour * 60 + dts.minute).to_numpy()
    dates = dts.date

    # Prev day 17:30 Xetra closes
    idx_x = np.flatnonzero((bmin >= 9 * 60) & (bmin < 17 * 60 + 30))
    xd = dates[idx_x]
    u_x, st_x = np.unique(xd, return_index=True)
    en_x = np.r_[st_x[1:], len(xd)]
    x_close_map = {u_x[i]: float(m1.c[idx_x[en_x[i] - 1]]) for i in range(len(u_x))}

    idx_o = np.flatnonzero((bmin >= 9 * 60) & (bmin < open_end_min))
    od = dates[idx_o]
    u_o, st_o = np.unique(od, return_index=True)
    en_o = np.r_[st_o[1:], len(od)]
    rows = []
    prev_xc = np.nan
    for i in range(len(u_o)):
        sl = idx_o[st_o[i]:en_o[i]]
        if len(sl) < 10:
            if u_o[i] in x_close_map:
                prev_xc = x_close_map[u_o[i]]
            continue
        rows.append({
            "t": int(m1.t[sl[0]]), "t_close": int(m1.t[sl[-1]] + 60), "t_last_m1": int(m1.t[sl[-1]]),
            "o": float(m1.o[sl[0]]), "h": float(m1.h[sl].max()), "l": float(m1.l[sl].min()),
            "c": float(m1.c[sl[-1]]), "v": float(m1.v[sl].sum()), "n_m1": int(len(sl)),
            "prev_xetra_c": prev_xc,
        })
        if u_o[i] in x_close_map:
            prev_xc = x_close_map[u_o[i]]
    df = pd.DataFrame(rows)
    df = add_ek3_extra(df)
    df = eng.attach_d1_context(df, d1)
    df = eng.attach_daily_aux(df, aux)
    df["gap_atr"] = (df["o"] - df["prev_xetra_c"]) / df["d1_atr14"].replace(0.0, np.nan)
    df["open_ret_atr"] = (df["c"] - df["o"]) / df["d1_atr14"].replace(0.0, np.nan)
    return df


def build_frames(m1: eng.M1Data, aux: pd.DataFrame) -> dict[str, pd.DataFrame]:
    d1 = add_ek3_extra(eng.resample_causal(m1, 86400, day_offset_sec=7200))

    def _p(raw):
        return eng.attach_daily_aux(eng.attach_d1_context(add_ek3_extra(raw), d1), aux)

    xetra_d1 = ek2_mod.build_xetra_daily(m1, d1, aux)
    xetra_d1["ll10_prev"] = xetra_d1["l"].shift(1).rolling(10).min()
    dts_x = pd.to_datetime(xetra_d1["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    xetra_d1["is_tom"] = ((dts_x.dt.day <= 3) | (dts_x.dt.day >= dts_x.dt.days_in_month - 2)).astype(np.int8)

    return {
        "D1_REF": d1,
        "XETRA_D1": xetra_d1,
        "XETRA_0930": build_xetra_open_bars(m1, d1, aux, 9 * 60 + 30),
        "H1": _p(eng.resample_causal(m1, 3600)),
        "H6X": _p(eng.resample_causal(m1, 21600, day_offset_sec=2 * 3600)),   # closes 04/10/16/22 UTC
        "H8": _p(eng.resample_causal(m1, 28800)),
        "H12X": _p(eng.resample_causal(m1, 43200, day_offset_sec=8 * 3600)),  # closes 04/16 UTC (Xetra close!)
        "RB35": _p(eng.build_event_bars_causal(m1, d1, "range", 0.35)),
        "RB50": _p(eng.build_event_bars_causal(m1, d1, "range", 0.50)),
        "RB60": _p(eng.build_event_bars_causal(m1, d1, "range", 0.60)),
        "RB75": _p(eng.build_event_bars_causal(m1, d1, "range", 0.75)),
        "RB85": _p(eng.build_event_bars_causal(m1, d1, "range", 0.85)),
    }


def make_signals_for_frame(tf: str, df: pd.DataFrame) -> list[tuple[str, np.ndarray]]:
    bull = df["d1_bull200"].to_numpy() == 1
    c = df["c"].to_numpy(float)
    o = df["o"].to_numpy(float)
    h = df["h"].to_numpy(float)
    l = df["l"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    lw = df["lower_wick"].to_numpy(float)
    rsi2 = df["rsi2"].to_numpy(float)
    cr2 = df["cum_rsi2_2"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float)
    cci = df["cci20"].to_numpy(float)
    cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    stk = df["stoch_k"].to_numpy(float)
    std = df["stoch_d"].to_numpy(float)
    wr = df["willr14"].to_numpy(float)
    wr_p1 = pd.Series(wr).shift(1).to_numpy(float)
    kc_lo = df["ema20"].to_numpy(float) - 1.5 * df["atr20"].to_numpy(float)
    ll10 = df["ll10_prev"].to_numpy(float)
    ll20 = df["ll20_prev"].to_numpy(float)
    dn_st = df["dn_streak"].to_numpy()
    dow = df["dow"].to_numpy()
    bh = df["berlin_h"].to_numpy()
    is_tom = df["is_tom"].to_numpy() == 1

    sigs = []
    if tf == "XETRA_D1":
        vix = df["vix"].to_numpy(float)
        eur3 = df["eurusd_r3"].to_numpy(float)
        eur5 = df["eurusd_r5"].to_numpy(float)
        spy_dax3 = df["spy_minus_dax_r3"].to_numpy(float)
        xret = (c - o) / o
        sigs += [
            ("X_RSI2_25_BULL", bull & (rsi2 < 25)),
            ("X_RSI2_30_BULL", bull & (rsi2 < 30)),
            ("X_CRSI2_25_BULL", bull & (cr2 < 25)),
            ("X_CRSI2_35_BULL", bull & (cr2 < 35)),
            ("X_IBS25_BULL", bull & (ibs < 0.25)),
            ("X_IBS35_BULL", bull & (ibs < 0.35)),
            ("X_DN2_BULL", bull & (dn_st >= 2)),
            ("X_RED_BULL", bull & (xret < -0.002)),
            ("X_RED_ALL", (xret < -0.003)),
            ("X_IBS25_ALL", (ibs < 0.25)),
            ("X_RSI2_20_ALL", (rsi2 < 20)),
            ("X_CRSI2_20_ALL", (cr2 < 20)),
            ("X_TTUE_ALL", (dow == 0) & (xret < -0.002)),
            ("X_TTUE_IBS", (dow == 0) & (ibs < 0.40)),
            ("X_TOM_ALL", is_tom),
            ("X_TOM_DIP", is_tom & (ibs < 0.50)),
            ("X_MON_WED_RED", (dow <= 2) & (xret < -0.002)),
            ("X_VIX15_RSI25", (vix >= 15.0) & (rsi2 < 25)),
            ("X_VIX16_IBS30", (vix >= 16.0) & (ibs < 0.30)),
            ("X_WEAKEUR_DIP", (eur5 < -0.003) & (rsi2 < 35)),
            ("X_WEAKEUR_BULL", bull & (eur3 < 0.0) & (ibs < 0.40)),
            ("X_USLAG_DIP", bull & (spy_dax3 > 0.002) & (ibs < 0.40)),
            ("X_TSOUP10_BULL", bull & (l < ll10) & (c > ll10)),
            ("X_KC_PIERCE_BULL", bull & (l < kc_lo) & (c > kc_lo)),
        ]
    elif tf == "XETRA_0930":
        gap = df["gap_atr"].to_numpy(float)
        oret = df["open_ret_atr"].to_numpy(float)
        sigs += [
            ("OPEN_GAPDN_GREEN", bull & (gap < -0.15) & (c > o)),
            ("OPEN_GAPDN_ALL", (gap < -0.25) & (ibs > 0.55)),
            ("OPEN_FLUSH_REJ", bull & (oret < -0.15) & (lw > 0.35)),
            ("OPEN_DIP_BULL", bull & (gap < -0.10) & (ibs > 0.50)),
            ("OPEN_MON_DIP", (dow == 0) & (gap < -0.10)),
            ("OPEN_TOM_GREEN", is_tom & (c > o)),
        ]
    elif tf == "H1":
        # Strictly Xetra cash hours 09:00-17:00 Berlin (1.5p spread!)
        x_hr = (bh >= 10) & (bh <= 17)
        sigs += [
            ("H1_TSOUP20_BULL", bull & x_hr & (l < ll20) & (c > ll20) & (ibs > 0.50)),
            ("H1_TSOUP10_BULL", bull & x_hr & (l < ll10) & (c > ll10) & (ibs > 0.55)),
            ("H1_KC_PIERCE_BULL", bull & x_hr & (l < kc_lo) & (c > kc_lo) & (ibs > 0.55)),
            ("H1_BBZ18_REJ", bull & x_hr & (bbz < -1.8) & (ibs > 0.50)),
            ("H1_CRSI15_BULL", bull & x_hr & (cr2 < 15) & (ibs > 0.45)),
            ("H1_CCI120_X", bull & x_hr & (cci_p1 < -120) & (cci > -120)),
            ("H1_US16_SWEEP", bull & ((bh == 16) | (bh == 17)) & (l < ll10) & (c > ll10)),
            ("H1_US16_IBS20", bull & ((bh == 16) | (bh == 17)) & (ibs < 0.25)),
        ]
    else:
        # RB50, RB60, RB75, RB85, H6X, H12X
        sigs += [
            ("TSOUP10_BULL", bull & (l < ll10) & (c > ll10) & (ibs > 0.45)),
            ("TSOUP20_BULL", bull & (l < ll20) & (c > ll20) & (ibs > 0.45)),
            ("TSOUP10_ALL", (l < ll10) & (c > ll10) & (ibs > 0.55)),
            ("KC_PIERCE_BULL", bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.45)),
            ("KC_PIERCE_50", bull & (l < kc_lo) & (c > kc_lo) & (ibs > 0.50)),
            ("CRSI20_BULL", bull & (cr2 < 20)),
            ("CRSI25_BULL", bull & (cr2 < 25)),
            ("RSI2_15_BULL", bull & (rsi2 < 15)),
            ("IBS20_BULL", bull & (ibs < 0.20)),
            ("DN2_WICK_BULL", bull & (dn_st >= 2) & (lw > 0.30)),
            ("STOCH25_X", bull & (stk < 25) & (stk > std)),
            ("WILLR80_X", bull & (wr_p1 < -80) & (wr > -80)),
            ("BBZ14_REJ", bull & (bbz < -1.4) & (ibs > 0.45)),
            ("CCI100_X", bull & (cci_p1 < -100) & (cci > -100)),
        ]
    return sigs


def run_combo(m1: eng.M1Data, df: pd.DataFrame, mask: np.ndarray, exit_kind: str, sl_m: float, mh: float) -> pd.DataFrame:
    sd_full = df["d1_atr14"].to_numpy(float) * sl_m
    min_sd = 0.0005 * df["c"].to_numpy(float)
    idx = np.flatnonzero(mask & np.isfinite(sd_full) & (sd_full > min_sd))
    if len(idx) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"])
    tc = df["t_close"].to_numpy(np.int64)[idx]
    da = np.ones(len(idx), np.int8)
    sd = sd_full[idx]
    op = df["c"].to_numpy(float)[idx]
    if exit_kind == "TWOSTAGE":
        return t9_mod.run_2s_full(m1, tc, da, sd, op, mh, 1.0, 1.0, False, 300)
    elif exit_kind == "DYN_XP":
        de = ek2_mod.compute_xp_exit_times(df, max_bars=12)[idx]
    elif exit_kind == "DYN_PREVH":
        c = df["c"].to_numpy(float)
        hp = pd.Series(df["h"]).shift(1).to_numpy(float)
        de = ek2_mod.compute_dyn_exit_times(df, c > hp)[idx]
    elif exit_kind == "DYN_EMA5":
        de = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["ema5"].to_numpy(float))[idx]
    elif exit_kind == "DYN_MID20":
        de = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["sma20"].to_numpy(float))[idx]
    elif exit_kind == "FIX_0905":
        de = compute_fixed_berlin_exit_times(m1, tc, 9, 5, next_day=True)
    elif exit_kind == "FIX_1100":
        de = compute_fixed_berlin_exit_times(m1, tc, 11, 0, next_day=True)
    elif exit_kind == "FIX_1725_NEXT":
        de = compute_fixed_berlin_exit_times(m1, tc, 17, 25, next_day=True)
    elif exit_kind == "FIX_1725_SAME":
        de = compute_fixed_berlin_exit_times(m1, tc, 17, 25, next_day=False)
    else:
        raise ValueError(exit_kind)
    ms = np.full(len(idx), int(mh * 3600), np.int64)
    return eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(idx)), de, ms, 1.0, 1.0, True, False, op, 300)


def main() -> None:
    print("=== EK-3 KEŞİF ONLY (STRICTLY < 2022-01-01 on Dukascopy & EUSTX50) ===")
    aux = eng.load_daily_aux()
    m1_dk = slice_kesif_m1(eng.load_dax_duka_m1(2018))
    m1_eu = slice_kesif_m1(eng.load_mt5_eu_m1("EUSTX50", 2018))
    assert int(m1_dk.t[-1]) < eng.T_TEST_START and int(m1_eu.t[-1]) < eng.T_TEST_START, "LEAK GUARD FAILED!"

    fr_dk = build_frames(m1_dk, aux)
    fr_eu = build_frames(m1_eu, aux)

    # Compute locked champions' KEŞİF daily PnL for orthogonality filter (< 2022-01-01 ONLY!)
    df_h8 = fr_dk["H8"]
    tr_c1 = run_combo(m1_dk, df_h8, (df_h8["d1_bull200"].to_numpy() == 1) & (df_h8["bb_z"].to_numpy(float) < -1.2) & (df_h8["ibs"].to_numpy(float) > 0.45), "DYN_PREVH", 1.8, 168.0)
    df_rb = fr_dk["RB35"]
    cci_rb = df_rb["cci20"].to_numpy(float)
    tr_c2 = run_combo(m1_dk, df_rb, (df_rb["d1_bull200"].to_numpy() == 1) & (pd.Series(cci_rb).shift(1).to_numpy() < -100) & (cci_rb > -100), "TWOSTAGE", 1.4, 96.0)
    s_c1 = eng.daily_pnl_series(tr_c1, eng.T_KESIF_START, eng.T_TEST_START)
    s_c2 = eng.daily_pnl_series(tr_c2, eng.T_KESIF_START, eng.T_TEST_START)

    exits_by_tf = {
        "XETRA_D1": [("DYN_XP", 2.0, 168.0), ("DYN_PREVH", 1.8, 168.0), ("DYN_EMA5", 2.0, 168.0), ("TWOSTAGE", 1.4, 168.0),
                     ("FIX_0905", 1.8, 48.0), ("FIX_1100", 1.8, 48.0), ("FIX_1725_NEXT", 1.8, 72.0)],
        "XETRA_0930": [("FIX_1725_SAME", 1.5, 24.0), ("DYN_XP", 1.8, 144.0), ("TWOSTAGE", 1.4, 96.0)],
        "H1": [("DYN_XP", 1.8, 96.0), ("DYN_PREVH", 1.8, 96.0), ("DYN_MID20", 1.8, 96.0), ("TWOSTAGE", 1.4, 72.0)],
        "H6X": [("DYN_XP", 2.0, 144.0), ("DYN_PREVH", 1.8, 168.0), ("DYN_EMA5", 2.0, 144.0), ("DYN_MID20", 2.0, 144.0), ("TWOSTAGE", 1.4, 120.0)],
        "H12X": [("DYN_XP", 2.0, 168.0), ("DYN_PREVH", 1.8, 168.0), ("DYN_EMA5", 2.0, 168.0), ("DYN_MID20", 2.0, 168.0), ("TWOSTAGE", 1.4, 144.0)],
        "RB50": [("DYN_XP", 2.0, 144.0), ("DYN_PREVH", 1.8, 168.0), ("DYN_EMA5", 2.0, 144.0), ("DYN_MID20", 2.0, 144.0), ("TWOSTAGE", 1.4, 120.0)],
        "RB60": [("DYN_XP", 2.0, 144.0), ("DYN_PREVH", 1.8, 168.0), ("DYN_EMA5", 2.0, 144.0), ("DYN_MID20", 2.0, 144.0), ("TWOSTAGE", 1.4, 120.0)],
        "RB75": [("DYN_XP", 2.0, 144.0), ("DYN_PREVH", 1.8, 168.0), ("DYN_EMA5", 2.0, 144.0), ("DYN_MID20", 2.0, 144.0), ("TWOSTAGE", 1.4, 120.0)],
        "RB85": [("DYN_XP", 2.0, 144.0), ("DYN_PREVH", 1.8, 168.0), ("DYN_EMA5", 2.0, 144.0), ("DYN_MID20", 2.0, 144.0), ("TWOSTAGE", 1.4, 120.0)],
    }

    hits = []
    tested = 0
    for tf, exit_list in exits_by_tf.items():
        df_dk = fr_dk[tf]
        df_eu = fr_eu[tf]
        sigs_dk = dict(make_signals_for_frame(tf, df_dk))
        sigs_eu = dict(make_signals_for_frame(tf, df_eu))
        for sname, mask_dk in sigs_dk.items():
            for ek, sl_m, mh in exit_list:
                tested += 1
                tr_dk = run_combo(m1_dk, df_dk, mask_dk, ek, sl_m, mh)
                st = eng.eval_trades(tr_dk, eng.T_KESIF_START, eng.T_TEST_START, n_boot=600)
                if st["n"] < 55 or st["wr"] < 0.72 or st["avg_r"] < 0.03 or st["pf"] < 1.35:
                    continue
                if st["h1_r"] <= 0 or st["h2_r"] <= 0 or st["p_ev"] < 0.92 or st["ex5_r"] <= 0:
                    continue
                # KEŞİF correlation check against the 2 locked champions
                sk = eng.daily_pnl_series(tr_dk, eng.T_KESIF_START, eng.T_TEST_START)
                rho1 = eng.corr_active_days(sk, s_c1)
                rho2 = eng.corr_active_days(sk, s_c2)
                if max(abs(rho1), abs(rho2)) > 0.30:
                    continue
                # Cross-market EUSTX50 KEŞİF (< 2022) pre-check (ZERO TEST data!)
                tr_eu = run_combo(m1_eu, df_eu, sigs_eu[sname], ek, sl_m, mh)
                st_eu = eng.eval_trades(tr_eu, eng.T_KESIF_START, eng.T_TEST_START, n_boot=300)
                if st_eu["n"] < 40 or st_eu["avg_r"] <= 0.01 or st_eu["wr"] < 0.68:
                    continue
                hits.append({
                    "tf": tf, "sig": sname, "exit": ek, "sl_m": sl_m, "mh": mh,
                    "n": st["n"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"],
                    "pf": st["pf"], "p_ev": st["p_ev"], "sharpe": st["sharpe"], "dd": st["max_dd_r"],
                    "h1_r": st["h1_r"], "h2_r": st["h2_r"], "by_yr": st["by_yr"],
                    "rho_h8": round(rho1, 3), "rho_rb35": round(rho2, 3),
                    "eu_n": st_eu["n"], "eu_wr": st_eu["wr"], "eu_r": st_eu["avg_r"], "eu_pf": st_eu["pf"],
                })

    hits.sort(key=lambda x: (-x["sharpe"], -x["eu_r"]))
    print(f"Total EK-3 KEŞİF combinations tested: {tested}")
    print(f"EK-3 KEŞİF survivors (Duka KEŞİF + EUSTX50 KEŞİF + |rho|<=0.30): {len(hits)}")
    for h in hits[:35]:
        print(
            f"  {h['tf']:10s} {h['sig']:18s} {h['exit']:13s} | "
            f"DK n={h['n']:3d} WR={100*h['wr']:5.1f}% R={h['avg_r']:+.4f} PF={h['pf']:4.2f} P={h['p_ev']:.3f} Sh={h['sharpe']:4.2f} "
            f"rho=({h['rho_h8']:+.2f},{h['rho_rb35']:+.2f}) | EU n={h['eu_n']:3d} WR={100*h['eu_wr']:5.1f}% R={h['eu_r']:+.4f} PF={h['eu_pf']:4.2f}"
        )

    (OUT / "kesif_ek3_hits.json").write_text(json.dumps({"tested": tested, "hits": hits}, indent=2))
    print("Saved kesif_ek3_hits.json")


if __name__ == "__main__":
    main()

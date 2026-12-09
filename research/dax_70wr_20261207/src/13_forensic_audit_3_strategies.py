"""7-Stage Independent Forensic Causality, Pure-Python Parity, Multi-Source Portfolio,
Concurrency, BH-FDR / Deflated Sharpe Ratio (DSR) & 28y ^GDAXI KASA Audit
for the 3 Final Dual-Broker Confirmed 6/6 DAX Strategies:
  - DX-01: DX_H8_BBZ_PREVH     (EK1_H8_BBZ12_PREVH)
  - DX-02: DX_RB35_CCI_2S      (EK2_RB35_CCI_2S)
  - DX-03: DX_H6X_TSOUP_PREVH  (EK3_H6X_TSOUP10_PREVH)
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

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()
t9_mod = SourceFileLoader("t9_mod", str(Path(__file__).resolve().parent / "09_ek2_oneshot_blind_test.py")).load_module()
m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
ek3_mod = SourceFileLoader("ek3_mod", str(Path(__file__).resolve().parent / "11_kesif_ek3_broker_invariant.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def run_final_3(m1: eng.M1Data, sid: str, d1_override: pd.DataFrame | None = None, spread_mult: float = 1.0, swap_mult: float = 1.0):
    """Canonical unified runner for DX-01, DX-02, DX-03 (zero external daily CSV dependency!)."""
    d1 = d1_override if d1_override is not None else ek3_mod.add_ek3_extra(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    if sid == "DX_H8_BBZ_PREVH":
        raw = eng.resample_causal(m1, 28800)
        df = eng.attach_d1_context(ek3_mod.add_ek3_extra(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        mask = bull & (df["bb_z"].to_numpy(float) < -1.2) & (df["ibs"].to_numpy(float) > 0.45)
        sl_m, mh, ek = 1.8, 168.0, "DYN_PREVH"
    elif sid == "DX_RB35_CCI_2S":
        raw = eng.build_event_bars_causal(m1, d1, "range", 0.35)
        df = eng.attach_d1_context(ek3_mod.add_ek3_extra(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        cci = df["cci20"].to_numpy(float)
        mask = bull & (pd.Series(cci).shift(1).to_numpy() < -100.0) & (cci > -100.0)
        sl_m, mh, ek = 1.4, 96.0, "TWOSTAGE"
    elif sid == "DX_H6X_TSOUP_PREVH":
        raw = eng.resample_causal(m1, 21600, day_offset_sec=2 * 3600)
        df = eng.attach_d1_context(ek3_mod.add_ek3_extra(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        ll10 = df["l"].shift(1).rolling(10).min().to_numpy(float)
        mask = bull & (df["l"].to_numpy(float) < ll10) & (df["c"].to_numpy(float) > ll10) & (df["ibs"].to_numpy(float) > 0.45)
        sl_m, mh, ek = 1.8, 168.0, "DYN_PREVH"
    else:
        raise ValueError(sid)

    sd_full = df["d1_atr14"].to_numpy(float) * sl_m
    min_sd = 0.0005 * df["c"].to_numpy(float)
    idx = np.flatnonzero(mask & np.isfinite(sd_full) & (sd_full > min_sd))
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sd_full[idx]
    op = df["c"].to_numpy(float)[idx]
    da = np.ones(len(idx), np.int8)

    if ek == "TWOSTAGE":
        tr = t9_mod.run_2s_full(m1, tc, da, sd, op, mh, spread_mult, swap_mult, 0, 300)
        de = None
    else:
        hp = pd.Series(df["h"]).shift(1).to_numpy(float)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > hp)
        de = de_all[idx]
        tr = eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(idx)), de, np.full(len(idx), int(mh * 3600), np.int64), spread_mult, swap_mult, True, False, op, 300)

    meta = {"idx": idx, "tc": tc, "sd": sd, "de": de, "mh": mh, "ek": ek, "df": df}
    return tr, meta


def py_count_rollovers(t_entry: int, t_exit: int) -> int:
    if t_exit <= t_entry:
        return 0
    d0 = (t_entry + 7200) // 86400
    d1 = (t_exit + 7200) // 86400
    return max(0, int(d1 - d0))


def pure_python_sim(m1: eng.M1Data, meta: dict, no_pos_tp_gap: bool = False, same_bar_lock_pess: bool = False) -> tuple[pd.DataFrame, dict]:
    """100% independent Pure-Python 1m simulator (zero C99 code!)."""
    t, o, h, l, c, spr = m1.t, m1.o, m1.h, m1.l, m1.c, m1.spr_pts
    n_bars = len(t)
    tc = meta["tc"]
    sd_arr = meta["sd"]
    ek = meta["ek"]
    mh_sec = int(meta["mh"] * 3600)
    de_arr = meta["de"]

    rows = []
    last_ex = -1
    stats_extra = {"e97_violations": 0, "one_pos_violations": 0, "sl_first_ties": 0, "tp_pos_gaps": 0, "sl_neg_gaps": 0, "same_bar_trig1_lock1": 0}

    for k in range(len(tc)):
        ei = int(np.searchsorted(t, tc[k], side="left"))
        if ei >= n_bars - 1:
            continue
        gap = int(t[ei] - tc[k])
        if gap < 0 or gap > 300:
            continue
        if ei <= last_ex:
            continue
        sd = float(sd_arr[k])
        if sd <= 1e-6:
            continue

        raw_en = float(o[ei])
        en_px = raw_en + float(spr[ei]) * 0.5
        t0 = int(t[ei])
        t_end = t0 + mh_sec

        if ek == "DYN_PREVH":
            dyn_i = -1
            if de_arr[k] > 0:
                di = int(np.searchsorted(t, de_arr[k], side="left"))
                if di < n_bars:
                    dyn_i = di
            cur_sl = en_px - sd
            ex_idx = ei
            raw_ex = float(c[ei])
            how = 4
            for j in range(ei, n_bars):
                if dyn_i >= ei and j == dyn_i:
                    raw_ex = float(o[j])
                    ex_idx = j
                    how = 6
                    break
                if l[j] <= cur_sl:
                    if j > ei and o[j] < cur_sl:
                        raw_ex = float(o[j])
                        stats_extra["sl_neg_gaps"] += 1
                    else:
                        raw_ex = cur_sl
                    ex_idx = j
                    how = 2
                    break
                if t[j] + 60 >= t_end or j == n_bars - 1:
                    raw_ex = float(c[j])
                    ex_idx = j
                    how = 4
                    break
            ex_px = raw_ex - float(spr[ex_idx]) * 0.5
            nights = py_count_rollovers(t0, int(t[ex_idx]) + 60)
            swap_px = raw_en * (eng.SWAP_LONG_BP * nights) / 10000.0
            pnl = (ex_px - en_px) - swap_px
        else:
            # TWOSTAGE
            cur_sl = en_px - sd
            tp_px = en_px + sd * 1.10
            trig1_px = en_px + sd * 0.38
            lock1_px = en_px + sd * 0.12
            trig2_px = en_px + sd * 0.70
            lock2_px = en_px + sd * 0.45
            stage = 0
            realized_pnl = 0.0
            rem_frac = 1.0
            ex_idx = ei
            raw_ex = float(c[ei])
            how = 4
            for j in range(ei, n_bars):
                if l[j] <= cur_sl:
                    if h[j] >= tp_px:
                        stats_extra["sl_first_ties"] += 1
                    if j > ei and o[j] < cur_sl:
                        raw_ex = float(o[j])
                        stats_extra["sl_neg_gaps"] += 1
                    else:
                        raw_ex = cur_sl
                    ex_idx = j
                    how = 2 if stage == 0 else (3 if stage == 1 else 7)
                    break
                if h[j] >= tp_px:
                    if j > ei and o[j] > tp_px:
                        stats_extra["tp_pos_gaps"] += 1
                        raw_ex = tp_px if no_pos_tp_gap else float(o[j])
                    else:
                        raw_ex = tp_px
                    ex_idx = j
                    how = 1
                    break
                if stage < 1 and h[j] >= trig1_px:
                    p_ex = trig1_px - float(spr[j]) * 0.5
                    p_nights = py_count_rollovers(t0, int(t[j]) + 60)
                    p_swap = raw_en * (eng.SWAP_LONG_BP * p_nights) / 10000.0
                    realized_pnl += 0.50 * ((p_ex - en_px) - p_swap)
                    rem_frac = 0.50
                    if lock1_px > cur_sl:
                        cur_sl = lock1_px
                    stage = 1
                    if l[j] <= lock1_px:
                        stats_extra["same_bar_trig1_lock1"] += 1
                        if same_bar_lock_pess:
                            raw_ex = lock1_px
                            ex_idx = j
                            how = 3
                            break
                if stage < 2 and h[j] >= trig2_px:
                    if lock2_px > cur_sl:
                        cur_sl = lock2_px
                    stage = 2
                if t[j] + 60 >= t_end or j == n_bars - 1:
                    raw_ex = float(c[j])
                    ex_idx = j
                    how = 4
                    break
            ex_px = raw_ex - float(spr[ex_idx]) * 0.5
            nights = py_count_rollovers(t0, int(t[ex_idx]) + 60)
            swap_px = raw_en * (eng.SWAP_LONG_BP * nights) / 10000.0
            pnl = realized_pnl + rem_frac * ((ex_px - en_px) - swap_px)

        if rows and t0 < rows[-1]["exit_t"] - 60:
            stats_extra["one_pos_violations"] += 1
        if gap > 300 or gap < 0:
            stats_extra["e97_violations"] += 1
        rows.append({"sig_i": k, "entry_t": t0, "exit_t": int(t[ex_idx]) + 60, "R": pnl / sd, "bp": pnl / raw_en * 1e4, "how": how})
        last_ex = ex_idx
    return pd.DataFrame(rows), stats_extra


def deflated_sharpe_ratio(r_daily: np.ndarray, n_trials: int) -> dict:
    """López de Prado & Bailey (2014) Deflated Sharpe Ratio on daily return series."""
    T = len(r_daily)
    mu = float(np.mean(r_daily))
    sd = float(np.std(r_daily, ddof=1))
    if sd < 1e-12 or T < 30:
        return {"sr_ann": 0.0, "sr_daily": 0.0, "sr0_daily": 0.0, "dsr": 0.0}
    sr = mu / sd
    skew = float(stats.skew(r_daily))
    kurt = float(stats.kurtosis(r_daily, fisher=False))  # non-excess kurtosis
    # Expected maximum daily SR under null across n_trials independent normal trials
    euler_gamma = 0.5772156649
    # Variance of daily SR under null ~ 1/(T-1)
    sr_std_null = 1.0 / math.sqrt(T - 1)
    z1 = stats.norm.ppf(1.0 - 1.0 / max(n_trials, 2))
    z2 = stats.norm.ppf(1.0 - 1.0 / (max(n_trials, 2) * math.e))
    sr0 = sr_std_null * ((1.0 - euler_gamma) * z1 + euler_gamma * z2)
    denom = math.sqrt(max(1e-12, (1.0 - skew * sr + ((kurt - 1.0) / 4.0) * (sr ** 2)) / (T - 1)))
    z_dsr = (sr - sr0) / denom
    dsr = float(stats.norm.cdf(z_dsr))
    return {
        "sr_ann": round(sr * math.sqrt(252), 3),
        "sr0_ann": round(sr0 * math.sqrt(252), 3),
        "skew": round(skew, 3),
        "kurt": round(kurt, 2),
        "z_dsr": round(z_dsr, 3),
        "dsr": round(dsr, 5),
    }


def run_28y_gdaxi_kasa_all3() -> dict:
    """28-year untouched ^GDAXI daily KASA (1990-01-01 -> 2017-12-31) for all 3 core mechanisms."""
    df = pd.read_csv(eng.ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv")
    tc = df.columns[0]
    df["date"] = pd.to_datetime(df[tc], utc=True, errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    for src, dst in [("Open", "o"), ("High", "h"), ("Low", "l"), ("Close", "c"), ("Volume", "v")]:
        df[dst] = pd.to_numeric(df[src], errors="coerce")
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    df["t"] = (df["date"].astype("int64") // 10**9).to_numpy(np.int64)
    df["t_close"] = df["t"] + 16 * 3600
    df = ek3_mod.add_ek3_extra(df)

    o, h, l, c = (df[col].to_numpy(float) for col in ("o", "h", "l", "c"))
    atr = df["atr14"].to_numpy(float)
    bull = c > df["ema200"].to_numpy(float)
    cci = df["cci20"].to_numpy(float)
    cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    ll10 = df["ll10_prev"].to_numpy(float)
    t_1990 = int(dt.datetime(1990, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2018 = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    yrs = df["date"].dt.year.to_numpy()

    def sim_d1(sig_mask, mode, sl_m):
        rows = []
        free_i = 0
        n = len(df)
        for i in range(210, n - 2):
            if not sig_mask[i] or i < free_i:
                continue
            if not (t_1990 <= df["t"].iloc[i] < t_2018):
                continue
            ei = i + 1
            en_px = o[ei] * (1.0 + 0.0001)
            sd = atr[i] * sl_m
            if not np.isfinite(sd) or sd <= 0:
                continue
            cur_sl = en_px - sd
            ex_i = ei
            ex_px = c[ei]
            if mode == "PREVH":
                for j in range(ei, min(ei + 10, n - 1)):
                    if l[j] <= cur_sl:
                        ex_i = j; ex_px = min(o[j], cur_sl) * (1.0 - 0.0001); break
                    if c[j] > h[j - 1] or j == min(ei + 10, n - 1) - 1:
                        ex_i = j + 1; ex_px = o[ex_i] * (1.0 - 0.0001); break
                nights = max(1, ex_i - ei)
                pnl = (ex_px - en_px) - en_px * (0.00015 * nights)
            else:
                # TWOSTAGE daily proxy
                tp_px = en_px + 1.10 * sd
                t1 = en_px + 0.38 * sd
                l1 = en_px + 0.12 * sd
                t2 = en_px + 0.70 * sd
                l2 = en_px + 0.45 * sd
                st = 0; rpnl = 0.0; rem = 1.0
                for j in range(ei, min(ei + 8, n - 1)):
                    if l[j] <= cur_sl:
                        ex_i = j; ex_px = min(o[j], cur_sl) * (1.0 - 0.0001); break
                    if h[j] >= tp_px:
                        ex_i = j; ex_px = tp_px * (1.0 - 0.0001); break
                    if st < 1 and h[j] >= t1:
                        rpnl += 0.50 * ((t1 * (1.0 - 0.0001) - en_px) - en_px * 0.00015 * max(1, j - ei))
                        rem = 0.50; cur_sl = max(cur_sl, l1); st = 1
                    if st < 2 and h[j] >= t2:
                        cur_sl = max(cur_sl, l2); st = 2
                    if j == min(ei + 8, n - 1) - 1:
                        ex_i = j + 1; ex_px = o[ex_i] * (1.0 - 0.0001); break
                nights = max(1, ex_i - ei)
                pnl = rpnl + rem * ((ex_px - en_px) - en_px * 0.00015 * nights)
            rows.append({"yr": int(yrs[ei]), "R": float(pnl / sd), "bp": float(pnl / en_px * 1e4)})
            free_i = ex_i + 1
        tdf = pd.DataFrame(rows)
        r = tdf["R"].to_numpy()
        wins = r[r > 0].sum(); losses = abs(r[r < 0].sum())
        pf = float(wins / losses) if losses > 1e-9 else 99.0
        dec = {}
        for d0, d1y in [(1990, 1999), (2000, 2009), (2010, 2017)]:
            sub = tdf[(tdf["yr"] >= d0) & (tdf["yr"] <= d1y)]["R"]
            dec[f"{d0}_{d1y}"] = {"n": int(len(sub)), "wr": round(float((sub > 0).mean()), 4) if len(sub) else 0.0, "avg_r": round(float(sub.mean()), 4) if len(sub) else 0.0}
        return {"n": int(len(r)), "wr": round(float((r > 0).mean()), 4), "avg_r": round(float(r.mean()), 4), "sum_r": round(float(r.sum()), 2), "avg_bp": round(float(tdf["bp"].mean()), 1), "pf": round(pf, 3), "decades": dec}

    return {
        "DX01_D1_BBZ12_PREVH": sim_d1(bull & (df["bb_z"].to_numpy(float) < -1.2) & (df["ibs"].to_numpy(float) > 0.45), "PREVH", 1.8),
        "DX02_D1_CCI100_2S": sim_d1(bull & (cci_p1 < -100.0) & (cci > -100.0), "TWOSTAGE", 1.4),
        "DX03_D1_TSOUP10_PREVH": sim_d1(bull & (l < ll10) & (c > ll10) & (df["ibs"].to_numpy(float) > 0.45), "PREVH", 1.8),
    }


def eval_portfolio(tr_map: dict[str, pd.DataFrame], t0: int, t1: int, start_date: str, end_date: str) -> dict:
    comb = pd.concat([tr.assign(strat=s) for s, tr in tr_map.items()], ignore_index=True).sort_values("entry_t")
    st = eng.eval_trades(comb, t0, t1, n_boot=2000)
    bdays = pd.date_range(start_date, end_date, freq="B", tz="UTC")
    day_s = sum(eng.daily_pnl_series(tr, t0, t1).reindex(bdays, fill_value=0.0) for tr in tr_map.values())
    eq = day_s.cumsum()
    dd = float((eq.cummax() - eq).max())
    sh = float(day_s.mean() / day_s.std(ddof=1) * np.sqrt(252)) if day_s.std(ddof=1) > 1e-9 else 0.0
    calmar = float((eq.iloc[-1] / max(len(bdays) / 252.0, 0.25)) / dd) if dd > 1e-9 else 0.0

    # Monthly breakdown
    sub = comb[(comb["entry_t"] >= t0) & (comb["entry_t"] < t1)].copy()
    sub["ym"] = pd.to_datetime(sub["entry_t"], unit="s", utc=True).dt.strftime("%Y-%m")
    m_sum = sub.groupby("ym")["R"].sum()
    pos_m = int((m_sum > 0).sum())
    tot_m = int(len(m_sum))
    # Yearly sum_R and WR
    sub["yr"] = pd.to_datetime(sub["entry_t"], unit="s", utc=True).dt.year
    yr_detail = {}
    for y, g in sub.groupby("yr"):
        yr_detail[int(y)] = {"n": int(len(g)), "wr": round(float((g["R"] > 0).mean()), 4), "sum_r": round(float(g["R"].sum()), 2), "avg_r": round(float(g["R"].mean()), 4)}

    # Minute-by-minute concurrency distribution (0, 1, 2, 3 open simultaneously)
    events = []
    for en, ex in zip(sub["entry_t"].to_numpy(), sub["exit_t"].to_numpy()):
        events.append((int(en), +1))
        events.append((int(ex), -1))
    events.sort(key=lambda x: (x[0], x[1]))
    cur = 0
    max_conc = 0
    conc_sec = {1: 0, 2: 0, 3: 0}
    prev_t = None
    for ts, d in events:
        if prev_t is not None and cur > 0:
            conc_sec[min(cur, 3)] += max(0, ts - prev_t)
        cur += d
        if cur > max_conc:
            max_conc = cur
        prev_t = ts
    tot_open = max(1, sum(conc_sec.values()))
    conc_pct = {k: round(100.0 * v / tot_open, 1) for k, v in conc_sec.items()}

    return {
        "n": st["n"], "per_yr": st["per_yr"], "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"],
        "avg_bp": st["avg_bp"], "pf": st["pf"], "p_ev": st["p_ev"], "h1_r": st["h1_r"], "h2_r": st["h2_r"],
        "ex5_r": st["ex5_r"], "port_sharpe": round(sh, 2), "port_maxdd_r": round(dd, 2), "port_calmar": round(calmar, 2),
        "pos_months": f"{pos_m}/{tot_m} ({round(100.0*pos_m/max(tot_m,1),1)}%)",
        "max_concurrent": max_conc, "concurrent_open_time_pct": conc_pct,
        "yearly": yr_detail,
    }


def main() -> None:
    sids = ["DX_H8_BBZ_PREVH", "DX_RB35_CCI_2S", "DX_H6X_TSOUP_PREVH"]
    audit: dict = {"stage1_repro": {}, "stage2_prefix_cut": {}, "stage3_pure_py": {}, "stage4_invariants": {},
                   "stage5_portfolio": {}, "stage6_multiple_testing": {}, "stage7_kasa_28y": {}}

    print("=== STAGE 1: BIT-FOR-BIT RAW REPRODUCTION (Dukascopy 2018-2026) ===")
    m1_dk = eng.load_dax_duka_m1(2018)
    d1_dk = ek3_mod.add_ek3_extra(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    tr_dk = {}
    meta_dk = {}
    for sid in sids:
        tr, meta = run_final_3(m1_dk, sid, d1_override=d1_dk)
        tr_dk[sid] = tr
        meta_dk[sid] = meta
        st_k = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=2000)
        st_t = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        st_9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
        audit["stage1_repro"][sid] = {"kesif": st_k, "test": st_t, "all9y": st_9}
        print(f"  {sid:20s}: TEST n={st_t['n']:3d} WR={100*st_t['wr']:5.1f}% avgR={st_t['avg_r']:+.4f} sumR={st_t['sum_r']:+5.2f} PF={st_t['pf']:.3f} P={st_t['p_ev']:.4f} | 9y n={st_9['n']} sumR={st_9['sum_r']:+.2f}")

    print("\n=== STAGE 2: 3-DATE PHYSICAL PREFIX-CUT CAUSALITY TEST (0 LOOKAHEAD) ===")
    cut_dates = ["2023-06-01", "2024-09-01", "2025-11-01"]
    all_prefix_pass = True
    for cdate in cut_dates:
        t_cut = int(dt.datetime.strptime(cdate, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())
        m = m1_dk.t < t_cut
        m1_cut = eng.M1Data(*(np.ascontiguousarray(getattr(m1_dk, f)[m]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
        d1_cut = ek3_mod.add_ek3_extra(eng.resample_causal(m1_cut, 86400, day_offset_sec=7200))
        audit["stage2_prefix_cut"][cdate] = {}
        for sid in sids:
            tr_c, meta_c = run_final_3(m1_cut, sid, d1_override=d1_cut)
            # Check raw signals strictly <= t_cut - 86400 (fully closed bar before cutoff)
            safe_t = t_cut - 86400
            sig_full = meta_dk[sid]["tc"][meta_dk[sid]["tc"] <= safe_t]
            sig_cut = meta_c["tc"][meta_c["tc"] <= safe_t]
            sig_match = bool(len(sig_full) == len(sig_cut) and np.array_equal(sig_full, sig_cut))

            # Check all completed trades with exit_t <= safe_t
            tf = tr_dk[sid][tr_dk[sid]["exit_t"] <= safe_t].reset_index(drop=True)
            tc_df = tr_c[tr_c["exit_t"] <= safe_t].reset_index(drop=True)
            n_match = len(tf) == len(tc_df)
            max_dr = float(np.max(np.abs(tf["R"].to_numpy() - tc_df["R"].to_numpy()))) if (n_match and len(tf) > 0) else 999.0
            t_match = bool(n_match and np.array_equal(tf["entry_t"].to_numpy(), tc_df["entry_t"].to_numpy()) and np.array_equal(tf["exit_t"].to_numpy(), tc_df["exit_t"].to_numpy()))
            passed = sig_match and t_match and (max_dr < 1e-12)
            all_prefix_pass &= passed
            audit["stage2_prefix_cut"][cdate][sid] = {
                "pass": passed, "sig_n_full": int(len(sig_full)), "sig_n_cut": int(len(sig_cut)), "sig_bit_equal": sig_match,
                "trades_n_full": int(len(tf)), "trades_n_cut": int(len(tc_df)), "max_abs_dR": max_dr,
            }
            print(f"  Cut {cdate} | {sid:20s}: {'PASS' if passed else 'FAIL'} | sig={len(sig_cut)}/{len(sig_full)} trades={len(tc_df)}/{len(tf)} max|dR|={max_dr:.2e}")
    assert all_prefix_pass, "PREFIX CAUSALITY FAILED!"

    print("\n=== STAGE 3 & 4: INDEPENDENT PURE-PYTHON 1M SIMULATOR + INVARIANTS + GAP/COLLISION STRESS ===")
    for sid in sids:
        tr_py, ex_st = pure_python_sim(m1_dk, meta_dk[sid], no_pos_tp_gap=False, same_bar_lock_pess=False)
        tr_c = tr_dk[sid]
        assert len(tr_py) == len(tr_c), f"Length mismatch {sid}: {len(tr_py)} vs {len(tr_c)}"
        max_dr = float(np.max(np.abs(tr_py["R"].to_numpy() - tr_c["R"].to_numpy())))
        exact_t = bool(np.array_equal(tr_py["entry_t"].to_numpy(), tr_c["entry_t"].to_numpy()) and np.array_equal(tr_py["exit_t"].to_numpy(), tr_c["exit_t"].to_numpy()) and np.array_equal(tr_py["how"].to_numpy(), tr_c["how"].to_numpy()))
        assert max_dr < 1e-12 and exact_t, f"Pure-Python mismatch {sid}: {max_dr}"

        # Zero-positive-TP-gap + same-bar-lock1 pessimistic stress
        tr_pess, _ = pure_python_sim(m1_dk, meta_dk[sid], no_pos_tp_gap=True, same_bar_lock_pess=True)
        st_base = eng.eval_trades(tr_c, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        st_pess = eng.eval_trades(tr_pess, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

        audit["stage3_pure_py"][sid] = {
            "pass": True, "n_trades_9y": int(len(tr_py)), "max_abs_dR_py_vs_c": max_dr, "exact_timestamps_and_how": exact_t,
            "test_base_sum_r": st_base["sum_r"], "test_no_pos_tp_gap_and_lock_pess_sum_r": st_pess["sum_r"],
            "test_pess_diff_r": round(st_pess["sum_r"] - st_base["sum_r"], 4),
        }
        audit["stage4_invariants"][sid] = ex_st
        print(
            f"  {sid:20s}: PASS | max|R_py-R_c|={max_dr:.2e} | E97_viol={ex_st['e97_violations']} 1pos_viol={ex_st['one_pos_violations']} "
            f"sl_ties={ex_st['sl_first_ties']} tp_pos_gaps={ex_st['tp_pos_gaps']} sl_neg_gaps={ex_st['sl_neg_gaps']} "
            f"samebar_trig1_lock1={ex_st['same_bar_trig1_lock1']} | pess_diff={st_pess['sum_r'] - st_base['sum_r']:+.4f}R"
        )

    print("\n=== STAGE 5: COMBINED 3-STRATEGY PORTFOLIO ACROSS ALL SOURCES (DUKA, PEP GER40, LIVE26, EUSTX50, FRA40) ===")
    audit["stage5_portfolio"]["duka_kesif_18_21"] = eval_portfolio(tr_dk, eng.T_KESIF_START, eng.T_TEST_START, "2018-01-01", "2021-12-31")
    audit["stage5_portfolio"]["duka_test_22_26"] = eval_portfolio(tr_dk, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
    audit["stage5_portfolio"]["duka_9y_18_26"] = eval_portfolio(tr_dk, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2026-11-13")

    # Pairwise correlations in TEST & 9y
    s_t = {sid: eng.daily_pnl_series(tr_dk[sid], eng.T_TEST_START, eng.T_TEST_END) for sid in sids}
    s_9 = {sid: eng.daily_pnl_series(tr_dk[sid], eng.T_KESIF_START, eng.T_TEST_END) for sid in sids}
    audit["stage5_portfolio"]["pairwise_corr_test"] = {
        f"{a}__vs__{b}": round(eng.corr_active_days(s_t[a], s_t[b]), 3)
        for i, a in enumerate(sids) for b in sids[i + 1:]
    }
    audit["stage5_portfolio"]["pairwise_corr_9y"] = {
        f"{a}__vs__{b}": round(eng.corr_active_days(s_9[a], s_9[b]), 3)
        for i, a in enumerate(sids) for b in sids[i + 1:]
    }

    # Pepperstone GER40
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020)
    d1_pep = ek3_mod.add_ek3_extra(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    tr_pep = {sid: run_final_3(m1_pep, sid, d1_override=d1_pep)[0] for sid in sids}
    t_2021 = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    audit["stage5_portfolio"]["pep_ger40_test_22_25"] = eval_portfolio(tr_pep, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30")
    audit["stage5_portfolio"]["pep_ger40_all_21_25"] = eval_portfolio(tr_pep, t_2021, eng.T_TEST_END, "2021-01-01", "2025-12-30")

    # Live Broker 2026 H2
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26 = m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)
    tr_l26 = {sid: run_final_3(m1_l26, sid, d1_override=d1_l26)[0] for sid in sids}
    t_l26 = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())
    audit["stage5_portfolio"]["live_broker_2026_h2"] = eval_portfolio(tr_l26, t_l26, eng.T_TEST_END, "2026-07-01", "2026-12-01")

    # EUSTX50 & Clean FRA40
    for sym in ("EUSTX50", "FRA40"):
        m_eu = t12_mod.load_mt5_eu_clean(sym, 2017)
        d1_eu = ek3_mod.add_ek3_extra(eng.resample_causal(m_eu, 86400, day_offset_sec=7200))
        tr_eu = {sid: run_final_3(m_eu, sid, d1_override=d1_eu)[0] for sid in sids}
        audit["stage5_portfolio"][f"{sym}_18_25"] = eval_portfolio(tr_eu, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30")
        audit["stage5_portfolio"][f"{sym}_22_25"] = eval_portfolio(tr_eu, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30")

    for k, v in audit["stage5_portfolio"].items():
        if isinstance(v, dict) and "n" in v:
            print(
                f"  [{k:22s}] n={v['n']:3d} WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} sumR={v['sum_r']:+6.2f}R "
                f"PF={v['pf']:4.2f} P={v['p_ev']:.4f} Sh={v['port_sharpe']:4.2f} DD={v['port_maxdd_r']:4.2f}R "
                f"Calmar={v['port_calmar']:4.2f} posM={v['pos_months']} maxConc={v['max_concurrent']} open%={v['concurrent_open_time_pct']}"
            )
    print("  Pairwise corr (TEST):", audit["stage5_portfolio"]["pairwise_corr_test"], "| (9y):", audit["stage5_portfolio"]["pairwise_corr_9y"])

    print("\n=== STAGE 6: MULTIPLE TESTING REALITY CHECK (BH-FDR & LÓPEZ DE PRADO DSR) ===")
    # Honest total trial accounting:
    # M_kesif = 498 (intraday) + 1903 (multitf R1) + 4024 (EK-1) + 1090 (EK-2) + 638 (EK-3) = 8,153 (+ ~40 M5/Y1a -> 8,193)
    # M_test  = 17 (R1) + 16 (EK-1) + 9 (EK-2 new) + 5 (EK-3) = 47 blind TEST evaluations
    M_test = 47
    M_kesif = 8193
    bdays_t = pd.date_range("2022-01-01", "2026-11-13", freq="B", tz="UTC")
    raw_p = {}
    for sid in sids:
        r_tr = tr_dk[sid][tr_dk[sid]["entry_t"] >= eng.T_TEST_START]["R"].to_numpy(float)
        t_stat = float(np.mean(r_tr) / (np.std(r_tr, ddof=1) / math.sqrt(len(r_tr))))
        p_one = float(1.0 - stats.t.cdf(t_stat, df=len(r_tr) - 1))
        raw_p[sid] = p_one
        r_d = eng.daily_pnl_series(tr_dk[sid], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0).to_numpy()
        audit["stage6_multiple_testing"][sid] = {
            "t_stat_test": round(t_stat, 3), "p_one_sided": round(p_one, 5),
            "dsr_Mtest47": deflated_sharpe_ratio(r_d, M_test),
            "dsr_Mkesif8193": deflated_sharpe_ratio(r_d, M_kesif),
        }
    # Combined 3-strategy portfolio
    comb_t = pd.concat([tr_dk[s][tr_dk[s]["entry_t"] >= eng.T_TEST_START] for s in sids], ignore_index=True)
    r_p_tr = comb_t["R"].to_numpy(float)
    t_p = float(np.mean(r_p_tr) / (np.std(r_p_tr, ddof=1) / math.sqrt(len(r_p_tr))))
    p_p = float(1.0 - stats.t.cdf(t_p, df=len(r_p_tr) - 1))
    r_p_d = sum(eng.daily_pnl_series(tr_dk[s], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0) for s in sids).to_numpy()
    # BH-FDR conservative q at M_test=47 (assuming our 3 have ranks 1..3 among 47)
    ordered = sorted(sids, key=lambda s: raw_p[s])
    for rk, sid in enumerate(ordered, 1):
        audit["stage6_multiple_testing"][sid]["bh_q_Mtest47"] = round(min(1.0, raw_p[sid] * M_test / rk), 4)
        audit["stage6_multiple_testing"][sid]["bh_q_Mkesif8193"] = round(min(1.0, raw_p[sid] * M_kesif / rk), 4)
    audit["stage6_multiple_testing"]["PORTFOLIO_3_COMBINED"] = {
        "t_stat_test": round(t_p, 3), "p_one_sided": round(p_p, 5),
        "M_test": M_test, "M_kesif": M_kesif,
        "dsr_Mtest47": deflated_sharpe_ratio(r_p_d, M_test),
        "dsr_Mkesif8193": deflated_sharpe_ratio(r_p_d, M_kesif),
    }
    for k, v in audit["stage6_multiple_testing"].items():
        print(f"  {k:22s}: t={v['t_stat_test']:5.2f} p={v['p_one_sided']:.5f} DSR(M=47)={100*v['dsr_Mtest47']['dsr']:5.2f}% DSR(M=8193)={100*v['dsr_Mkesif8193']['dsr']:5.2f}% bh_q47={v.get('bh_q_Mtest47','-')}")

    print("\n=== STAGE 7: 28-YEAR UNTOUCHED ^GDAXI DAILY KASA (1990-2017) ===")
    kasa = run_28y_gdaxi_kasa_all3()
    audit["stage7_kasa_28y"] = kasa
    for k, v in kasa.items():
        print(f"  {k:22s}: n={v['n']:3d} WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} sumR={v['sum_r']:+5.1f} PF={v['pf']:.2f} dec={v['decades']}")

    (OUT / "forensic_audit_3_strategies.json").write_text(json.dumps(audit, indent=2))
    print("\nSaved forensic_audit_3_strategies.json")


if __name__ == "__main__":
    main()

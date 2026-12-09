"""7-Stage Grand Independent Forensic, 9/9 Plateau, Multi-Source, Concurrency/Capital-Cap,
Cumulative Multiple-Testing (BH-FDR & DSR) & 28-Year ^GDAXI KASA Audit for ALL 8 DAX Strategies:
  Core 6/6 Champions (DX-01 .. DX-06):
    - DX-01: DX_H8_BBZ_PREVH       (H8 BB_Z<-1.2 & IBS>0.45, DYN_PREVH, SL 1.8x)
    - DX-02: DX_RB35_CCI_2S        (RB35 CCI20<-100 cross-up, TWOSTAGE, SL 1.4x)
    - DX-03: DX_H6X_TSOUP_PREVH    (H6X 10-bar Turtle Soup, DYN_PREVH, SL 1.8x)
    - DX-04: DX_RB50_PWL_HH7       (RB50 Previous Week Low sweep, DYN_HH7, SL 2.0x)
    - DX-05: DX_H6X_STOCH_H2       (H6X Slow Stoch(14,3,3)<25 K>D, DYN_HIGH2, SL 1.8x)
    - DX-06: DX_H6X_BBRE_RSI70     (H6X BB_Z -1.8 cross-up re-entry, DYN_RSI70, SL 1.8x)
  Class-B 5/6 Sniper Gems (DX-S1 .. DX-S2 — volume-only 9y n=89 < 120, kept strictly separate):
    - DX-S1: DX_RB75_TSOUP20_EMA5  (RB75 20-bar Turtle Soup, DYN_EMA5, SL 1.8x)
    - DX-S2: DX_RB65_ULT35_PREVH   (RB65 Ultimate Osc(7,14,28)<35 cross-up, DYN_PREVH, SL 1.8x)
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
import features_ek5 as fe5

ek2_mod = SourceFileLoader("ek2_mod", str(Path(__file__).resolve().parent / "08_kesif_ek2_new_paradigms.py")).load_module()
t9_mod = SourceFileLoader("t9_mod", str(Path(__file__).resolve().parent / "09_ek2_oneshot_blind_test.py")).load_module()
m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)

CORE6 = [
    "DX_H8_BBZ_PREVH",
    "DX_RB35_CCI_2S",
    "DX_H6X_TSOUP_PREVH",
    "DX_RB50_PWL_HH7",
    "DX_H6X_STOCH_H2",
    "DX_H6X_BBRE_RSI70",
]
SNIPERS2 = [
    "DX_RB75_TSOUP20_EMA5",
    "DX_RB65_ULT35_PREVH",
]
ALL8 = CORE6 + SNIPERS2


def run_dx(
    m1: eng.M1Data,
    sid: str,
    d1_override: pd.DataFrame | None = None,
    param_override: dict | None = None,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    optimistic: bool = False,
) -> tuple[pd.DataFrame, dict]:
    """Unified, 100% causal, zero-external-CSV runner for all 8 DX strategies."""
    p = param_override or {}
    d1 = d1_override if d1_override is not None else fe5.add_ek5_features(eng.resample_causal(m1, 86400, day_offset_sec=7200))

    if sid == "DX_H8_BBZ_PREVH":
        bb_th = float(p.get("bb_th", -1.2))
        ibs_th = float(p.get("ibs_th", 0.45))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        raw = eng.resample_causal(m1, 28800, day_offset_sec=0)
        df = eng.attach_d1_context(fe5.add_ek5_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        mask = bull & (df["bb_z"].to_numpy(float) < bb_th) & (df["ibs"].to_numpy(float) > ibs_th)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > pd.Series(df["h"]).shift(1).to_numpy(float))
        ek = "DYN"

    elif sid == "DX_RB35_CCI_2S":
        rb_m = float(p.get("rb_m", 0.35))
        cci_th = float(p.get("cci_th", -100.0))
        sl_m = float(p.get("sl_m", 1.4))
        mh = 96.0
        raw = eng.build_event_bars_causal(m1, d1, "range", rb_m)
        df = eng.attach_d1_context(fe5.add_ek5_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        cci = df["cci20"].to_numpy(float)
        mask = bull & (pd.Series(cci).shift(1).to_numpy(float) < cci_th) & (cci > cci_th)
        de_all = None
        ek = "TWOSTAGE"

    elif sid == "DX_H6X_TSOUP_PREVH":
        lb = int(p.get("lb", 10))
        ibs_th = float(p.get("ibs_th", 0.45))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        raw = eng.resample_causal(m1, 21600, day_offset_sec=7200)
        df = eng.attach_d1_context(fe5.add_ek5_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        ll_n = df["l"].shift(1).rolling(lb).min().to_numpy(float)
        mask = bull & (df["l"].to_numpy(float) < ll_n) & (df["c"].to_numpy(float) > ll_n) & (df["ibs"].to_numpy(float) > ibs_th)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > pd.Series(df["h"]).shift(1).to_numpy(float))
        ek = "DYN"

    elif sid == "DX_RB50_PWL_HH7":
        rb_m = float(p.get("rb_m", 0.50))
        ibs_th = float(p.get("ibs_th", 0.45))
        hh_n = int(p.get("hh_n", 7))
        sl_m = float(p.get("sl_m", 2.0))
        mh = 168.0
        raw = eng.build_event_bars_causal(m1, d1, "range", rb_m)
        df = eng.attach_d1_context(fe5.add_ek5_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        pwl = df["pwl"].to_numpy(float)
        mask = bull & (df["l"].to_numpy(float) < pwl) & (df["c"].to_numpy(float) > pwl) & (df["ibs"].to_numpy(float) > ibs_th)
        hh_cn = df["c"].rolling(hh_n).max().shift(1).to_numpy(float)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) >= hh_cn)
        ek = "DYN"

    elif sid == "DX_H6X_STOCH_H2":
        sk_th = float(p.get("sk_th", 25.0))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        raw = eng.resample_causal(m1, 21600, day_offset_sec=7200)
        df = eng.attach_d1_context(fe5.add_ek5_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        stk = df["stoch_k"].to_numpy(float)
        std = df["stoch_d"].to_numpy(float)
        mask = bull & (stk < sk_th) & (stk > std)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["h2_prev"].to_numpy(float))
        ek = "DYN"

    elif sid == "DX_H6X_BBRE_RSI70":
        bb_th = float(p.get("bb_th", -1.8))
        rsi_ex = float(p.get("rsi_ex", 70.0))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 144.0
        raw = eng.resample_causal(m1, 21600, day_offset_sec=7200)
        df = eng.attach_d1_context(fe5.add_ek5_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        bbz = df["bb_z"].to_numpy(float)
        mask = bull & (pd.Series(bbz).shift(1).to_numpy(float) < bb_th) & (bbz > bb_th)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["rsi2"].to_numpy(float) > rsi_ex)
        ek = "DYN"

    elif sid == "DX_RB75_TSOUP20_EMA5":
        rb_m = float(p.get("rb_m", 0.75))
        lb = int(p.get("lb", 20))
        ibs_th = float(p.get("ibs_th", 0.45))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 144.0
        raw = eng.build_event_bars_causal(m1, d1, "range", rb_m)
        df = eng.attach_d1_context(fe5.add_ek5_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        ll_n = df["l"].shift(1).rolling(lb).min().to_numpy(float)
        mask = bull & (df["l"].to_numpy(float) < ll_n) & (df["c"].to_numpy(float) > ll_n) & (df["ibs"].to_numpy(float) > ibs_th)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["ema5"].to_numpy(float))
        ek = "DYN"

    elif sid == "DX_RB65_ULT35_PREVH":
        rb_m = float(p.get("rb_m", 0.65))
        uo_th = float(p.get("uo_th", 35.0))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        raw = eng.build_event_bars_causal(m1, d1, "range", rb_m)
        df = eng.attach_d1_context(fe5.add_ek5_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        uo = df["ultosc"].to_numpy(float)
        mask = bull & (pd.Series(uo).shift(1).to_numpy(float) < uo_th) & (uo > uo_th)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > pd.Series(df["h"]).shift(1).to_numpy(float))
        ek = "DYN"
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
        tr = t9_mod.run_2s_full(m1, tc, da, sd, op, mh, spread_mult, swap_mult, int(optimistic), 300)
        de = None
    else:
        de = de_all[idx]
        tr = eng.run_dynamic_sim(
            m1, tc, da, sd, np.zeros(len(idx)), de,
            np.full(len(idx), int(mh * 3600), np.int64),
            spread_mult, swap_mult, True, optimistic, op, 300,
        )

    meta = {"idx": idx, "tc": tc, "sd": sd, "de": de, "mh": mh, "ek": "DYN_PREVH" if ek == "DYN" else "TWOSTAGE", "df": df, "bull": bull, "sd_full": sd_full, "min_sd": min_sd, "de_all": de_all}
    return tr, meta


def eval_portfolio_ext(tr_map: dict[str, pd.DataFrame], t0: int, t1: int, start_date: str, end_date: str, cap: int | None = None) -> dict:
    comb = pd.concat([tr.assign(strat=s) for s, tr in tr_map.items()], ignore_index=True)
    comb = comb[(comb["entry_t"] >= t0) & (comb["entry_t"] < t1)].sort_values(["entry_t", "strat"]).reset_index(drop=True)

    skipped_by_cap = 0
    if cap is not None:
        kept_rows = []
        active_exits: list[int] = []
        for row in comb.itertuples(index=False):
            et = int(row.entry_t)
            active_exits = [x for x in active_exits if x > et]
            if len(active_exits) < cap:
                kept_rows.append(row)
                active_exits.append(int(row.exit_t))
            else:
                skipped_by_cap += 1
        comb = pd.DataFrame(kept_rows, columns=comb.columns) if kept_rows else comb.iloc[:0]

    st = eng.eval_trades(comb, t0, t1, n_boot=2000)
    bdays = pd.date_range(start_date, end_date, freq="B", tz="UTC")
    if len(comb):
        day_s = eng.daily_pnl_series(comb, t0, t1).reindex(bdays, fill_value=0.0)
    else:
        day_s = pd.Series(0.0, index=bdays)
    eq = day_s.cumsum()
    dd = float((eq.cummax() - eq).max())
    sh = float(day_s.mean() / day_s.std(ddof=1) * np.sqrt(252)) if day_s.std(ddof=1) > 1e-9 else 0.0
    calmar = float((eq.iloc[-1] / max(len(bdays) / 252.0, 0.25)) / dd) if dd > 1e-9 else 0.0

    # Monthly & yearly
    if len(comb):
        sub = comb.copy()
        sub["ym"] = pd.to_datetime(sub["entry_t"], unit="s", utc=True).dt.strftime("%Y-%m")
        m_sum = sub.groupby("ym")["R"].sum()
        pos_m = int((m_sum > 0).sum())
        tot_m = int(len(m_sum))
        sub["yr"] = pd.to_datetime(sub["entry_t"], unit="s", utc=True).dt.year
        yr_detail = {}
        for y, g in sub.groupby("yr"):
            yr_detail[int(y)] = {"n": int(len(g)), "wr": round(float((g["R"] > 0).mean()), 4), "sum_r": round(float(g["R"].sum()), 2), "avg_r": round(float(g["R"].mean()), 4)}
    else:
        pos_m = tot_m = 0
        yr_detail = {}

    # Concurrency distribution
    events = []
    for en, ex in zip(comb["entry_t"].to_numpy(), comb["exit_t"].to_numpy()):
        events.append((int(en), +1))
        events.append((int(ex), -1))
    events.sort(key=lambda x: (x[0], x[1]))
    cur = 0
    max_conc = 0
    conc_sec: dict[int, int] = {}
    prev_t = None
    for ts, d in events:
        if prev_t is not None and cur > 0:
            conc_sec[cur] = conc_sec.get(cur, 0) + max(0, ts - prev_t)
        cur += d
        if cur > max_conc:
            max_conc = cur
        prev_t = ts
    tot_open = max(1, sum(conc_sec.values()))
    conc_pct = {int(k): round(100.0 * v / tot_open, 1) for k, v in sorted(conc_sec.items())}

    return {
        "n": st["n"], "skipped_by_cap": skipped_by_cap, "per_yr": st["per_yr"],
        "wr": st["wr"], "avg_r": st["avg_r"], "sum_r": st["sum_r"], "avg_bp": st["avg_bp"],
        "pf": st["pf"], "p_ev": st["p_ev"], "h1_r": st["h1_r"], "h2_r": st["h2_r"], "ex5_r": st["ex5_r"],
        "port_sharpe": round(sh, 2), "port_maxdd_r": round(dd, 2), "port_calmar": round(calmar, 2),
        "pos_months": f"{pos_m}/{tot_m} ({round(100.0*pos_m/max(tot_m,1),1)}%)",
        "max_concurrent": max_conc, "concurrent_open_time_pct": conc_pct,
        "yearly": yr_detail,
    }


def run_28y_gdaxi_kasa_all8() -> dict:
    """28-year untouched ^GDAXI daily KASA (1990-01-01 -> 2017-12-31) for all 8 core mechanisms."""
    df = pd.read_csv(eng.ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv")
    tc = df.columns[0]
    df["date"] = pd.to_datetime(df[tc], utc=True, errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    for src, dst in [("Open", "o"), ("High", "h"), ("Low", "l"), ("Close", "c"), ("Volume", "v")]:
        df[dst] = pd.to_numeric(df[src], errors="coerce")
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    df["t"] = (df["date"].astype("int64") // 10**9).to_numpy(np.int64)
    df["t_close"] = df["t"] + 16 * 3600
    df = fe5.add_ek5_features(df)

    o, h, l, c = (df[col].to_numpy(float) for col in ("o", "h", "l", "c"))
    atr = df["atr14"].to_numpy(float)
    bull = c > df["ema200"].to_numpy(float)
    cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    ll10 = df["ll10_prev"].to_numpy(float)
    ll20 = df["ll20_prev"].to_numpy(float)
    pwl = df["pwl"].to_numpy(float)
    stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
    bbz = df["bb_z"].to_numpy(float); bbz_p1 = pd.Series(bbz).shift(1).to_numpy(float)
    uo = df["ultosc"].to_numpy(float); uo_p1 = pd.Series(uo).shift(1).to_numpy(float)
    hh_c7_p1 = pd.Series(df["hh_c7"]).shift(1).to_numpy(float)
    h2_prev = df["h2_prev"].to_numpy(float)
    rsi2 = df["rsi2"].to_numpy(float)
    ema5 = df["ema5"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)

    t_1990 = int(dt.datetime(1990, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2018 = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    yrs = df["date"].dt.year.to_numpy()

    def sim_d1(sig_mask, mode, sl_m, max_d=10):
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
            if mode == "TWOSTAGE":
                tp_px = en_px + 1.10 * sd
                t1 = en_px + 0.38 * sd; l1 = en_px + 0.12 * sd
                t2 = en_px + 0.70 * sd; l2 = en_px + 0.45 * sd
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
            else:
                for j in range(ei, min(ei + max_d, n - 1)):
                    if l[j] <= cur_sl:
                        ex_i = j; ex_px = min(o[j], cur_sl) * (1.0 - 0.0001); break
                    trig = False
                    if mode == "PREVH":
                        trig = c[j] > h[j - 1]
                    elif mode == "HH7":
                        trig = np.isfinite(hh_c7_p1[j]) and (c[j] >= hh_c7_p1[j])
                    elif mode == "HIGH2":
                        trig = np.isfinite(h2_prev[j]) and (c[j] > h2_prev[j])
                    elif mode == "RSI70":
                        trig = rsi2[j] > 70.0
                    elif mode == "EMA5":
                        trig = c[j] > ema5[j]
                    if trig or j == min(ei + max_d, n - 1) - 1:
                        ex_i = j + 1; ex_px = o[ex_i] * (1.0 - 0.0001); break
                nights = max(1, ex_i - ei)
                pnl = (ex_px - en_px) - en_px * (0.00015 * nights)
            rows.append({"yr": int(yrs[ei]), "R": float(pnl / sd), "bp": float(pnl / en_px * 1e4)})
            free_i = ex_i + 1
        tdf = pd.DataFrame(rows)
        if len(tdf) == 0:
            return {"n": 0, "wr": 0.0, "avg_r": 0.0, "sum_r": 0.0, "pf": 0.0, "decades": {}}
        r = tdf["R"].to_numpy()
        wins = r[r > 0].sum(); losses = abs(r[r < 0].sum())
        pf = float(wins / losses) if losses > 1e-9 else 99.0
        dec = {}
        for d0, d1y in [(1990, 1999), (2000, 2009), (2010, 2017)]:
            sub = tdf[(tdf["yr"] >= d0) & (tdf["yr"] <= d1y)]["R"]
            dec[f"{d0}_{d1y}"] = {"n": int(len(sub)), "wr": round(float((sub > 0).mean()), 4) if len(sub) else 0.0, "avg_r": round(float(sub.mean()), 4) if len(sub) else 0.0}
        return {"n": int(len(r)), "wr": round(float((r > 0).mean()), 4), "avg_r": round(float(r.mean()), 4), "sum_r": round(float(r.sum()), 2), "avg_bp": round(float(tdf["bp"].mean()), 1), "pf": round(pf, 3), "decades": dec}

    return {
        "DX01_D1_BBZ12_PREVH":   sim_d1(bull & (bbz < -1.2) & (ibs > 0.45), "PREVH", 1.8),
        "DX02_D1_CCI100_2S":     sim_d1(bull & (cci_p1 < -100.0) & (cci > -100.0), "TWOSTAGE", 1.4),
        "DX03_D1_TSOUP10_PREVH": sim_d1(bull & (l < ll10) & (c > ll10) & (ibs > 0.45), "PREVH", 1.8),
        "DX04_D1_PWL_HH7":       sim_d1(bull & (l < pwl) & (c > pwl) & (ibs > 0.45), "HH7", 2.0, max_d=12),
        "DX05_D1_STOCH25_HIGH2": sim_d1(bull & (stk < 25.0) & (stk > std), "HIGH2", 1.8),
        "DX06_D1_BBRE18_RSI70":  sim_d1(bull & (bbz_p1 < -1.8) & (bbz > -1.8), "RSI70", 1.8, max_d=10),
        "DXS1_D1_TSOUP20_EMA5":  sim_d1(bull & (l < ll20) & (c > ll20) & (ibs > 0.45), "EMA5", 1.8),
        "DXS2_D1_ULT35_PREVH":   sim_d1(bull & (uo_p1 < 35.0) & (uo > 35.0), "PREVH", 1.8),
    }


def main() -> None:
    audit: dict = {
        "stage1_multisource": {}, "stage2_plateau": {}, "stage3_prefix_cut": {},
        "stage4_pure_py": {}, "stage5_corr_and_cap": {}, "stage6_portfolios_and_mt": {},
        "stage7_kasa_28y": {},
    }

    print("=== STAGE 1: BIT-FOR-BIT MULTI-SOURCE REPRODUCTION (ALL 8 STRATEGIES) ===")
    m1_dk = eng.load_dax_duka_m1(2018)
    d1_dk = fe5.add_ek5_features(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020)
    d1_pep = fe5.add_ek5_features(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26_raw = m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)
    d1_l26 = fe5.add_ek5_features(d1_l26_raw[["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"]].copy())
    m1_eu = t12_mod.load_mt5_eu_clean("EUSTX50", 2017)
    d1_eu = fe5.add_ek5_features(eng.resample_causal(m1_eu, 86400, day_offset_sec=7200))
    m1_fr = t12_mod.load_mt5_eu_clean("FRA40", 2017)
    d1_fr = fe5.add_ek5_features(eng.resample_causal(m1_fr, 86400, day_offset_sec=7200))
    m1_uk = t12_mod.load_mt5_eu_clean("UK100", 2017)
    d1_uk = fe5.add_ek5_features(eng.resample_causal(m1_uk, 86400, day_offset_sec=7200))

    t_2021 = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_l26 = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())

    bot_days = set()
    bot_path = OUT / "bot_trades_dax.json"
    if bot_path.exists():
        for row in json.loads(bot_path.read_text()):
            ts = row.get("opened_at") or row.get("open_time")
            if ts:
                bot_days.add(str(ts)[:10])

    tr_dk, meta_dk, tr_pep, tr_l26, tr_eu, tr_fr = {}, {}, {}, {}, {}, {}
    for sid in ALL8:
        tr, meta = run_dx(m1_dk, sid, d1_override=d1_dk)
        tr_s, _ = run_dx(m1_dk, sid, d1_override=d1_dk, spread_mult=1.5, swap_mult=1.5)
        tr_o, _ = run_dx(m1_dk, sid, d1_override=d1_dk, optimistic=True)
        tr_dk[sid] = tr; meta_dk[sid] = meta

        sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=2000)
        st = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        s9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
        sts = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        sto = eng.eval_trades(tr_o, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

        # E169 Placebo (RegPay / TrigPay)
        df = meta["df"]; sd_full = meta["sd_full"]; min_sd = meta["min_sd"]; bull = meta["bull"]
        r_idx = np.flatnonzero(bull & np.isfinite(sd_full) & (sd_full > min_sd))
        r_idx = r_idx[::max(1, len(r_idx) // 700)]
        a_idx = np.flatnonzero(np.isfinite(sd_full) & (sd_full > min_sd))
        a_idx = a_idx[::max(1, len(a_idx) // 700)]

        def _sim_idx(ix):
            tc = df["t_close"].to_numpy(np.int64)[ix]
            sd = sd_full[ix]; op = df["c"].to_numpy(float)[ix]; da = np.ones(len(ix), np.int8)
            if meta["ek"] == "TWOSTAGE":
                return t9_mod.run_2s_full(m1_dk, tc, da, sd, op, meta["mh"], 1.0, 1.0, 0, 300)
            return eng.run_dynamic_sim(m1_dk, tc, da, sd, np.zeros(len(ix)), meta["de_all"][ix], np.full(len(ix), int(meta["mh"] * 3600), np.int64), 1.0, 1.0, True, False, op, 300)

        reg_r = eng.eval_trades(_sim_idx(r_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
        all_r = eng.eval_trades(_sim_idx(a_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]

        sub_t = tr[tr["entry_t"] >= eng.T_TEST_START]
        how_cnt = {int(k): int(v) for k, v in sub_t["how"].value_counts().to_dict().items()}
        hold_h = (sub_t["exit_t"] - sub_t["entry_t"]) / 3600.0

        tp, _ = run_dx(m1_pep, sid, d1_override=d1_pep)
        tps, _ = run_dx(m1_pep, sid, d1_override=d1_pep, spread_mult=1.5, swap_mult=1.5)
        tl, _ = run_dx(m1_l26, sid, d1_override=d1_l26)
        te, _ = run_dx(m1_eu, sid, d1_override=d1_eu)
        tf, _ = run_dx(m1_fr, sid, d1_override=d1_fr)
        tu, _ = run_dx(m1_uk, sid, d1_override=d1_uk)
        tr_pep[sid] = tp; tr_l26[sid] = tl; tr_eu[sid] = te; tr_fr[sid] = tf

        pep22 = eng.eval_trades(tp, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        pep21 = eng.eval_trades(tp, t_2021, eng.T_TEST_END, n_boot=2000)
        pepstr = eng.eval_trades(tps, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)["avg_r"]
        l26_st = eng.eval_trades(tl, t_l26, eng.T_TEST_END, n_boot=1000)
        sub26 = tl[tl["entry_t"] >= t_l26]
        sdays = set(pd.to_datetime(sub26["entry_t"], unit="s", utc=True).dt.strftime("%Y-%m-%d")) if len(sub26) else set()

        eu18 = eng.eval_trades(te, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)
        eu22 = eng.eval_trades(te, eng.T_TEST_START, eng.T_TEST_END, n_boot=1000)
        fr18 = eng.eval_trades(tf, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)
        fr22 = eng.eval_trades(tf, eng.T_TEST_START, eng.T_TEST_END, n_boot=1000)
        uk18 = eng.eval_trades(tu, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)

        audit["stage1_multisource"][sid] = {
            "duka_kesif": sk, "duka_test": st, "duka_9y": s9,
            "duka_test_stress_r": sts["avg_r"], "duka_test_opt_r": sto["avg_r"], "exec_diff_r": round(abs(sto["avg_r"] - st["avg_r"]), 4),
            "reg_pay": round(reg_r - all_r, 4), "trig_pay": round(st["avg_r"] - reg_r, 4),
            "test_how_counts": how_cnt,
            "test_hold_h_med": round(float(hold_h.median()), 1) if len(hold_h) else 0.0,
            "test_hold_h_p90": round(float(hold_h.quantile(0.90)), 1) if len(hold_h) else 0.0,
            "pep_22_25": pep22, "pep_21_25": pep21, "pep_stress_r": pepstr,
            "live_26_h2": l26_st, "live_bot_day_overlap": f"{len(sdays & bot_days)}/{len(sdays)}",
            "eustx50_18_25": eu18, "eustx50_22_25": eu22,
            "fra40_18_25": fr18, "fra40_22_25": fr22, "uk100_18_25": uk18,
        }
        print(
            f"  {sid:22s} | TEST n={st['n']:3d} WR={100*st['wr']:5.1f}% R={st['avg_r']:+.4f}({st['sum_r']:+5.2f}R) PF={st['pf']:4.2f} P={st['p_ev']:.3f} "
            f"| 9y={s9['n']:3d}({s9['sum_r']:+5.1f}R) | PEP={pep22['avg_r']:+.4f}(str={pepstr:+.3f}) L26={l26_st['avg_r']:+.3f}({l26_st['n']:2d}) "
            f"| EU={eu18['avg_r']:+.3f} FR={fr18['avg_r']:+.3f}"
        )

    print("\n=== STAGE 2: 3x3 PARAMETER PLATEAU GRID (HARD GATE: >= 7/9 POSITIVE TEST CELLS) ===")
    grids = {
        "DX_H8_BBZ_PREVH":      [("bb_th", [-1.0, -1.2, -1.4]), ("sl_m", [1.5, 1.8, 2.1])],
        "DX_RB35_CCI_2S":       [("cci_th", [-120.0, -100.0, -80.0]), ("sl_m", [1.2, 1.4, 1.6])],
        "DX_H6X_TSOUP_PREVH":   [("lb", [8, 10, 12]), ("sl_m", [1.5, 1.8, 2.1])],
        "DX_RB50_PWL_HH7":      [("rb_m", [0.45, 0.50, 0.55]), ("sl_m", [1.7, 2.0, 2.3])],
        "DX_H6X_STOCH_H2":      [("sk_th", [20.0, 25.0, 30.0]), ("sl_m", [1.5, 1.8, 2.1])],
        "DX_H6X_BBRE_RSI70":    [("bb_th", [-1.6, -1.8, -2.0]), ("sl_m", [1.5, 1.8, 2.1])],
        "DX_RB75_TSOUP20_EMA5": [("rb_m", [0.65, 0.75, 0.85]), ("sl_m", [1.5, 1.8, 2.1])],
        "DX_RB65_ULT35_PREVH":  [("uo_th", [32.0, 35.0, 38.0]), ("sl_m", [1.5, 1.8, 2.1])],
    }
    # Extra secondary plateau grids for DX-04 (ibs x hh_n) and DX-06 (rsi_ex x sl_m)
    extra_grids = {
        "DX_RB50_PWL_HH7_ALT":   ("DX_RB50_PWL_HH7",   [("ibs_th", [0.35, 0.45, 0.55]), ("hh_n", [5, 7, 9])]),
        "DX_H6X_BBRE_RSI70_ALT": ("DX_H6X_BBRE_RSI70", [("rsi_ex", [65.0, 70.0, 75.0]), ("sl_m", [1.5, 1.8, 2.1])]),
    }
    plateau_pass = {}
    for sid in ALL8:
        (k1, v1s), (k2, v2s) = grids[sid]
        cells = []
        pos_t = wr70_t = pos_9 = 0
        for a in v1s:
            for b in v2s:
                tr_g, _ = run_dx(m1_dk, sid, d1_override=d1_dk, param_override={k1: a, k2: b})
                st = eng.eval_trades(tr_g, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
                s9 = eng.eval_trades(tr_g, eng.T_KESIF_START, eng.T_TEST_END, n_boot=200)
                if st["avg_r"] > 0:
                    pos_t += 1
                if st["avg_r"] > 0 and st["wr"] >= 0.70:
                    wr70_t += 1
                if s9["avg_r"] > 0:
                    pos_9 += 1
                cells.append({k1: a, k2: b, "t_n": st["n"], "t_wr": st["wr"], "t_r": st["avg_r"], "t_pf": st["pf"], "y9_r": s9["avg_r"]})
        ok = pos_t >= 7
        plateau_pass[sid] = ok
        audit["stage2_plateau"][sid] = {"axes": [k1, k2], "test_pos": pos_t, "test_wr70_pos": wr70_t, "all9y_pos": pos_9, "pass": ok, "cells": cells}
        print(f"  {sid:22s}: {'PASS' if ok else 'FAIL'} | TEST+={pos_t}/9 (WR>=70%={wr70_t}/9) | 9y+={pos_9}/9 | axes=({k1} x {k2})")

    for label, (sid, [(k1, v1s), (k2, v2s)]) in extra_grids.items():
        pos_t = wr70_t = pos_9 = 0
        cells = []
        for a in v1s:
            for b in v2s:
                tr_g, _ = run_dx(m1_dk, sid, d1_override=d1_dk, param_override={k1: a, k2: b})
                st = eng.eval_trades(tr_g, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
                s9 = eng.eval_trades(tr_g, eng.T_KESIF_START, eng.T_TEST_END, n_boot=200)
                if st["avg_r"] > 0: pos_t += 1
                if st["avg_r"] > 0 and st["wr"] >= 0.70: wr70_t += 1
                if s9["avg_r"] > 0: pos_9 += 1
                cells.append({k1: a, k2: b, "t_n": st["n"], "t_wr": st["wr"], "t_r": st["avg_r"], "y9_r": s9["avg_r"]})
        audit["stage2_plateau"][label] = {"axes": [k1, k2], "test_pos": pos_t, "test_wr70_pos": wr70_t, "all9y_pos": pos_9, "cells": cells}
        print(f"  {label:22s}: ALT  | TEST+={pos_t}/9 (WR>=70%={wr70_t}/9) | 9y+={pos_9}/9 | axes=({k1} x {k2})")

    print("\n=== STAGE 3: 3-DATE PHYSICAL PREFIX-CUT CAUSALITY TEST (0 LOOKAHEAD) ===")
    cut_dates = ["2023-06-01", "2024-09-01", "2025-11-01"]
    all_prefix_pass = True
    for cdate in cut_dates:
        t_cut = int(dt.datetime.strptime(cdate, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())
        m = m1_dk.t < t_cut
        m1_cut = eng.M1Data(*(np.ascontiguousarray(getattr(m1_dk, f)[m]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
        d1_cut = fe5.add_ek5_features(eng.resample_causal(m1_cut, 86400, day_offset_sec=7200))
        safe_t = t_cut - 86400
        audit["stage3_prefix_cut"][cdate] = {}
        for sid in ALL8:
            tr_c, meta_c = run_dx(m1_cut, sid, d1_override=d1_cut)
            sig_full = meta_dk[sid]["tc"][meta_dk[sid]["tc"] <= safe_t]
            sig_cut = meta_c["tc"][meta_c["tc"] <= safe_t]
            sig_eq = bool(len(sig_full) == len(sig_cut) and np.array_equal(sig_full, sig_cut))

            tf = tr_dk[sid][tr_dk[sid]["exit_t"] <= safe_t].reset_index(drop=True)
            tc_df = tr_c[tr_c["exit_t"] <= safe_t].reset_index(drop=True)
            n_eq = len(tf) == len(tc_df)
            max_dr = float(np.max(np.abs(tf["R"].to_numpy() - tc_df["R"].to_numpy()))) if (n_eq and len(tf) > 0) else 999.0
            t_eq = bool(n_eq and np.array_equal(tf["entry_t"].to_numpy(), tc_df["entry_t"].to_numpy()) and np.array_equal(tf["exit_t"].to_numpy(), tc_df["exit_t"].to_numpy()))
            passed = sig_eq and t_eq and (max_dr < 1e-12)
            all_prefix_pass &= passed
            audit["stage3_prefix_cut"][cdate][sid] = {"pass": passed, "sig_n": int(len(sig_cut)), "trades_n": int(len(tc_df)), "max_abs_dR": max_dr}
        n_ok = sum(1 for v in audit["stage3_prefix_cut"][cdate].values() if v["pass"])
        max_d = max(v["max_abs_dR"] for v in audit["stage3_prefix_cut"][cdate].values())
        print(f"  Cut {cdate}: {n_ok}/{len(ALL8)} PASS | worst max|dR|={max_d:.2e}")
    assert all_prefix_pass, "PREFIX CAUSALITY FAILED!"

    print("\n=== STAGE 4: 100% INDEPENDENT PURE-PYTHON 1M SIMULATOR + INVARIANTS + GAP/LOCK STRESS ===")
    for sid in ALL8:
        tr_py, ex_st = a13_mod.pure_python_sim(m1_dk, meta_dk[sid], no_pos_tp_gap=False, same_bar_lock_pess=False)
        tr_c = tr_dk[sid]
        assert len(tr_py) == len(tr_c), f"Length mismatch {sid}"
        max_dr = float(np.max(np.abs(tr_py["R"].to_numpy() - tr_c["R"].to_numpy())))
        exact_t = bool(np.array_equal(tr_py["entry_t"].to_numpy(), tr_c["entry_t"].to_numpy()) and np.array_equal(tr_py["exit_t"].to_numpy(), tr_c["exit_t"].to_numpy()) and np.array_equal(tr_py["how"].to_numpy(), tr_c["how"].to_numpy()))
        assert max_dr < 1e-12 and exact_t, f"Pure-Python mismatch {sid}: {max_dr}"

        tr_pess, _ = a13_mod.pure_python_sim(m1_dk, meta_dk[sid], no_pos_tp_gap=True, same_bar_lock_pess=True)
        st_base = eng.eval_trades(tr_c, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
        st_pess = eng.eval_trades(tr_pess, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
        audit["stage4_pure_py"][sid] = {
            "pass": True, "n_trades_9y": int(len(tr_py)), "max_abs_dR": max_dr, "exact_ts_how": exact_t,
            "invariants": ex_st, "test_pess_diff_r": round(st_pess["sum_r"] - st_base["sum_r"], 4),
        }
        print(
            f"  {sid:22s}: PASS | max|R_py-R_c|={max_dr:.2e} | E97={ex_st['e97_violations']} 1pos={ex_st['one_pos_violations']} "
            f"sl_ties={ex_st['sl_first_ties']} tp_gaps={ex_st['tp_pos_gaps']} sl_gaps={ex_st['sl_neg_gaps']} pess_diff={st_pess['sum_r'] - st_base['sum_r']:+.4f}R"
        )

    # Filter survivors that passed plateau (>= 7/9)
    valid_core = [s for s in CORE6 if plateau_pass[s]]
    valid_snip = [s for s in SNIPERS2 if plateau_pass[s]]
    valid_all = valid_core + valid_snip
    print(f"\n=== PLATEAU-VERIFIED ROSTER: Core 6/6 = {len(valid_core)}/{len(CORE6)} | Snipers 5/6 = {len(valid_snip)}/{len(SNIPERS2)} ===")

    print("\n=== STAGE 5: FULL PAIRWISE CORRELATION MATRIX (9y & TEST) + CAPITAL-CAP STRESS ===")
    s9_map = {s: eng.daily_pnl_series(tr_dk[s], eng.T_KESIF_START, eng.T_TEST_END) for s in ALL8}
    st_map = {s: eng.daily_pnl_series(tr_dk[s], eng.T_TEST_START, eng.T_TEST_END) for s in ALL8}
    corr9 = {}
    corrt = {}
    hdr = " " * 23 + " ".join(f"{s[-7:]:>7s}" for s in ALL8)
    print("  9y Active-Day Correlation Matrix:")
    print("  " + hdr)
    for a in ALL8:
        corr9[a] = {}
        corrt[a] = {}
        row_s = []
        for b in ALL8:
            c9 = round(eng.corr_active_days(s9_map[a], s9_map[b]), 3)
            ct = round(eng.corr_active_days(st_map[a], st_map[b]), 3)
            corr9[a][b] = c9; corrt[a][b] = ct
            row_s.append(f"{c9:+7.3f}")
        print(f"  {a:23s}" + " ".join(row_s))
    off_core9 = [abs(corr9[a][b]) for i, a in enumerate(valid_core) for b in valid_core[i + 1:]]
    off_all9 = [abs(corr9[a][b]) for i, a in enumerate(valid_all) for b in valid_all[i + 1:]]
    print(f"  Core-{len(valid_core)} off-diag |rho_9y|: mean={np.mean(off_core9):.3f}, max={np.max(off_core9):.3f}")
    print(f"  Full-{len(valid_all)} off-diag |rho_9y|: mean={np.mean(off_all9):.3f}, max={np.max(off_all9):.3f}")

    # Capital-cap stress on Core & Full (Duka TEST)
    cap_res = {}
    for pname, plist in [(f"CORE_{len(valid_core)}", valid_core), (f"FULL_{len(valid_all)}", valid_all)]:
        cap_res[pname] = {}
        for cap in (None, 4, 3, 2):
            ck = "UNLIM" if cap is None else f"CAP_{cap}"
            ev = eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=cap)
            cap_res[pname][ck] = ev
            print(
                f"  [{pname:7s} {ck:5s}] n={ev['n']:3d} (skip={ev['skipped_by_cap']:2d}) WR={100*ev['wr']:5.1f}% "
                f"sumR={ev['sum_r']:+6.2f}R PF={ev['pf']:4.2f} Sh={ev['port_sharpe']:4.2f} DD={ev['port_maxdd_r']:4.2f}R Calmar={ev['port_calmar']:4.2f} maxConc={ev['max_concurrent']}"
            )
    audit["stage5_corr_and_cap"] = {"corr_9y": corr9, "corr_test": corrt, "cap_stress_test": cap_res}

    print("\n=== STAGE 6: PORTFOLIO COMPARISON (ORIG-3 vs CORE-6 vs FULL-8) ACROSS ALL 7 DATASETS + BH-FDR / DSR ===")
    port_defs = {
        "ORIG_3": CORE6[:3],
        f"CORE_{len(valid_core)}": valid_core,
        f"FULL_{len(valid_all)}": valid_all,
    }
    for pname, plist in port_defs.items():
        pdict = {
            "duka_kesif_18_21": eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_START, "2018-01-01", "2021-12-31"),
            "duka_test_22_26":  eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13"),
            "duka_9y_18_26":    eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2026-11-13"),
            "pep_ger40_22_25":  eval_portfolio_ext({s: tr_pep[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30"),
            "pep_ger40_21_25":  eval_portfolio_ext({s: tr_pep[s] for s in plist}, t_2021, eng.T_TEST_END, "2021-01-01", "2025-12-30"),
            "live_2026_h2":     eval_portfolio_ext({s: tr_l26[s] for s in plist}, t_l26, eng.T_TEST_END, "2026-07-01", "2026-12-01"),
            "eustx50_18_25":    eval_portfolio_ext({s: tr_eu[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
            "fra40_18_25":      eval_portfolio_ext({s: tr_fr[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
        }
        audit["stage6_portfolios_and_mt"][pname] = pdict
        print(f"\n  --- Portfolio {pname} ({len(plist)} strategies) ---")
        for dk_name, v in pdict.items():
            print(
                f"    [{dk_name:16s}] n={v['n']:4d} ({v['per_yr']:5.1f}/y) WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} "
                f"sumR={v['sum_r']:+7.2f}R PF={v['pf']:4.2f} P={v['p_ev']:.4f} Sh={v['port_sharpe']:4.2f} "
                f"DD={v['port_maxdd_r']:4.2f}R Calmar={v['port_calmar']:4.2f} posM={v['pos_months']} maxConc={v['max_concurrent']}"
            )

    # Exact cumulative multiple-testing accounting from JSON files!
    k4 = json.loads((OUT / "kesif_ek4_hits.json").read_text())
    k5 = json.loads((OUT / "kesif_ek5_hits.json").read_text())
    k6 = json.loads((OUT / "kesif_ek6_hits.json").read_text())
    M_kesif = 8193 + int(k4["tested"]) + int(k5["tested"]) + int(k6["tested"])
    M_test = 47 + len(k4["frozen_shortlist"]) + len(k5["frozen_shortlist"]) + len(k6["frozen_shortlist"])
    print(f"\n  Cumulative Multiple-Testing Accounting: M_kesif={M_kesif:,} | M_test={M_test}")

    bdays_t = pd.date_range("2022-01-01", "2026-11-13", freq="B", tz="UTC")
    mt_dict = {"M_kesif": M_kesif, "M_test": M_test, "individual": {}, "portfolios": {}}
    raw_p = {}
    for sid in ALL8:
        r_tr = tr_dk[sid][tr_dk[sid]["entry_t"] >= eng.T_TEST_START]["R"].to_numpy(float)
        t_stat = float(np.mean(r_tr) / (np.std(r_tr, ddof=1) / math.sqrt(len(r_tr))))
        p_one = float(1.0 - stats.t.cdf(t_stat, df=len(r_tr) - 1))
        raw_p[sid] = p_one
        r_d = eng.daily_pnl_series(tr_dk[sid], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0).to_numpy()
        mt_dict["individual"][sid] = {
            "t_stat": round(t_stat, 3), "p_one": round(p_one, 5),
            "dsr_Mtest": a13_mod.deflated_sharpe_ratio(r_d, M_test),
            "dsr_Mkesif": a13_mod.deflated_sharpe_ratio(r_d, M_kesif),
        }
    for rk, sid in enumerate(sorted(ALL8, key=lambda s: raw_p[s]), 1):
        mt_dict["individual"][sid]["bh_q_Mtest"] = round(min(1.0, raw_p[sid] * M_test / rk), 4)
        mt_dict["individual"][sid]["bh_q_Mkesif"] = round(min(1.0, raw_p[sid] * M_kesif / rk), 4)
        v = mt_dict["individual"][sid]
        print(f"    {sid:22s}: t={v['t_stat']:5.2f} p={v['p_one']:.5f} DSR(M={M_test})={100*v['dsr_Mtest']['dsr']:5.2f}% DSR(M={M_kesif})={100*v['dsr_Mkesif']['dsr']:5.2f}% bh_q({M_test})={v['bh_q_Mtest']:.4f}")

    for pname, plist in port_defs.items():
        comb_t = pd.concat([tr_dk[s][tr_dk[s]["entry_t"] >= eng.T_TEST_START] for s in plist], ignore_index=True)
        r_tr = comb_t["R"].to_numpy(float)
        t_p = float(np.mean(r_tr) / (np.std(r_tr, ddof=1) / math.sqrt(len(r_tr))))
        p_p = float(1.0 - stats.t.cdf(t_p, df=len(r_tr) - 1))
        r_d = sum(eng.daily_pnl_series(tr_dk[s], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0) for s in plist).to_numpy()
        d_mt = a13_mod.deflated_sharpe_ratio(r_d, M_test)
        d_mk = a13_mod.deflated_sharpe_ratio(r_d, M_kesif)
        mt_dict["portfolios"][pname] = {"t_stat": round(t_p, 3), "p_one": round(p_p, 6), "dsr_Mtest": d_mt, "dsr_Mkesif": d_mk}
        print(f"    PORT {pname:17s}: t={t_p:5.2f} p={p_p:.6f} DSR(M={M_test})={100*d_mt['dsr']:5.2f}% DSR(M={M_kesif})={100*d_mk['dsr']:5.2f}%")
    audit["stage6_portfolios_and_mt"]["multiple_testing"] = mt_dict

    print("\n=== STAGE 7: 28-YEAR UNTOUCHED ^GDAXI DAILY KASA (1990-2017) FOR ALL 8 MECHANISMS ===")
    kasa = run_28y_gdaxi_kasa_all8()
    audit["stage7_kasa_28y"] = kasa
    for k, v in kasa.items():
        print(f"  {k:24s}: n={v['n']:3d} WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} sumR={v['sum_r']:+6.2f} PF={v['pf']:4.2f} dec={v['decades']}")

    (OUT / "grand_audit_all_dx.json").write_text(json.dumps(audit, indent=2))
    print("\nSaved grand_audit_all_dx.json")


if __name__ == "__main__":
    main()

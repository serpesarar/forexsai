"""Multi-Source (Pepperstone GER40, Live Broker 2026, EUSTX50/FRA40/UK100), 9/9 Parameter Plateau,
Portfolio Correlation/Concurrency & 28-Year ^GDAXI KASA Validation for all four 6/6 DAX Winners."""
from __future__ import annotations

import datetime as dt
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


def run_strategy_on_m1(
    m1: eng.M1Data,
    strat_id: str,
    d1_override: pd.DataFrame | None = None,
    param_override: dict | None = None,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run one of the 4 frozen 6/6 strategies causally on any M1Data feed."""
    p = param_override or {}
    d1 = d1_override if d1_override is not None else ek2_mod.add_ek2_features(eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200)))

    if strat_id == "EK1_VB4_KC_XP":
        vb_n = float(p.get("vb_n", 4.0))
        kc_m = float(p.get("kc_m", 1.5))
        ibs_th = float(p.get("ibs_th", 0.50))
        sl_m = float(p.get("sl_m", 2.0))
        raw = eng.build_event_bars_causal(m1, d1, "vol", vb_n)
        df = eng.attach_d1_context(ek2_mod.add_ek2_features(eng.add_indicators(raw)), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        kc_lo = df["ema20"].to_numpy(float) - kc_m * df["atr20"].to_numpy(float)
        mask = bull & (df["l"].to_numpy(float) < kc_lo) & (df["c"].to_numpy(float) > kc_lo) & (df["ibs"].to_numpy(float) > ibs_th)
        de_all = ek2_mod.compute_xp_exit_times(df, max_bars=12)
        mh = 144.0
        exit_kind = "DYN"

    elif strat_id == "EK1_H8_BBZ12_PREVH":
        bb_th = float(p.get("bb_th", -1.2))
        ibs_th = float(p.get("ibs_th", 0.45))
        sl_m = float(p.get("sl_m", 1.8))
        raw = eng.resample_causal(m1, 28800)
        df = eng.attach_d1_context(ek2_mod.add_ek2_features(eng.add_indicators(raw)), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        mask = bull & (df["bb_z"].to_numpy(float) < bb_th) & (df["ibs"].to_numpy(float) > ibs_th)
        c = df["c"].to_numpy(float)
        h_p1 = pd.Series(df["h"]).shift(1).to_numpy(float)
        de_all = ek2_mod.compute_dyn_exit_times(df, c > h_p1)
        mh = 168.0
        exit_kind = "DYN"

    elif strat_id == "EK2_H4_CCI_MID20":
        cci_th = float(p.get("cci_th", -100.0))
        sl_m = float(p.get("sl_m", 2.0))
        raw = eng.resample_causal(m1, 14400)
        df = eng.attach_d1_context(ek2_mod.add_ek2_features(eng.add_indicators(raw)), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        cci = df["cci20"].to_numpy(float)
        mask = bull & (pd.Series(cci).shift(1).to_numpy() < cci_th) & (cci > cci_th)
        de_all = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["sma20"].to_numpy(float))
        mh = 144.0
        exit_kind = "DYN"

    elif strat_id == "EK2_RB35_CCI_2S":
        rb_m = float(p.get("rb_m", 0.35))
        cci_th = float(p.get("cci_th", -100.0))
        sl_m = float(p.get("sl_m", 1.4))
        raw = eng.build_event_bars_causal(m1, d1, "range", rb_m)
        df = eng.attach_d1_context(ek2_mod.add_ek2_features(eng.add_indicators(raw)), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        cci = df["cci20"].to_numpy(float)
        mask = bull & (pd.Series(cci).shift(1).to_numpy() < cci_th) & (cci > cci_th)
        de_all = None
        mh = 96.0
        exit_kind = "TWOSTAGE"
    else:
        raise ValueError(strat_id)

    sd_full = df["d1_atr14"].to_numpy(float) * sl_m
    min_sd = 0.0005 * df["c"].to_numpy(float)
    idx = np.flatnonzero(mask & np.isfinite(sd_full) & (sd_full > min_sd))
    if len(idx) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"]), df

    tc = df["t_close"].to_numpy(np.int64)[idx]
    da = np.ones(len(idx), np.int8)
    sd = sd_full[idx]
    op = df["c"].to_numpy(float)[idx]
    if exit_kind == "TWOSTAGE":
        tr = t9_mod.run_2s_full(m1, tc, da, sd, op, mh, spread_mult, swap_mult, False, 300)
    else:
        ms = np.full(len(idx), int(mh * 3600), np.int64)
        tr = eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(idx)), de_all[idx], ms, spread_mult, swap_mult, True, False, op, 300)
    return tr, df


def build_warmed_d1_for_2026(m1_duka: eng.M1Data, m1_live26: eng.M1Data) -> pd.DataFrame:
    """Strictly causal D1 warmup for 2026 H2 broker feed: Dukascopy < first live timestamp + live 2026 bars."""
    t_cut = int(m1_live26.t[0])
    m = m1_duka.t < t_cut
    t_all = np.concatenate([m1_duka.t[m], m1_live26.t])
    o_all = np.concatenate([m1_duka.o[m], m1_live26.o])
    h_all = np.concatenate([m1_duka.h[m], m1_live26.h])
    l_all = np.concatenate([m1_duka.l[m], m1_live26.l])
    c_all = np.concatenate([m1_duka.c[m], m1_live26.c])
    v_all = np.concatenate([m1_duka.v[m], m1_live26.v])
    s_all = np.concatenate([m1_duka.spr_pts[m], m1_live26.spr_pts])
    comb = eng.M1Data(t_all, o_all, h_all, l_all, c_all, v_all, s_all)
    return ek2_mod.add_ek2_features(eng.add_indicators(eng.resample_causal(comb, 86400, day_offset_sec=7200)))


def build_warmed_m1_for_2026(m1_duka: eng.M1Data, m1_live26: eng.M1Data, warmup_days: int = 45) -> eng.M1Data:
    """Warm up rolling H4/H8/RB/VB indicators using strictly past Dukascopy bars (< 2026-06-17),
    then execute trades ONLY with entry_t >= m1_live26.t[0] on real live broker 1m bars!"""
    t_cut = int(m1_live26.t[0])
    t_start = t_cut - warmup_days * 86400
    m = (m1_duka.t >= t_start) & (m1_duka.t < t_cut)
    # Normalize Duka volume scale to match live broker median volume strictly on overlap? No — keep pure live volume for 2026-07+!
    # Actually let's use pure live26 for M1 bars after 2026-07-05 (18 days natural warmup) AND warmed D1 for ema200!
    return eng.M1Data(
        np.ascontiguousarray(np.concatenate([m1_duka.t[m], m1_live26.t])),
        np.ascontiguousarray(np.concatenate([m1_duka.o[m], m1_live26.o])),
        np.ascontiguousarray(np.concatenate([m1_duka.h[m], m1_live26.h])),
        np.ascontiguousarray(np.concatenate([m1_duka.l[m], m1_live26.l])),
        np.ascontiguousarray(np.concatenate([m1_duka.c[m], m1_live26.c])),
        np.ascontiguousarray(np.concatenate([m1_duka.v[m], m1_live26.v])),
        np.ascontiguousarray(np.concatenate([m1_duka.spr_pts[m], m1_live26.spr_pts])),
    )


def run_28y_gdaxi_kasa() -> dict:
    """28-year untouched ^GDAXI daily vault (1990-01-01 -> 2017-12-31) verifying core equity-index mean-reversion physics."""
    df = pd.read_csv(eng.ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv")
    tc = df.columns[0]
    df["date"] = pd.to_datetime(df[tc], utc=True, errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    for src, dst in [("Open", "o"), ("High", "h"), ("Low", "l"), ("Close", "c"), ("Volume", "v")]:
        df[dst] = pd.to_numeric(df[src], errors="coerce")
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    df["t"] = (df["date"].astype("int64") // 10**9).to_numpy(np.int64)
    df["t_close"] = df["t"] + 16 * 3600
    df = ek2_mod.add_ek2_features(eng.add_indicators(df))

    # Next-day open entry, pessimistic daily low<=SL check, dynamic close exit (next-day open), 1.5bp/night swap + 2bp spread
    o = df["o"].to_numpy(float)
    h = df["h"].to_numpy(float)
    l = df["l"].to_numpy(float)
    c = df["c"].to_numpy(float)
    atr = df["atr14"].to_numpy(float)
    bull = (c > df["ema200"].to_numpy(float))
    kc_lo = df["ema20"].to_numpy(float) - 1.5 * df["atr20"].to_numpy(float)
    cci = df["cci20"].to_numpy(float)
    cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    h_p1 = pd.Series(h).shift(1).to_numpy(float)
    sma20 = df["sma20"].to_numpy(float)

    t_1990 = int(dt.datetime(1990, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2018 = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    yrs = df["date"].dt.year.to_numpy()

    def sim_daily(sig_mask, exit_kind, sl_m, max_d=10):
        rows = []
        free_i = 0
        n = len(df)
        for i in range(210, n - 2):
            if not sig_mask[i] or i < free_i:
                continue
            if not (t_1990 <= df["t"].iloc[i] < t_2018):
                continue
            ei = i + 1
            entry_px = o[ei] * (1.0 + 0.0001)  # half spread 1bp
            sd = atr[i] * sl_m
            if not np.isfinite(sd) or sd <= 0:
                continue
            sl_px = entry_px - sd
            ex_i = ei
            ex_px = c[ei]
            for j in range(ei, min(ei + max_d, n - 1)):
                if l[j] <= sl_px:
                    ex_i = j
                    ex_px = min(o[j], sl_px) - entry_px * 0.0001
                    break
                trig = False
                if exit_kind == "XP":
                    trig = (c[j] > c[i])
                elif exit_kind == "PREVH":
                    trig = (c[j] > h[j - 1])
                elif exit_kind == "MID20":
                    trig = (c[j] > sma20[j])
                if trig or j == min(ei + max_d, n - 1) - 1:
                    ex_i = j + 1
                    ex_px = o[ex_i] * (1.0 - 0.0001)
                    break
            nights = max(1, ex_i - ei)
            cost = entry_px * (0.00015 * nights)
            pnl = ex_px - entry_px - cost
            r = pnl / sd
            rows.append({"yr": int(yrs[ei]), "R": float(r), "bp": float(pnl / entry_px * 1e4)})
            free_i = ex_i + 1
        if not rows:
            return {"n": 0}
        tdf = pd.DataFrame(rows)
        r = tdf["R"].to_numpy()
        wins = r[r > 0].sum()
        losses = abs(r[r < 0].sum())
        pf = float(wins / losses) if losses > 1e-9 else 99.0
        # Decade breakdown
        dec = {}
        for d0, d1_y in [(1990, 1999), (2000, 2009), (2010, 2017)]:
            sub = tdf[(tdf["yr"] >= d0) & (tdf["yr"] <= d1_y)]["R"]
            dec[f"{d0}_{d1_y}"] = {"n": int(len(sub)), "wr": round(float((sub > 0).mean()), 4) if len(sub) else 0.0, "avg_r": round(float(sub.mean()), 4) if len(sub) else 0.0}
        return {
            "n": int(len(r)), "wr": round(float((r > 0).mean()), 4),
            "avg_r": round(float(r.mean()), 4), "sum_r": round(float(r.sum()), 2),
            "avg_bp": round(float(tdf["bp"].mean()), 1), "pf": round(pf, 3),
            "decades": dec,
        }

    return {
        "D1_KC_PIERCE_XP": sim_daily(bull & (l < kc_lo) & (c > kc_lo) & (df["ibs"].to_numpy(float) > 0.50), "XP", 2.0),
        "D1_BBZ12_PREVH": sim_daily(bull & (df["bb_z"].to_numpy(float) < -1.2) & (df["ibs"].to_numpy(float) > 0.45), "PREVH", 1.8),
        "D1_CCI100_MID20": sim_daily(bull & (cci_p1 < -100) & (cci > -100), "MID20", 2.0),
        "D1_RSI2_25_XP": sim_daily(bull & (df["rsi2"].to_numpy(float) < 25), "XP", 2.0),
    }


def main() -> None:
    strats = ["EK1_VB4_KC_XP", "EK1_H8_BBZ12_PREVH", "EK2_H4_CCI_MID20", "EK2_RB35_CCI_2S"]
    report: dict = {"strategies": {}, "correlations": {}, "portfolios": {}, "kasa_28y": {}}

    print("1) Loading Primary Dukascopy 1m (2018-2026)...")
    m1_duka = eng.load_dax_duka_m1(2018)
    d1_duka = ek2_mod.add_ek2_features(eng.add_indicators(eng.resample_causal(m1_duka, 86400, day_offset_sec=7200)))

    duka_tr = {}
    for sid in strats:
        tr, _ = run_strategy_on_m1(m1_duka, sid, d1_override=d1_duka)
        duka_tr[sid] = tr
        how_cnt = tr[tr["entry_t"] >= eng.T_TEST_START]["how"].value_counts().to_dict()
        hold_h = ((tr[tr["entry_t"] >= eng.T_TEST_START]["exit_t"] - tr[tr["entry_t"] >= eng.T_TEST_START]["entry_t"]) / 3600.0)
        report["strategies"][sid] = {
            "duka_kesif": eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=2000),
            "duka_test": eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000),
            "duka_9y": eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000),
            "test_how_counts": {int(k): int(v) for k, v in how_cnt.items()},
            "test_hold_h_med": round(float(hold_h.median()), 1) if len(hold_h) else 0.0,
            "test_hold_h_p90": round(float(hold_h.quantile(0.90)), 1) if len(hold_h) else 0.0,
        }

    print("2) Independent 2nd Source: Pepperstone MT5 GER40.parquet (2020-06 -> 2025-12, real tick vol & real spr_pt)...")
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020)
    d1_pep = ek2_mod.add_ek2_features(eng.add_indicators(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200)))
    t_2021 = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    for sid in strats:
        tr_p, _ = run_strategy_on_m1(m1_pep, sid, d1_override=d1_pep)
        st_p_test = eng.eval_trades(tr_p, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        st_p_all = eng.eval_trades(tr_p, t_2021, eng.T_TEST_END, n_boot=2000)
        tr_ps, _ = run_strategy_on_m1(m1_pep, sid, d1_override=d1_pep, spread_mult=1.5, swap_mult=1.5)
        st_ps = eng.eval_trades(tr_ps, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        report["strategies"][sid]["pepperstone_ger40_test_22_25"] = st_p_test
        report["strategies"][sid]["pepperstone_ger40_21_25"] = st_p_all
        report["strategies"][sid]["pepperstone_ger40_stress"] = st_ps["avg_r"]
        print(
            f"  [PEP GER40 22-25] {sid:20s}: n={st_p_test['n']:3d} WR={100*st_p_test['wr']:5.1f}% "
            f"avgR={st_p_test['avg_r']:+.4f} ({st_p_test['avg_bp']:+5.1f}bp) sumR={st_p_test['sum_r']:+5.1f} "
            f"PF={st_p_test['pf']:4.2f} P={st_p_test['p_ev']:.3f} str={st_ps['avg_r']:+.4f} | yrs={st_p_test['by_yr']}"
        )

    print("3) Independent 3rd Source: Pepperstone Live Broker 2026 H2 (2026-06-17 -> 2026-12-01) + live bot overlap...")
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26 = build_warmed_d1_for_2026(m1_duka, m1_l26)
    t_l26_start = int(m1_l26.t[0])
    # Also check bot_trades_dax dates
    bot_path = OUT / "bot_trades_dax.json"
    bot_days = set()
    if bot_path.exists():
        bt = json.loads(bot_path.read_text())
        for row in bt:
            ts = row.get("opened_at") or row.get("open_time")
            if ts:
                bot_days.add(str(ts)[:10])
    # For live 2026, run on pure live26 M1 (starting after 15d natural bar warmup, July 2026+) with causally warmed D1
    t_l26_eval = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())
    for sid in strats:
        tr_26, _ = run_strategy_on_m1(m1_l26, sid, d1_override=d1_l26)
        st_26 = eng.eval_trades(tr_26, t_l26_eval, eng.T_TEST_END, n_boot=1000)
        sub_26 = tr_26[tr_26["entry_t"] >= t_l26_eval]
        s_days = set(pd.to_datetime(sub_26["entry_t"], unit="s", utc=True).dt.strftime("%Y-%m-%d")) if len(sub_26) else set()
        ov = len(s_days & bot_days)
        report["strategies"][sid]["broker_live_2026_h2"] = st_26
        report["strategies"][sid]["live_bot_day_overlap"] = {"strat_days": len(s_days), "bot_days": len(bot_days), "overlap": ov}
        print(
            f"  [LIVE 2026 H2]    {sid:20s}: n={st_26['n']:2d} WR={100*st_26['wr']:5.1f}% "
            f"avgR={st_26['avg_r']:+.4f} sumR={st_26['sum_r']:+5.2f} PF={st_26['pf']:4.2f} | bot_day_ov={ov}/{len(s_days)}"
        )

    print("4) Independent 4th Source (E23 Cross-Market): EUSTX50, FRA40, UK100 (ZERO parameter tweaks!)...")
    for sym in ["EUSTX50", "FRA40", "UK100"]:
        m1_eu = eng.load_mt5_eu_m1(sym, 2017)
        d1_eu = ek2_mod.add_ek2_features(eng.add_indicators(eng.resample_causal(m1_eu, 86400, day_offset_sec=7200)))
        for sid in strats:
            tr_eu, _ = run_strategy_on_m1(m1_eu, sid, d1_override=d1_eu)
            st_eu_t = eng.eval_trades(tr_eu, eng.T_TEST_START, eng.T_TEST_END, n_boot=1000)
            st_eu_a = eng.eval_trades(tr_eu, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)
            report["strategies"][sid].setdefault("eu_siblings", {})[sym] = {"test_22_25": st_eu_t, "all_18_25": st_eu_a}
            print(
                f"  [{sym:7s} 18-25]   {sid:20s}: 18-25 n={st_eu_a['n']:3d} WR={100*st_eu_a['wr']:5.1f}% "
                f"avgR={st_eu_a['avg_r']:+.4f} PF={st_eu_a['pf']:4.2f} P={st_eu_a['p_ev']:.3f} | "
                f"22-25 n={st_eu_t['n']:3d} WR={100*st_eu_t['wr']:5.1f}% avgR={st_eu_t['avg_r']:+.4f} PF={st_eu_t['pf']:4.2f}"
            )

    print("5) 9/9 Parameter Plateau Grid (Dukascopy KEŞİF & Blind TEST)...")
    grids = {
        "EK1_VB4_KC_XP": [("kc_m", [1.3, 1.5, 1.7]), ("sl_m", [1.7, 2.0, 2.3])],
        "EK1_H8_BBZ12_PREVH": [("bb_th", [-1.0, -1.2, -1.4]), ("sl_m", [1.5, 1.8, 2.1])],
        "EK2_H4_CCI_MID20": [("cci_th", [-120.0, -100.0, -80.0]), ("sl_m", [1.7, 2.0, 2.3])],
        "EK2_RB35_CCI_2S": [("cci_th", [-120.0, -100.0, -80.0]), ("sl_m", [1.2, 1.4, 1.6])],
    }
    for sid in strats:
        (k1, v1s), (k2, v2s) = grids[sid]
        cells = []
        pos_t = 0
        wr70_t = 0
        pos_9 = 0
        for a in v1s:
            for b in v2s:
                tr_g, _ = run_strategy_on_m1(m1_duka, sid, d1_override=d1_duka, param_override={k1: a, k2: b})
                sk = eng.eval_trades(tr_g, eng.T_KESIF_START, eng.T_TEST_START, n_boot=300)
                st = eng.eval_trades(tr_g, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
                s9 = eng.eval_trades(tr_g, eng.T_KESIF_START, eng.T_TEST_END, n_boot=300)
                if st["avg_r"] > 0:
                    pos_t += 1
                if st["avg_r"] > 0 and st["wr"] >= 0.70:
                    wr70_t += 1
                if s9["avg_r"] > 0:
                    pos_9 += 1
                cells.append({k1: a, k2: b, "k_wr": sk["wr"], "k_r": sk["avg_r"], "t_n": st["n"], "t_wr": st["wr"], "t_r": st["avg_r"], "t_pf": st["pf"], "y9_r": s9["avg_r"]})
        report["strategies"][sid]["plateau_9x9"] = {
            "axes": [k1, k2], "test_pos": f"{pos_t}/9", "test_pos_wr70": f"{wr70_t}/9", "all9y_pos": f"{pos_9}/9", "cells": cells
        }
        print(f"  [PLATEAU 9/9]     {sid:20s}: TEST EV>0 = {pos_t}/9, TEST EV>0 & WR>=70% = {wr70_t}/9, 9y EV>0 = {pos_9}/9")

    # Also extra event-bar scale plateau for VB4 & RB35
    for sid, k, vals in [("EK1_VB4_KC_XP", "vb_n", [3.5, 4.0, 4.5]), ("EK2_RB35_CCI_2S", "rb_m", [0.30, 0.35, 0.40])]:
        sub_c = []
        for v in vals:
            tr_g, _ = run_strategy_on_m1(m1_duka, sid, d1_override=d1_duka, param_override={k: v})
            st = eng.eval_trades(tr_g, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
            s9 = eng.eval_trades(tr_g, eng.T_KESIF_START, eng.T_TEST_END, n_boot=300)
            sub_c.append({k: v, "t_n": st["n"], "t_wr": st["wr"], "t_r": st["avg_r"], "t_pf": st["pf"], "y9_r": s9["avg_r"]})
        report["strategies"][sid]["scale_plateau"] = sub_c
        print(f"  [SCALE PLATEAU]   {sid:20s} ({k}): " + " | ".join(f"{x[k]}: WR={100*x['t_wr']:.1f}% R={x['t_r']:+.4f}" for x in sub_c))

    print("6) Pairwise Correlations (Active-Day & All-Day) + All 3-Strategy Portfolios...")
    s_test = {sid: eng.daily_pnl_series(duka_tr[sid], eng.T_TEST_START, eng.T_TEST_END) for sid in strats}
    all_bdays = pd.date_range("2022-01-01", "2026-11-13", freq="B", tz="UTC")
    for s1 in strats:
        report["correlations"][s1] = {}
        for s2 in strats:
            c_act = eng.corr_active_days(s_test[s1], s_test[s2])
            a = s_test[s1].reindex(all_bdays, fill_value=0.0).to_numpy()
            b = s_test[s2].reindex(all_bdays, fill_value=0.0).to_numpy()
            c_all = float(np.corrcoef(a, b)[0, 1]) if np.std(a) > 1e-9 and np.std(b) > 1e-9 else 0.0
            # Simultaneous open time overlap
            t1 = duka_tr[s1][duka_tr[s1]["entry_t"] >= eng.T_TEST_START]
            t2 = duka_tr[s2][duka_tr[s2]["entry_t"] >= eng.T_TEST_START]
            ov_tr = 0
            for en1, ex1 in zip(t1["entry_t"].to_numpy(), t1["exit_t"].to_numpy()):
                if np.any((t2["entry_t"].to_numpy() < ex1) & (t2["exit_t"].to_numpy() > en1)):
                    ov_tr += 1
            report["correlations"][s1][s2] = {
                "corr_active": round(c_act, 3),
                "corr_all_days": round(c_all, 3),
                "overlap_trades_pct": round(100.0 * ov_tr / max(len(t1), 1), 1),
            }

    from itertools import combinations
    for combo in combinations(strats, 3):
        cname = " + ".join(combo)
        comb_tr = pd.concat([duka_tr[s].assign(strat=s) for s in combo], ignore_index=True).sort_values("entry_t")
        st_t = eng.eval_trades(comb_tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        st_9 = eng.eval_trades(comb_tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
        # Portfolio daily equity curve (equal 1R per trade)
        day_p = sum(s_test[s].reindex(all_bdays, fill_value=0.0) for s in combo)
        eq = day_p.cumsum()
        dd = float((eq.cummax() - eq).max())
        sh = float(day_p.mean() / day_p.std(ddof=1) * np.sqrt(252)) if day_p.std(ddof=1) > 1e-9 else 0.0
        calmar = float((eq.iloc[-1] / (len(all_bdays) / 252.0)) / dd) if dd > 1e-9 else 0.0
        max_rho_act = max(report["correlations"][a][b]["corr_active"] for a, b in combinations(combo, 2))
        max_rho_all = max(report["correlations"][a][b]["corr_all_days"] for a, b in combinations(combo, 2))
        # Yearly portfolio sum_R
        yr_sum = {}
        for y in (2022, 2023, 2024, 2025, 2026):
            sub_y = comb_tr[(comb_tr["entry_t"] >= int(dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc).timestamp())) &
                            (comb_tr["entry_t"] < int(dt.datetime(y + 1, 1, 1, tzinfo=dt.timezone.utc).timestamp()))]
            yr_sum[y] = round(float(sub_y["R"].sum()), 2)
        report["portfolios"][cname] = {
            "test": st_t, "all9y": st_9, "port_sharpe_test": round(sh, 2),
            "port_maxdd_r_test": round(dd, 2), "port_calmar_test": round(calmar, 2),
            "max_rho_active": round(max_rho_act, 3), "max_rho_all_days": round(max_rho_all, 3),
            "test_yearly_sum_r": yr_sum,
        }
        print(
            f"  [PORTFOLIO] {cname}\n"
            f"     TEST n={st_t['n']} WR={100*st_t['wr']:.1f}% sumR={st_t['sum_r']:+.1f}R avgR={st_t['avg_r']:+.4f} "
            f"PF={st_t['pf']:.2f} P={st_t['p_ev']:.4f} Sh={sh:.2f} DD={dd:.2f}R Calmar={calmar:.2f} "
            f"maxRho(act/all)={max_rho_act:.3f}/{max_rho_all:.3f} yrs_R={yr_sum}"
        )

    print("7) 28-Year Untouched ^GDAXI Daily KASA (1990-2017)...")
    kasa = run_28y_gdaxi_kasa()
    report["kasa_28y"] = kasa
    for k, v in kasa.items():
        print(f"  [28y KASA 90-17] {k:18s}: n={v['n']:3d} WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} sumR={v['sum_r']:+5.1f} PF={v['pf']:.2f} dec={v['decades']}")

    (OUT / "multisource_plateau_kasa.json").write_text(json.dumps(report, indent=2))
    print("\nSaved multisource_plateau_kasa.json")


if __name__ == "__main__":
    main()

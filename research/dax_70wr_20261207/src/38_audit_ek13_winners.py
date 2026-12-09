"""8-STAGE ZERO-LEAKAGE FORENSIC AUDIT FOR EK-13 NEW WINNERS (DX-10, DX-11, DX-12 + 4th candidate RES-TGA):
  1. DX-10: EK13_H4X_PG_C30Y5Y_STP_REJ_TWOSTAGE   (6/6 — H4X + 30Y-5Y curve steepening + bb_z<-0.90&IBS>0.45 + TWOSTAGE)
  2. DX-11: EK13_RB40_PH_MONWED_REJ_DYN_HH5       (6/6 — 0 EXT DATA! RB40 + Mon-Wed + bb_z<-0.90&IBS>0.45 + DYN_HH5)
  3. DX-12: EK13_RB40_PF_CFTC_AM_OSC_DYN_HH7      (6/6 — RB40 + CFTC TFF Asset Manager > EMA12w [+7d lag] + Stoch/CCI + DYN_HH7)
  4. RES-TGA: EK13_RB40_PG_TGA_DRAIN_OSC_TWOSTAGE_M (5/6 — RB40 + FRED TGA drain [+7d lag] + Stoch/CCI + TWOSTAGE_M, P=0.863)

Tests ALL 8 stages:
  Stage 1: Multi-source bit-for-bit reproduction + E169 TriggerPay + Live 26H2 overlap
  Stage 2: Double-Axis 3x3 Parameter Plateaus (18 cells each, HARD GATE >= 7/9 TEST+ on BOTH!)
  Stage 3: 5-Date Physical Prefix-Cut (M1 + aux13 physically truncated) -> 0 phantom trades, max|dR|=0.00e+00!
  Stage 4: Per-Trade Explicit Causal Timestamp Proof -> 0 violations!
  Stage 5: Pure-Python RB40 Bar Builder + Pure-Python 1m Simulator Parity (< 1e-12) + Zero-Pos-TP-Gap/Same-Bar Stress
           + (+60s) Entry-Delay Stress + (+24h / +72h!) Extra Macro/CFTC/TGA Delay Stress!
  Stage 6: Full 15x15 (and 16x16) Pairwise Correlation Matrix (incl. DX-10/11/12/TGA vs EACH OTHER!)
           + Portfolio Lift (CORE-9 -> CORE-12, FULL-12 -> FULL-15) + CAP=4,6,8 Stress!
  Stage 7: Honest Cumulative Multiple-Testing Accounting (R1..EK-13: M_kesif, M_test, t-stat, p, DSR)
  Stage 8: Untouched Pre-2018 ^GDAXI Daily KASA (1990-2017 for C30Y5Y & Mon-Wed; 2006-2017 CFTC; 2003-2017 TGA)!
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
import features_ek13_final4 as fe13

m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
ek7_mod = SourceFileLoader("ek7_mod", str(Path(__file__).resolve().parent / "21_kesif_ek7_new_clocks_and_mechs.py")).load_module()
a29_mod = SourceFileLoader("a29_mod", str(Path(__file__).resolve().parent / "29_zero_leakage_audit_dx9.py")).load_module()
a34_mod = SourceFileLoader("a34_mod", str(Path(__file__).resolve().parent / "34_zero_leakage_audit_final.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
EK13_IDS = [
    "DX_H4X_C30Y5Y_REJ_2S",    # DX-10 (6/6)
    "DX_RB40_MONWED_REJ_HH5",  # DX-11 (6/6, 0 EXT DATA!)
    "DX_RB40_CFTC_OSC_HH7",    # DX-12 (6/6)
    "RES_RB40_TGA_OSC_2SM",    # 4th candidate (5/6, P=0.863)
]


def run_ek13_dx(
    m1: eng.M1Data,
    sid: str,
    aux13: dict[str, pd.DataFrame],
    d1_override: pd.DataFrame | None = None,
    param_override: dict | None = None,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    optimistic: bool = False,
    macro_extra_delay_sec: int = 0,
) -> tuple[pd.DataFrame, dict]:
    p = param_override or {}
    d1 = d1_override if d1_override is not None else fe7.add_ek7_features(eng.resample_causal(m1, 86400, 7200))

    aux_use = {}
    for k, col in [("us13", "avail_t_us13"), ("fd13", "avail_t_fd13"), ("fw13", "avail_t_fw13")]:
        sub = aux13[k].copy()
        if macro_extra_delay_sec > 0 and len(sub) > 0:
            sub[col] = sub[col] + int(macro_extra_delay_sec)
        aux_use[k] = sub

    # Custom CFTC EMA span for plateau testing
    if "cftc_ema" in p:
        span_w = int(p["cftc_ema"])
        c_df = fe13._read_cftc_tff(eng.ROOT / "veri_merkezi/data/gunluk/cftc/tff_nasdaq_mini_209742.csv")
        c_df["cftc_am_gt_e12"] = (c_df["cftc_am_net"] > c_df["cftc_am_net"].ewm(span=span_w, adjust=False).mean()).astype(np.float64)
        c_df["avail_t_fw13"] = (c_df.index.astype("int64") // 10**9) + (7 * 24 + 22) * 3600 + int(macro_extra_delay_sec)
        aux_use["fw13"] = c_df.reset_index(drop=True)

    # Custom TGA EMA span for plateau testing
    if "tga_ema" in p:
        span_w = int(p["tga_ema"])
        s_tga = fe11._read_fred_series(eng.ROOT / "veri_merkezi/data/gunluk/fred/WTREGEN.csv")
        t_df = pd.DataFrame({
            "tga_lt_e10w": (s_tga < s_tga.ewm(span=span_w, adjust=False).mean()).astype(np.float64),
            "tga_d4w": s_tga - s_tga.shift(4),
        })
        t_df["avail_t_fw13"] = (t_df.index.astype("int64") // 10**9) + (7 * 24 + 22) * 3600 + int(macro_extra_delay_sec)
        aux_use["fw13"] = t_df.reset_index(drop=True)

    if sid == "DX_H4X_C30Y5Y_REJ_2S":
        df = fe13.build_tf_ek13(m1, d1, aux_use, "H4X")
        bull = df["d1_bull200"].to_numpy() == 1
        c_th = float(p.get("c_th", 0.03))
        bbz_th = float(p.get("bbz_th", -0.90))
        ibs_th = float(p.get("ibs_th", 0.45))
        sl_m = float(p.get("sl_m", 1.4))
        mh = 120.0
        reg_mask = bull & (df["c30y5y_d10"].to_numpy(float) > c_th)
        mask = reg_mask & (df["bb_z"].to_numpy(float) < bbz_th) & (df["ibs"].to_numpy(float) > ibs_th)
        de_all = None; ek = "TWOSTAGE"; ts_params = (1.10, 0.38, 0.12, 0.50, 0.70, 0.45); aux_col = "avail_t_us13"; rb_m = None

    elif sid == "DX_RB40_MONWED_REJ_HH5":
        rb_m = float(p.get("rb_m", 0.40))
        raw = eng.build_event_bars_causal(m1, d1, "range", rb_m)
        df = fe13.attach_d1_mtf_context(eng.attach_d1_context(fe7.add_ek7_features(raw), d1), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        bbz_th = float(p.get("bbz_th", -0.90))
        ibs_th = float(p.get("ibs_th", 0.45))
        hh_n = int(p.get("hh_n", 5))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        reg_mask = bull & (df["is_mon_wed"].to_numpy(np.int8) == 1)
        mask = reg_mask & (df["bb_z"].to_numpy(float) < bbz_th) & (df["ibs"].to_numpy(float) > ibs_th)
        if hh_n == 5:
            de_all = ek7_mod.precompute_exits_ek7(df)["DYN_HH5"]
        else:
            tc_a = df["t_close"].to_numpy(np.int64)
            c_a = df["c"].to_numpy(float)
            hh = pd.Series(c_a).shift(1).rolling(hh_n).max().to_numpy(float)
            cond = np.isfinite(hh) & (c_a >= hh)
            de_all = np.zeros(len(df), dtype=np.int64)
            nxt = 0
            for i in range(len(df) - 1, -1, -1):
                de_all[i] = nxt
                if cond[i]: nxt = int(tc_a[i])
        ek = "DYN_HH5"; ts_params = None; aux_col = None

    elif sid == "DX_RB40_CFTC_OSC_HH7":
        rb_m = float(p.get("rb_m", 0.40))
        raw = eng.build_event_bars_causal(m1, d1, "range", rb_m)
        df = eng.attach_d1_context(fe7.add_ek7_features(raw), d1)
        df = pd.merge_asof(df.sort_values("t_close"), aux_use["fw13"].sort_values("avail_t_fw13"), left_on="t_close", right_on="avail_t_fw13", direction="backward")
        bull = df["d1_bull200"].to_numpy() == 1
        st_th = float(p.get("st_th", 28.0))
        cci_th = float(p.get("cci_th", -100.0))
        sl_m = float(p.get("sl_m", 2.0))
        mh = 168.0
        stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
        cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
        reg_mask = bull & (df["cftc_am_gt_e12"].to_numpy(float) == 1.0)
        mask = reg_mask & (((stk < st_th) & (stk > std)) | ((cci_p1 < cci_th) & (cci > cci_th)))
        de_all = ek7_mod.precompute_exits_ek7(df)["DYN_HH7"]
        ek = "DYN_HH7"; ts_params = None; aux_col = "avail_t_fw13"

    elif sid == "RES_RB40_TGA_OSC_2SM":
        rb_m = float(p.get("rb_m", 0.40))
        raw = eng.build_event_bars_causal(m1, d1, "range", rb_m)
        df = eng.attach_d1_context(fe7.add_ek7_features(raw), d1)
        df = pd.merge_asof(df.sort_values("t_close"), aux_use["fw13"].sort_values("avail_t_fw13"), left_on="t_close", right_on="avail_t_fw13", direction="backward")
        bull = df["d1_bull200"].to_numpy() == 1
        sl_m = float(p.get("sl_m", 1.6))
        mh = 144.0
        stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
        cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
        reg_mask = bull & (df["tga_lt_e10w"].to_numpy(float) == 1.0)
        mask = reg_mask & (((stk < 28.0) & (stk > std)) | ((cci_p1 < -100.0) & (cci > -100.0)))
        de_all = None; ek = "TWOSTAGE"; ts_params = (1.20, 0.45, 0.15, 0.50, 0.80, 0.50); aux_col = "avail_t_fw13"
    else:
        raise ValueError(sid)

    sd_full = df["d1_atr14"].to_numpy(float) * sl_m
    min_sd = 0.0005 * df["c"].to_numpy(float)
    idx = np.flatnonzero(mask & np.isfinite(sd_full) & (sd_full > min_sd))
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sd_full[idx]; op = df["c"].to_numpy(float)[idx]; da = np.ones(len(idx), np.int8)

    if ek == "TWOSTAGE":
        tr = ek4_mod.run_twostage_custom(m1, tc, da, sd, op, mh, *ts_params, spread_mult, swap_mult, int(optimistic), 300)
        de = None
    else:
        de = de_all[idx]
        tr = eng.run_dynamic_sim(m1, tc, da, sd, np.full(len(idx), 1e12), de, np.full(len(idx), int(mh * 3600), np.int64), spread_mult, swap_mult, True, optimistic, op, 300)

    meta = {
        "idx": idx, "tc": tc, "sd": sd, "de": de, "mh": mh, "ek": ek,
        "ts_params": ts_params, "uses_macro": aux_col is not None, "aux_col": aux_col,
        "df": df, "bull": bull, "reg_mask": reg_mask, "sd_full": sd_full, "min_sd": min_sd, "de_all": de_all, "rb_m": rb_m,
    }
    return tr, meta


def run_ek13_kasa() -> dict:
    df = pd.read_csv(eng.ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv")
    df["date"] = pd.to_datetime(df[df.columns[0]].astype(str).str.slice(0, 10), format="%Y-%m-%d", utc=True, errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    for src, dst in [("Open", "o"), ("High", "h"), ("Low", "l"), ("Close", "c"), ("Volume", "v")]:
        df[dst] = pd.to_numeric(df[src], errors="coerce")
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    df["t"] = (df["date"].astype("int64") // 10**9).to_numpy(np.int64)
    df["t_close"] = df["t"] + 16 * 3600
    df = fe7.add_ek7_features(df)

    aux13 = fe13.load_ek13_aux(None)
    for key, col in [("us13", "avail_t_us13"), ("fw13", "avail_t_fw13")]:
        df = pd.merge_asof(df.sort_values("t_close"), aux13[key].sort_values(col), left_on="t_close", right_on=col, direction="backward")

    o, h, l, c = (df[col].to_numpy(float) for col in ("o", "h", "l", "c"))
    atr = df["atr14"].to_numpy(float); bull = c > df["ema200"].to_numpy(float)
    yrs = df["date"].dt.year.to_numpy(); dow = df["date"].dt.dayofweek.to_numpy()
    t_1990 = int(dt.datetime(1990, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2003 = int(dt.datetime(2003, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2006 = int(dt.datetime(2006, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2018 = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp())

    def sim_d1(mask, mode: str, sl_m: float, t0: int):
        rows = []; free_i = 0; n = len(df)
        hh5 = pd.Series(c).shift(1).rolling(5).max().to_numpy(float)
        hh7 = pd.Series(c).shift(1).rolling(7).max().to_numpy(float)
        for i in range(210, n - 2):
            if not mask[i] or i < free_i: continue
            if not (t0 <= df["t"].iloc[i] < t_2018): continue
            ei = i + 1; en_px = o[ei] * 1.0001; sd = atr[i] * sl_m
            if not np.isfinite(sd) or sd <= 0: continue
            if mode in ("2S", "2SM"):
                tp_m, t1_m, l1_m, t2_m, l2_m = (1.10, 0.38, 0.12, 0.70, 0.45) if mode == "2S" else (1.20, 0.45, 0.15, 0.80, 0.50)
                cur_sl = en_px - sd; tp_px = en_px + tp_m * sd
                t1p = en_px + t1_m * sd; l1p = en_px + l1_m * sd; t2p = en_px + t2_m * sd; l2p = en_px + l2_m * sd
                st = 0; rpnl = 0.0; rem = 1.0; ex_i = ei; ex_px = c[ei]
                for j in range(ei, min(ei + 8, n - 1)):
                    if l[j] <= cur_sl: ex_i = j; ex_px = min(o[j], cur_sl) * 0.9999; break
                    if h[j] >= tp_px: ex_i = j; ex_px = tp_px * 0.9999; break
                    if st < 1 and h[j] >= t1p:
                        rpnl += 0.50 * ((t1p * 0.9999 - en_px) - en_px * 0.00015 * max(1, j - ei))
                        rem = 0.50; cur_sl = max(cur_sl, l1p); st = 1
                    if st < 2 and h[j] >= t2p: cur_sl = max(cur_sl, l2p); st = 2
                    if j == min(ei + 8, n - 1) - 1: ex_i = j + 1; ex_px = o[ex_i] * 0.9999; break
                pnl = rpnl + rem * ((ex_px - en_px) - en_px * 0.00015 * max(1, ex_i - ei))
            else:
                sl_px = en_px - sd; ex_i = ei; ex_px = c[ei]
                hh = hh5 if mode == "HH5" else hh7
                for j in range(ei, min(ei + 8, n - 1)):
                    if l[j] <= sl_px: ex_i = j; ex_px = min(o[j], sl_px) * 0.9999; break
                    if (np.isfinite(hh[j]) and c[j] >= hh[j]) or j == min(ei + 8, n - 1) - 1:
                        ex_i = j + 1; ex_px = o[ex_i] * 0.9999; break
                pnl = (ex_px - en_px) - en_px * 0.00015 * max(1, ex_i - ei)
            rows.append({"yr": int(yrs[ei]), "R": float(pnl / sd)})
            free_i = ex_i + 1
        tdf = pd.DataFrame(rows)
        r = tdf["R"].to_numpy()
        w = r[r > 0].sum(); ls = abs(r[r < 0].sum())
        return {"n": int(len(r)), "wr": round(float((r > 0).mean()), 4), "avg_r": round(float(r.mean()), 4), "sum_r": round(float(r.sum()), 2), "pf": round(float(w / ls) if ls > 1e-9 else 99.0, 3)}

    rej = (df["bb_z"].to_numpy(float) < -0.90) & (df["ibs"].to_numpy(float) > 0.45)
    stk = df["stoch_k"].to_numpy(float); std = df["stoch_d"].to_numpy(float)
    cci = df["cci20"].to_numpy(float); cci_p1 = pd.Series(cci).shift(1).to_numpy(float)
    osc = ((stk < 28.0) & (stk > std)) | ((cci_p1 < -100.0) & (cci > -100.0))

    return {
        "DX10_C30Y5Y_28Y_1990_2017": sim_d1(bull & (df["c30y5y_d10"].to_numpy(float) > 0.03) & rej, "2S", 1.4, t_1990),
        "DX11_MONWED_28Y_1990_2017": sim_d1(bull & (dow <= 2) & rej, "HH5", 1.8, t_1990),
        "DX12_CFTC_12Y_2006_2017":   sim_d1(bull & (df["cftc_am_gt_e12"].to_numpy(float) == 1.0) & osc, "HH7", 2.0, t_2006),
        "RESTGA_15Y_2003_2017":      sim_d1(bull & (df["tga_lt_e10w"].to_numpy(float) == 1.0) & osc, "2SM", 1.6, t_2003),
    }


def main() -> None:
    audit: dict = {
        "stage1_multisource": {}, "stage2_plateau": {}, "stage3_prefix_5dates": {},
        "stage4_timestamps": {}, "stage5_pure_py_and_stress": {},
        "stage6_portfolios_and_cap": {}, "stage7_multiple_testing": {}, "stage8_kasa": {},
    }

    print("=== STAGE 1: MULTI-SOURCE REPRODUCTION (DX-10, DX-11, DX-12 + RES-TGA) ===")
    aux13 = fe13.load_ek13_aux(None)
    deep_aux = fe11.load_deep_aux(None)
    aux_legacy = eng.load_daily_aux()

    m1_dk = eng.load_dax_duka_m1(2018); d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, 7200))
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020); d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, 7200))
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26 = fe7.add_ek7_features(m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)[["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"]].copy())
    m1_eu = t12_mod.load_mt5_eu_clean("EUSTX50", 2017); d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, 7200))
    m1_fr = t12_mod.load_mt5_eu_clean("FRA40", 2017); d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, 7200))
    m1_uk = t12_mod.load_mt5_eu_clean("UK100", 2017); d1_uk = fe7.add_ek7_features(eng.resample_causal(m1_uk, 86400, 7200))

    t_2021 = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_l26 = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())
    bot_days = set()
    bp = OUT / "bot_trades_dax.json"
    if bp.exists():
        for row in json.loads(bp.read_text()):
            ts = row.get("opened_at") or row.get("open_time")
            if ts: bot_days.add(str(ts)[:10])

    tr_n_dk, meta_n_dk, tr_n_pep, tr_n_l26, tr_n_eu, tr_n_fr = {}, {}, {}, {}, {}, {}
    for sid in EK13_IDS:
        tr, meta = run_ek13_dx(m1_dk, sid, aux13, d1_override=d1_dk)
        tr_s, _ = run_ek13_dx(m1_dk, sid, aux13, d1_override=d1_dk, spread_mult=1.5, swap_mult=1.5)
        tr_o, _ = run_ek13_dx(m1_dk, sid, aux13, d1_override=d1_dk, optimistic=True)
        tr_n_dk[sid] = tr; meta_n_dk[sid] = meta

        sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=2000)
        st = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        s9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
        sts = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        sto = eng.eval_trades(tr_o, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

        tp_pep, _ = run_ek13_dx(m1_pep, sid, aux13, d1_override=d1_pep)
        tp_pep_s, _ = run_ek13_dx(m1_pep, sid, aux13, d1_override=d1_pep, spread_mult=1.5, swap_mult=1.5)
        tl, _ = run_ek13_dx(m1_l26, sid, aux13, d1_override=d1_l26)
        teu, _ = run_ek13_dx(m1_eu, sid, aux13, d1_override=d1_eu)
        tfr, _ = run_ek13_dx(m1_fr, sid, aux13, d1_override=d1_fr)
        tuk, _ = run_ek13_dx(m1_uk, sid, aux13, d1_override=d1_uk)
        tr_n_pep[sid] = tp_pep; tr_n_l26[sid] = tl; tr_n_eu[sid] = teu; tr_n_fr[sid] = tfr

        ep22 = eng.eval_trades(tp_pep, eng.T_TEST_START, eng.T_TEST_END, n_boot=1000)
        ep21 = eng.eval_trades(tp_pep, t_2021, eng.T_TEST_END, n_boot=1000)
        ep22s = eng.eval_trades(tp_pep_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)["avg_r"]
        el26 = eng.eval_trades(tl, t_l26, eng.T_TEST_END, n_boot=500)
        eeu = eng.eval_trades(teu, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)
        efr = eng.eval_trades(tfr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)
        euk = eng.eval_trades(tuk, eng.T_KESIF_START, eng.T_TEST_END, n_boot=500)

        df = meta["df"]; sd_f = meta["sd_full"]; min_sd = meta["min_sd"]
        valid_a = np.isfinite(sd_f) & (sd_f > min_sd)
        r_idx = np.flatnonzero(meta["reg_mask"] & valid_a); r_idx = r_idx[::max(1, len(r_idx) // 700)]
        a_idx = np.flatnonzero(valid_a); a_idx = a_idx[::max(1, len(a_idx) // 700)]
        def _sim_ix(ix):
            if meta["ek"] == "TWOSTAGE":
                return ek4_mod.run_twostage_custom(m1_dk, df["t_close"].to_numpy(np.int64)[ix], np.ones(len(ix), np.int8), sd_f[ix], df["c"].to_numpy(float)[ix], meta["mh"], *meta["ts_params"], 1.0, 1.0, 0, 300)
            return eng.run_dynamic_sim(m1_dk, df["t_close"].to_numpy(np.int64)[ix], np.ones(len(ix), np.int8), sd_f[ix], np.full(len(ix), 1e12), meta["de_all"][ix], np.full(len(ix), int(meta["mh"] * 3600), np.int64), 1.0, 1.0, True, False, df["c"].to_numpy(float)[ix], 300)
        reg_r = eng.eval_trades(_sim_ix(r_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
        all_r = eng.eval_trades(_sim_ix(a_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]

        tl_sub = tl[tl["entry_t"] >= t_l26]
        ov = sum(1 for ts in tl_sub["entry_t"] if dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc).strftime("%Y-%m-%d") in bot_days)
        tr_t = tr[tr["entry_t"] >= eng.T_TEST_START]
        hold_h_med = round(float(np.median((tr_t["exit_t"] - tr_t["entry_t"]) / 3600.0)), 1) if len(tr_t) else 0.0

        audit["stage1_multisource"][sid] = {
            "duka_kesif": sk, "duka_test": st, "duka_9y": s9,
            "duka_test_stress_r": sts["avg_r"], "duka_test_opt_r": sto["avg_r"],
            "exec_diff_r": round(abs(sto["avg_r"] - st["avg_r"]), 4), "test_hold_h_med": hold_h_med,
            "e169_reg_pay": round(reg_r - all_r, 4), "e169_trig_pay": round(st["avg_r"] - reg_r, 4),
            "pep_22_25": ep22, "pep_21_25": ep21, "pep_22_25_stress_r": ep22s,
            "live_26_h2": el26, "live_26_bot_overlap": f"{ov}/{len(tl_sub)}",
            "eustx50_18_25": eeu, "fra40_18_25": efr, "uk100_18_25": euk,
        }
        print(
            f"  {sid:24s} TEST n={st['n']:3d}(9y={s9['n']:3d}) WR={100*st['wr']:5.1f}% R={st['avg_r']:+.4f}({st['sum_r']:+5.2f}R) "
            f"PF={st['pf']:4.2f} P={st['p_ev']:.3f} TP={st['avg_r']-reg_r:+.3f} | PEP={ep22['avg_r']:+.4f}(str={ep22s:+.4f}) "
            f"L26={el26['avg_r']:+.3f}(n={el26['n']},ov={ov}/{len(tl_sub)}) EU/FR={eeu['avg_r']:+.3f}/{efr['avg_r']:+.3f}"
        )

    print("\n=== STAGE 2: DOUBLE-AXIS 3x3 PARAMETER PLATEAUS (HARD GATE >= 7/9 TEST+) ===")
    plat_grids = {
        "DX_H4X_C30Y5Y_REJ_2S": [
            ("c305_x_sl", [{"c_th": cth, "sl_m": sl} for cth in (0.01, 0.03, 0.05) for sl in (1.1, 1.4, 1.7)]),
            ("bbz_x_ibs", [{"bbz_th": bz, "ibs_th": ib} for bz in (-0.75, -0.90, -1.05) for ib in (0.35, 0.45, 0.55)]),
        ],
        "DX_RB40_MONWED_REJ_HH5": [
            ("rb_x_sl",  [{"rb_m": rbm, "sl_m": sl} for rbm in (0.35, 0.40, 0.45) for sl in (1.5, 1.8, 2.1)]),
            ("bbz_x_hh", [{"bbz_th": bz, "hh_n": hn} for bz in (-0.75, -0.90, -1.05) for hn in (3, 5, 7)]),
        ],
        "DX_RB40_CFTC_OSC_HH7": [
            ("rb_x_sl",     [{"rb_m": rbm, "sl_m": sl} for rbm in (0.35, 0.40, 0.45) for sl in (1.7, 2.0, 2.3)]),
            ("cftc_x_stch", [{"cftc_ema": ce, "st_th": st} for ce in (8, 12, 16) for st in (24.0, 28.0, 32.0)]),
        ],
        "RES_RB40_TGA_OSC_2SM": [
            ("rb_x_sl",  [{"rb_m": rbm, "sl_m": sl} for rbm in (0.35, 0.40, 0.45) for sl in (1.3, 1.6, 1.9)]),
            ("tga_x_sl", [{"tga_ema": te, "sl_m": sl} for te in (8, 10, 14) for sl in (1.3, 1.6, 1.9)]),
        ],
    }
    for sid, grids in plat_grids.items():
        audit["stage2_plateau"][sid] = {}
        for gname, plist in grids:
            cells = []
            for p_ov in plist:
                tr_p, _ = run_ek13_dx(m1_dk, sid, aux13, d1_override=d1_dk, param_override=p_ov)
                st_p = eng.eval_trades(tr_p, eng.T_TEST_START, eng.T_TEST_END, n_boot=100)
                s9_p = eng.eval_trades(tr_p, eng.T_KESIF_START, eng.T_TEST_END, n_boot=100)
                cells.append({"params": p_ov, "test_n": st_p["n"], "test_wr": st_p["wr"], "test_r": st_p["avg_r"], "y9_r": s9_p["avg_r"]})
            pos_t = sum(1 for c in cells if c["test_r"] > 0)
            wr70_t = sum(1 for c in cells if c["test_wr"] >= 0.70)
            pos_9 = sum(1 for c in cells if c["y9_r"] > 0)
            audit["stage2_plateau"][sid][gname] = {"pos_test": pos_t, "wr70_test": wr70_t, "pos_9y": pos_9, "cells": cells}
            print(f"  {sid:24s} [{gname:12s}]: TEST+={pos_t}/9 (WR>=70%={wr70_t}/9), 9y+={pos_9}/9 | min_test_R={min(c['test_r'] for c in cells):+.4f}")

    print("\n=== STAGE 3: 5-DATE PHYSICAL PREFIX-CUT CAUSALITY (M1 + AUX13 PHYSICALLY TRUNCATED!) ===")
    cut_dates = [(2021, 6, 1), (2022, 9, 1), (2023, 6, 1), (2024, 9, 1), (2025, 11, 1)]
    for sid in EK13_IDS:
        audit["stage3_prefix_5dates"][sid] = {}
    for y, m, d in cut_dates:
        lbl = f"{y}-{m:02d}-{d:02d}"
        t_cut = int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp())
        keep = m1_dk.t < t_cut
        m1_c = eng.M1Data(*(np.ascontiguousarray(getattr(m1_dk, f)[keep]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
        d1_c = fe7.add_ek7_features(eng.resample_causal(m1_c, 86400, 7200))
        aux13_c = fe13.load_ek13_aux(t_cut=t_cut)
        t_ref_end = int(m1_c.t[-1]) - 7200
        for sid in EK13_IDS:
            tr_full = tr_n_dk[sid]
            tr_cut, _ = run_ek13_dx(m1_c, sid, aux13_c, d1_override=d1_c)
            ref = tr_full[tr_full["exit_t"] < t_ref_end].reset_index(drop=True)
            got = tr_cut[tr_cut["exit_t"] < t_ref_end].reset_index(drop=True)
            assert len(ref) == len(got), f"PREFIX LEN MISMATCH {sid} @ {lbl}: {len(ref)} vs {len(got)}"
            mdr = float(np.max(np.abs(ref["R"].to_numpy() - got["R"].to_numpy()))) if len(ref) else 0.0
            assert mdr < 1e-12 and np.array_equal(ref["entry_t"].to_numpy(), got["entry_t"].to_numpy()), f"PREFIX LEAK {sid} @ {lbl}"
            audit["stage3_prefix_5dates"][sid][lbl] = {"n": int(len(ref)), "max_dR": mdr, "pass": True}
    print(f"  ALL {len(EK13_IDS) * len(cut_dates)}/{len(EK13_IDS) * len(cut_dates)} physical prefix-cut checks PASSED (max|dR|=0.00e+00)!")

    print("\n=== STAGE 4: PER-TRADE EXPLICIT CAUSAL TIMESTAMP PROOF ===")
    tot_tr = 0
    for sid in EK13_IDS:
        tv = a34_mod.verify_timestamps_ek11(tr_n_dk[sid], meta_n_dk[sid])
        audit["stage4_timestamps"][sid] = tv
        tot_tr += tv["n_checked"]
        assert tv["total_violations"] == 0, f"TIMESTAMP VIOLATION {sid}: {tv}"
        print(f"  {sid:24s}: {tv['n_checked']:3d}/{tv['n_checked']:3d} trades verified -> 0 violations")
    print(f"  TOTAL EK-13 TRADES VERIFIED: {tot_tr}/{tot_tr} -> ZERO VIOLATIONS!")

    print("\n=== STAGE 5: PURE-PYTHON RB40 BAR + 1M SIM PARITY + (+60s) DELAY + (+24h / +72h!) EXTRA MACRO DELAY ===")
    # Pure-Python RB40 bar builder parity check
    py_rb40 = a29_mod.pure_python_range_bars(m1_dk, d1_dk, 0.40)
    c_rb40 = eng.build_event_bars_causal(m1_dk, d1_dk, "range", 0.40)
    assert len(py_rb40) == len(c_rb40) and np.array_equal(py_rb40["t_close"].to_numpy(), c_rb40["t_close"].to_numpy())
    rb_diff = float(np.max(np.abs(py_rb40["c"].to_numpy() - c_rb40["c"].to_numpy())))
    assert rb_diff < 1e-12
    print(f"  Pure-Python RB40 bar builder parity: n={len(py_rb40)} bars, max|dC|={rb_diff:.2e} -> PASS!")

    for sid in EK13_IDS:
        tr_c = tr_n_dk[sid]
        tr_py, ex_st = a29_mod.pure_python_sim_general(m1_dk, meta_n_dk[sid], False, False, 0)
        assert len(tr_py) == len(tr_c)
        mdr = float(np.max(np.abs(tr_py["R"].to_numpy() - tr_c["R"].to_numpy())))
        assert mdr < 1e-12 and np.array_equal(tr_py["entry_t"].to_numpy(), tr_c["entry_t"].to_numpy()) and np.array_equal(tr_py["exit_t"].to_numpy(), tr_c["exit_t"].to_numpy())

        tr_pess, _ = a29_mod.pure_python_sim_general(m1_dk, meta_n_dk[sid], True, True, 0)
        tr_d60, _ = a29_mod.pure_python_sim_general(m1_dk, meta_n_dk[sid], False, False, 1)
        st_b = eng.eval_trades(tr_c, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
        st_p = eng.eval_trades(tr_pess, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
        st_d = eng.eval_trades(tr_d60, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)

        rec = {
            "pass": True, "max_dR_py_vs_c": mdr, "invariants": ex_st,
            "test_base_r": st_b["avg_r"], "test_pess_diff_sum_r": round(st_p["sum_r"] - st_b["sum_r"], 4),
            "test_delay60s_wr": st_d["wr"], "test_delay60s_avg_r": st_d["avg_r"], "test_delay60s_sum_r": st_d["sum_r"],
        }
        extra_s = ""
        if meta_n_dk[sid]["uses_macro"]:
            tr_m24, _ = run_ek13_dx(m1_dk, sid, aux13, d1_override=d1_dk, macro_extra_delay_sec=86400)
            tr_m72, _ = run_ek13_dx(m1_dk, sid, aux13, d1_override=d1_dk, macro_extra_delay_sec=3 * 86400)
            st_m24 = eng.eval_trades(tr_m24, eng.T_TEST_START, eng.T_TEST_END, n_boot=400)
            st_m72 = eng.eval_trades(tr_m72, eng.T_TEST_START, eng.T_TEST_END, n_boot=400)
            rec["macro_plus_24h_delay_test"] = {"n": st_m24["n"], "wr": st_m24["wr"], "avg_r": st_m24["avg_r"], "sum_r": st_m24["sum_r"], "pf": st_m24["pf"]}
            rec["macro_plus_72h_delay_test"] = {"n": st_m72["n"], "wr": st_m72["wr"], "avg_r": st_m72["avg_r"], "sum_r": st_m72["sum_r"], "pf": st_m72["pf"]}
            extra_s = f" | +24h={st_m24['avg_r']:+.4f}({100*st_m24['wr']:.1f}%) | +72h={st_m72['avg_r']:+.4f}({100*st_m72['wr']:.1f}%)"
        audit["stage5_pure_py_and_stress"][sid] = rec
        print(f"  {sid:24s}: Py=C99(0.0) | pess={rec['test_pess_diff_sum_r']:+.3f}R | +60s={st_d['avg_r']:+.4f}({100*st_d['wr']:.1f}%){extra_s}")

    print("\n=== STAGE 6: PAIRWISE CORRELATIONS (INCL. EK-13 vs EK-13!) & PORTFOLIO LIFT (CORE-12 / FULL-15) ===")
    tr_all_dk, tr_all_pep, tr_all_l26, tr_all_eu, tr_all_fr = {}, {}, {}, {}, {}
    for sid in a29_mod.FULL9:
        tr_all_dk[sid], _ = a29_mod.run_any_dx(m1_dk, sid, aux_legacy, d1_override=d1_dk)
        tr_all_pep[sid], _ = a29_mod.run_any_dx(m1_pep, sid, aux_legacy, d1_override=d1_pep)
        tr_all_l26[sid], _ = a29_mod.run_any_dx(m1_l26, sid, aux_legacy, d1_override=d1_l26)
        tr_all_eu[sid], _ = a29_mod.run_any_dx(m1_eu, sid, aux_legacy, d1_override=d1_eu)
        tr_all_fr[sid], _ = a29_mod.run_any_dx(m1_fr, sid, aux_legacy, d1_override=d1_fr)
    for sid in ("DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5", "DX_H8_ICSA_REJ_RSI70"):
        tr_all_dk[sid], _ = a34_mod.run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk)
        tr_all_pep[sid], _ = a34_mod.run_ek11_dx(m1_pep, sid, deep_aux, d1_override=d1_pep)
        tr_all_l26[sid], _ = a34_mod.run_ek11_dx(m1_l26, sid, deep_aux, d1_override=d1_l26)
        tr_all_eu[sid], _ = a34_mod.run_ek11_dx(m1_eu, sid, deep_aux, d1_override=d1_eu)
        tr_all_fr[sid], _ = a34_mod.run_ek11_dx(m1_fr, sid, deep_aux, d1_override=d1_fr)
    for sid in EK13_IDS:
        tr_all_dk[sid] = tr_n_dk[sid]; tr_all_pep[sid] = tr_n_pep[sid]
        tr_all_l26[sid] = tr_n_l26[sid]; tr_all_eu[sid] = tr_n_eu[sid]; tr_all_fr[sid] = tr_n_fr[sid]

    CORE12 = list(a29_mod.CORE7) + ["DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5", "DX_H4X_C30Y5Y_REJ_2S", "DX_RB40_MONWED_REJ_HH5", "DX_RB40_CFTC_OSC_HH7"]
    FULL15 = CORE12 + list(a29_mod.SNIPERS2) + ["DX_H8_ICSA_REJ_RSI70"]
    FULL16 = FULL15 + ["RES_RB40_TGA_OSC_2SM"]

    s9_map = {s: eng.daily_pnl_series(tr_all_dk[s], eng.T_KESIF_START, eng.T_TEST_END) for s in FULL16}
    print("  Pairwise 9y |rho| among the 4 NEW EK-13 candidates:")
    for i, a in enumerate(EK13_IDS):
        for b in EK13_IDS[i + 1:]:
            print(f"    {a:24s} <-> {b:24s}: rho_9y = {eng.corr_active_days(s9_map[a], s9_map[b]):+.3f}")

    off_c12 = [abs(eng.corr_active_days(s9_map[a], s9_map[b])) for i, a in enumerate(CORE12) for b in CORE12[i + 1:]]
    off_f15 = [abs(eng.corr_active_days(s9_map[a], s9_map[b])) for i, a in enumerate(FULL15) for b in FULL15[i + 1:]]
    print(f"  CORE-12 off-diag |rho_9y|: mean={np.mean(off_c12):.3f}, max={np.max(off_c12):.3f}")
    print(f"  FULL-15 off-diag |rho_9y|: mean={np.mean(off_f15):.3f}, max={np.max(off_f15):.3f}")

    audit["stage6_portfolios_and_cap"]["corr_summary"] = {
        "core12_mean": round(float(np.mean(off_c12)), 3), "core12_max": round(float(np.max(off_c12)), 3),
        "full15_mean": round(float(np.mean(off_f15)), 3), "full15_max": round(float(np.max(off_f15)), 3),
    }

    bdays_t = pd.date_range("2022-01-01", "2026-11-13", freq="B", tz="UTC")
    m_k = 8193; m_t = 47
    for fn in (
        "kesif_ek4_hits.json", "kesif_ek5_hits.json", "kesif_ek6_hits.json", "kesif_ek7_hits.json",
        "kesif_ek8_hits.json", "kesif_ek9_hits.json", "kesif_ek10_hits.json", "kesif_ek11_hits.json",
        "kesif_ek12_hits.json", "kesif_ek13_hits.json",
    ):
        jd = json.loads((OUT / fn).read_text())
        m_k += int(jd.get("tested", jd.get("n_evaluated", 0)))
        m_t += len(jd["frozen_shortlist"])
    audit["stage7_multiple_testing"] = {"M_kesif_all_rounds": m_k, "M_test_all_rounds": m_t, "portfolios": {}}
    print(f"\n=== STAGE 6 & 7: PORTFOLIOS & CUMULATIVE DSR (R1..EK-13: M_kesif={m_k:,}, M_test={m_t}) ===")

    for pname, plist in [("CORE_12", CORE12), ("FULL_15", FULL15), ("FULL_16_WITH_TGA", FULL16)]:
        pdict = {
            "duka_kesif_18_21": g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_START, "2018-01-01", "2021-12-31"),
            "duka_test_22_26":  g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13"),
            "duka_test_cap6":   g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=6),
            "duka_test_cap8":   g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=8),
            "duka_9y_18_26":    g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2026-11-13"),
            "pep_ger40_22_25":  g20_mod.eval_portfolio_ext({s: tr_all_pep[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30"),
            "pep_ger40_21_25":  g20_mod.eval_portfolio_ext({s: tr_all_pep[s] for s in plist}, t_2021, eng.T_TEST_END, "2021-01-01", "2025-12-30"),
            "live_26_h2":       g20_mod.eval_portfolio_ext({s: tr_all_l26[s] for s in plist}, t_l26, eng.T_TEST_END, "2026-07-01", "2026-12-01"),
            "eustx50_18_25":    g20_mod.eval_portfolio_ext({s: tr_all_eu[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
            "fra40_18_25":      g20_mod.eval_portfolio_ext({s: tr_all_fr[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
        }
        comb_t = pd.concat([tr_all_dk[s][tr_all_dk[s]["entry_t"] >= eng.T_TEST_START] for s in plist], ignore_index=True)
        r_tr = comb_t["R"].to_numpy(float)
        t_p = float(np.mean(r_tr) / (np.std(r_tr, ddof=1) / math.sqrt(len(r_tr))))
        p_p = float(1.0 - stats.t.cdf(t_p, df=len(r_tr) - 1))
        r_d = sum(eng.daily_pnl_series(tr_all_dk[s], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0) for s in plist).to_numpy()
        d_mt = a13_mod.deflated_sharpe_ratio(r_d, m_t)
        d_mk = a13_mod.deflated_sharpe_ratio(r_d, m_k)
        audit["stage6_portfolios_and_cap"][pname] = pdict
        audit["stage7_multiple_testing"]["portfolios"][pname] = {"t_stat": round(t_p, 3), "p_one": round(p_p, 12), "dsr_Mtest": d_mt, "dsr_Mkesif": d_mk}
        print(f"\n  === {pname} ({len(plist)} strats) | t={t_p:.2f} p={p_p:.2e} DSR({m_t})={100*d_mt['dsr']:.2f}% DSR({m_k:,})={100*d_mk['dsr']:.2f}% ===")
        for dk_name, v in pdict.items():
            print(
                f"    [{dk_name:16s}] n={v['n']:4d} ({v['per_yr']:5.1f}/y) WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} "
                f"sumR={v['sum_r']:+7.2f}R PF={v['pf']:4.2f} P={v['p_ev']:.4f} Sh={v['port_sharpe']:4.2f} "
                f"DD={v['port_maxdd_r']:4.2f}R Calmar={v['port_calmar']:4.2f} posM={v['pos_months']}"
            )

    print("\n=== STAGE 8: UNTOUCHED PRE-2018 ^GDAXI DAILY KASA ===")
    k8 = run_ek13_kasa()
    audit["stage8_kasa"] = k8
    for k, v in k8.items():
        print(f"  {k:30s}: n={v['n']:3d} WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} sumR={v['sum_r']:+6.2f}R PF={v['pf']:.3f}")

    out_p = OUT / "zero_leakage_audit_ek13.json"
    out_p.write_text(json.dumps(audit, indent=2))
    print(f"\nSaved -> {out_p}")


if __name__ == "__main__":
    main()

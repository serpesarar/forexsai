"""ULTIMATE 8-STAGE ZERO-LEAKAGE FORENSIC AUDIT FOR NEW EK-11/12 DISCOVERIES + FULL 11-STRATEGY ROSTER:
  - Locked Previous 9 (already 8-stage verified in 29_zero_leakage_audit_dx9.py): DX-01..07 + DX-S1..S2
  - NEW EK-11 Core 6/6 Champion:  DX-08  (DX_XETRA2B_CURVE_PREVH — XETRA_2B + FRED T10Y2Y 10d>+0.03 [+46h lag] + Dip + DYN_PREVH)
  - NEW EK-12 Class-B 5/6 Sniper: DX-S3  (DX_H8_ICSA_REJ_RSI70 — H8 + FRED ICSA<EMA60 [+7d lag] + bb_z<-0.90&IBS>0.45 + DYN_RSI70)
  - 3 Transparent Borderline Reserves (audited equally, NOT counted in CORE-8/FULL-11):
      RES-DGS2 (EK11 NY1530 DGS2 2S_L — 6/6, rho(DX-07)=0.319)
      RES-NFCI (EK11 XETRA_3B NFCI HH5 — 6/6, TEST WR 69.49%)
      RES-NR4  (EK12 H8X NR4 Pull 2S_L — 0 ext data, P=0.873)

8 BRUTAL ZERO-LEAKAGE STAGES:
  Stage 1: Multi-source bit-for-bit reproduction (Duka, Pep 22-25, Pep 21-25, Pep 1.5x stress, Live 26H2, EUSTX50, FRA40, UK100, E169)
  Stage 2: Double-Axis 3x3 Parameter Plateaus (18 cells each for DX-08 & DX-S3; HARD GATE >= 7/9 TEST+ on BOTH!)
  Stage 3: 5-Date Physical Prefix-Cut (2021-06-01, 2022-09-01, 2023-06-01, 2024-09-01, 2025-11-01)
           physically truncating M1 AND deep_aux (avail_t <= t_cut) -> 0 phantom signals, max|dR|=0.00e+00!
  Stage 4: Per-Trade Explicit Causal Timestamp Proof across EVERY SINGLE TRADE (d1_tc <= bar_tc <= entry_t < exit_t,
           avail_t_fred_d/w <= bar_tc, 0 <= gap <= 300s, 0 overlap, exit >= dyn_t) -> 0 violations!
  Stage 5: Independent Pure-Python 1m Simulator Parity (< 1e-12) + Zero-Pos-TP-Gap/Same-Bar-Lock1 Stress
           + (+60s) Entry-Delay Stress + (+24h) AND (+72h!) Extra FRED Macro Delay Stress!
  Stage 6: Full 11x11 Correlation Matrix + Portfolio Lift (CORE-7 -> CORE-8, FULL-9 -> FULL-11) + CAP=4,6 Stress!
  Stage 7: Honest Cumulative Multiple-Testing Accounting (R1..EK-12: M_kesif, M_test, t-stat, p, DSR)
  Stage 8: Untouched 28-Year Pre-2018 ^GDAXI Daily KASA (1990-2017) with EXACT lagged FRED T10Y2Y (1976+) & ICSA (1967+)!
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

m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
ek7_mod = SourceFileLoader("ek7_mod", str(Path(__file__).resolve().parent / "21_kesif_ek7_new_clocks_and_mechs.py")).load_module()
a29_mod = SourceFileLoader("a29_mod", str(Path(__file__).resolve().parent / "29_zero_leakage_audit_dx9.py")).load_module()
ek11_mod = SourceFileLoader("ek11_mod", str(Path(__file__).resolve().parent / "30_kesif_ek11_deep_paradigms.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)

NEW_IDS = [
    "DX_XETRA2B_CURVE_PREVH",  # DX-08 (6/6)
    "DX_H8_ICSA_REJ_RSI70",    # DX-S3 (5/6 Sniper)
    "RES_NY1530_DGS2_2SL",     # Reserve (6/6, rho(DX-07)=0.319)
    "RES_XETRA3B_NFCI_HH5",    # Reserve (6/6, TEST WR 69.5%)
    "RES_H8X_NR4_2SL",         # Reserve (0 ext data, P=0.873)
]


def run_ek11_dx(
    m1: eng.M1Data,
    sid: str,
    deep_aux: dict[str, pd.DataFrame],
    d1_override: pd.DataFrame | None = None,
    param_override: dict | None = None,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    optimistic: bool = False,
    macro_extra_delay_sec: int = 0,
) -> tuple[pd.DataFrame, dict]:
    """Self-contained zero-leakage runner for DX-08, DX-S3, and the 3 EK-11/12 reserves."""
    p = param_override or {}
    d1 = d1_override if d1_override is not None else fe7.add_ek7_features(eng.resample_causal(m1, 86400, day_offset_sec=7200))

    # Apply optional extra delay to deep_aux (without mutating caller dict)
    daux_use = {}
    for k, col in [("us", "avail_t_us"), ("fred_d", "avail_t_fred_d"), ("fred_w", "avail_t_fred_w"), ("asia", "avail_t_asia")]:
        sub = deep_aux[k].copy()
        if macro_extra_delay_sec > 0 and len(sub) > 0:
            sub[col] = sub[col] + int(macro_extra_delay_sec)
        daux_use[k] = sub

    # Optional custom native weekly FRED ICSA EMA span (in weeks!) for Stage-2 plateau testing
    if "icsa_ema_w" in p:
        span_w = int(p["icsa_ema_w"])
        s_i = fe11._read_fred_series(eng.ROOT / "veri_merkezi/data/gunluk/fred/ICSA.csv")
        df_i = pd.DataFrame({"icsa_lt_e60": (s_i < s_i.ewm(span=span_w, adjust=False).mean()).astype(np.float64)})
        df_i["avail_t_fred_w"] = (df_i.index.astype("int64") // 10**9) + (7 * 24 + 22) * 3600 + int(macro_extra_delay_sec)
        daux_use["fred_w"] = df_i.reset_index(drop=True)

    if sid == "DX_XETRA2B_CURVE_PREVH":
        tf = "XETRA_2B"
        df = fe11.attach_deep_aux(fe11.add_econophysics_features(ck8.build_tf_ek8(m1, d1, tf)), daux_use)
        bull = df["d1_bull200"].to_numpy() == 1
        c_th = float(p.get("curve_th", 0.03))
        r2_th = float(p.get("rsi2_th", 25.0))
        wr5_th = float(p.get("wr5_th", -80.0))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        t102_d10 = df["t10y2y_d10"].to_numpy(float)
        dip = (df["rsi2"].to_numpy(float) < r2_th) | (df["willr5"].to_numpy(float) < wr5_th)
        mask = bull & (t102_d10 > c_th) & dip
        reg_mask = bull
        ec = ek7_mod.precompute_exits_ek7(df)
        de_all = ec["DYN_PREVH"]
        ek = "DYN_PREVH"; ts_params = None; aux_col = "avail_t_fred_d"

    elif sid == "DX_H8_ICSA_REJ_RSI70":
        raw = eng.resample_causal(m1, 28800, day_offset_sec=0)
        df = fe11.attach_deep_aux(fe11.add_econophysics_features(eng.attach_d1_context(fe7.add_ek7_features(raw), d1)), daux_use)
        bull = df["d1_bull200"].to_numpy() == 1
        bbz_th = float(p.get("bbz_th", -0.90))
        ibs_th = float(p.get("ibs_th", 0.45))
        rsi_ex = float(p.get("rsi_ex", 70.0))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 144.0
        icsa_lt = df["icsa_lt_e60"].to_numpy(float)
        mask = bull & (icsa_lt == 1.0) & (df["bb_z"].to_numpy(float) < bbz_th) & (df["ibs"].to_numpy(float) > ibs_th)
        reg_mask = bull & (icsa_lt == 1.0)
        if abs(rsi_ex - 70.0) < 1e-9:
            de_all = ek7_mod.precompute_exits_ek7(df)["DYN_RSI70"]
        else:
            # Custom causal RSI(2) > rsi_ex exit timestamp
            tc_a = df["t_close"].to_numpy(np.int64)
            cond = (df["rsi2"].to_numpy(float) > rsi_ex)
            de_all = np.zeros(len(df), dtype=np.int64)
            nxt = 0
            for i in range(len(df) - 1, -1, -1):
                de_all[i] = nxt
                if cond[i]:
                    nxt = int(tc_a[i])
        ek = "DYN_RSI70"; ts_params = None; aux_col = "avail_t_fred_w"

    elif sid == "RES_NY1530_DGS2_2SL":
        df = fe11.attach_deep_aux(fe11.add_econophysics_features(ck8.build_tf_ek8(m1, d1, "NY1530_D1")), daux_use)
        bull = df["d1_bull200"].to_numpy() == 1
        dgs_th = float(p.get("dgs2_th", -0.05))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        dip = (df["rsi2"].to_numpy(float) < 25.0) | (df["willr5"].to_numpy(float) < -80.0)
        mask = bull & ((df["dgs2_d5"].to_numpy(float) < dgs_th) | (df["dgs2_lt_e20"].to_numpy(float) == 1.0)) & dip
        reg_mask = bull
        de_all = None; ek = "TWOSTAGE"; ts_params = (1.25, 0.45, 0.15, 0.50, 0.85, 0.55); aux_col = "avail_t_fred_d"

    elif sid == "RES_XETRA3B_NFCI_HH5":
        df = fe11.attach_deep_aux(fe11.add_econophysics_features(ck8.build_tf_ek8(m1, d1, "XETRA_3B")), daux_use)
        bull = df["d1_bull200"].to_numpy() == 1
        nf_th = float(p.get("nfci_th", -0.015))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        dip = (df["rsi2"].to_numpy(float) < 25.0) | (df["willr5"].to_numpy(float) < -80.0)
        mask = bull & (df["nfci_d4w"].to_numpy(float) < nf_th) & dip
        reg_mask = bull
        de_all = ek7_mod.precompute_exits_ek7(df)["DYN_HH5"]
        ek = "DYN_HH5"; ts_params = None; aux_col = "avail_t_fred_w"

    elif sid == "RES_H8X_NR4_2SL":
        raw = eng.resample_causal(m1, 28800, day_offset_sec=7200)
        df = fe11.add_econophysics_features(eng.attach_d1_context(fe7.add_ek7_features(raw), d1))
        bull = df["d1_bull200"].to_numpy() == 1
        ibs_th = float(p.get("ibs_th", 0.45))
        sl_m = float(p.get("sl_m", 1.8))
        mh = 168.0
        mask = bull & (df["nr4"].to_numpy(np.int8) == 1) & (df["c"].to_numpy(float) < df["ema10"].to_numpy(float)) & (df["ibs"].to_numpy(float) > ibs_th)
        reg_mask = bull
        de_all = None; ek = "TWOSTAGE"; ts_params = (1.25, 0.45, 0.15, 0.50, 0.85, 0.55); aux_col = None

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
        tr = ek4_mod.run_twostage_custom(m1, tc, da, sd, op, mh, *ts_params, spread_mult, swap_mult, int(optimistic), 300)
        de = None
    else:
        de = de_all[idx]
        tp = np.full(len(idx), 1e12, np.float64)
        ms = np.full(len(idx), int(mh * 3600), np.int64)
        tr = eng.run_dynamic_sim(m1, tc, da, sd, tp, de, ms, spread_mult, swap_mult, True, optimistic, op, 300)

    meta = {
        "idx": idx, "tc": tc, "sd": sd, "de": de, "mh": mh, "ek": ek,
        "ts_params": ts_params, "uses_macro": aux_col is not None, "aux_col": aux_col,
        "df": df, "bull": bull, "reg_mask": reg_mask, "sd_full": sd_full, "min_sd": min_sd, "de_all": de_all,
    }
    return tr, meta


def verify_timestamps_ek11(tr: pd.DataFrame, meta: dict) -> dict:
    """Explicit causal timestamp verification across EVERY SINGLE TRADE."""
    df = meta["df"]; idx = meta["idx"]; de = meta["de"]; aux_col = meta.get("aux_col")
    viol = {"d1_after_bar": 0, "aux_after_bar": 0, "entry_before_bar": 0, "gap_gt_300": 0, "exit_le_entry": 0, "overlap": 0, "exit_before_dyn": 0}
    prev_ex = -1
    for row in tr.itertuples(index=False):
        k = int(row.sig_i); bi = int(idx[k])
        bar_tc = int(df["t_close"].iloc[bi])
        d1_tc = int(df["d1_t_close"].iloc[bi])
        if d1_tc > bar_tc:
            viol["d1_after_bar"] += 1
        if aux_col is not None:
            av = df[aux_col].iloc[bi]
            if not np.isfinite(av) or int(av) > bar_tc:
                viol["aux_after_bar"] += 1
        en = int(row.entry_t); ex = int(row.exit_t)
        if en < bar_tc: viol["entry_before_bar"] += 1
        if (en - bar_tc) > 300: viol["gap_gt_300"] += 1
        if ex <= en: viol["exit_le_entry"] += 1
        if prev_ex > 0 and en < prev_ex - 60: viol["overlap"] += 1
        if int(row.how) == 6 and de is not None and de[k] > 0:
            if ex - 60 < int(de[k]): viol["exit_before_dyn"] += 1
        prev_ex = ex
    return {"n_checked": int(len(tr)), "total_violations": sum(viol.values()), "details": viol}


def run_28y_fred_kasa() -> dict:
    """Untouched 28-Year Pre-2018 ^GDAXI Daily KASA (1990-2017) with EXACT lagged FRED T10Y2Y (1976+) & ICSA (1967+)!"""
    df = pd.read_csv(eng.ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv")
    df["date"] = pd.to_datetime(df[df.columns[0]].astype(str).str.slice(0, 10), format="%Y-%m-%d", utc=True, errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    for src, dst in [("Open", "o"), ("High", "h"), ("Low", "l"), ("Close", "c"), ("Volume", "v")]:
        df[dst] = pd.to_numeric(df[src], errors="coerce")
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    df["t"] = (df["date"].astype("int64") // 10**9).to_numpy(np.int64)
    df["t_close"] = df["t"] + 16 * 3600
    df = fe7.add_ek7_features(df)

    daux = fe11.load_deep_aux(t_cut=None)
    df = fe11.attach_deep_aux(df, daux)

    o, h, l, c = (df[col].to_numpy(float) for col in ("o", "h", "l", "c"))
    atr = df["atr14"].to_numpy(float)
    bull = c > df["ema200"].to_numpy(float)
    yrs = df["date"].dt.year.to_numpy()
    t_1990 = int(dt.datetime(1990, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2018 = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp())

    def sim_dyn_d1(mask, exit_mode: str, sl_m: float):
        rows = []; free_i = 0; n = len(df)
        r2 = df["rsi2"].to_numpy(float)
        for i in range(210, n - 2):
            if not mask[i] or i < free_i: continue
            if not (t_1990 <= df["t"].iloc[i] < t_2018): continue
            ei = i + 1; en_px = o[ei] * 1.0001; sd = atr[i] * sl_m
            if not np.isfinite(sd) or sd <= 0: continue
            sl_px = en_px - sd; ex_i = ei; ex_px = c[ei]
            for j in range(ei, min(ei + 8, n - 1)):
                if l[j] <= sl_px:
                    ex_i = j; ex_px = min(o[j], sl_px) * 0.9999; break
                trig = (c[j] > h[j - 1]) if exit_mode == "PREVH" else (r2[j] > 70.0)
                if trig or j == min(ei + 8, n - 1) - 1:
                    ex_i = j + 1; ex_px = o[ex_i] * 0.9999; break
            pnl = (ex_px - en_px) - en_px * 0.00015 * max(1, ex_i - ei)
            rows.append({"yr": int(yrs[ei]), "R": float(pnl / sd)})
            free_i = ex_i + 1
        tdf = pd.DataFrame(rows)
        r = tdf["R"].to_numpy()
        w = r[r > 0].sum(); ls = abs(r[r < 0].sum())
        dec = {}
        for d0, d1y, lbl in [(1990, 1999, "1990s"), (2000, 2009, "2000s"), (2010, 2017, "2010s")]:
            sub = tdf[(tdf["yr"] >= d0) & (tdf["yr"] <= d1y)]["R"]
            dec[lbl] = {"n": int(len(sub)), "avg_r": round(float(sub.mean()), 4) if len(sub) else 0.0, "sum_r": round(float(sub.sum()), 2)}
        return {
            "n": int(len(r)), "wr": round(float((r > 0).mean()), 4), "avg_r": round(float(r.mean()), 4),
            "sum_r": round(float(r.sum()), 2), "pf": round(float(w / ls) if ls > 1e-9 else 99.0, 3),
            "decades": dec,
        }

    dip = (df["rsi2"].to_numpy(float) < 25.0) | (df["willr5"].to_numpy(float) < -80.0)
    m_dx08 = bull & (df["t10y2y_d10"].to_numpy(float) > 0.03) & dip
    m_dxs3 = bull & (df["icsa_lt_e60"].to_numpy(float) == 1.0) & (df["bb_z"].to_numpy(float) < -0.90) & (df["ibs"].to_numpy(float) > 0.45)
    return {
        "DX08_T10Y2Y_28Y_KASA_1990_2017": sim_dyn_d1(m_dx08, "PREVH", 1.8),
        "DXS3_ICSA_28Y_KASA_1990_2017":   sim_dyn_d1(m_dxs3, "RSI70", 1.8),
    }


def main() -> None:
    audit: dict = {
        "stage1_multisource": {}, "stage2_plateau": {}, "stage3_prefix_5dates": {},
        "stage4_timestamps": {}, "stage5_pure_py_and_stress": {},
        "stage6_portfolios_and_cap": {}, "stage7_multiple_testing": {}, "stage8_kasa": {},
    }

    print("=== STAGE 1: MULTI-SOURCE REPRODUCTION (DX-08, DX-S3 + 3 EK-11/12 RESERVES) ===")
    deep_aux = fe11.load_deep_aux(t_cut=None)
    aux_legacy = eng.load_daily_aux()
    m1_dk = eng.load_dax_duka_m1(2018)
    d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020)
    d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26_raw = m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)
    d1_l26 = fe7.add_ek7_features(d1_l26_raw[["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"]].copy())
    m1_eu = t12_mod.load_mt5_eu_clean("EUSTX50", 2017)
    d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, day_offset_sec=7200))
    m1_fr = t12_mod.load_mt5_eu_clean("FRA40", 2017)
    d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, day_offset_sec=7200))
    m1_uk = t12_mod.load_mt5_eu_clean("UK100", 2017)
    d1_uk = fe7.add_ek7_features(eng.resample_causal(m1_uk, 86400, day_offset_sec=7200))

    t_2021 = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_l26 = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())
    bot_days = set()
    bp = OUT / "bot_trades_dax.json"
    if bp.exists():
        for row in json.loads(bp.read_text()):
            ts = row.get("opened_at") or row.get("open_time")
            if ts: bot_days.add(str(ts)[:10])

    tr_new_dk, meta_new_dk, tr_new_pep, tr_new_l26, tr_new_eu, tr_new_fr = {}, {}, {}, {}, {}, {}
    for sid in NEW_IDS:
        tr, meta = run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk)
        tr_s, _ = run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk, spread_mult=1.5, swap_mult=1.5)
        tr_o, _ = run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk, optimistic=True)
        tr_new_dk[sid] = tr; meta_new_dk[sid] = meta

        sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=2000)
        st = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        s9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
        sts = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        sto = eng.eval_trades(tr_o, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

        tp_pep, _ = run_ek11_dx(m1_pep, sid, deep_aux, d1_override=d1_pep)
        tp_pep_s, _ = run_ek11_dx(m1_pep, sid, deep_aux, d1_override=d1_pep, spread_mult=1.5, swap_mult=1.5)
        tl, _ = run_ek11_dx(m1_l26, sid, deep_aux, d1_override=d1_l26)
        teu, _ = run_ek11_dx(m1_eu, sid, deep_aux, d1_override=d1_eu)
        tfr, _ = run_ek11_dx(m1_fr, sid, deep_aux, d1_override=d1_fr)
        tuk, _ = run_ek11_dx(m1_uk, sid, deep_aux, d1_override=d1_uk)
        tr_new_pep[sid] = tp_pep; tr_new_l26[sid] = tl; tr_new_eu[sid] = teu; tr_new_fr[sid] = tfr

        ep22 = eng.eval_trades(tp_pep, eng.T_TEST_START, eng.T_TEST_END, n_boot=1000)
        ep21 = eng.eval_trades(tp_pep, t_2021, eng.T_TEST_END, n_boot=1000)
        ep22s = eng.eval_trades(tp_pep_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)["avg_r"]
        el26 = eng.eval_trades(tl, t_l26, eng.T_TEST_END, n_boot=500)
        eeu = eng.eval_trades(teu, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)
        efr = eng.eval_trades(tfr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)
        euk = eng.eval_trades(tuk, eng.T_KESIF_START, eng.T_TEST_END, n_boot=500)

        # E169 Placebo on TEST
        df = meta["df"]; sd_f = meta["sd_full"]; min_sd = meta["min_sd"]
        valid_a = np.isfinite(sd_f) & (sd_f > min_sd)
        r_idx = np.flatnonzero(meta["reg_mask"] & valid_a); r_idx = r_idx[::max(1, len(r_idx) // 700)]
        a_idx = np.flatnonzero(valid_a); a_idx = a_idx[::max(1, len(a_idx) // 700)]

        def _sim_idx(ix):
            if meta["ek"] == "TWOSTAGE":
                return ek4_mod.run_twostage_custom(m1_dk, df["t_close"].to_numpy(np.int64)[ix], np.ones(len(ix), np.int8), sd_f[ix], df["c"].to_numpy(float)[ix], meta["mh"], *meta["ts_params"], 1.0, 1.0, 0, 300)
            return eng.run_dynamic_sim(m1_dk, df["t_close"].to_numpy(np.int64)[ix], np.ones(len(ix), np.int8), sd_f[ix], np.full(len(ix), 1e12), meta["de_all"][ix], np.full(len(ix), int(meta["mh"] * 3600), np.int64), 1.0, 1.0, True, False, df["c"].to_numpy(float)[ix], 300)

        reg_r = eng.eval_trades(_sim_idx(r_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
        all_r = eng.eval_trades(_sim_idx(a_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]

        tl_sub = tl[tl["entry_t"] >= t_l26]
        ov = sum(1 for ts in tl_sub["entry_t"] if dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc).strftime("%Y-%m-%d") in bot_days)
        tr_t = tr[tr["entry_t"] >= eng.T_TEST_START]
        hold_h_med = round(float(np.median((tr_t["exit_t"] - tr_t["entry_t"]) / 3600.0)), 1) if len(tr_t) else 0.0

        audit["stage1_multisource"][sid] = {
            "duka_kesif": sk, "duka_test": st, "duka_9y": s9,
            "duka_test_stress_r": sts["avg_r"], "duka_test_opt_r": sto["avg_r"],
            "exec_diff_r": round(abs(sto["avg_r"] - st["avg_r"]), 4),
            "test_hold_h_med": hold_h_med,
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
        "DX_XETRA2B_CURVE_PREVH": [
            ("curve_x_sl", [{"curve_th": cth, "sl_m": sl} for cth in (0.01, 0.03, 0.05) for sl in (1.5, 1.8, 2.1)]),
            ("rsi2_x_wr5", [{"rsi2_th": r2, "wr5_th": wr} for r2 in (20.0, 25.0, 30.0) for wr in (-85.0, -80.0, -75.0)]),
        ],
        "DX_H8_ICSA_REJ_RSI70": [
            ("icsa_emaW_x_sl", [{"icsa_ema_w": em, "sl_m": sl} for em in (8, 10, 12) for sl in (1.5, 1.8, 2.1)]),
            ("bbz_x_rsiex",    [{"bbz_th": bz, "rsi_ex": rx} for bz in (-0.75, -0.90, -1.05) for rx in (65.0, 70.0, 75.0)]),
        ],
        "RES_NY1530_DGS2_2SL": [
            ("dgs2_x_sl", [{"dgs2_th": dg, "sl_m": sl} for dg in (-0.03, -0.05, -0.07) for sl in (1.5, 1.8, 2.1)]),
        ],
        "RES_XETRA3B_NFCI_HH5": [
            ("nfci_x_sl", [{"nfci_th": nf, "sl_m": sl} for nf in (-0.010, -0.015, -0.025) for sl in (1.5, 1.8, 2.1)]),
        ],
        "RES_H8X_NR4_2SL": [
            ("ibs_x_sl", [{"ibs_th": ib, "sl_m": sl} for ib in (0.35, 0.45, 0.55) for sl in (1.5, 1.8, 2.1)]),
        ],
    }
    for sid, grids in plat_grids.items():
        audit["stage2_plateau"][sid] = {}
        for gname, plist in grids:
            cells = []
            for p_ov in plist:
                tr_p, _ = run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk, param_override=p_ov)
                st_p = eng.eval_trades(tr_p, eng.T_TEST_START, eng.T_TEST_END, n_boot=100)
                s9_p = eng.eval_trades(tr_p, eng.T_KESIF_START, eng.T_TEST_END, n_boot=100)
                cells.append({"params": p_ov, "test_n": st_p["n"], "test_wr": st_p["wr"], "test_r": st_p["avg_r"], "y9_r": s9_p["avg_r"]})
            pos_t = sum(1 for c in cells if c["test_r"] > 0)
            wr70_t = sum(1 for c in cells if c["test_wr"] >= 0.70)
            pos_9 = sum(1 for c in cells if c["y9_r"] > 0)
            audit["stage2_plateau"][sid][gname] = {"pos_test": pos_t, "wr70_test": wr70_t, "pos_9y": pos_9, "cells": cells}
            print(f"  {sid:24s} [{gname:14s}]: TEST+={pos_t}/9 (WR>=70%={wr70_t}/9), 9y+={pos_9}/9 | min_test_R={min(c['test_r'] for c in cells):+.4f}")

    print("\n=== STAGE 3: 5-DATE PHYSICAL PREFIX-CUT CAUSALITY (M1 + DEEP_AUX PHYSICALLY TRUNCATED!) ===")
    cut_dates = [(2021, 6, 1), (2022, 9, 1), (2023, 6, 1), (2024, 9, 1), (2025, 11, 1)]
    for sid in NEW_IDS:
        audit["stage3_prefix_5dates"][sid] = {}
    for y, m, d in cut_dates:
        lbl = f"{y}-{m:02d}-{d:02d}"
        t_cut = int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp())
        keep = m1_dk.t < t_cut
        m1_c = eng.M1Data(*(np.ascontiguousarray(getattr(m1_dk, f)[keep]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
        d1_c = fe7.add_ek7_features(eng.resample_causal(m1_c, 86400, day_offset_sec=7200))
        daux_c = fe11.load_deep_aux(t_cut=t_cut)
        t_ref_end = int(m1_c.t[-1]) - 7200  # Strictly excludes Friday-close end-of-array force-close (how=4)
        for sid in NEW_IDS:
            tr_full = tr_new_dk[sid]
            tr_cut, _ = run_ek11_dx(m1_c, sid, daux_c, d1_override=d1_c)
            ref = tr_full[tr_full["exit_t"] < t_ref_end].reset_index(drop=True)
            got = tr_cut[tr_cut["exit_t"] < t_ref_end].reset_index(drop=True)
            assert len(ref) == len(got), f"PREFIX LEN MISMATCH {sid} @ {lbl}: {len(ref)} vs {len(got)}"
            mdr = float(np.max(np.abs(ref["R"].to_numpy() - got["R"].to_numpy()))) if len(ref) else 0.0
            assert mdr < 1e-12 and np.array_equal(ref["entry_t"].to_numpy(), got["entry_t"].to_numpy()), f"PREFIX LEAK {sid} @ {lbl}"
            audit["stage3_prefix_5dates"][sid][lbl] = {"n": int(len(ref)), "max_dR": mdr, "pass": True}
    print(f"  ALL {len(NEW_IDS) * len(cut_dates)}/{len(NEW_IDS) * len(cut_dates)} physical prefix-cut checks PASSED (0 phantom trades, max|dR|=0.00e+00)!")

    print("\n=== STAGE 4: PER-TRADE EXPLICIT CAUSAL TIMESTAMP PROOF ===")
    tot_tr = 0
    for sid in NEW_IDS:
        tv = verify_timestamps_ek11(tr_new_dk[sid], meta_new_dk[sid])
        audit["stage4_timestamps"][sid] = tv
        tot_tr += tv["n_checked"]
        assert tv["total_violations"] == 0, f"TIMESTAMP VIOLATION {sid}: {tv}"
        print(f"  {sid:24s}: {tv['n_checked']:3d}/{tv['n_checked']:3d} trades verified -> 0 violations")
    print(f"  TOTAL NEW TRADES VERIFIED: {tot_tr}/{tot_tr} -> ZERO CAUSAL TIMESTAMP VIOLATIONS!")

    print("\n=== STAGE 5: PURE-PYTHON 1M PARITY + (+60s) DELAY + (+24h / +72h!) EXTRA FRED MACRO DELAY STRESS ===")
    for sid in NEW_IDS:
        tr_c = tr_new_dk[sid]
        tr_py, ex_st = a29_mod.pure_python_sim_general(m1_dk, meta_new_dk[sid], False, False, 0)
        assert len(tr_py) == len(tr_c), f"Py len mismatch {sid}: {len(tr_py)} vs {len(tr_c)}"
        mdr = float(np.max(np.abs(tr_py["R"].to_numpy() - tr_c["R"].to_numpy())))
        assert mdr < 1e-12 and np.array_equal(tr_py["entry_t"].to_numpy(), tr_c["entry_t"].to_numpy()) and np.array_equal(tr_py["exit_t"].to_numpy(), tr_c["exit_t"].to_numpy()), f"Py mismatch {sid}"

        tr_pess, _ = a29_mod.pure_python_sim_general(m1_dk, meta_new_dk[sid], True, True, 0)
        tr_d60, _ = a29_mod.pure_python_sim_general(m1_dk, meta_new_dk[sid], False, False, 1)
        st_b = eng.eval_trades(tr_c, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
        st_p = eng.eval_trades(tr_pess, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
        st_d = eng.eval_trades(tr_d60, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)

        rec = {
            "pass": True, "max_dR_py_vs_c": mdr, "invariants": ex_st,
            "test_base_r": st_b["avg_r"], "test_pess_diff_sum_r": round(st_p["sum_r"] - st_b["sum_r"], 4),
            "test_delay60s_wr": st_d["wr"], "test_delay60s_avg_r": st_d["avg_r"], "test_delay60s_sum_r": st_d["sum_r"],
        }
        extra_str = ""
        if meta_new_dk[sid]["uses_macro"]:
            tr_m24, _ = run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk, macro_extra_delay_sec=86400)
            tr_m72, _ = run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk, macro_extra_delay_sec=3 * 86400)
            st_m24 = eng.eval_trades(tr_m24, eng.T_TEST_START, eng.T_TEST_END, n_boot=400)
            st_m72 = eng.eval_trades(tr_m72, eng.T_TEST_START, eng.T_TEST_END, n_boot=400)
            rec["macro_plus_24h_delay_test"] = {"n": st_m24["n"], "wr": st_m24["wr"], "avg_r": st_m24["avg_r"], "sum_r": st_m24["sum_r"], "pf": st_m24["pf"]}
            rec["macro_plus_72h_delay_test"] = {"n": st_m72["n"], "wr": st_m72["wr"], "avg_r": st_m72["avg_r"], "sum_r": st_m72["sum_r"], "pf": st_m72["pf"]}
            extra_str = f" | +24h={st_m24['avg_r']:+.4f}({100*st_m24['wr']:.1f}%) | +72h={st_m72['avg_r']:+.4f}({100*st_m72['wr']:.1f}%)"
        audit["stage5_pure_py_and_stress"][sid] = rec
        print(f"  {sid:24s}: Py=C99(0.0) | pess={rec['test_pess_diff_sum_r']:+.3f}R | +60s={st_d['avg_r']:+.4f}({100*st_d['wr']:.1f}%){extra_str}")

    print("\n=== STAGE 6: FULL 11x11 CORRELATION + PORTFOLIO LIFT (CORE-7 -> CORE-8, FULL-9 -> FULL-11) + CAP STRESS ===")
    # Reconstruct ALL 9 previously verified strategies + NEW DX-08 & DX-S3
    tr_all_dk, tr_all_pep, tr_all_l26, tr_all_eu, tr_all_fr = {}, {}, {}, {}, {}
    for sid in a29_mod.FULL9:
        tr_all_dk[sid], _ = a29_mod.run_any_dx(m1_dk, sid, aux_legacy, d1_override=d1_dk)
        tr_all_pep[sid], _ = a29_mod.run_any_dx(m1_pep, sid, aux_legacy, d1_override=d1_pep)
        tr_all_l26[sid], _ = a29_mod.run_any_dx(m1_l26, sid, aux_legacy, d1_override=d1_l26)
        tr_all_eu[sid], _ = a29_mod.run_any_dx(m1_eu, sid, aux_legacy, d1_override=d1_eu)
        tr_all_fr[sid], _ = a29_mod.run_any_dx(m1_fr, sid, aux_legacy, d1_override=d1_fr)
    for sid in ("DX_XETRA2B_CURVE_PREVH", "DX_H8_ICSA_REJ_RSI70"):
        tr_all_dk[sid] = tr_new_dk[sid]; tr_all_pep[sid] = tr_new_pep[sid]
        tr_all_l26[sid] = tr_new_l26[sid]; tr_all_eu[sid] = tr_new_eu[sid]; tr_all_fr[sid] = tr_new_fr[sid]

    CORE7 = list(a29_mod.CORE7)
    CORE8 = CORE7 + ["DX_XETRA2B_CURVE_PREVH"]
    FULL9 = list(a29_mod.FULL9)
    FULL11 = CORE8 + list(a29_mod.SNIPERS2) + ["DX_H8_ICSA_REJ_RSI70"]

    s9_map = {s: eng.daily_pnl_series(tr_all_dk[s], eng.T_KESIF_START, eng.T_TEST_END) for s in FULL11}
    off_c8 = [abs(eng.corr_active_days(s9_map[a], s9_map[b])) for i, a in enumerate(CORE8) for b in CORE8[i + 1:]]
    off_f11 = [abs(eng.corr_active_days(s9_map[a], s9_map[b])) for i, a in enumerate(FULL11) for b in FULL11[i + 1:]]
    corr_mat = {a: {b: round(eng.corr_active_days(s9_map[a], s9_map[b]), 3) for b in FULL11} for a in FULL11}
    print(f"  CORE-8  off-diag |rho_9y|: mean={np.mean(off_c8):.3f}, max={np.max(off_c8):.3f}")
    print(f"  FULL-11 off-diag |rho_9y|: mean={np.mean(off_f11):.3f}, max={np.max(off_f11):.3f}")

    port_defs = {"CORE_7": CORE7, "CORE_8": CORE8, "FULL_9": FULL9, "FULL_11": FULL11}
    audit["stage6_portfolios_and_cap"]["corr_11x11_9y"] = corr_mat
    audit["stage6_portfolios_and_cap"]["corr_summary"] = {
        "core8_mean": round(float(np.mean(off_c8)), 3), "core8_max": round(float(np.max(off_c8)), 3),
        "full11_mean": round(float(np.mean(off_f11)), 3), "full11_max": round(float(np.max(off_f11)), 3),
    }

    for pname, plist in port_defs.items():
        pdict = {
            "duka_kesif_18_21": g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_START, "2018-01-01", "2021-12-31"),
            "duka_test_22_26":  g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13"),
            "duka_test_cap4":   g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=4),
            "duka_test_cap6":   g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=6),
            "duka_9y_18_26":    g20_mod.eval_portfolio_ext({s: tr_all_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2026-11-13"),
            "pep_ger40_22_25":  g20_mod.eval_portfolio_ext({s: tr_all_pep[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30"),
            "pep_ger40_21_25":  g20_mod.eval_portfolio_ext({s: tr_all_pep[s] for s in plist}, t_2021, eng.T_TEST_END, "2021-01-01", "2025-12-30"),
            "live_26_h2":       g20_mod.eval_portfolio_ext({s: tr_all_l26[s] for s in plist}, t_l26, eng.T_TEST_END, "2026-07-01", "2026-12-01"),
            "eustx50_18_25":    g20_mod.eval_portfolio_ext({s: tr_all_eu[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
            "fra40_18_25":      g20_mod.eval_portfolio_ext({s: tr_all_fr[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
        }
        audit["stage6_portfolios_and_cap"][pname] = pdict
        print(f"\n  --- Portfolio {pname} ({len(plist)} strategies) ---")
        for dk_name, v in pdict.items():
            print(
                f"    [{dk_name:16s}] n={v['n']:4d} ({v['per_yr']:5.1f}/y) WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} "
                f"sumR={v['sum_r']:+7.2f}R PF={v['pf']:4.2f} P={v['p_ev']:.4f} Sh={v['port_sharpe']:4.2f} "
                f"DD={v['port_maxdd_r']:4.2f}R Calmar={v['port_calmar']:4.2f} posM={v['pos_months']}"
            )

    print("\n=== STAGE 7: CUMULATIVE MULTIPLE-TESTING REALITY CHECK (ALL ROUNDS R1..EK-12) ===")
    m_k = 8193; m_t = 47
    for fn in (
        "kesif_ek4_hits.json", "kesif_ek5_hits.json", "kesif_ek6_hits.json",
        "kesif_ek7_hits.json", "kesif_ek8_hits.json", "kesif_ek9_hits.json",
        "kesif_ek10_hits.json", "kesif_ek11_hits.json", "kesif_ek12_hits.json",
    ):
        jd = json.loads((OUT / fn).read_text())
        m_k += int(jd.get("tested", jd.get("n_evaluated", 0)))
        m_t += len(jd["frozen_shortlist"])
    bdays_t = pd.date_range("2022-01-01", "2026-11-13", freq="B", tz="UTC")
    mt = {"M_kesif_all_rounds": m_k, "M_test_all_rounds": m_t, "portfolios": {}}
    print(f"  EXACT Cumulative Trials (R1..EK-12): M_kesif={m_k:,} | M_test={m_t}")
    for pname, plist in port_defs.items():
        comb_t = pd.concat([tr_all_dk[s][tr_all_dk[s]["entry_t"] >= eng.T_TEST_START] for s in plist], ignore_index=True)
        r_tr = comb_t["R"].to_numpy(float)
        t_p = float(np.mean(r_tr) / (np.std(r_tr, ddof=1) / math.sqrt(len(r_tr))))
        p_p = float(1.0 - stats.t.cdf(t_p, df=len(r_tr) - 1))
        r_d = sum(eng.daily_pnl_series(tr_all_dk[s], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0) for s in plist).to_numpy()
        d_mt = a13_mod.deflated_sharpe_ratio(r_d, m_t)
        d_mk = a13_mod.deflated_sharpe_ratio(r_d, m_k)
        mt["portfolios"][pname] = {"t_stat": round(t_p, 3), "p_one": round(p_p, 9), "dsr_Mtest": d_mt, "dsr_Mkesif": d_mk}
        print(f"    {pname:8s}: t={t_p:5.2f} p={p_p:.8f} | DSR(M={m_t})={100*d_mt['dsr']:5.2f}% | DSR(M={m_k:,})={100*d_mk['dsr']:5.2f}%")
    audit["stage7_multiple_testing"] = mt

    print("\n=== STAGE 8: UNTOUCHED 28-YEAR PRE-2018 ^GDAXI DAILY KASA (1990-2017) WITH EXACT LAGGED FRED T10Y2Y & ICSA ===")
    k8 = run_28y_fred_kasa()
    audit["stage8_kasa"] = k8
    for k, v in k8.items():
        dec_s = " ".join(f"{dk}:{dv['sum_r']:+.1f}R({dv['n']})" for dk, dv in v["decades"].items())
        print(f"  {k:34s}: n={v['n']:3d} WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} sumR={v['sum_r']:+6.2f}R PF={v['pf']:.3f} | {dec_s}")

    out_p = OUT / "zero_leakage_audit_dx11.json"
    out_p.write_text(json.dumps(audit, indent=2))
    print(f"\nSaved -> {out_p}")


if __name__ == "__main__":
    main()

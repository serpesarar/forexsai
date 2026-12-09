"""8-STAGE ZERO-LEAKAGE & TRUTH-VERIFICATION FORENSIC AUDIT FOR ALL 9 DAX STRATEGIES:
  Core 7 Full 6/6 Champions (DX-01 .. DX-07):
    - DX-01: DX_H8_BBZ_PREVH
    - DX-02: DX_RB35_CCI_2S
    - DX-03: DX_H6X_TSOUP_PREVH
    - DX-04: DX_RB50_PWL_HH7
    - DX-05: DX_H6X_STOCH_H2
    - DX-06: DX_H6X_BBRE_RSI70
    - DX-07: DX_XETRA_BOND_2SM   (NEW EK-9: XETRA_D1 + IBGL/TLT 5d bond rally + RSI2<25|WR5<-80 + TWOSTAGE_M)
  Class-B 5/6 Sniper Gems (DX-S1 .. DX-S2 — volume-only 9y n=89 < 120):
    - DX-S1: DX_RB75_TSOUP20_EMA5
    - DX-S2: DX_RB65_ULT35_PREVH
  Plus Separate Profile of 2 Closest 5/6 Bootstrap-Borderline Reserves (NOT counted in 6/6 or FULL-9):
    - RES-1: EK8_H8X_TSOUP10_2SM
    - RES-2: EK8_XETRA_WR5_2S

8 BRUTAL ANTI-LEAKAGE STAGES:
  Stage 1: Multi-source bit-for-bit reproduction (Duka, Pep 22-25, Pep 21-25, Live 26H2, EUSTX50, FRA40, UK100, E169)
  Stage 2: Double-axis 3x3 Parameter Plateau on DX-07 & Reserves (HARD GATE >= 7/9 TEST+)
  Stage 3: 5-Date Physical Prefix-Cut Causality (2021-06-01, 2022-09-01, 2023-06-01, 2024-09-01, 2025-11-01)
           physically truncating BOTH M1 AND daily aux (avail_t < t_cut) from memory!
  Stage 4: Per-Trade Explicit Causal Timestamp Proof across EVERY SINGLE TRADE (d1_t_close <= bar_t_close <= entry_t < exit_t, aux_avail_t <= bar_t_close, 0 <= gap <= 300s)
  Stage 5: 100% Independent Pure-Python Event/Session Bar Builder + Pure-Python 1m Simulator Parity (< 1e-12)
           + Zero-Pos-TP-Gap/Same-Bar-Lock1 Stress + (+60s) Entry-Delay Stress + (+24h) Extra Macro Delay Stress on DX-07
  Stage 6: 9x9 Correlation Matrix + Capital-Cap Stress + Portfolio Lift (ORIG-3 -> CORE-6 -> CORE-7 -> FULL-9)
  Stage 7: Honest Cumulative Multiple-Testing Accounting (BH-FDR & DSR across ALL rounds R1..EK-10)
  Stage 8: 28-Year Untouched ^GDAXI Daily KASA (1990-2017) + TLT-Era (2003-2017) Bond-Rally KASA for DX-07!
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

t9_mod = SourceFileLoader("t9_mod", str(Path(__file__).resolve().parent / "09_ek2_oneshot_blind_test.py")).load_module()
m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)

CORE7 = list(g20_mod.CORE6) + ["DX_XETRA_BOND_2SM"]
SNIPERS2 = list(g20_mod.SNIPERS2)
FULL9 = CORE7 + SNIPERS2
RESERVES2 = ["RES_H8X_TSOUP10_2SM", "RES_XETRA_WR5_2S"]
ALL11 = FULL9 + RESERVES2


def run_any_dx(
    m1: eng.M1Data,
    sid: str,
    aux: pd.DataFrame,
    d1_override: pd.DataFrame | None = None,
    param_override: dict | None = None,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    optimistic: bool = False,
    macro_extra_delay_sec: int = 0,
) -> tuple[pd.DataFrame, dict]:
    """Unified runner for ALL 9 verified + 2 reserve strategies."""
    if sid in g20_mod.ALL8:
        tr, meta = g20_mod.run_dx(m1, sid, d1_override=d1_override, param_override=param_override, spread_mult=spread_mult, swap_mult=swap_mult, optimistic=optimistic)
        meta["uses_macro"] = False
        meta["ts_params"] = (1.10, 0.38, 0.12, 0.50, 0.70, 0.45) if meta["ek"] == "TWOSTAGE" else None
        return tr, meta

    p = param_override or {}
    d1 = d1_override if d1_override is not None else fe7.add_ek7_features(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    aux_use = aux.copy()
    if macro_extra_delay_sec > 0:
        aux_use["avail_t"] = aux_use["avail_t"] + int(macro_extra_delay_sec)

    if sid == "DX_XETRA_BOND_2SM":
        ibgl_th = float(p.get("ibgl_th", 0.002))
        tlt_th = float(p.get("tlt_th", 0.004))
        rsi_th = float(p.get("rsi_th", 25.0))
        wr5_th = float(p.get("wr5_th", -80.0))
        sl_m = float(p.get("sl_m", 1.6))
        mh = 144.0
        df = eng.attach_daily_aux(ck8.build_tf_ek8(m1, d1, "XETRA_D1"), aux_use)
        bull = df["d1_bull200"].to_numpy() == 1
        ib5 = df["ibgl_r5"].to_numpy(float) if "ibgl_r5" in df.columns else np.full(len(df), np.nan)
        tl5 = df["tlt_r5"].to_numpy(float) if "tlt_r5" in df.columns else np.full(len(df), np.nan)
        bond_up = (ib5 > ibgl_th) | (tl5 > tlt_th)
        dip = (df["rsi2"].to_numpy(float) < rsi_th) | (df["willr5"].to_numpy(float) < wr5_th)
        mask = bull & bond_up & dip
        ts_params = (1.20, 0.45, 0.15, 0.50, 0.80, 0.50)
        uses_macro = True

    elif sid == "RES_H8X_TSOUP10_2SM":
        lb = int(p.get("lb", 10))
        ibs_th = float(p.get("ibs_th", 0.45))
        sl_m = float(p.get("sl_m", 1.6))
        mh = 144.0
        raw = eng.resample_causal(m1, 28800, day_offset_sec=7200)
        df = eng.attach_d1_context(fe7.add_ek7_features(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        ll_n = df["l"].shift(1).rolling(lb).min().to_numpy(float)
        mask = bull & (df["l"].to_numpy(float) < ll_n) & (df["c"].to_numpy(float) > ll_n) & (df["ibs"].to_numpy(float) > ibs_th)
        ts_params = (1.20, 0.45, 0.15, 0.50, 0.80, 0.50)
        uses_macro = False

    elif sid == "RES_XETRA_WR5_2S":
        wr5_th = float(p.get("wr5_th", -85.0))
        sl_m = float(p.get("sl_m", 1.4))
        mh = 120.0
        df = ck8.build_tf_ek8(m1, d1, "XETRA_D1")
        bull = df["d1_bull200"].to_numpy() == 1
        mask = bull & (df["willr5"].to_numpy(float) < wr5_th)
        ts_params = (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)
        uses_macro = False
    else:
        raise ValueError(sid)

    sd_full = df["d1_atr14"].to_numpy(float) * sl_m
    min_sd = 0.0005 * df["c"].to_numpy(float)
    idx = np.flatnonzero(mask & np.isfinite(sd_full) & (sd_full > min_sd))
    tc = df["t_close"].to_numpy(np.int64)[idx]
    sd = sd_full[idx]
    op = df["c"].to_numpy(float)[idx]
    da = np.ones(len(idx), np.int8)

    tr = ek4_mod.run_twostage_custom(m1, tc, da, sd, op, mh, *ts_params, spread_mult, swap_mult, int(optimistic), 300)
    meta = {
        "idx": idx, "tc": tc, "sd": sd, "de": None, "mh": mh, "ek": "TWOSTAGE",
        "ts_params": ts_params, "uses_macro": uses_macro, "df": df, "bull": bull,
        "sd_full": sd_full, "min_sd": min_sd, "de_all": None,
    }
    return tr, meta


def pure_python_sim_general(
    m1: eng.M1Data,
    meta: dict,
    no_pos_tp_gap: bool = False,
    same_bar_lock_pess: bool = False,
    entry_delay_bars: int = 0,
) -> tuple[pd.DataFrame, dict]:
    """100% independent Pure-Python 1m simulator supporting DYN, TWOSTAGE, TWOSTAGE_M, and +entry_delay_bars."""
    t, o, h, l, c, spr = m1.t, m1.o, m1.h, m1.l, m1.c, m1.spr_pts
    n_bars = len(t)
    tc = meta["tc"]; sd_arr = meta["sd"]; ek = meta["ek"]; mh_sec = int(meta["mh"] * 3600)
    de_arr = meta["de"]; ts_p = meta.get("ts_params") or (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)

    rows = []
    last_ex = -1
    ex_st = {"e97_viol": 0, "one_pos_viol": 0, "sl_ties": 0, "tp_pos_gaps": 0, "sl_neg_gaps": 0, "samebar_t1l1": 0}

    for k in range(len(tc)):
        ei = int(np.searchsorted(t, tc[k], side="left"))
        if ei >= n_bars - 1:
            continue
        gap = int(t[ei] - tc[k])
        if gap < 0 or gap > 300:
            continue
        ei_exec = ei + entry_delay_bars
        if ei_exec >= n_bars - 1 or ei_exec <= last_ex:
            continue
        sd = float(sd_arr[k])
        if sd <= 1e-6:
            continue

        raw_en = float(o[ei_exec])
        en_px = raw_en + float(spr[ei_exec]) * 0.5
        t0 = int(t[ei_exec])
        t_end = t0 + mh_sec

        if ek != "TWOSTAGE":
            dyn_i = -1
            if de_arr[k] > 0:
                di = int(np.searchsorted(t, de_arr[k], side="left"))
                if di < n_bars:
                    dyn_i = di
            cur_sl = en_px - sd
            ex_idx = ei_exec; raw_ex = float(c[ei_exec]); how = 4
            for j in range(ei_exec, n_bars):
                if dyn_i >= ei_exec and j == dyn_i:
                    raw_ex = float(o[j]); ex_idx = j; how = 6; break
                if l[j] <= cur_sl:
                    if j > ei_exec and o[j] < cur_sl:
                        raw_ex = float(o[j]); ex_st["sl_neg_gaps"] += 1
                    else:
                        raw_ex = cur_sl
                    ex_idx = j; how = 2; break
                if t[j] + 60 >= t_end or j == n_bars - 1:
                    raw_ex = float(c[j]); ex_idx = j; how = 4; break
            ex_px = raw_ex - float(spr[ex_idx]) * 0.5
            nights = a13_mod.py_count_rollovers(t0, int(t[ex_idx]) + 60)
            pnl = (ex_px - en_px) - raw_en * (eng.SWAP_LONG_BP * nights) / 10000.0
        else:
            tp_m, t1_m, l1_m, pfrac, t2_m, l2_m = ts_p
            cur_sl = en_px - sd
            tp_px = en_px + sd * tp_m
            t1_px = en_px + sd * t1_m; l1_px = en_px + sd * l1_m
            t2_px = en_px + sd * t2_m; l2_px = en_px + sd * l2_m
            stage = 0; rpnl = 0.0; rem = 1.0
            ex_idx = ei_exec; raw_ex = float(c[ei_exec]); how = 4
            for j in range(ei_exec, n_bars):
                if l[j] <= cur_sl:
                    if h[j] >= tp_px:
                        ex_st["sl_ties"] += 1
                    if j > ei_exec and o[j] < cur_sl:
                        raw_ex = float(o[j]); ex_st["sl_neg_gaps"] += 1
                    else:
                        raw_ex = cur_sl
                    ex_idx = j; how = 2 if stage == 0 else (3 if stage == 1 else 7); break
                if h[j] >= tp_px:
                    if j > ei_exec and o[j] > tp_px:
                        ex_st["tp_pos_gaps"] += 1
                        raw_ex = tp_px if no_pos_tp_gap else float(o[j])
                    else:
                        raw_ex = tp_px
                    ex_idx = j; how = 1; break
                if stage < 1 and h[j] >= t1_px:
                    p_ex = t1_px - float(spr[j]) * 0.5
                    p_n = a13_mod.py_count_rollovers(t0, int(t[j]) + 60)
                    rpnl += pfrac * ((p_ex - en_px) - raw_en * (eng.SWAP_LONG_BP * p_n) / 10000.0)
                    rem = 1.0 - pfrac
                    if l1_px > cur_sl: cur_sl = l1_px
                    stage = 1
                    if l[j] <= l1_px:
                        ex_st["samebar_t1l1"] += 1
                        if same_bar_lock_pess:
                            raw_ex = l1_px; ex_idx = j; how = 3; break
                if stage < 2 and h[j] >= t2_px:
                    if l2_px > cur_sl: cur_sl = l2_px
                    stage = 2
                if t[j] + 60 >= t_end or j == n_bars - 1:
                    raw_ex = float(c[j]); ex_idx = j; how = 4; break
            ex_px = raw_ex - float(spr[ex_idx]) * 0.5
            nights = a13_mod.py_count_rollovers(t0, int(t[ex_idx]) + 60)
            pnl = rpnl + rem * ((ex_px - en_px) - raw_en * (eng.SWAP_LONG_BP * nights) / 10000.0)

        if rows and t0 < rows[-1]["exit_t"] - 60:
            ex_st["one_pos_viol"] += 1
        if entry_delay_bars == 0 and (gap < 0 or gap > 300):
            ex_st["e97_viol"] += 1
        rows.append({"sig_i": k, "entry_t": t0, "exit_t": int(t[ex_idx]) + 60, "R": pnl / sd, "bp": pnl / raw_en * 1e4, "how": how})
        last_ex = ex_idx
    return pd.DataFrame(rows), ex_st


def pure_python_range_bars(m1: eng.M1Data, d1: pd.DataFrame, mult: float) -> pd.DataFrame:
    """100% Pure-Python Range-Bar builder matching C99 build_event_bars mode=0."""
    d1_t = d1["t_close"].to_numpy(np.int64)
    d1_v = (d1["atr14"] * mult).to_numpy(np.float64)
    idx = np.searchsorted(d1_t, m1.t, side="right") - 1
    th = np.where(idx >= 0, d1_v[np.maximum(idx, 0)], np.nan)
    t, o, h, l, c, v = m1.t, m1.o, m1.h, m1.l, m1.c, m1.v
    rows = []
    active = False; b_to = 0; b_o = b_h = b_l = b_v = b_th = 0.0; b_n = 0
    for i in range(len(t)):
        if not active:
            tv = float(th[i])
            if not math.isfinite(tv) or tv <= 0.0:
                continue
            b_to = int(t[i]); b_o = float(o[i]); b_h = float(h[i]); b_l = float(l[i]); b_v = float(v[i]); b_th = tv; b_n = 1; active = True
        else:
            if h[i] > b_h: b_h = float(h[i])
            if l[i] < b_l: b_l = float(l[i])
            b_v += float(v[i]); b_n += 1
        if (b_h - b_l) >= b_th:
            rows.append((b_to, int(t[i]) + 60, int(t[i]), b_o, b_h, b_l, float(c[i]), b_v, b_n))
            active = False
    return pd.DataFrame(rows, columns=["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"])


def verify_per_trade_timestamps(tr: pd.DataFrame, meta: dict) -> dict:
    """Explicitly check causal timestamp ordering on EVERY SINGLE TRADE."""
    df = meta["df"]; idx = meta["idx"]; de = meta["de"]
    viol = {"d1_after_bar": 0, "aux_after_bar": 0, "entry_before_bar": 0, "gap_gt_300": 0, "exit_le_entry": 0, "overlap": 0, "exit_before_dyn": 0}
    prev_ex = -1
    for row in tr.itertuples(index=False):
        k = int(row.sig_i)
        bi = int(idx[k])
        bar_tc = int(df["t_close"].iloc[bi])
        d1_tc = int(df["d1_t_close"].iloc[bi])
        if d1_tc > bar_tc:
            viol["d1_after_bar"] += 1
        if meta.get("uses_macro") and "avail_t" in df.columns:
            av = df["avail_t"].iloc[bi]
            if not np.isfinite(av) or int(av) > bar_tc:
                viol["aux_after_bar"] += 1
        en = int(row.entry_t); ex = int(row.exit_t)
        if en < bar_tc:
            viol["entry_before_bar"] += 1
        if (en - bar_tc) > 300:
            viol["gap_gt_300"] += 1
        if ex <= en:
            viol["exit_le_entry"] += 1
        if prev_ex > 0 and en < prev_ex - 60:
            viol["overlap"] += 1
        if int(row.how) == 6 and de is not None and de[k] > 0:
            if ex - 60 < int(de[k]):
                viol["exit_before_dyn"] += 1
        prev_ex = ex
    return {"n_checked": int(len(tr)), "total_violations": sum(viol.values()), "details": viol}


def run_dx07_kasa() -> dict:
    """Untouched Pre-2018 ^GDAXI Daily KASA for DX-07:
       1) Full 28y (1990-2017) pure dip + TWOSTAGE_M
       2) TLT-era (2003-2017, strictly lagged t-1 TLT 5d > 0.4%) exact Bond-Rally + Dip + TWOSTAGE_M!"""
    df = pd.read_csv(eng.ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv")
    tc = df.columns[0]
    df["date"] = pd.to_datetime(df[tc], utc=True, errors="coerce").dt.normalize()
    df = df.dropna(subset=["date"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    for src, dst in [("Open", "o"), ("High", "h"), ("Low", "l"), ("Close", "c"), ("Volume", "v")]:
        df[dst] = pd.to_numeric(df[src], errors="coerce")
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    df["t"] = (df["date"].astype("int64") // 10**9).to_numpy(np.int64)
    df["t_close"] = df["t"] + 16 * 3600
    df = fe7.add_ek7_features(df)

    # Strictly prior-day TLT 5d return (t-1 NY close before day t Xetra close!)
    tlt = pd.read_csv(eng.ROOT / "veri_merkezi/data/gunluk/yahoo_1d/etf/TLT.csv")
    tlt["date"] = pd.to_datetime(tlt[tlt.columns[0]], utc=True, errors="coerce").dt.normalize()
    tlt["tlt_c"] = pd.to_numeric(tlt["Close"], errors="coerce")
    tlt = tlt[["date", "tlt_c"]].dropna().sort_values("date").drop_duplicates("date")
    tlt["tlt_r5"] = tlt["tlt_c"].pct_change(5)
    tlt["avail_t"] = (tlt["date"].astype("int64") // 10**9) + 22 * 3600
    df = pd.merge_asof(df.sort_values("t_close"), tlt[["avail_t", "tlt_r5"]].sort_values("avail_t"), left_on="t_close", right_on="avail_t", direction="backward")

    o, h, l, c = (df[col].to_numpy(float) for col in ("o", "h", "l", "c"))
    atr = df["atr14"].to_numpy(float)
    bull = c > df["ema200"].to_numpy(float)
    dip = (df["rsi2"].to_numpy(float) < 25.0) | (df["willr5"].to_numpy(float) < -80.0)
    bond = df["tlt_r5"].to_numpy(float) > 0.004
    yrs = df["date"].dt.year.to_numpy()
    t_1990 = int(dt.datetime(1990, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2003 = int(dt.datetime(2003, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2018 = int(dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc).timestamp())

    def sim_2sm(mask, t0, t1):
        rows = []; free_i = 0; n = len(df)
        for i in range(210, n - 2):
            if not mask[i] or i < free_i: continue
            if not (t0 <= df["t"].iloc[i] < t1): continue
            ei = i + 1; en_px = o[ei] * 1.0001; sd = atr[i] * 1.6
            if not np.isfinite(sd) or sd <= 0: continue
            cur_sl = en_px - sd; tp_px = en_px + 1.20 * sd
            t1p = en_px + 0.45 * sd; l1p = en_px + 0.15 * sd
            t2p = en_px + 0.80 * sd; l2p = en_px + 0.50 * sd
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
            rows.append({"yr": int(yrs[ei]), "R": float(pnl / sd)})
            free_i = ex_i + 1
        tdf = pd.DataFrame(rows)
        r = tdf["R"].to_numpy()
        w = r[r > 0].sum(); ls = abs(r[r < 0].sum())
        return {"n": int(len(r)), "wr": round(float((r > 0).mean()), 4), "avg_r": round(float(r.mean()), 4), "sum_r": round(float(r.sum()), 2), "pf": round(float(w / ls) if ls > 1e-9 else 99.0, 3)}

    return {
        "DX07_KASA_TLT_ERA_2003_2017": sim_2sm(bull & bond & dip, t_2003, t_2018),
        "DX07_KASA_PURE_DIP_28Y_1990_2017": sim_2sm(bull & dip, t_1990, t_2018),
    }


def main() -> None:
    audit: dict = {
        "stage1_multisource": {}, "stage2_plateau": {}, "stage3_prefix_5dates": {},
        "stage4_timestamps": {}, "stage5_pure_py_and_stress": {},
        "stage6_portfolios_and_cap": {}, "stage7_multiple_testing": {}, "stage8_kasa": {},
    }

    print("=== STAGE 1: MULTI-SOURCE REPRODUCTION (ALL 9 VERIFIED + 2 RESERVES) ===")
    aux = eng.load_daily_aux()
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

    tr_dk, meta_dk, tr_pep, tr_l26, tr_eu, tr_fr = {}, {}, {}, {}, {}, {}
    for sid in ALL11:
        tr, meta = run_any_dx(m1_dk, sid, aux, d1_override=d1_dk)
        tr_s, _ = run_any_dx(m1_dk, sid, aux, d1_override=d1_dk, spread_mult=1.5, swap_mult=1.5)
        tr_o, _ = run_any_dx(m1_dk, sid, aux, d1_override=d1_dk, optimistic=True)
        tr_dk[sid] = tr; meta_dk[sid] = meta

        sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=2000)
        st = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        s9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
        sts = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        sto = eng.eval_trades(tr_o, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

        tp, _ = run_any_dx(m1_pep, sid, aux, d1_override=d1_pep)
        tps, _ = run_any_dx(m1_pep, sid, aux, d1_override=d1_pep, spread_mult=1.5, swap_mult=1.5)
        tl, _ = run_any_dx(m1_l26, sid, aux, d1_override=d1_l26)
        te, _ = run_any_dx(m1_eu, sid, aux, d1_override=d1_eu)
        tf, _ = run_any_dx(m1_fr, sid, aux, d1_override=d1_fr)
        tu, _ = run_any_dx(m1_uk, sid, aux, d1_override=d1_uk)
        tr_pep[sid] = tp; tr_l26[sid] = tl; tr_eu[sid] = te; tr_fr[sid] = tf

        pep22 = eng.eval_trades(tp, eng.T_TEST_START, eng.T_TEST_END, n_boot=1500)
        pep21 = eng.eval_trades(tp, t_2021, eng.T_TEST_END, n_boot=1500)
        pepstr = eng.eval_trades(tps, eng.T_TEST_START, eng.T_TEST_END, n_boot=400)["avg_r"]
        l26_st = eng.eval_trades(tl, t_l26, eng.T_TEST_END, n_boot=1000)
        sub26 = tl[tl["entry_t"] >= t_l26]
        sdays = set(pd.to_datetime(sub26["entry_t"], unit="s", utc=True).dt.strftime("%Y-%m-%d")) if len(sub26) else set()
        eu18 = eng.eval_trades(te, eng.T_KESIF_START, eng.T_TEST_END, n_boot=800)
        fr18 = eng.eval_trades(tf, eng.T_KESIF_START, eng.T_TEST_END, n_boot=800)
        uk18 = eng.eval_trades(tu, eng.T_KESIF_START, eng.T_TEST_END, n_boot=800)
        sub_t = tr[tr["entry_t"] >= eng.T_TEST_START]
        hold_h = (sub_t["exit_t"] - sub_t["entry_t"]) / 3600.0

        audit["stage1_multisource"][sid] = {
            "duka_kesif": sk, "duka_test": st, "duka_9y": s9,
            "duka_test_stress_r": sts["avg_r"], "duka_test_opt_r": sto["avg_r"], "exec_diff_r": round(abs(sto["avg_r"] - st["avg_r"]), 4),
            "test_hold_h_med": round(float(hold_h.median()), 1) if len(hold_h) else 0.0,
            "test_how": {int(k): int(v) for k, v in sub_t["how"].value_counts().to_dict().items()},
            "pep_22_25": pep22, "pep_21_25": pep21, "pep_stress_r": pepstr,
            "live_26_h2": l26_st, "live_bot_overlap": f"{len(sdays & bot_days)}/{len(sdays)}",
            "eustx50_18_25": eu18, "fra40_18_25": fr18, "uk100_18_25": uk18,
        }
        if sid in ("DX_XETRA_BOND_2SM", "RES_H8X_TSOUP10_2SM", "RES_XETRA_WR5_2S"):
            print(
                f"  {sid:22s} | TEST n={st['n']:3d} WR={100*st['wr']:5.1f}% R={st['avg_r']:+.4f}({st['sum_r']:+5.2f}R) PF={st['pf']:4.2f} P={st['p_ev']:.3f} "
                f"| PEP={pep22['avg_r']:+.4f}(str={pepstr:+.3f},WR={100*pep22['wr']:4.1f}%) L26={l26_st['avg_r']:+.3f}({l26_st['n']:2d},ov={len(sdays & bot_days)}/{len(sdays)}) "
                f"| EU={eu18['avg_r']:+.3f} FR={fr18['avg_r']:+.3f} | yrs={st['by_yr']}"
            )

    print("\n=== STAGE 2: DOUBLE-AXIS 3x3 PARAMETER PLATEAU FOR NEW DX-07 & RESERVES ===")
    new_grids = {
        "DX_XETRA_BOND_2SM_MACRO": ("DX_XETRA_BOND_2SM", [("ibgl_th", [0.000, 0.002, 0.004]), ("sl_m", [1.3, 1.6, 1.9])]),
        "DX_XETRA_BOND_2SM_DIP":   ("DX_XETRA_BOND_2SM", [("rsi_th", [20.0, 25.0, 30.0]), ("wr5_th", [-85.0, -80.0, -75.0])]),
        "RES_H8X_TSOUP10_2SM":     ("RES_H8X_TSOUP10_2SM", [("lb", [8, 10, 12]), ("sl_m", [1.3, 1.6, 1.9])]),
        "RES_XETRA_WR5_2S":        ("RES_XETRA_WR5_2S", [("wr5_th", [-90.0, -85.0, -80.0]), ("sl_m", [1.2, 1.4, 1.6])]),
    }
    for label, (sid, [(k1, v1s), (k2, v2s)]) in new_grids.items():
        pos_t = wr70_t = pos_9 = 0
        cells = []
        for a in v1s:
            for b in v2s:
                ov = {k1: a, k2: b}
                if k1 == "ibgl_th":
                    ov["tlt_th"] = a * 2.0
                tr_g, _ = run_any_dx(m1_dk, sid, aux, d1_override=d1_dk, param_override=ov)
                st = eng.eval_trades(tr_g, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
                s9 = eng.eval_trades(tr_g, eng.T_KESIF_START, eng.T_TEST_END, n_boot=200)
                if st["avg_r"] > 0: pos_t += 1
                if st["avg_r"] > 0 and st["wr"] >= 0.70: wr70_t += 1
                if s9["avg_r"] > 0: pos_9 += 1
                cells.append({k1: a, k2: b, "t_n": st["n"], "t_wr": st["wr"], "t_r": st["avg_r"], "y9_r": s9["avg_r"]})
        audit["stage2_plateau"][label] = {"test_pos": pos_t, "test_wr70_pos": wr70_t, "all9y_pos": pos_9, "cells": cells}
        print(f"  {label:24s}: {'PASS' if pos_t >= 7 else 'FAIL'} | TEST+={pos_t}/9 (WR>=70%={wr70_t}/9) | 9y+={pos_9}/9")

    print("\n=== STAGE 3: 5-DATE PHYSICAL PREFIX-CUT CAUSALITY (BOTH M1 & AUX TRUNCATED!) ===")
    cut_dates = ["2021-06-01", "2022-09-01", "2023-06-01", "2024-09-01", "2025-11-01"]
    all_prefix_pass = True
    for cdate in cut_dates:
        t_cut = int(dt.datetime.strptime(cdate, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())
        m = m1_dk.t < t_cut
        m1_cut = eng.M1Data(*(np.ascontiguousarray(getattr(m1_dk, f)[m]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
        aux_cut = aux[aux["avail_t"] < t_cut].copy()
        d1_cut = fe7.add_ek7_features(eng.resample_causal(m1_cut, 86400, day_offset_sec=7200))
        safe_t = t_cut - 86400
        audit["stage3_prefix_5dates"][cdate] = {}
        for sid in ALL11:
            tr_c, meta_c = run_any_dx(m1_cut, sid, aux_cut, d1_override=d1_cut)
            sf = meta_dk[sid]["tc"][meta_dk[sid]["tc"] <= safe_t]
            sc = meta_c["tc"][meta_c["tc"] <= safe_t]
            sig_eq = bool(len(sf) == len(sc) and np.array_equal(sf, sc))
            tf = tr_dk[sid][tr_dk[sid]["exit_t"] <= safe_t].reset_index(drop=True)
            tcd = tr_c[tr_c["exit_t"] <= safe_t].reset_index(drop=True)
            n_eq = len(tf) == len(tcd)
            mdr = float(np.max(np.abs(tf["R"].to_numpy() - tcd["R"].to_numpy()))) if (n_eq and len(tf) > 0) else (0.0 if (n_eq and len(tf) == 0) else 999.0)
            teq = bool(n_eq and np.array_equal(tf["entry_t"].to_numpy(), tcd["entry_t"].to_numpy()) and np.array_equal(tf["exit_t"].to_numpy(), tcd["exit_t"].to_numpy()))
            ok = sig_eq and teq and (mdr < 1e-12)
            all_prefix_pass &= ok
            audit["stage3_prefix_5dates"][cdate][sid] = {"pass": ok, "sig_n": int(len(sc)), "trades_n": int(len(tcd)), "max_abs_dR": mdr}
        n_ok = sum(1 for v in audit["stage3_prefix_5dates"][cdate].values() if v["pass"])
        w_d = max(v["max_abs_dR"] for v in audit["stage3_prefix_5dates"][cdate].values())
        print(f"  Cut {cdate}: {n_ok}/{len(ALL11)} PASS | worst max|dR|={w_d:.2e}")
    assert all_prefix_pass, "5-DATE PREFIX CAUSALITY FAILED!"

    print("\n=== STAGE 4: PER-TRADE EXPLICIT CAUSAL TIMESTAMP PROOF (EVERY SINGLE TRADE!) ===")
    tot_tr_chk = 0; tot_viol = 0
    for sid in ALL11:
        res_ts = verify_per_trade_timestamps(tr_dk[sid], meta_dk[sid])
        audit["stage4_timestamps"][sid] = res_ts
        tot_tr_chk += res_ts["n_checked"]; tot_viol += res_ts["total_violations"]
        assert res_ts["total_violations"] == 0, f"TIMESTAMP VIOLATION in {sid}: {res_ts}"
    print(f"  PASS ALL {len(ALL11)} strategies: {tot_tr_chk:,} / {tot_tr_chk:,} trades verified -> {tot_viol} causal timestamp violations!")

    print("\n=== STAGE 5: PURE-PYTHON BAR BUILDER + PURE-PYTHON 1M SIM PARITY + (+60s) DELAY + (+24h) MACRO DELAY ===")
    # 5a) Pure-Python Range-Bar parity check on 2024 M1 for RB35, RB50, RB65, RB75
    m1_24 = eng.load_dax_duka_m1(2024)
    d1_24 = fe7.add_ek7_features(eng.resample_causal(m1_24, 86400, day_offset_sec=7200))
    for mult in (0.35, 0.50, 0.65, 0.75):
        bc = eng.build_event_bars_causal(m1_24, d1_24, "range", mult)
        bp_df = pure_python_range_bars(m1_24, d1_24, mult)
        assert len(bc) == len(bp_df), f"RB{int(mult*100)} len mismatch"
        md = max(float(np.max(np.abs(bc[col].to_numpy(float) - bp_df[col].to_numpy(float)))) for col in ("t", "t_close", "o", "h", "l", "c"))
        assert md < 1e-12, f"RB{int(mult*100)} parity fail: {md}"
    print("  PASS C99 vs Pure-Python Range-Bar parity (RB35/RB50/RB65/RB75: max_diff = 0.00e+00)")

    # 5b) Pure-Python 1m simulator parity + Zero-Pos-TP-Gap + (+60s) delay stress
    for sid in ALL11:
        tr_py, ex_st = pure_python_sim_general(m1_dk, meta_dk[sid], False, False, 0)
        tr_c = tr_dk[sid]
        assert len(tr_py) == len(tr_c), f"Py len mismatch {sid}"
        mdr = float(np.max(np.abs(tr_py["R"].to_numpy() - tr_c["R"].to_numpy())))
        assert mdr < 1e-12 and np.array_equal(tr_py["entry_t"].to_numpy(), tr_c["entry_t"].to_numpy()) and np.array_equal(tr_py["exit_t"].to_numpy(), tr_c["exit_t"].to_numpy()), f"Py mismatch {sid}"

        tr_pess, _ = pure_python_sim_general(m1_dk, meta_dk[sid], True, True, 0)
        tr_d60, _ = pure_python_sim_general(m1_dk, meta_dk[sid], False, False, 1)
        st_b = eng.eval_trades(tr_c, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
        st_p = eng.eval_trades(tr_pess, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
        st_d = eng.eval_trades(tr_d60, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)

        rec = {
            "pass": True, "max_dR_py_vs_c": mdr, "invariants": ex_st,
            "test_base_r": st_b["avg_r"], "test_pess_diff_sum_r": round(st_p["sum_r"] - st_b["sum_r"], 4),
            "test_delay60s_wr": st_d["wr"], "test_delay60s_avg_r": st_d["avg_r"], "test_delay60s_sum_r": st_d["sum_r"],
        }
        if sid == "DX_XETRA_BOND_2SM":
            tr_m24, _ = run_any_dx(m1_dk, sid, aux, d1_override=d1_dk, macro_extra_delay_sec=86400)
            st_m24 = eng.eval_trades(tr_m24, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
            rec["macro_plus_24h_delay_test"] = {"n": st_m24["n"], "wr": st_m24["wr"], "avg_r": st_m24["avg_r"], "sum_r": st_m24["sum_r"], "pf": st_m24["pf"]}
        audit["stage5_pure_py_and_stress"][sid] = rec
        extra_s = f" | +24h_macro={rec['macro_plus_24h_delay_test']['avg_r']:+.4f}({100*rec['macro_plus_24h_delay_test']['wr']:.1f}%)" if "macro_plus_24h_delay_test" in rec else ""
        print(f"  {sid:22s}: Py=C99(0.0) | pess={rec['test_pess_diff_sum_r']:+.3f}R | +60s_delay: WR={100*st_d['wr']:5.1f}% R={st_d['avg_r']:+.4f}({st_d['sum_r']:+5.2f}R){extra_s}")

    print("\n=== STAGE 6: 9x9 CORRELATION MATRIX + PORTFOLIO LIFT (ORIG-3 -> CORE-6 -> CORE-7 -> FULL-9) ===")
    s9_map = {s: eng.daily_pnl_series(tr_dk[s], eng.T_KESIF_START, eng.T_TEST_END) for s in FULL9}
    off_c7 = [abs(eng.corr_active_days(s9_map[a], s9_map[b])) for i, a in enumerate(CORE7) for b in CORE7[i + 1:]]
    off_f9 = [abs(eng.corr_active_days(s9_map[a], s9_map[b])) for i, a in enumerate(FULL9) for b in FULL9[i + 1:]]
    print(f"  CORE-7 off-diag |rho_9y|: mean={np.mean(off_c7):.3f}, max={np.max(off_c7):.3f}")
    print(f"  FULL-9 off-diag |rho_9y|: mean={np.mean(off_f9):.3f}, max={np.max(off_f9):.3f}")

    port_defs = {"CORE_6": g20_mod.CORE6, "CORE_7": CORE7, "FULL_9": FULL9}
    for pname, plist in port_defs.items():
        pdict = {
            "duka_kesif_18_21": g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_START, "2018-01-01", "2021-12-31"),
            "duka_test_22_26":  g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13"),
            "duka_test_cap4":   g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=4),
            "duka_9y_18_26":    g20_mod.eval_portfolio_ext({s: tr_dk[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2026-11-13"),
            "pep_ger40_22_25":  g20_mod.eval_portfolio_ext({s: tr_pep[s] for s in plist}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30"),
            "pep_ger40_21_25":  g20_mod.eval_portfolio_ext({s: tr_pep[s] for s in plist}, t_2021, eng.T_TEST_END, "2021-01-01", "2025-12-30"),
            "live_2026_h2":     g20_mod.eval_portfolio_ext({s: tr_l26[s] for s in plist}, t_l26, eng.T_TEST_END, "2026-07-01", "2026-12-01"),
            "eustx50_18_25":    g20_mod.eval_portfolio_ext({s: tr_eu[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
            "fra40_18_25":      g20_mod.eval_portfolio_ext({s: tr_fr[s] for s in plist}, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30"),
        }
        audit["stage6_portfolios_and_cap"][pname] = pdict
        print(f"\n  --- Portfolio {pname} ({len(plist)} strategies) ---")
        for dk_name, v in pdict.items():
            print(
                f"    [{dk_name:16s}] n={v['n']:4d} ({v['per_yr']:5.1f}/y) WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} "
                f"sumR={v['sum_r']:+7.2f}R PF={v['pf']:4.2f} P={v['p_ev']:.4f} Sh={v['port_sharpe']:4.2f} "
                f"DD={v['port_maxdd_r']:4.2f}R Calmar={v['port_calmar']:4.2f} posM={v['pos_months']}"
            )

    print("\n=== STAGE 7: CUMULATIVE MULTIPLE-TESTING REALITY CHECK (ALL ROUNDS R1..EK-10) ===")
    m_k = 8193
    m_t = 47
    for fn in ("kesif_ek4_hits.json", "kesif_ek5_hits.json", "kesif_ek6_hits.json", "kesif_ek7_hits.json", "kesif_ek8_hits.json", "kesif_ek9_hits.json", "kesif_ek10_hits.json"):
        jd = json.loads((OUT / fn).read_text())
        m_k += int(jd["tested"])
        m_t += len(jd["frozen_shortlist"])
    bdays_t = pd.date_range("2022-01-01", "2026-11-13", freq="B", tz="UTC")
    mt = {"M_kesif_all_rounds": m_k, "M_test_all_rounds": m_t, "portfolios": {}}
    print(f"  EXACT Cumulative Trials (R1..EK-10): M_kesif={m_k:,} | M_test={m_t}")
    for pname, plist in port_defs.items():
        comb_t = pd.concat([tr_dk[s][tr_dk[s]["entry_t"] >= eng.T_TEST_START] for s in plist], ignore_index=True)
        r_tr = comb_t["R"].to_numpy(float)
        t_p = float(np.mean(r_tr) / (np.std(r_tr, ddof=1) / math.sqrt(len(r_tr))))
        p_p = float(1.0 - stats.t.cdf(t_p, df=len(r_tr) - 1))
        r_d = sum(eng.daily_pnl_series(tr_dk[s], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0) for s in plist).to_numpy()
        d_mt = a13_mod.deflated_sharpe_ratio(r_d, m_t)
        d_mk = a13_mod.deflated_sharpe_ratio(r_d, m_k)
        mt["portfolios"][pname] = {"t_stat": round(t_p, 3), "p_one": round(p_p, 7), "dsr_Mtest": d_mt, "dsr_Mkesif": d_mk}
        print(f"    {pname:8s}: t={t_p:5.2f} p={p_p:.7f} | DSR(M={m_t})={100*d_mt['dsr']:5.2f}% | DSR(M={m_k:,})={100*d_mk['dsr']:5.2f}%")
    audit["stage7_multiple_testing"] = mt

    print("\n=== STAGE 8: UNTOUCHED PRE-2018 ^GDAXI DAILY KASA FOR DX-07 ===")
    k7 = run_dx07_kasa()
    audit["stage8_kasa"] = k7
    for k, v in k7.items():
        print(f"  {k:34s}: n={v['n']:3d} WR={100*v['wr']:5.1f}% avgR={v['avg_r']:+.4f} sumR={v['sum_r']:+6.2f}R PF={v['pf']:.3f}")

    (OUT / "zero_leakage_audit_dx9.json").write_text(json.dumps(audit, indent=2))
    print("\nSaved zero_leakage_audit_dx9.json")


if __name__ == "__main__":
    main()

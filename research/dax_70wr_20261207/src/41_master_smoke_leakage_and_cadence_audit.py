"""MASTER ADVERSARIAL ZERO-LEAKAGE, SMOKE-TEST, PLACEBO, CARD-PARITY & WEEKLY-CADENCE AUDIT (ALL 16 DAX STRATEGIES + UPGRADE-V2).

Independently verifies EVERY SINGLE rule across all 16 DAX strategies (DX-01..12, DX-S1..S3, RES-TGA)
plus accepted UPGRADE-V2 overlays (U12_CUT_D1_E200, U3_NO_OVEREXT_E50, U12+U3):
  1. Static codebase AST/regex leakage scan across research/dax_70wr_20261207/src/*.py
  2. End-to-End Physical Truncation / Prefix-Cut (5 cutoffs x 16 strategies + V2) rebuilding bars/features/trades from scratch
  3. Per-Trade Causal Timestamp, Official Macro Release-Lag, Scheduled Xetra Clock Boundary & Execution-Invariant Audit
  4. Pure-Python Clean-Room 1m Replay Parity (<1e-12) + Ultra-Pessimistic Intrabar/Delay (+1m/+2m/+5m) / Spread (1.5x/2x/3x) / Macro (+24h/+72h/+120h) Stress
  5. Signal-vs-Placebo Monte Carlo (500 perms: Unconditional AND D1>EMA200-Conditioned Bull Placebo!) on Blind TEST
  6. UPGRADE-V2 Exact Verification (v1, +U12, +U3, +U12+U3) incl. fixed-notional bp (E50-proof) & multi-day U12 check
  7. Card-to-Code Consistency & Full Tail-Risk / Year-by-Year Transparency Audit (all 16 SHADOW cards)
  8. Exact Weekly Trade Cadence, Bull-vs-Bear Regime Breakdown, Concurrency Histogram & Weekly Expectancy
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import math
import re
from importlib.machinery import SourceFileLoader
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats

import clocks_ek8 as ck8
import engine as eng
import features_ek7 as fe7
import features_ek11_deep as fe11
import features_ek13_final4 as fe13

SRC = Path(__file__).resolve().parent
OUT = SRC.parent / "results"
OUT.mkdir(parents=True, exist_ok=True)
CARDS_DIR = eng.ROOT / "backend/data/evolution/go_live_cards"
BERLIN = ZoneInfo("Europe/Berlin")

m10_mod = SourceFileLoader("m10_mod", str(SRC / "10_multisource_plateau_kasa.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(SRC / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(SRC / "13_forensic_audit_3_strategies.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(SRC / "20_grand_audit_all_dx.py")).load_module()
a29_mod = SourceFileLoader("a29_mod", str(SRC / "29_zero_leakage_audit_dx9.py")).load_module()
a34_mod = SourceFileLoader("a34_mod", str(SRC / "34_zero_leakage_audit_final.py")).load_module()
a38_mod = SourceFileLoader("a38_mod", str(SRC / "38_audit_ek13_winners.py")).load_module()
a39_mod = SourceFileLoader("a39_mod", str(SRC / "39_tp_sl_autopsy_all_dx.py")).load_module()
u40_mod = SourceFileLoader("u40_mod", str(SRC / "40_level_up_sl_reduction_v2.py")).load_module()

ALL16 = list(a39_mod.ALL15_IDS)
LABELS = dict(a39_mod.LABELS)
CORE12 = ALL16[:12]
FULL15 = ALL16[:15]

CARD_FILES = {
    "DX_H8_BBZ_PREVH": "dax_h8_bbz_prevh.json",
    "DX_RB35_CCI_2S": "dax_rb35_cci_2s.json",
    "DX_H6X_TSOUP_PREVH": "dax_h6x_tsoup_prevh.json",
    "DX_RB50_PWL_HH7": "dax_rb50_pwl_hh7.json",
    "DX_H6X_STOCH_H2": "dax_h6x_stoch_h2.json",
    "DX_H6X_BBRE_RSI70": "dax_h6x_bbre_rsi70.json",
    "DX_XETRA_BOND_2SM": "dax_xetra_bond_2sm.json",
    "DX_XETRA2B_CURVE_PREVH": "dax_xetra2b_curve_prevh.json",
    "RES_XETRA3B_NFCI_HH5": "dax_xetra3b_nfci_hh5.json",
    "DX_H4X_C30Y5Y_REJ_2S": "dax_h4x_c30y5y_rej_2s.json",
    "DX_RB40_MONWED_REJ_HH5": "dax_rb40_monwed_rej_hh5.json",
    "DX_RB40_CFTC_OSC_HH7": "dax_rb40_cftc_osc_hh7.json",
    "DX_RB75_TSOUP20_EMA5": "dax_rb75_tsoup20_ema5.json",
    "DX_RB65_ULT35_PREVH": "dax_rb65_ult35_prevh.json",
    "DX_H8_ICSA_REJ_RSI70": "dax_h8_icsa_rej_rsi70.json",
    "RES_RB40_TGA_OSC_2SM": "dax_rb40_tga_osc_2sm.json",
}

MACRO_INFO = {
    "DX_XETRA_BOND_2SM": ("avail_t", "US/LSE Close (22:00 UTC)", 0.0),
    "DX_XETRA2B_CURVE_PREVH": ("avail_t_fred_d", "FRED T10Y2Y (+46h vs +45h official)", 46.0),
    "RES_XETRA3B_NFCI_HH5": ("avail_t_fred_w", "FRED NFCI (+7d22h vs +4d14.5h official)", 190.0),
    "DX_H4X_C30Y5Y_REJ_2S": ("avail_t_us13", "CBOE TYX-FVX Close (22:00 UTC)", 0.0),
    "DX_RB40_CFTC_OSC_HH7": ("avail_t_fw13", "CFTC TFF (+7d22h vs +3d20.5h official)", 190.0),
    "DX_H8_ICSA_REJ_RSI70": ("avail_t_fred_w", "FRED ICSA (+7d22h vs +4d13.5h official)", 190.0),
    "RES_RB40_TGA_OSC_2SM": ("avail_t_fw13", "FRED WTREGEN TGA (+7d22h vs +1d21.5h official)", 190.0),
}


def clean_room_pure_python_range_bars(m1: eng.M1Data, d1: pd.DataFrame, mult: float) -> pd.DataFrame:
    """100% standalone clean-room Pure-Python causal adaptive RangeBar builder (zero C99 code)."""
    d1_t = d1["t_close"].to_numpy(np.int64)
    d1_v = (d1["atr14"] * mult).to_numpy(np.float64)
    idx = np.searchsorted(d1_t, m1.t, side="right") - 1
    th = np.where(idx >= 0, d1_v[np.maximum(idx, 0)], np.nan)
    t, o, h, l, c, v = m1.t, m1.o, m1.h, m1.l, m1.c, m1.v
    rows = []
    in_bar = False
    b_t0 = 0; b_o = b_h = b_l = b_v = b_th = 0.0; b_cnt = 0
    for i in range(len(t)):
        if not in_bar:
            tv = float(th[i])
            if not (tv > 0.0) or math.isnan(tv):
                continue
            in_bar = True
            b_t0 = int(t[i]); b_o = float(o[i]); b_h = float(h[i]); b_l = float(l[i]); b_v = float(v[i])
            b_th = tv; b_cnt = 1
        else:
            if h[i] > b_h: b_h = float(h[i])
            if l[i] < b_l: b_l = float(l[i])
            b_v += float(v[i]); b_cnt += 1
        if (b_h - b_l) >= b_th:
            rows.append((b_t0, int(t[i]) + 60, int(t[i]), b_o, b_h, b_l, float(c[i]), b_v, b_cnt))
            in_bar = False
    return pd.DataFrame(rows, columns=["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"])


def trunc_m1(m1: eng.M1Data, t_cut: int) -> eng.M1Data:
    m = (m1.t + 60) <= t_cut  # strictly completed 1m bars at or before t_cut!
    return eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[m]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))


def trunc_aux_leg(aux: pd.DataFrame, t_cut: int) -> pd.DataFrame:
    return aux[aux["avail_t"] <= t_cut].reset_index(drop=True)


def run_u12_u3_combo(
    m1: eng.M1Data,
    meta: dict,
    veto: dict[str, np.ndarray],
    d1: pd.DataFrame,
    use_u12: bool = False,
    use_u3: bool = False,
    u12_multi_day: bool = False,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    entry_delay_bars: int = 0,
    no_pos_tp_gap: bool = False,
    same_bar_lock_pess: bool = False,
) -> tuple[pd.DataFrame, list[dict]]:
    """Clean-room Pure-Python 1m simulator supporting BASE, U12 (single or multi-day bear check),
    U3 (dist_e50 <= 2.2), U12+U3, entry delay, spread stress, and ultra-pessimistic tie-breaks."""
    idx = meta["idx"]
    if len(idx) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"]), []

    keep = np.ones(len(idx), dtype=bool)
    if use_u3:
        v = veto["dist_e50"][idx]
        keep &= ~(np.isfinite(v) & (v > 2.2))

    sel = np.flatnonzero(keep)
    if len(sel) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"]), []

    tc = meta["tc"][sel]
    sd = meta["sd"][sel]
    mh = float(meta["mh"])
    ek = meta["ek"]
    de = meta["de"][sel] if meta["de"] is not None else None
    ts_p = meta.get("ts_params") or (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)

    t, o, h, l, c, spr = m1.t, m1.o, m1.h, m1.l, m1.c, m1.spr_pts
    n_bars = len(t)
    mh_sec = int(mh * 3600)

    d1_tc = d1["t_close"].to_numpy(np.int64)
    d1_c_arr = d1["c"].to_numpy(float)
    d1_e200_arr = d1["ema200"].to_numpy(float)
    d1_bull = d1_c_arr > d1_e200_arr
    d1_bear_mask = ~d1_bull
    d1_bear_t = d1_tc[d1_bear_mask]
    d1_bear_c = d1_c_arr[d1_bear_mask]
    d1_bear_e200 = d1_e200_arr[d1_bear_mask]

    rows = []
    u12_log = []
    last_ex = -1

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
        sd_k = float(sd[k])
        if sd_k <= 1e-6:
            continue

        raw_en = float(o[ei_exec])
        en_px = raw_en + float(spr[ei_exec]) * 0.5 * spread_mult
        t0 = int(t[ei_exec])
        t_end = t0 + mh_sec

        # Precompute strictly causal D1 bear close m1 indices AFTER entry (d1_bear_t >= t0 + 60)
        cut_indices = {}
        if use_u12 and len(d1_bear_t) > 0:
            bi0 = int(np.searchsorted(d1_bear_t, t0 + 60, side="left"))
            bi_end = len(d1_bear_t) if u12_multi_day else min(bi0 + 1, len(d1_bear_t))
            for bi in range(bi0, bi_end):
                bt = int(d1_bear_t[bi])
                if bt > t_end + 86400:
                    break
                ci_m = int(np.searchsorted(t, bt, side="left"))
                if ci_m < n_bars and ci_m not in cut_indices:
                    cut_indices[ci_m] = (bt, float(d1_bear_c[bi]), float(d1_bear_e200[bi]))

        if ek != "TWOSTAGE":
            dyn_i = -1
            if de is not None and de[k] > 0:
                di = int(np.searchsorted(t, de[k], side="left"))
                if di < n_bars:
                    dyn_i = di
            cur_sl = en_px - sd_k
            ex_idx = ei_exec
            raw_ex = float(c[ei_exec])
            how = 4
            for j in range(ei_exec, n_bars):
                if dyn_i >= ei_exec and j == dyn_i:
                    raw_ex = float(o[j]); ex_idx = j; how = 6; break
                if l[j] <= cur_sl:
                    raw_ex = float(o[j]) if (j > ei_exec and o[j] < cur_sl) else cur_sl
                    ex_idx = j; how = 2; break
                if j in cut_indices and float(o[j]) < en_px:
                    bt, bc, be2 = cut_indices[j]
                    raw_ex = float(o[j]); ex_idx = j; how = 8
                    u12_log.append({
                        "entry_t": t0, "d1_bear_tc": bt, "cut_m1_t": int(t[j]),
                        "en_px": en_px, "cut_o": float(o[j]), "d1_c": bc, "d1_e200": be2,
                    })
                    break
                if t[j] + 60 >= t_end or j == n_bars - 1:
                    raw_ex = float(c[j]); ex_idx = j; how = 4; break
            ex_px = raw_ex - float(spr[ex_idx]) * 0.5 * spread_mult
            nights = a13_mod.py_count_rollovers(t0, int(t[ex_idx]) + 60)
            pnl = (ex_px - en_px) - raw_en * (eng.SWAP_LONG_BP * swap_mult * nights) / 10000.0
        else:
            tp_m, t1_m, l1_m, pfrac, t2_m, l2_m = ts_p
            cur_sl = en_px - sd_k
            tp_px = en_px + sd_k * tp_m
            t1_px = en_px + sd_k * t1_m
            l1_px = en_px + sd_k * l1_m
            t2_px = en_px + sd_k * t2_m
            l2_px = en_px + sd_k * l2_m
            stage = 0; rpnl = 0.0; rem = 1.0
            ex_idx = ei_exec; raw_ex = float(c[ei_exec]); how = 4
            for j in range(ei_exec, n_bars):
                if l[j] <= cur_sl:
                    raw_ex = float(o[j]) if (j > ei_exec and o[j] < cur_sl) else cur_sl
                    ex_idx = j; how = 2 if stage == 0 else (3 if stage == 1 else 7); break
                if h[j] >= tp_px:
                    if no_pos_tp_gap:
                        raw_ex = tp_px
                    else:
                        raw_ex = float(o[j]) if (j > ei_exec and o[j] > tp_px) else tp_px
                    ex_idx = j; how = 1; break
                if stage < 1 and h[j] >= t1_px:
                    p_ex = t1_px - float(spr[j]) * 0.5 * spread_mult
                    p_n = a13_mod.py_count_rollovers(t0, int(t[j]) + 60)
                    rpnl += pfrac * ((p_ex - en_px) - raw_en * (eng.SWAP_LONG_BP * swap_mult * p_n) / 10000.0)
                    rem = 1.0 - pfrac
                    if l1_px > cur_sl:
                        cur_sl = l1_px
                    stage = 1
                    if same_bar_lock_pess and l[j] <= cur_sl:
                        raw_ex = cur_sl; ex_idx = j; how = 3; break
                if stage < 2 and h[j] >= t2_px:
                    if l2_px > cur_sl:
                        cur_sl = l2_px
                    stage = 2
                    if same_bar_lock_pess and l[j] <= cur_sl:
                        raw_ex = cur_sl; ex_idx = j; how = 7; break
                if stage == 0 and j in cut_indices and float(o[j]) < en_px:
                    bt, bc, be2 = cut_indices[j]
                    raw_ex = float(o[j]); ex_idx = j; how = 8
                    u12_log.append({
                        "entry_t": t0, "d1_bear_tc": bt, "cut_m1_t": int(t[j]),
                        "en_px": en_px, "cut_o": float(o[j]), "d1_c": bc, "d1_e200": be2,
                    })
                    break
                if t[j] + 60 >= t_end or j == n_bars - 1:
                    raw_ex = float(c[j]); ex_idx = j; how = 4; break
            ex_px = raw_ex - float(spr[ex_idx]) * 0.5 * spread_mult
            nights = a13_mod.py_count_rollovers(t0, int(t[ex_idx]) + 60)
            pnl = rpnl + rem * ((ex_px - en_px) - raw_en * (eng.SWAP_LONG_BP * swap_mult * nights) / 10000.0)

        rows.append({
            "sig_i": int(sel[k]), "entry_t": t0, "exit_t": int(t[ex_idx]) + 60,
            "R": pnl / sd_k, "bp": pnl / raw_en * 1e4, "how": how,
        })
        last_ex = ex_idx

    return pd.DataFrame(rows), u12_log


def eval_portfolio_full(tr_map: dict[str, pd.DataFrame], t0: int, t1: int, start_date: str, end_date: str, cap: int | None = None) -> dict:
    """Extended portfolio stats incl. fixed-notional bp, PF_bp, full SL count, tail risks, worst month/quarter, DD duration."""
    comb = pd.concat([tr.assign(strat=s) for s, tr in tr_map.items() if len(tr) > 0], ignore_index=True)
    comb = comb[(comb["entry_t"] >= t0) & (comb["entry_t"] < t1)].sort_values(["entry_t", "strat"]).reset_index(drop=True)
    if cap is not None and len(comb) > 0:
        kept = []
        active_exits: list[int] = []
        for row in comb.itertuples(index=False):
            active_exits = [ex for ex in active_exits if ex > row.entry_t]
            if len(active_exits) < cap:
                kept.append(row)
                active_exits.append(int(row.exit_t))
        comb = pd.DataFrame(kept)
    if len(comb) == 0:
        return {"n": 0}

    r = comb["R"].to_numpy(float)
    bp = comb["bp"].to_numpy(float)
    how = comb["how"].to_numpy(int)
    fsl = int(((how == 2) | (r <= -0.85)).sum())
    wr = float(np.mean(r > 0))
    wins_r = float(r[r > 0].sum()); loss_r = float(abs(r[r < 0].sum()))
    pf_r = wins_r / loss_r if loss_r > 1e-9 else 99.0
    wins_bp = float(bp[bp > 0].sum()); loss_bp = float(abs(bp[bp < 0].sum()))
    pf_bp = wins_bp / loss_bp if loss_bp > 1e-9 else 99.0

    # Daily equity curve on trading days (entry-day grouped)
    cal = pd.bdate_range(start_date, end_date, tz="UTC")
    dts_e = pd.to_datetime(comb["entry_t"], unit="s", utc=True)
    day_r = comb.groupby(dts_e.dt.normalize())["R"].sum().reindex(cal, fill_value=0.0)
    sh = float(day_r.mean() / day_r.std(ddof=1) * math.sqrt(252)) if day_r.std(ddof=1) > 1e-9 else 0.0
    eq_d = day_r.cumsum()
    pk_d = eq_d.cummax()
    dd_d = pk_d - eq_d
    max_dd = float(dd_d.max())

    # Longest DD duration in calendar days
    underwater = dd_d > 1e-9
    max_dd_days = 0
    cur_start = None
    for ts_i, uw in zip(dd_d.index, underwater):
        if uw:
            if cur_start is None:
                cur_start = ts_i
            dur = (ts_i - cur_start).days
            if dur > max_dd_days:
                max_dd_days = dur
        else:
            cur_start = None

    # Monthly & Quarterly PnL
    mon = comb.groupby(dts_e.dt.tz_localize(None).dt.to_period("M"))["R"].sum()
    qtr = comb.groupby(dts_e.dt.tz_localize(None).dt.to_period("Q"))["R"].sum()
    yr_s = comb.groupby(dts_e.dt.year)["R"].agg(["count", "sum", lambda x: float(np.mean(x > 0))])
    yr_s.columns = ["n", "sum_r", "wr"]
    by_yr = {int(y): {"n": int(rw["n"]), "sum_r": round(float(rw["sum_r"]), 2), "wr": round(float(rw["wr"]), 4)} for y, rw in yr_s.iterrows()}

    # Longest losing streak in trades
    max_ls = 0; cur_ls = 0
    for rv in r:
        if rv <= 0:
            cur_ls += 1
            if cur_ls > max_ls:
                max_ls = cur_ls
        else:
            cur_ls = 0

    t_stat = float(np.mean(r) / (np.std(r, ddof=1) / math.sqrt(len(r)))) if len(r) > 2 else 0.0
    p_val = float(1.0 - stats.t.cdf(t_stat, df=len(r) - 1)) if len(r) > 2 else 1.0

    return {
        "n": int(len(comb)),
        "n_fsl": fsl, "fsl_rate": round(fsl / len(comb), 4),
        "wr": round(wr, 4),
        "avg_r": round(float(np.mean(r)), 4), "sum_r": round(float(r.sum()), 2), "pf": round(pf_r, 3),
        "avg_bp": round(float(np.mean(bp)), 2), "sum_bp": round(float(bp.sum()), 0), "pf_bp": round(pf_bp, 3),
        "sharpe": round(sh, 2), "max_dd_r": round(max_dd, 2), "max_dd_cal_days": int(max_dd_days),
        "worst_trade_r": round(float(np.min(r)), 3),
        "worst_day_r": round(float(day_r.min()), 2),
        "worst_month_r": round(float(mon.min()), 2) if len(mon) else 0.0,
        "worst_month_lbl": str(mon.idxmin()) if len(mon) else "",
        "pos_month_pct": round(float((mon > 0).mean()), 4) if len(mon) else 0.0,
        "worst_qtr_r": round(float(qtr.min()), 2) if len(qtr) else 0.0,
        "worst_qtr_lbl": str(qtr.idxmin()) if len(qtr) else "",
        "max_loss_streak": int(max_ls),
        "t_stat": round(t_stat, 2), "p_val": p_val,
        "by_yr": by_yr,
    }


def compute_cadence_and_concurrency(
    tr_map: dict[str, pd.DataFrame],
    d1: pd.DataFrame,
    t0: int,
    t1: int,
    cap: int | None = None,
) -> dict:
    """Compute exact weekly trade cadence (overall, bull-regime active weeks, bear/cash weeks),
    weekly quantiles, concurrency histogram, and weekly expectancy."""
    comb = pd.concat([tr.assign(strat=s) for s, tr in tr_map.items() if len(tr) > 0], ignore_index=True)
    comb = comb[(comb["entry_t"] >= t0) & (comb["entry_t"] < t1)].sort_values(["entry_t", "strat"]).reset_index(drop=True)
    if cap is not None and len(comb) > 0:
        kept = []
        active_exits: list[int] = []
        for row in comb.itertuples(index=False):
            active_exits = [ex for ex in active_exits if ex > row.entry_t]
            if len(active_exits) < cap:
                kept.append(row)
                active_exits.append(int(row.exit_t))
        comb = pd.DataFrame(kept)

    # Build full Monday-anchored ISO week grid covering [d1_start, d1_end] inside [t0, t1)
    d1_sub = d1[(d1["t_close"] >= t0) & (d1["t_close"] < t1)].copy()
    d1_sub["dt"] = pd.to_datetime(d1_sub["t_close"], unit="s", utc=True)
    d1_sub["wk"] = d1_sub["dt"].dt.tz_localize(None).dt.to_period("W-SUN")
    d1_sub["bull"] = (d1_sub["c"] > d1_sub["ema200"]).astype(int)
    wk_bull = d1_sub.groupby("wk")["bull"].mean()  # fraction of days in that week with D1 > EMA200
    all_wks = wk_bull.index

    dts_e = pd.to_datetime(comb["entry_t"], unit="s", utc=True).dt.tz_localize(None) if len(comb) else pd.Series([], dtype="datetime64[ns]")
    wk_cnt = comb.groupby(dts_e.dt.to_period("W-SUN")).size().reindex(all_wks, fill_value=0) if len(comb) else pd.Series(0, index=all_wks)
    wk_r = comb.groupby(dts_e.dt.to_period("W-SUN"))["R"].sum().reindex(all_wks, fill_value=0.0) if len(comb) else pd.Series(0.0, index=all_wks)

    # Split weeks into Bull (>=50% days D1>EMA200) vs Bear/Cash (<50% days D1>EMA200)
    bull_wks = wk_bull >= 0.50
    bear_wks = ~bull_wks
    cnt_all = wk_cnt.to_numpy(int)
    cnt_bull = wk_cnt[bull_wks].to_numpy(int)
    cnt_bear = wk_cnt[bear_wks].to_numpy(int)
    r_all = wk_r.to_numpy(float)
    r_bull = wk_r[bull_wks].to_numpy(float)

    # Exact sweep-line concurrency calculation over the period!
    events = []
    for row in comb.itertuples(index=False):
        events.append((int(row.entry_t), 1))
        events.append((int(row.exit_t), -1))
    events.sort(key=lambda x: (x[0], x[1]))  # exits (-1) processed before entries (+1) at same second

    cur = 0; max_conc = 0
    dur_by_conc: dict[int, float] = {}
    prev_t = None
    conc_at_entry = []
    # Also track conc at each entry event
    cur_e = 0
    for ts_e, delta in events:
        if prev_t is not None and ts_e > prev_t:
            dur_by_conc[cur] = dur_by_conc.get(cur, 0.0) + (ts_e - prev_t)
        cur += delta
        if delta == 1:
            conc_at_entry.append(cur)
        if cur > max_conc:
            max_conc = cur
        prev_t = ts_e

    tot_sec = max(float(t1 - t0), 1.0)
    # Time spent with >=1 open trade vs 0 open
    open_sec = sum(v for k, v in dur_by_conc.items() if k >= 1)
    conc_4p_sec = sum(v for k, v in dur_by_conc.items() if k >= 4)
    conc_7p_sec = sum(v for k, v in dur_by_conc.items() if k >= 7)
    avg_conc_all = sum(k * v for k, v in dur_by_conc.items()) / tot_sec
    avg_conc_when_open = sum(k * v for k, v in dur_by_conc.items() if k >= 1) / max(open_sec, 1.0)

    hold_h = ((comb["exit_t"] - comb["entry_t"]) / 3600.0).to_numpy(float) if len(comb) else np.array([0.0])

    return {
        "n_trades": int(len(comb)),
        "n_weeks_total": int(len(all_wks)),
        "n_weeks_bull": int(bull_wks.sum()),
        "n_weeks_bear": int(bear_wks.sum()),
        "pct_weeks_bull": round(float(bull_wks.mean()), 4),
        "avg_per_week_all": round(float(cnt_all.mean()), 2),
        "avg_per_week_bull": round(float(cnt_bull.mean()), 2) if len(cnt_bull) else 0.0,
        "avg_per_week_bear": round(float(cnt_bear.mean()), 2) if len(cnt_bear) else 0.0,
        "avg_per_month_all": round(float(len(comb) / (len(all_wks) / 4.345)), 1),
        "pct_zero_weeks_all": round(float((cnt_all == 0).mean()), 4),
        "pct_zero_weeks_bull": round(float((cnt_bull == 0).mean()), 4) if len(cnt_bull) else 0.0,
        "wk_quantiles_all": {q: int(np.percentile(cnt_all, p)) for q, p in [("p10", 10), ("p25", 25), ("p50", 50), ("p75", 75), ("p90", 90), ("max", 100)]},
        "wk_quantiles_bull": {q: int(np.percentile(cnt_bull, p)) for q, p in [("p10", 10), ("p25", 25), ("p50", 50), ("p75", 75), ("p90", 90), ("max", 100)]} if len(cnt_bull) else {},
        "exp_r_per_week_all": round(float(r_all.mean()), 3),
        "exp_r_per_week_bull": round(float(r_bull.mean()), 3) if len(r_bull) else 0.0,
        "exp_r_per_month_all": round(float(comb["R"].sum() / (len(all_wks) / 4.345)), 2) if len(comb) else 0.0,
        "pct_pos_weeks_active": round(float((r_all[cnt_all > 0] > 0).mean()), 4) if (cnt_all > 0).any() else 0.0,
        "hold_h_median": round(float(np.median(hold_h)), 1),
        "hold_h_mean": round(float(np.mean(hold_h)), 1),
        "hold_h_p90": round(float(np.percentile(hold_h, 90)), 1),
        "max_concurrent": int(max_conc),
        "p90_conc_at_entry": int(np.percentile(conc_at_entry, 90)) if conc_at_entry else 0,
        "p95_conc_at_entry": int(np.percentile(conc_at_entry, 95)) if conc_at_entry else 0,
        "avg_conc_calendar": round(float(avg_conc_all), 2),
        "avg_conc_when_open": round(float(avg_conc_when_open), 2),
        "pct_time_in_market": round(float(open_sec / tot_sec), 4),
        "pct_time_4plus_open": round(float(conc_4p_sec / tot_sec), 4),
        "pct_time_7plus_open": round(float(conc_7p_sec / tot_sec), 4),
    }


def main() -> None:
    report: dict = {}

    # =========================================================================
    # SMOKE TEST 1: STATIC CODEBASE LEAKAGE PATTERN SCAN
    # =========================================================================
    print("=== SMOKE TEST 1: STATIC CODEBASE LEAKAGE PATTERN SCAN (src/*.py) ===")
    patterns = {
        "neg_shift": re.compile(r"\.shift\(\s*-"),
        "bfill": re.compile(r"\.(?:bfill|backfill)\s*\("),
        "center_true": re.compile(r"center\s*=\s*True"),
        "asof_forward_or_nearest": re.compile(r"direction\s*=\s*['\"](?:forward|nearest)['\"]"),
        "mt5_copy_rates_from": re.compile(r"copy_rates_from\s*\("),
    }
    static_hits = {k: [] for k in patterns}
    py_files = sorted(SRC.glob("*.py"))
    for pf in py_files:
        if pf.name == Path(__file__).name:
            continue
        lines = pf.read_text(encoding="utf-8", errors="ignore").splitlines()
        for ln_no, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            for pk, rx in patterns.items():
                if rx.search(line):
                    static_hits[pk].append(f"{pf.name}:{ln_no}: {stripped[:100]}")
    for pk, hits in static_hits.items():
        print(f"  Pattern {pk:26s}: {len(hits)} hits")
        for h in hits[:5]:
            print(f"      -> {h}")
    report["smoke1_static_scan"] = {k: {"count": len(v), "hits": v} for k, v in static_hits.items()}

    # Load primary & secondary feeds once
    print("\nLoading feeds (Dukascopy 2018-2026, Pepperstone GER40, Live 26H2, EUSTX50, FRA40)...")
    m1_dk = eng.load_dax_duka_m1(2018)
    d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, 7200))
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020)
    d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, 7200))
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26 = fe7.add_ek7_features(m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)[["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"]].copy())
    m1_eu = t12_mod.load_mt5_eu_clean("EUSTX50", 2017)
    d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, 7200))
    m1_fr = t12_mod.load_mt5_eu_clean("FRA40", 2017)
    d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, 7200))

    aux_leg = eng.load_daily_aux()
    deep_aux = fe11.load_deep_aux(None)
    aux13 = fe13.load_ek13_aux(None)

    t_dk_end = int(m1_dk.t[-1]) + 60
    t_l26 = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())
    t_2025 = int(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    print(f"Duka M1 range: {pd.Timestamp(m1_dk.t[0], unit='s', tz='UTC')} -> {pd.Timestamp(m1_dk.t[-1], unit='s', tz='UTC')} ({len(m1_dk.t):,} bars)")

    # Run baseline for all 16 strategies on DUKA + cache veto arrays
    dk_base = {}
    pep_base = {}
    eu_base = {}
    fr_base = {}
    l26_base = {}
    for sid in ALL16:
        tr, meta = a39_mod.run_unified_dx(m1_dk, sid, d1_dk, aux_leg, deep_aux, aux13)
        veto = u40_mod.compute_bar_veto_arrays(meta["df"], d1_dk, aux_leg, deep_aux)
        dk_base[sid] = (tr, meta, veto)
        trp, metap = a39_mod.run_unified_dx(m1_pep, sid, d1_pep, aux_leg, deep_aux, aux13)
        pep_base[sid] = (trp, metap, u40_mod.compute_bar_veto_arrays(metap["df"], d1_pep, aux_leg, deep_aux))
        tre, metae = a39_mod.run_unified_dx(m1_eu, sid, d1_eu, aux_leg, deep_aux, aux13)
        eu_base[sid] = (tre, metae, u40_mod.compute_bar_veto_arrays(metae["df"], d1_eu, aux_leg, deep_aux))
        trf, metaf = a39_mod.run_unified_dx(m1_fr, sid, d1_fr, aux_leg, deep_aux, aux13)
        fr_base[sid] = (trf, metaf, u40_mod.compute_bar_veto_arrays(metaf["df"], d1_fr, aux_leg, deep_aux))
        trl, metal = a39_mod.run_unified_dx(m1_l26, sid, d1_l26, aux_leg, deep_aux, aux13)
        l26_base[sid] = (trl, metal, u40_mod.compute_bar_veto_arrays(metal["df"], d1_l26, aux_leg, deep_aux))

    # =========================================================================
    # SMOKE TEST 2: END-TO-END 5-DATE PHYSICAL PREFIX-CUT (ALL 16 + U12 + U3)
    # =========================================================================
    print("\n=== SMOKE TEST 2: END-TO-END 5-DATE PHYSICAL TRUNCATION PREFIX-CUT (ALL 16 + U12 + U3) ===")
    cut_dates = ["2020-06-30", "2021-12-31", "2023-06-30", "2024-12-31", "2025-10-31"]
    pc_pass = 0
    pc_total = 0
    pc_max_diff = 0.0
    pc_failures = []

    for cstr in cut_dates:
        t_cut = int(dt.datetime.fromisoformat(cstr + "T23:59:59+00:00").timestamp())
        t_safe = t_cut - 10 * 86400  # trades closed <= t_safe cannot be clipped by file truncation
        m1_c = trunc_m1(m1_dk, t_cut)
        d1_c = fe7.add_ek7_features(eng.resample_causal(m1_c, 86400, 7200))
        aux_c = trunc_aux_leg(aux_leg, t_cut)
        daux_c = fe11.load_deep_aux(t_cut)
        a13_c = fe13.load_ek13_aux(t_cut)

        for sid in ALL16:
            pc_total += 1
            tr_full = dk_base[sid][0]
            tr_cut, meta_cut = a39_mod.run_unified_dx(m1_c, sid, d1_c, aux_c, daux_c, a13_c)
            f_sub = tr_full[tr_full["exit_t"] <= t_safe].reset_index(drop=True)
            c_sub = tr_cut[tr_cut["exit_t"] <= t_safe].reset_index(drop=True)
            ok = (
                len(f_sub) == len(c_sub)
                and np.array_equal(f_sub["entry_t"].to_numpy(), c_sub["entry_t"].to_numpy())
                and np.array_equal(f_sub["exit_t"].to_numpy(), c_sub["exit_t"].to_numpy())
            )
            diff = float(np.max(np.abs(f_sub["R"].to_numpy() - c_sub["R"].to_numpy()))) if (ok and len(f_sub) > 0) else (0.0 if ok else 999.0)
            if ok and diff < 1e-12:
                pc_pass += 1
                pc_max_diff = max(pc_max_diff, diff)
            else:
                pc_failures.append({"cut": cstr, "sid": sid, "n_full": len(f_sub), "n_cut": len(c_sub), "diff": diff})

            # Also verify U12 + U3 combined on cut vs full!
            pc_total += 1
            veto_c = u40_mod.compute_bar_veto_arrays(meta_cut["df"], d1_c, aux_c, daux_c)
            tr_v2_f, _ = run_u12_u3_combo(m1_dk, dk_base[sid][1], dk_base[sid][2], d1_dk, use_u12=True, use_u3=True)
            tr_v2_c, _ = run_u12_u3_combo(m1_c, meta_cut, veto_c, d1_c, use_u12=True, use_u3=True)
            fv = tr_v2_f[tr_v2_f["exit_t"] <= t_safe].reset_index(drop=True)
            cv = tr_v2_c[tr_v2_c["exit_t"] <= t_safe].reset_index(drop=True)
            ok2 = (
                len(fv) == len(cv)
                and np.array_equal(fv["entry_t"].to_numpy(), cv["entry_t"].to_numpy())
                and np.array_equal(fv["exit_t"].to_numpy(), cv["exit_t"].to_numpy())
            )
            diff2 = float(np.max(np.abs(fv["R"].to_numpy() - cv["R"].to_numpy()))) if (ok2 and len(fv) > 0) else (0.0 if ok2 else 999.0)
            if ok2 and diff2 < 1e-12:
                pc_pass += 1
                pc_max_diff = max(pc_max_diff, diff2)
            else:
                pc_failures.append({"cut": cstr, "sid": sid + "+U12U3", "n_full": len(fv), "n_cut": len(cv), "diff": diff2})

    print(f"  PHYSICAL PREFIX-CUT RESULT: {pc_pass}/{pc_total} PASS | max|ΔR|={pc_max_diff:.2e} | failures={len(pc_failures)}")
    if pc_failures:
        for fl in pc_failures[:10]:
            print("    FAIL:", fl)
    report["smoke2_prefix_cut"] = {"passed": pc_pass, "total": pc_total, "max_diff_r": pc_max_diff, "failures": pc_failures}

    # =========================================================================
    # SMOKE TEST 3: PER-TRADE CAUSAL TIMESTAMPS, MACRO LAG, XETRA SCHEDULED CLOCK & U12 AUDIT
    # =========================================================================
    print("\n=== SMOKE TEST 3: PER-TRADE CAUSAL TIMESTAMPS, MACRO LAG, XETRA CLOCK & U12 AUDIT ===")
    ts_total_trades = 0
    ts_violations = 0
    ts_details = {}
    xetra_early_close_trades = {}

    for sid in ALL16:
        tr, meta, veto = dk_base[sid]
        df = meta["df"]; idx = meta["idx"]
        v_d1 = v_en = v_gap = v_ex = v_ov = v_mac = 0
        min_mac_lag_h = 999999.0
        early_xetra_n = 0
        prev_ex = -1

        for row in tr.itertuples(index=False):
            ts_total_trades += 1
            k = int(row.sig_i)
            bi = int(idx[k])
            bar_tc = int(df["t_close"].iloc[bi])
            d1_tc = int(df["d1_t_close"].iloc[bi])
            en_t = int(row.entry_t); ex_t = int(row.exit_t)
            if d1_tc > bar_tc:
                v_d1 += 1
            if en_t < bar_tc:
                v_en += 1
            if (en_t - bar_tc) < 0 or (en_t - bar_tc) > 300:
                v_gap += 1
            if ex_t <= en_t:
                v_ex += 1
            if prev_ex > en_t:
                v_ov += 1
            prev_ex = ex_t

            if sid in MACRO_INFO:
                acol = MACRO_INFO[sid][0]
                av = int(df[acol].iloc[bi])
                if av > bar_tc:
                    v_mac += 1
                min_mac_lag_h = min(min_mac_lag_h, (bar_tc - av) / 3600.0)

            # Check scheduled Berlin clock boundary for Xetra cash-session clocks!
            if sid in ("DX_XETRA_BOND_2SM", "DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5"):
                dt_b = dt.datetime.fromtimestamp(bar_tc, tz=dt.timezone.utc).astimezone(BERLIN)
                bmin = dt_b.hour * 60 + dt_b.minute
                if sid == "DX_XETRA_BOND_2SM" and bmin < 1050:
                    early_xetra_n += 1
                elif sid == "DX_XETRA2B_CURVE_PREVH" and bmin not in (795, 1050):
                    early_xetra_n += 1
                elif sid == "RES_XETRA3B_NFCI_HH5" and bmin not in (710, 880, 1050):
                    early_xetra_n += 1

        tot_v = v_d1 + v_en + v_gap + v_ex + v_ov + v_mac
        ts_violations += tot_v
        ts_details[LABELS[sid]] = {
            "n_9y": int(len(tr)), "violations": int(tot_v),
            "min_macro_buffer_h": round(min_mac_lag_h, 2) if sid in MACRO_INFO else None,
            "early_xetra_close_trades": int(early_xetra_n) if sid in ("DX_XETRA_BOND_2SM", "DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5") else None,
        }
        if sid in ("DX_XETRA_BOND_2SM", "DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5"):
            xetra_early_close_trades[LABELS[sid]] = early_xetra_n

    # Test strict scheduled Berlin close for XETRA clocks (force t_close to exact 17:30 / 13:15 / 11:50-14:40-17:30!)
    xetra_strict_res = {}
    for sid, splits in [("DX_XETRA_BOND_2SM", 1), ("DX_XETRA2B_CURVE_PREVH", 2), ("RES_XETRA3B_NFCI_HH5", 3)]:
        tr0, meta0, veto0 = dk_base[sid]
        # Snap every bar_tc to exact scheduled Berlin boundary >= bar_tc
        tc_orig = meta0["tc"].copy()
        tc_sched = []
        for t_val in tc_orig:
            db = dt.datetime.fromtimestamp(int(t_val), tz=dt.timezone.utc).astimezone(BERLIN)
            bm = db.hour * 60 + db.minute
            if splits == 1:
                tgt = 1050
            elif splits == 2:
                tgt = 795 if bm <= 795 else 1050
            else:
                tgt = 710 if bm <= 710 else (880 if bm <= 880 else 1050)
            sch_dt = dt.datetime(db.year, db.month, db.day, tgt // 60, tgt % 60, 0, tzinfo=BERLIN)
            tc_sched.append(int(sch_dt.astimezone(dt.timezone.utc).timestamp()))
        meta_s = dict(meta0)
        meta_s["tc"] = np.array(tc_sched, dtype=np.int64)
        tr_s, _ = run_u12_u3_combo(m1_dk, meta_s, veto0, d1_dk)
        e0 = eng.eval_trades(tr0, eng.T_TEST_START, eng.T_TEST_END, n_boot=400)
        es = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=400)
        xetra_strict_res[LABELS[sid]] = {
            "early_close_n_9y": xetra_early_close_trades[LABELS[sid]],
            "orig_test": {"n": e0["n"], "wr": e0["wr"], "sum_r": e0["sum_r"], "pf": e0["pf"]},
            "strict_sched_test": {"n": es["n"], "wr": es["wr"], "sum_r": es["sum_r"], "pf": es["pf"]},
        }
        print(f"  XETRA Strict Scheduled Clock {LABELS[sid]}: early_close_9y={xetra_early_close_trades[LABELS[sid]]} | orig TEST n={e0['n']} WR={100*e0['wr']:.1f}% {e0['sum_r']:+.2f}R -> sched TEST n={es['n']} WR={100*es['wr']:.1f}% {es['sum_r']:+.2f}R")

    # Audit EVERY SINGLE U12_CUT_D1_E200 event across all 16 strategies!
    u12_events_all = []
    u12_viol = 0
    for sid in ALL16:
        _, meta, veto = dk_base[sid]
        _, log = run_u12_u3_combo(m1_dk, meta, veto, d1_dk, use_u12=True, use_u3=False)
        for ev in log:
            if not (ev["d1_bear_tc"] > ev["entry_t"] and ev["cut_m1_t"] >= ev["d1_bear_tc"] and ev["cut_o"] < ev["en_px"] and ev["d1_c"] <= ev["d1_e200"]):
                u12_viol += 1
            u12_events_all.append({**ev, "strat": LABELS[sid]})

    print(f"  PER-TRADE TIMESTAMPS: {ts_total_trades} trades audited across 16 strategies -> {ts_violations} violations!")
    print(f"  U12_CUT_D1_E200 CAUSAL AUDIT: {len(u12_events_all)} cuts across 9y -> {u12_viol} violations!")
    report["smoke3_timestamps_and_xetra"] = {
        "total_trades_9y": ts_total_trades, "total_violations": ts_violations,
        "per_strategy": ts_details, "xetra_strict_scheduled": xetra_strict_res,
        "u12_cuts_9y": len(u12_events_all), "u12_violations": u12_viol,
    }

    # =========================================================================
    # SMOKE TEST 4: PURE-PYTHON CLEAN-ROOM PARITY & ULTRA-PESSIMISTIC STRESS
    # =========================================================================
    print("\n=== SMOKE TEST 4: PURE-PYTHON CLEAN-ROOM PARITY, RB PARITY & EXTREME EXECUTION STRESS ===")
    parity_max_diff = 0.0
    parity_fail = 0
    stress_per_strat = {}

    # 4a) C99 vs Pure-Python RangeBar Parity on RB35, RB40, RB50, RB65, RB75 (2024 sample)
    m1_24 = eng.load_dax_duka_m1(2024)
    d1_24 = fe7.add_ek7_features(eng.resample_causal(m1_24, 86400, 7200))
    rb_parity = {}
    for mult in (0.35, 0.40, 0.50, 0.65, 0.75):
        bc = eng.build_event_bars_causal(m1_24, d1_24, "range", mult)
        bp_py = clean_room_pure_python_range_bars(m1_24, d1_24, mult)
        same_n = len(bc) == len(bp_py)
        md = max(float(np.max(np.abs(bc[col].to_numpy(float) - bp_py[col].to_numpy(float)))) for col in ("t", "t_close", "o", "h", "l", "c")) if same_n else 999.0
        rb_parity[f"RB{int(round(mult*100))}"] = {"bars_2024": len(bc), "exact_match": same_n and md < 1e-12, "max_diff": md}
    print("  Pure-Python RangeBar Parity (RB35/40/50/65/75):", {k: v["max_diff"] for k, v in rb_parity.items()})

    # 4b) Clean-room 1m simulator parity + stress tests on ALL 16 strategies
    tr_d1m_map, tr_d2m_map, tr_d5m_map = {}, {}, {}
    tr_sp15_map, tr_sp20_map, tr_sp30_map = {}, {}, {}
    tr_pess_map = {}

    for sid in ALL16:
        tr_c, meta, veto = dk_base[sid]
        tr_py, _ = run_u12_u3_combo(m1_dk, meta, veto, d1_dk)
        ok_p = (
            len(tr_c) == len(tr_py)
            and np.array_equal(tr_c["entry_t"].to_numpy(), tr_py["entry_t"].to_numpy())
            and np.array_equal(tr_c["exit_t"].to_numpy(), tr_py["exit_t"].to_numpy())
        )
        dp = float(np.max(np.abs(tr_c["R"].to_numpy() - tr_py["R"].to_numpy()))) if (ok_p and len(tr_c)) else 999.0
        if not ok_p or dp >= 1e-11:
            parity_fail += 1
        parity_max_diff = max(parity_max_diff, dp)

        tr_pess, _ = run_u12_u3_combo(m1_dk, meta, veto, d1_dk, no_pos_tp_gap=True, same_bar_lock_pess=True)
        tr_d1, _ = run_u12_u3_combo(m1_dk, meta, veto, d1_dk, entry_delay_bars=1)
        tr_d2, _ = run_u12_u3_combo(m1_dk, meta, veto, d1_dk, entry_delay_bars=2)
        tr_d5, _ = run_u12_u3_combo(m1_dk, meta, veto, d1_dk, entry_delay_bars=5)
        tr_s15, _ = run_u12_u3_combo(m1_dk, meta, veto, d1_dk, spread_mult=1.5, swap_mult=1.5)
        tr_s20, _ = run_u12_u3_combo(m1_dk, meta, veto, d1_dk, spread_mult=2.0, swap_mult=2.0)
        tr_s30, _ = run_u12_u3_combo(m1_dk, meta, veto, d1_dk, spread_mult=3.0, swap_mult=2.0)

        tr_pess_map[sid] = tr_pess
        tr_d1m_map[sid] = tr_d1; tr_d2m_map[sid] = tr_d2; tr_d5m_map[sid] = tr_d5
        tr_sp15_map[sid] = tr_s15; tr_sp20_map[sid] = tr_s20; tr_sp30_map[sid] = tr_s30

        e_base = eng.eval_trades(tr_c, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
        e_pess = eng.eval_trades(tr_pess, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
        e_d1 = eng.eval_trades(tr_d1, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
        e_d2 = eng.eval_trades(tr_d2, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
        e_d5 = eng.eval_trades(tr_d5, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
        e_s20 = eng.eval_trades(tr_s20, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)
        e_s30 = eng.eval_trades(tr_s30, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)

        # Extra macro lag +120h (+5 extra days!) for all 7 macro strategies
        mac120_r = None
        if sid in MACRO_INFO:
            if sid == "DX_XETRA_BOND_2SM":
                tm, _ = a29_mod.run_any_dx(m1_dk, sid, aux_leg, d1_override=d1_dk, macro_extra_delay_sec=120 * 3600)
            elif sid in ("DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5", "DX_H8_ICSA_REJ_RSI70"):
                tm, _ = a34_mod.run_ek11_dx(m1_dk, sid, deep_aux, d1_override=d1_dk, macro_extra_delay_sec=120 * 3600)
            else:
                tm, _ = a38_mod.run_ek13_dx(m1_dk, sid, aux13, d1_override=d1_dk, macro_extra_delay_sec=120 * 3600)
            mac120_r = eng.eval_trades(tm, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["sum_r"]

        stress_per_strat[LABELS[sid]] = {
            "base_sum_r": e_base["sum_r"], "pess_sum_r": e_pess["sum_r"],
            "d1m_sum_r": e_d1["sum_r"], "d2m_sum_r": e_d2["sum_r"], "d5m_sum_r": e_d5["sum_r"],
            "sp2x_sum_r": e_s20["sum_r"], "sp3x_sum_r": e_s30["sum_r"],
            "mac_plus120h_sum_r": mac120_r,
        }

    p_f15_base = eval_portfolio_full({s: dk_base[s][0] for s in FULL15}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
    p_f15_pess = eval_portfolio_full({s: tr_pess_map[s] for s in FULL15}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
    p_f15_d1 = eval_portfolio_full({s: tr_d1m_map[s] for s in FULL15}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
    p_f15_d2 = eval_portfolio_full({s: tr_d2m_map[s] for s in FULL15}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
    p_f15_d5 = eval_portfolio_full({s: tr_d5m_map[s] for s in FULL15}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
    p_f15_s15 = eval_portfolio_full({s: tr_sp15_map[s] for s in FULL15}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
    p_f15_s20 = eval_portfolio_full({s: tr_sp20_map[s] for s in FULL15}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
    p_f15_s30 = eval_portfolio_full({s: tr_sp30_map[s] for s in FULL15}, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")

    print(f"  C99 vs Pure-Python 1m Sim Parity: {16 - parity_fail}/16 PASS | max|ΔR|={parity_max_diff:.2e}")
    print(f"  FULL-15 Stress TEST: Base={p_f15_base['sum_r']:+.2f}R (Sh {p_f15_base['sharpe']}) | UltraPess={p_f15_pess['sum_r']:+.2f}R | +1m={p_f15_d1['sum_r']:+.2f}R | +2m={p_f15_d2['sum_r']:+.2f}R | +5m={p_f15_d5['sum_r']:+.2f}R | 1.5xSpr={p_f15_s15['sum_r']:+.2f}R | 2xSpr={p_f15_s20['sum_r']:+.2f}R | 3xSpr={p_f15_s30['sum_r']:+.2f}R")
    print(f"  Per-strat +1m positive: {sum(1 for v in stress_per_strat.values() if v['d1m_sum_r']>0)}/16 | +5m positive: {sum(1 for v in stress_per_strat.values() if v['d5m_sum_r']>0)}/16 | 2xSpr positive: {sum(1 for v in stress_per_strat.values() if v['sp2x_sum_r']>0)}/16 | 3xSpr positive: {sum(1 for v in stress_per_strat.values() if v['sp3x_sum_r']>0)}/16")
    print(f"  Macro +120h (+5 extra days!) positive: {sum(1 for v in stress_per_strat.values() if v['mac_plus120h_sum_r'] is not None and v['mac_plus120h_sum_r']>0)}/7 ->", {k: v["mac_plus120h_sum_r"] for k, v in stress_per_strat.items() if v["mac_plus120h_sum_r"] is not None})

    report["smoke4_parity_and_stress"] = {
        "rb_parity": rb_parity,
        "sim_parity_pass": 16 - parity_fail, "sim_parity_max_diff": parity_max_diff,
        "full15_stress": {
            "base": p_f15_base, "ultra_pess": p_f15_pess,
            "delay_1m": p_f15_d1, "delay_2m": p_f15_d2, "delay_5m": p_f15_d5,
            "spread_1_5x": p_f15_s15, "spread_2_0x": p_f15_s20, "spread_3_0x": p_f15_s30,
        },
        "per_strategy": stress_per_strat,
    }

    # =========================================================================
    # SMOKE TEST 5: SIGNAL-VS-PLACEBO MONTE CARLO (500 PERMS, BLIND TEST 2022-26)
    # =========================================================================
    print("\n=== SMOKE TEST 5: RANDOM-ENTRY PLACEBO TEST (500 PERMS: UNCONDITIONAL & D1>EMA200 BULL PLACEBO!) ===")
    rng = np.random.default_rng(20261208)
    placebo_res = {}
    pool_actual_r = []
    pool_bull_rand_means = np.zeros(500)
    pool_uncond_rand_means = np.zeros(500)
    pool_n_tot = 0

    for sid in ALL16:
        tr, meta, _ = dk_base[sid]
        df = meta["df"]
        sub_t = tr[(tr["entry_t"] >= eng.T_TEST_START) & (tr["entry_t"] < eng.T_TEST_END)]
        n_act = len(sub_t)
        act_avg = float(sub_t["R"].mean()) if n_act else 0.0
        act_wr = float((sub_t["R"] > 0).mean()) if n_act else 0.0

        # Precompute outcome of EVERY valid bar in Blind TEST (one_pos=False pool) for fast exact Monte Carlo!
        tc_all = df["t_close"].to_numpy(np.int64)
        sd_all = meta["sd_full"]
        min_sd = meta["min_sd"]
        bull_all = meta["bull"]
        in_test = (tc_all >= eng.T_TEST_START) & (tc_all < eng.T_TEST_END) & np.isfinite(sd_all) & (sd_all > min_sd)
        cand_idx = np.flatnonzero(in_test)
        tc_c = tc_all[cand_idx]; sd_c = sd_all[cand_idx]; op_c = df["c"].to_numpy(float)[cand_idx]
        da_c = np.ones(len(cand_idx), np.int8)
        if meta["ek"] == "TWOSTAGE":
            ts_p = meta.get("ts_params") or (1.10, 0.38, 0.12, 0.50, 0.70, 0.45)
            # Run directly via C kernel with one_pos=0 for full candidate pool!
            ei = np.searchsorted(m1_dk.t, tc_c, side="left").astype(np.int32)
            vld = ei < len(m1_dk.t) - 1
            safe = np.minimum(ei, len(m1_dk.t) - 1)
            vld &= ((m1_dk.t[safe] - tc_c) >= 0) & ((m1_dk.t[safe] - tc_c) <= 300)
            ei = np.where(vld, ei, -1).astype(np.int32)
            ns = len(tc_c)
            o_si = np.empty(ns, np.int32); o_et = np.empty(ns, np.int64); o_xt = np.empty(ns, np.int64)
            o_r = np.empty(ns, np.float64); o_bp = np.empty(ns, np.float64); o_hw = np.empty(ns, np.int8)
            tp_m, t1_m, l1_m, pf, t2_m, l2_m = ts_p
            nout = eng.LIB.sim_two_stage_lock(
                len(m1_dk.t), m1_dk.t, m1_dk.o, m1_dk.h, m1_dk.l, m1_dk.c, m1_dk.spr_pts,
                ns, np.ascontiguousarray(ei, np.int32), da_c, np.ascontiguousarray(sd_c, np.float64),
                np.ascontiguousarray(sd_c * tp_m, np.float64), np.ascontiguousarray(sd_c * t1_m, np.float64),
                np.ascontiguousarray(sd_c * l1_m, np.float64), float(pf),
                np.ascontiguousarray(sd_c * t2_m, np.float64), np.ascontiguousarray(sd_c * l2_m, np.float64),
                np.full(ns, int(meta["mh"] * 3600), np.int64),
                1.0, 1.0, float(eng.SWAP_LONG_BP), float(eng.SWAP_SHORT_BP),
                0, 0, np.zeros(ns, np.float64), o_si, o_et, o_xt, o_r, o_bp, o_hw,
            )
            tr_pool = pd.DataFrame({"sig_i": o_si[:nout], "R": o_r[:nout]})
        else:
            de_c = meta["de_all"][cand_idx]
            tr_pool = eng.run_dynamic_sim(
                m1_dk, tc_c, da_c, sd_c, np.full(len(cand_idx), 1e12), de_c,
                np.full(len(cand_idx), int(meta["mh"] * 3600), np.int64),
                1.0, 1.0, False, False, op_c, 300,
            )

        r_uncond = tr_pool["R"].to_numpy(float)
        is_bull_pool = bull_all[cand_idx[tr_pool["sig_i"].to_numpy(int)]]
        r_bull = r_uncond[is_bull_pool]

        # 500 Monte Carlo draws of size n_act without replacement (matching exact trade count!)
        k_u = min(n_act, len(r_uncond))
        k_b = min(n_act, len(r_bull))
        mc_u = np.array([rng.choice(r_uncond, size=k_u, replace=False).mean() for _ in range(500)]) if k_u > 0 else np.zeros(500)
        mc_b = np.array([rng.choice(r_bull, size=k_b, replace=False).mean() for _ in range(500)]) if k_b > 0 else np.zeros(500)
        p_u = float(np.mean(mc_u >= act_avg))
        p_b = float(np.mean(mc_b >= act_avg))
        wr_b = float(np.mean(r_bull > 0)) if len(r_bull) else 0.0
        wr_u = float(np.mean(r_uncond > 0)) if len(r_uncond) else 0.0

        if sid in FULL15:
            pool_actual_r.append(sub_t["R"].to_numpy(float))
            pool_bull_rand_means += mc_b * n_act
            pool_uncond_rand_means += mc_u * n_act
            pool_n_tot += n_act

        placebo_res[LABELS[sid]] = {
            "n_test": n_act, "actual_wr": round(act_wr, 4), "actual_avg_r": round(act_avg, 4),
            "uncond_placebo_wr": round(wr_u, 4), "uncond_placebo_avg_r": round(float(mc_u.mean()), 4), "p_vs_uncond": round(p_u, 4),
            "bull_placebo_wr": round(wr_b, 4), "bull_placebo_avg_r": round(float(mc_b.mean()), 4),
            "alpha_vs_bull_r": round(act_avg - float(mc_b.mean()), 4), "p_vs_bull": round(p_b, 4),
        }
        print(
            f"  {LABELS[sid]:7s}: Actual WR={100*act_wr:5.1f}% avgR={act_avg:+.4f} "
            f"| UncondRand WR={100*wr_u:5.1f}% avgR={mc_u.mean():+.4f} (p={p_u:.3f}) "
            f"| BullRand(D1>200) WR={100*wr_b:5.1f}% avgR={mc_b.mean():+.4f} | Alpha={act_avg-mc_b.mean():+.4f}R (p={p_b:.3f})"
        )

    pool_act_mean = float(np.concatenate(pool_actual_r).mean())
    pool_b_dist = pool_bull_rand_means / max(pool_n_tot, 1)
    pool_u_dist = pool_uncond_rand_means / max(pool_n_tot, 1)
    f15_placebo = {
        "n_test": pool_n_tot,
        "actual_avg_r": round(pool_act_mean, 4),
        "uncond_placebo_avg_r": round(float(pool_u_dist.mean()), 4),
        "p_vs_uncond": round(float(np.mean(pool_u_dist >= pool_act_mean)), 4),
        "bull_placebo_avg_r": round(float(pool_b_dist.mean()), 4),
        "alpha_vs_bull_r": round(pool_act_mean - float(pool_b_dist.mean()), 4),
        "p_vs_bull": round(float(np.mean(pool_b_dist >= pool_act_mean)), 4),
        "n_beat_bull_placebo": sum(1 for v in placebo_res.values() if v["alpha_vs_bull_r"] > 0),
        "n_beat_uncond_placebo": sum(1 for v in placebo_res.values() if v["actual_avg_r"] > v["uncond_placebo_avg_r"]),
    }
    print(
        f"  >>> FULL-15 POOLED PLACEBO: Actual={pool_act_mean:+.4f}R vs UncondRand={pool_u_dist.mean():+.4f}R (p={f15_placebo['p_vs_uncond']:.4f}) "
        f"| vs BullRand(D1>200)={pool_b_dist.mean():+.4f}R -> Signal Alpha={f15_placebo['alpha_vs_bull_r']:+.4f}R (p={f15_placebo['p_vs_bull']:.4f}) "
        f"| {f15_placebo['n_beat_bull_placebo']}/16 beat BullRand!"
    )
    report["smoke5_placebo"] = {"full15_pooled": f15_placebo, "per_strategy": placebo_res}

    # =========================================================================
    # SMOKE TEST 6: UPGRADE-V2 EXACT VERIFICATION (v1, +U12, +U12_MULTI, +U3, +U12+U3)
    # =========================================================================
    print("\n=== SMOKE TEST 6: UPGRADE-V2 VERIFICATION (v1 vs +U12 vs +U12_MULTI vs +U3 vs +U12+U3) ===")
    v2_configs = [
        ("v1_BASE", False, False, False),
        ("v2_U12", True, False, False),
        ("v2_U12_MULTIDAY", True, False, True),
        ("v2_U3", False, True, False),
        ("v2_U12_PLUS_U3", True, True, False),
    ]
    v2_results = {}
    v2_tr_maps_dk = {}

    for cname, u12, u3, mday in v2_configs:
        m_dk = {s: run_u12_u3_combo(m1_dk, dk_base[s][1], dk_base[s][2], d1_dk, u12, u3, mday)[0] for s in FULL15}
        m_dk60 = {s: run_u12_u3_combo(m1_dk, dk_base[s][1], dk_base[s][2], d1_dk, u12, u3, mday, entry_delay_bars=1)[0] for s in FULL15}
        m_pep = {s: run_u12_u3_combo(m1_pep, pep_base[s][1], pep_base[s][2], d1_pep, u12, u3, mday)[0] for s in FULL15}
        m_eu = {s: run_u12_u3_combo(m1_eu, eu_base[s][1], eu_base[s][2], d1_eu, u12, u3, mday)[0] for s in FULL15}
        m_fr = {s: run_u12_u3_combo(m1_fr, fr_base[s][1], fr_base[s][2], d1_fr, u12, u3, mday)[0] for s in FULL15}
        m_l26 = {s: run_u12_u3_combo(m1_l26, l26_base[s][1], l26_base[s][2], d1_l26, u12, u3, mday)[0] for s in FULL15}
        v2_tr_maps_dk[cname] = m_dk

        pt = eval_portfolio_full(m_dk, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
        pt60 = eval_portfolio_full(m_dk60, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
        pp = eval_portfolio_full(m_pep, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30")
        pe = eval_portfolio_full(m_eu, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30")
        pf = eval_portfolio_full(m_fr, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30")
        pl = eval_portfolio_full(m_l26, t_l26, eng.T_TEST_END, "2026-07-01", "2026-12-07")
        v2_results[cname] = {"test": pt, "test_60s": pt60, "pep_22_25": pp, "eu_18_25": pe, "fr_18_25": pf, "l26": pl}
        print(
            f"  {cname:16s} | TEST n={pt['n']:4d} FSL={pt['n_fsl']:3d}({100*pt['fsl_rate']:4.1f}%) WR={100*pt['wr']:5.1f}% "
            f"bp={pt['avg_bp']:+6.2f}(PF_bp {pt['pf_bp']:.3f}) sumR={pt['sum_r']:+7.2f} PF={pt['pf']:.2f} Sh={pt['sharpe']:.2f} DD={pt['max_dd_r']:5.2f}R({pt['max_dd_cal_days']}d) "
            f"| +60s={pt60['sum_r']:+7.2f}R | PEP={pp['sum_r']:+6.1f}R(Sh {pp['sharpe']:.2f}) | L26={pl['sum_r']:+5.2f}R | EU={pe['sum_r']:+6.1f}R"
        )
    report["smoke6_v2_verification"] = v2_results

    # =========================================================================
    # SMOKE TEST 7: CARD-TO-CODE PARITY & FULL RISK TRANSPARENCY (ALL 16 CARDS)
    # =========================================================================
    print("\n=== SMOKE TEST 7: CARD-TO-CODE PARITY AUDIT (ALL 16 SHADOW CARDS) ===")
    card_audit = {}
    card_mismatches = 0
    for sid in ALL16:
        cp = CARDS_DIR / CARD_FILES[sid]
        cd = json.loads(cp.read_text())
        tr = dk_base[sid][0]
        et = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        e9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=500)
        ek_m = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=500)
        is_shadow = (cd.get("status") == "SHADOW" and cd.get("verdikt") == "SHADOW")
        c9 = cd.get("all9y_2018_2026") or {}
        ck = cd.get("kesif_2018_2021") or {}
        c9_n = c9.get("n"); c9_r = c9.get("sum_r"); ck_n = ck.get("n")
        n9_ok = (c9_n is not None) and (int(c9_n) == int(e9["n"]))
        r9_ok = (c9_r is not None) and (abs(float(c9_r) - float(e9["sum_r"])) <= 0.15)
        nk_ok = (ck_n is not None) and (int(ck_n) == int(ek_m["n"]))
        ok_all = is_shadow and n9_ok and r9_ok and nk_ok
        if not ok_all:
            card_mismatches += 1
        card_audit[LABELS[sid]] = {
            "file": CARD_FILES[sid], "shadow_ok": is_shadow,
            "card_9y_n": c9_n, "recalc_9y_n": e9["n"],
            "card_9y_sum_r": c9_r, "recalc_9y_sum_r": e9["sum_r"],
            "card_k_n": ck_n, "recalc_k_n": ek_m["n"],
            "recalc_test_n": et["n"], "recalc_test_wr": et["wr"], "recalc_test_sum_r": et["sum_r"],
            "match": ok_all,
        }
    print(f"  CARD PARITY RESULT: {16 - card_mismatches}/16 EXACT MATCH & SHADOW!")
    if card_mismatches:
        for k, v in card_audit.items():
            if not v["match"]:
                print("    MISMATCH:", k, v)

    # Full Risk Transparency for CORE-12, FULL-15, FULL-16 (TEST + 9y)
    port_transparency = {}
    for pname, sids in [("CORE-12", CORE12), ("FULL-15", FULL15), ("FULL-16", ALL16)]:
        pm_dk = {s: dk_base[s][0] for s in sids}
        pt = eval_portfolio_full(pm_dk, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
        p9 = eval_portfolio_full(pm_dk, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2026-11-13")
        pt_c6 = eval_portfolio_full(pm_dk, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=6)
        pt_c4 = eval_portfolio_full(pm_dk, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=4)
        port_transparency[pname] = {"test": pt, "y9": p9, "test_cap6": pt_c6, "test_cap4": pt_c4}
        print(
            f"  {pname:8s} RISK (TEST): DD={pt['max_dd_r']}R ({pt['max_dd_cal_days']}d) | worstTr={pt['worst_trade_r']}R worstDay={pt['worst_day_r']}R "
            f"worstMo={pt['worst_month_r']}R({pt['worst_month_lbl']}) worstQ={pt['worst_qtr_r']}R({pt['worst_qtr_lbl']}) posMo={100*pt['pos_month_pct']:.1f}% maxLS={pt['max_loss_streak']} "
            f"| CAP6={pt_c6['sum_r']:+.1f}R(Sh {pt_c6['sharpe']}) CAP4={pt_c4['sum_r']:+.1f}R(Sh {pt_c4['sharpe']})"
        )
    report["smoke7_cards_and_risk"] = {"mismatches": card_mismatches, "cards": card_audit, "portfolios": port_transparency}

    # =========================================================================
    # CHECK 8: EXACT WEEKLY TRADE CADENCE & CONCURRENCY ANALYSIS
    # =========================================================================
    print("\n=== CHECK 8: WEEKLY TRADE CADENCE, BULL-VS-BEAR REGIME & CONCURRENCY ===")
    cadence_per_strat = {}
    for sid in ALL16:
        c_t = compute_cadence_and_concurrency({sid: dk_base[sid][0]}, d1_dk, eng.T_TEST_START, t_dk_end)
        c_9 = compute_cadence_and_concurrency({sid: dk_base[sid][0]}, d1_dk, eng.T_KESIF_START, t_dk_end)
        c_r = compute_cadence_and_concurrency({sid: dk_base[sid][0]}, d1_dk, t_2025, t_dk_end)
        cadence_per_strat[LABELS[sid]] = {
            "test_wk_all": c_t["avg_per_week_all"], "test_wk_bull": c_t["avg_per_week_bull"],
            "y9_wk_all": c_9["avg_per_week_all"], "y9_wk_bull": c_9["avg_per_week_bull"],
            "recent25_26_wk": c_r["avg_per_week_all"],
            "hold_h_med": c_t["hold_h_median"], "pct_in_mkt": c_t["pct_time_in_market"],
        }
        print(
            f"  {LABELS[sid]:7s}: TEST={c_t['avg_per_week_all']:.2f}/wk (Bull={c_t['avg_per_week_bull']:.2f}/wk) "
            f"| 9y={c_9['avg_per_week_all']:.2f}/wk | 25-26={c_r['avg_per_week_all']:.2f}/wk | medHold={c_t['hold_h_median']:.0f}h"
        )

    cadence_ports = {}
    port_sets = [
        ("CORE-12", {s: dk_base[s][0] for s in CORE12}, None),
        ("FULL-15_v1", {s: dk_base[s][0] for s in FULL15}, None),
        ("FULL-15_CAP6", {s: dk_base[s][0] for s in FULL15}, 6),
        ("FULL-15_CAP4", {s: dk_base[s][0] for s in FULL15}, 4),
        ("FULL-15+U12", v2_tr_maps_dk["v2_U12"], None),
        ("FULL-15+U3", v2_tr_maps_dk["v2_U3"], None),
        ("FULL-15+U12+U3", v2_tr_maps_dk["v2_U12_PLUS_U3"], None),
        ("FULL-16_v1", {s: dk_base[s][0] for s in ALL16}, None),
    ]
    print("\n  --- PORTFOLIO WEEKLY CADENCE & CONCURRENCY ---")
    for pname, tmap, cap_v in port_sets:
        ct = compute_cadence_and_concurrency(tmap, d1_dk, eng.T_TEST_START, t_dk_end, cap=cap_v)
        c9 = compute_cadence_and_concurrency(tmap, d1_dk, eng.T_KESIF_START, t_dk_end, cap=cap_v)
        cr = compute_cadence_and_concurrency(tmap, d1_dk, t_2025, t_dk_end, cap=cap_v)
        cadence_ports[pname] = {"test_22_26": ct, "y9_18_26": c9, "recent_25_26": cr}
        print(
            f"  {pname:15s} | TEST: {ct['avg_per_week_all']:4.2f}/wk (Bull {ct['avg_per_week_bull']:4.2f}/wk, Bear {ct['avg_per_week_bear']:4.2f}/wk; "
            f"med={ct['wk_quantiles_all']['p50']} bullMed={ct['wk_quantiles_bull']['p50']} p90={ct['wk_quantiles_bull']['p90']} max={ct['wk_quantiles_all']['max']} 0wk={100*ct['pct_zero_weeks_all']:.0f}%/bull0={100*ct['pct_zero_weeks_bull']:.0f}%) "
            f"| 25-26: {cr['avg_per_week_all']:4.2f}/wk | Conc avg={ct['avg_conc_calendar']:.1f}(open {ct['avg_conc_when_open']:.1f}) p90={ct['p90_conc_at_entry']} max={ct['max_concurrent']} "
            f"| E[R]/wk={ct['exp_r_per_week_all']:+.3f}R (Bull {ct['exp_r_per_week_bull']:+.3f}R, Mo {ct['exp_r_per_month_all']:+.2f}R)"
        )

    report["check8_weekly_cadence"] = {"per_strategy": cadence_per_strat, "portfolios": cadence_ports}

    out_p = OUT / "master_smoke_leakage_and_cadence_audit.json"
    out_p.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nALL 8 MASTER AUDIT STAGES COMPLETE! Saved -> {out_p}")


if __name__ == "__main__":
    main()

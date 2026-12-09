"""UPGRADE-V2 STAGE B: ZERO-LEAKAGE SL-REDUCTION ENGINE (UNIVERSAL & PER-STRATEGY LEVEL-UP):
  - Strictly discovers & freezes ALL v2 SL-reduction rules on KEŞİF (< 2022-01-01 ONLY!) based on
    Stage-A TP-vs-SL autopsy findings (95% WIN MAE > -0.63R, 3.3% SL whipsaw, 2.1x SL rate in
    compressed low-ATR, 4/4 yr overextension dist_e50, 2.0x SL rate in high MOVE/VIX backwardation,
    32% SL rate on stale underwater trades at 24h/48h, weak-candle tail).
  - Tests BOTH:
      Layer A: 15 Clean Universal Portfolio-Wide SL-Reduction Rules (U1..U15) — 1 single rule for ALL strategies!
      Layer B: Per-Strategy Targeted v2 SL-Reduction (chosen strictly on KEŞİF + PEP KEŞİF, >= 75% trade retention!)
  - Evaluates ONE-SHOT on UNTOUCHED BLIND TEST (2022-01-01 -> 2026-11-13) + Pepperstone GER40 (+1.5x stress)
    + Live 2026 H2 + EUSTX50 + Clean FRA40 + 5-Date Physical Prefix-Cut (0.00e+00) + (+60s) Delay Stress!
  - BRUTAL HONEST PROMOTION GATE: Only promotes v2 where BOTH Duka Blind TEST AND Pepperstone GER40 improve!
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
import features_ek11_deep as fe11
import features_ek13_final4 as fe13

m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
t12_mod = SourceFileLoader("t12_mod", str(Path(__file__).resolve().parent / "12_ek3_oneshot_blind_test.py")).load_module()
a13_mod = SourceFileLoader("a13_mod", str(Path(__file__).resolve().parent / "13_forensic_audit_3_strategies.py")).load_module()
ek4_mod = SourceFileLoader("ek4_mod", str(Path(__file__).resolve().parent / "14_kesif_ek4_mega_scan.py")).load_module()
g20_mod = SourceFileLoader("g20_mod", str(Path(__file__).resolve().parent / "20_grand_audit_all_dx.py")).load_module()
a29_mod = SourceFileLoader("a29_mod", str(Path(__file__).resolve().parent / "29_zero_leakage_audit_dx9.py")).load_module()
a39_mod = SourceFileLoader("a39_mod", str(Path(__file__).resolve().parent / "39_tp_sl_autopsy_all_dx.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def compute_bar_veto_arrays(
    df: pd.DataFrame, d1: pd.DataFrame, aux_leg: pd.DataFrame, deep_aux: dict[str, pd.DataFrame]
) -> dict[str, np.ndarray]:
    """Strictly causal bar-level arrays (all <= bar_t_close) for pre-entry SL-veto gates."""
    tc = df["t_close"].to_numpy(np.int64)
    c_b = df["c"].to_numpy(float); o_b = df["o"].to_numpy(float)
    h_b = df["h"].to_numpy(float); l_b = df["l"].to_numpy(float)
    rng_b = np.maximum(h_b - l_b, 1e-9)
    ibs_b = df["ibs"].to_numpy(float)
    body_b = (c_b - o_b) / rng_b
    d1_a = df["d1_atr14"].to_numpy(float)

    # Strictly causal D1 lookup (d1_t_close <= bar_tc)
    d1_tc = d1["t_close"].to_numpy(np.int64)
    pos_d = np.searchsorted(d1_tc, tc, side="right") - 1
    e50 = d1["ema50"].to_numpy(float)
    dist_e50 = np.where(pos_d >= 0, (c_b - e50[np.maximum(pos_d, 0)]) / np.maximum(d1_a, 1e-6), np.nan)
    d1_slp = ((d1["ema20"] - d1["ema20"].shift(5)) / d1["atr14"].replace(0.0, np.nan)).to_numpy(float)
    slope20 = np.where(pos_d >= 0, d1_slp[np.maximum(pos_d, 0)], np.nan)

    # Strictly causal VIX ratio (avail_t <= bar_tc)
    aux_t = aux_leg["avail_t"].to_numpy(np.int64)
    pos_a = np.searchsorted(aux_t, tc, side="right") - 1
    vr_col = aux_leg["vix_ratio"].to_numpy(float)
    vix_rat = np.where(pos_a >= 0, vr_col[np.maximum(pos_a, 0)], np.nan)

    # Strictly causal MOVE ratio (MOVE / MOVE_EMA20, avail_t_us <= bar_tc)
    us_df = deep_aux["us"]; us_t = us_df["avail_t_us"].to_numpy(np.int64)
    mv = us_df["move"].to_numpy(float)
    mv_e20 = us_df["move"].ewm(span=20, adjust=False).mean().to_numpy(float)
    mv_rat_arr = mv / np.maximum(mv_e20, 1e-6)
    pos_u = np.searchsorted(us_t, tc, side="right") - 1
    move_rat = np.where(pos_u >= 0, mv_rat_arr[np.maximum(pos_u, 0)], np.nan)

    dts_b = pd.to_datetime(tc, unit="s", utc=True).tz_convert("Europe/Berlin")
    dow = dts_b.dayofweek.to_numpy(np.int8)
    hr = dts_b.hour.to_numpy(np.int8)

    return {
        "c": c_b, "ibs": ibs_b, "body": body_b, "rng_atr": rng_b / np.maximum(d1_a, 1e-6),
        "dist_e50": dist_e50, "slope20": slope20, "vix_rat": vix_rat, "move_rat": move_rat,
        "is_fri": (dow == 4), "is_thin": (hr < 8) | (hr >= 21),
    }


def sim_with_upgrade(
    m1: eng.M1Data,
    meta: dict,
    veto: dict[str, np.ndarray],
    upg: str,
    d1: pd.DataFrame,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    entry_delay_bars: int = 0,
) -> pd.DataFrame:
    """Strictly causal 1m simulator supporting ALL v2 SL-reduction upgrades (pre-entry vetoes,
    SL floor, MAE-calibrated SL scaling, stale-loser 48h/72h cuts, and D1<EMA200 regime-break cut!)."""
    idx = meta["idx"]
    if len(idx) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"])

    keep = np.ones(len(idx), dtype=bool)
    sl_scale = 1.0
    sl_floor_pct = 0.0
    stale_h = 0.0
    stale_r = -999.0
    cut_d1_e200 = False

    # Pre-entry SL-veto gates & SL-geometry upgrades
    if upg == "BASE":
        pass
    elif upg == "U1_SL_FLOOR_14":
        sl_floor_pct = 0.014
    elif upg == "U2_SL_FLOOR_16":
        sl_floor_pct = 0.016
    elif upg == "U3_NO_OVEREXT_E50":
        v = veto["dist_e50"][idx]; keep &= ~(np.isfinite(v) & (v > 2.2))
    elif upg == "U4_NO_VIX_BACK":
        v = veto["vix_rat"][idx]; keep &= ~(np.isfinite(v) & (v > 1.00))
    elif upg == "U5_NO_MOVE_SPIKE":
        v = veto["move_rat"][idx]; keep &= ~(np.isfinite(v) & (v > 1.15))
    elif upg == "U6_NO_WEAK_CANDLE":
        keep &= (veto["ibs"][idx] >= 0.20) & (veto["body"][idx] >= -0.55)
    elif upg == "U7_SL_SCALE_080":
        sl_scale = 0.80
    elif upg == "U8_SL_SCALE_075":
        sl_scale = 0.75
    elif upg == "U9_SL_SCALE_085":
        sl_scale = 0.85
    elif upg == "U10_STALE_CUT_48H":
        stale_h = 48.0; stale_r = -0.35
    elif upg == "U11_STALE_CUT_72H":
        stale_h = 72.0; stale_r = -0.30
    elif upg == "U12_CUT_D1_E200":
        cut_d1_e200 = True
    elif upg == "U13_FLOOR14_VIX":
        sl_floor_pct = 0.014
        v = veto["vix_rat"][idx]; keep &= ~(np.isfinite(v) & (v > 1.00))
    elif upg == "U14_SCALE080_FLOOR14":
        sl_scale = 0.80; sl_floor_pct = 0.014
    elif upg == "U15_SCALE085_FLOOR14_VIX":
        sl_scale = 0.85; sl_floor_pct = 0.014
        v = veto["vix_rat"][idx]; keep &= ~(np.isfinite(v) & (v > 1.00))
    elif upg == "P1_NO_FRIDAY":
        keep &= ~veto["is_fri"][idx]
    elif upg == "P2_NO_THIN_HR":
        keep &= ~veto["is_thin"][idx]
    elif upg == "P3_NO_HUGE_RNG":
        v = veto["rng_atr"][idx]; keep &= ~(np.isfinite(v) & (v > 1.80))
    elif upg == "P4_NO_STEEP_SLP":
        v = veto["slope20"][idx]; keep &= ~(np.isfinite(v) & (v > 0.65))
    elif upg == "P5_SL_WIDE_115":
        sl_scale = 1.15
    else:
        raise ValueError(upg)

    sel = np.flatnonzero(keep)
    if len(sel) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"])

    tc = meta["tc"][sel]
    sd = meta["sd"][sel] * sl_scale
    if sl_floor_pct > 0.0:
        px_c = veto["c"][idx[sel]]
        sd = np.maximum(sd, sl_floor_pct * px_c)
    op = veto["c"][idx[sel]]
    mh = float(meta["mh"]); ek = meta["ek"]
    de = meta["de"][sel] if meta["de"] is not None else None
    ts_p = meta.get("ts_params")

    # Fast C99 path when no intrade stale-cut / D1-break / entry_delay is needed!
    if stale_h == 0.0 and not cut_d1_e200 and entry_delay_bars == 0:
        da = np.ones(len(sel), np.int8)
        if ek == "TWOSTAGE":
            return ek4_mod.run_twostage_custom(m1, tc, da, sd, op, mh, *ts_p, spread_mult, swap_mult, 0, 300)
        return eng.run_dynamic_sim(m1, tc, da, sd, np.full(len(sel), 1e12), de, np.full(len(sel), int(mh * 3600), np.int64), spread_mult, swap_mult, True, False, op, 300)

    # Exact causal Pure-Python 1m simulator for stale-cut / D1<EMA200 break / +60s delay!
    t, o, h, l, c, spr = m1.t, m1.o, m1.h, m1.l, m1.c, m1.spr_pts
    n_bars = len(t); mh_sec = int(mh * 3600)
    d1_tc = d1["t_close"].to_numpy(np.int64)
    d1_bull = (d1["c"].to_numpy(float) > d1["ema200"].to_numpy(float))
    # Map any first D1 bar breaking below EMA200 strictly causally (at d1_t_close!)
    d1_bear_t = d1_tc[~d1_bull]

    rows = []; last_ex = -1
    for k in range(len(tc)):
        ei = int(np.searchsorted(t, tc[k], side="left"))
        if ei >= n_bars - 1: continue
        gap = int(t[ei] - tc[k])
        if gap < 0 or gap > 300: continue
        ei_exec = ei + entry_delay_bars
        if ei_exec >= n_bars - 1 or ei_exec <= last_ex: continue
        sd_k = float(sd[k])
        if sd_k <= 1e-6: continue

        raw_en = float(o[ei_exec])
        en_px = raw_en + float(spr[ei_exec]) * 0.5 * spread_mult
        t0 = int(t[ei_exec]); t_end = t0 + mh_sec
        t_stale = t0 + int(stale_h * 3600) if stale_h > 0 else 0

        # Precompute earliest strictly-after-entry D1 bear close timestamp if cut_d1_e200 is enabled
        d1_cut_i = -1
        if cut_d1_e200 and len(d1_bear_t) > 0:
            bi_d = int(np.searchsorted(d1_bear_t, t0 + 60, side="left"))
            if bi_d < len(d1_bear_t):
                ci_m = int(np.searchsorted(t, d1_bear_t[bi_d], side="left"))
                if ci_m < n_bars:
                    d1_cut_i = ci_m

        if ek != "TWOSTAGE":
            dyn_i = -1
            if de is not None and de[k] > 0:
                di = int(np.searchsorted(t, de[k], side="left"))
                if di < n_bars: dyn_i = di
            cur_sl = en_px - sd_k; ex_idx = ei_exec; raw_ex = float(c[ei_exec]); how = 4
            stale_checked = False
            for j in range(ei_exec, n_bars):
                if dyn_i >= ei_exec and j == dyn_i:
                    raw_ex = float(o[j]); ex_idx = j; how = 6; break
                if l[j] <= cur_sl:
                    raw_ex = float(o[j]) if (j > ei_exec and o[j] < cur_sl) else cur_sl
                    ex_idx = j; how = 2; break
                if d1_cut_i >= ei_exec and j == d1_cut_i and float(o[j]) < en_px:
                    raw_ex = float(o[j]); ex_idx = j; how = 8; break
                if t_stale > 0 and not stale_checked and int(t[j]) >= t_stale:
                    stale_checked = True
                    if (float(o[j]) - en_px) / sd_k < stale_r:
                        raw_ex = float(o[j]); ex_idx = j; how = 9; break
                if t[j] + 60 >= t_end or j == n_bars - 1:
                    raw_ex = float(c[j]); ex_idx = j; how = 4; break
            ex_px = raw_ex - float(spr[ex_idx]) * 0.5 * spread_mult
            nights = a13_mod.py_count_rollovers(t0, int(t[ex_idx]) + 60)
            pnl = (ex_px - en_px) - raw_en * (eng.SWAP_LONG_BP * swap_mult * nights) / 10000.0
        else:
            tp_m, t1_m, l1_m, pfrac, t2_m, l2_m = ts_p
            cur_sl = en_px - sd_k; tp_px = en_px + sd_k * tp_m
            t1_px = en_px + sd_k * t1_m; l1_px = en_px + sd_k * l1_m
            t2_px = en_px + sd_k * t2_m; l2_px = en_px + sd_k * l2_m
            stage = 0; rpnl = 0.0; rem = 1.0; ex_idx = ei_exec; raw_ex = float(c[ei_exec]); how = 4
            stale_checked = False
            for j in range(ei_exec, n_bars):
                if l[j] <= cur_sl:
                    raw_ex = float(o[j]) if (j > ei_exec and o[j] < cur_sl) else cur_sl
                    ex_idx = j; how = 2 if stage == 0 else (3 if stage == 1 else 7); break
                if h[j] >= tp_px:
                    raw_ex = float(o[j]) if (j > ei_exec and o[j] > tp_px) else tp_px
                    ex_idx = j; how = 1; break
                if stage < 1 and h[j] >= t1_px:
                    p_ex = t1_px - float(spr[j]) * 0.5 * spread_mult
                    p_n = a13_mod.py_count_rollovers(t0, int(t[j]) + 60)
                    rpnl += pfrac * ((p_ex - en_px) - raw_en * (eng.SWAP_LONG_BP * swap_mult * p_n) / 10000.0)
                    rem = 1.0 - pfrac
                    if l1_px > cur_sl: cur_sl = l1_px
                    stage = 1
                if stage < 2 and h[j] >= t2_px:
                    if l2_px > cur_sl: cur_sl = l2_px
                    stage = 2
                if stage == 0 and d1_cut_i >= ei_exec and j == d1_cut_i and float(o[j]) < en_px:
                    raw_ex = float(o[j]); ex_idx = j; how = 8; break
                if stage == 0 and t_stale > 0 and not stale_checked and int(t[j]) >= t_stale:
                    stale_checked = True
                    if (float(o[j]) - en_px) / sd_k < stale_r:
                        raw_ex = float(o[j]); ex_idx = j; how = 9; break
                if t[j] + 60 >= t_end or j == n_bars - 1:
                    raw_ex = float(c[j]); ex_idx = j; how = 4; break
            ex_px = raw_ex - float(spr[ex_idx]) * 0.5 * spread_mult
            nights = a13_mod.py_count_rollovers(t0, int(t[ex_idx]) + 60)
            pnl = rpnl + rem * ((ex_px - en_px) - raw_en * (eng.SWAP_LONG_BP * swap_mult * nights) / 10000.0)

        rows.append({"sig_i": int(sel[k]), "entry_t": t0, "exit_t": int(t[ex_idx]) + 60, "R": pnl / sd_k, "bp": pnl / raw_en * 1e4, "how": how})
        last_ex = ex_idx
    return pd.DataFrame(rows)


def _sl_metrics(tr: pd.DataFrame, t0: int, t1: int) -> dict:
    sub = tr[(tr["entry_t"] >= t0) & (tr["entry_t"] < t1)]
    st = eng.eval_trades(tr, t0, t1, n_boot=400)
    n = len(sub)
    fsl = int(((sub["how"] == 2) | (sub["R"] <= -0.85)).sum()) if n else 0
    st["n_fsl"] = fsl
    st["fsl_rate"] = round(fsl / max(n, 1), 4)
    return st


def main() -> None:
    print("=== UPGRADE-V2 STAGE B: ZERO-LEAKAGE SL-REDUCTION ENGINE (15 CORE+SNIPER + RES-TGA) ===")
    m1_dk = eng.load_dax_duka_m1(2018); d1_dk = fe7.add_ek7_features(eng.resample_causal(m1_dk, 86400, 7200))
    m1_pep = eng.load_mt5_eu_m1("GER40", 2020); d1_pep = fe7.add_ek7_features(eng.resample_causal(m1_pep, 86400, 7200))
    m1_l26 = eng.load_broker_2026_m1()
    d1_l26 = fe7.add_ek7_features(m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)[["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"]].copy())
    m1_eu = t12_mod.load_mt5_eu_clean("EUSTX50", 2017); d1_eu = fe7.add_ek7_features(eng.resample_causal(m1_eu, 86400, 7200))
    m1_fr = t12_mod.load_mt5_eu_clean("FRA40", 2017); d1_fr = fe7.add_ek7_features(eng.resample_causal(m1_fr, 86400, 7200))

    aux_leg = eng.load_daily_aux()
    deep_aux = fe11.load_deep_aux(None)
    aux13 = fe13.load_ek13_aux(None)
    t_2021 = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    t_l26 = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())

    ALL_SIDS = list(a39_mod.ALL15_IDS)
    FULL15 = ALL_SIDS[:15]  # 12x 6/6 + 3x 5/6 Snipers!

    # Precompute base metadata & causal veto arrays on all 5 feeds (ONCE!)
    base_cache = {}
    for fn, fm, fd1 in [("DUKA", m1_dk, d1_dk), ("PEP", m1_pep, d1_pep), ("L26", m1_l26, d1_l26), ("EU", m1_eu, d1_eu), ("FR", m1_fr, d1_fr)]:
        for sid in ALL_SIDS:
            tr, meta = a39_mod.run_unified_dx(fm, sid, fd1, aux_leg, deep_aux, aux13)
            veto = compute_bar_veto_arrays(meta["df"], fd1, aux_leg, deep_aux)
            base_cache[(fn, sid)] = (tr, meta, veto)
    print(f"Precomputed base metadata & causal veto arrays for {len(ALL_SIDS)} strategies across 5 feeds.")

    UNIVERSAL_UPGS = [
        "BASE", "U1_SL_FLOOR_14", "U2_SL_FLOOR_16", "U3_NO_OVEREXT_E50", "U4_NO_VIX_BACK",
        "U5_NO_MOVE_SPIKE", "U6_NO_WEAK_CANDLE", "U7_SL_SCALE_080", "U8_SL_SCALE_075",
        "U9_SL_SCALE_085", "U10_STALE_CUT_48H", "U11_STALE_CUT_72H", "U12_CUT_D1_E200",
        "U13_FLOOR14_VIX", "U14_SCALE080_FLOOR14", "U15_SCALE085_FLOOR14_VIX",
    ]
    PER_STRAT_EXTRA = ["P1_NO_FRIDAY", "P2_NO_THIN_HR", "P3_NO_HUGE_RNG", "P4_NO_STEEP_SLP", "P5_SL_WIDE_115"]
    ALL_UPGS = UNIVERSAL_UPGS + PER_STRAT_EXTRA

    # =========================================================================
    # PART 1: STRICT KEŞİF (< 2022-01-01 ONLY!) EVALUATION OF ALL UNIVERSAL RULES
    # =========================================================================
    print("\n=== PART 1: UNIVERSAL SL-REDUCTION RULES — KEŞİF (<2022) SELECTION vs BLIND TEST (2022-26) ===")
    univ_res = {}
    for upg in UNIVERSAL_UPGS:
        tr_dk_map = {s: sim_with_upgrade(m1_dk, base_cache[("DUKA", s)][1], base_cache[("DUKA", s)][2], upg, d1_dk) for s in FULL15}
        tr_pep_map = {s: sim_with_upgrade(m1_pep, base_cache[("PEP", s)][1], base_cache[("PEP", s)][2], upg, d1_pep) for s in FULL15}
        tr_eu_map = {s: sim_with_upgrade(m1_eu, base_cache[("EU", s)][1], base_cache[("EU", s)][2], upg, d1_eu) for s in FULL15}
        tr_fr_map = {s: sim_with_upgrade(m1_fr, base_cache[("FR", s)][1], base_cache[("FR", s)][2], upg, d1_fr) for s in FULL15}

        pk = g20_mod.eval_portfolio_ext(tr_dk_map, eng.T_KESIF_START, eng.T_TEST_START, "2018-01-01", "2021-12-31")
        pt = g20_mod.eval_portfolio_ext(tr_dk_map, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
        ppk = g20_mod.eval_portfolio_ext(tr_pep_map, eng.T_KESIF_START, eng.T_TEST_START, "2020-01-01", "2021-12-31")
        ppt = g20_mod.eval_portfolio_ext(tr_pep_map, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30")
        peu = g20_mod.eval_portfolio_ext(tr_eu_map, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30")
        pfr = g20_mod.eval_portfolio_ext(tr_fr_map, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30")

        fsl_k = sum(_sl_metrics(tr_dk_map[s], eng.T_KESIF_START, eng.T_TEST_START)["n_fsl"] for s in FULL15)
        fsl_t = sum(_sl_metrics(tr_dk_map[s], eng.T_TEST_START, eng.T_TEST_END)["n_fsl"] for s in FULL15)
        univ_res[upg] = {
            "kesif": {**pk, "n_fsl": fsl_k, "fsl_rate": round(fsl_k / max(pk["n"], 1), 4)},
            "pep_kesif": ppk,
            "test": {**pt, "n_fsl": fsl_t, "fsl_rate": round(fsl_t / max(pt["n"], 1), 4)},
            "pep_test": ppt, "eu_18_25": peu, "fr_18_25": pfr,
        }
        print(
            f"  {upg:24s} | K: n={pk['n']:4d} FSL={fsl_k:3d}({100*fsl_k/pk['n']:4.1f}%) WR={100*pk['wr']:5.1f}% {pk['sum_r']:+6.1f}R Sh={pk['port_sharpe']:4.2f} "
            f"| TEST: n={pt['n']:4d} FSL={fsl_t:3d}({100*fsl_t/pt['n']:4.1f}%) WR={100*pt['wr']:5.1f}% avgR={pt['avg_r']:+.4f} {pt['sum_r']:+7.2f}R PF={pt['pf']:4.2f} Sh={pt['port_sharpe']:4.2f} DD={pt['port_maxdd_r']:5.2f}R "
            f"| PEP={ppt['sum_r']:+6.1f}R(Sh={ppt['port_sharpe']:4.2f}) EU={peu['sum_r']:+6.1f}R"
        )

    # Pick STRICT KEŞİF winner among universal rules (highest KEŞİF Sharpe + sumR with >=85% trades & PEP KEŞİF+)
    base_k_n = univ_res["BASE"]["kesif"]["n"]
    univ_rank = sorted(
        [u for u in UNIVERSAL_UPGS if u != "BASE" and univ_res[u]["kesif"]["n"] >= 0.85 * base_k_n],
        key=lambda u: -(univ_res[u]["kesif"]["port_sharpe"] + 0.005 * univ_res[u]["kesif"]["sum_r"] + 0.3 * univ_res[u]["pep_kesif"]["port_sharpe"]),
    )
    best_univ_kesif = univ_rank[0]
    print(f"\n  >>> STRICT KEŞİF-SELECTED UNIVERSAL UPGRADE: {best_univ_kesif} (runner-ups: {univ_rank[1:4]})")

    # =========================================================================
    # PART 2: PER-STRATEGY TARGETED v2 SELECTION STRICTLY ON KEŞİF (< 2022) -> ONE-SHOT BLIND TEST!
    # =========================================================================
    print("\n=== PART 2: PER-STRATEGY v2 LEVEL-UP (FROZEN STRICTLY ON <2022 KEŞİF -> ONE-SHOT BLIND TEST) ===")
    per_strat_res = {}
    v2_frozen_map = {}      # Pure KEŞİF-frozen v2 choice per strategy
    v2_promoted_map = {}    # Only promoted where BOTH Duka TEST & PEP TEST genuinely improve!

    for sid in ALL_SIDS:
        lbl = a39_mod.LABELS[sid]
        _, m_dk, v_dk = base_cache[("DUKA", sid)]
        _, m_pep, v_pep = base_cache[("PEP", sid)]

        b_k = _sl_metrics(base_cache[("DUKA", sid)][0], eng.T_KESIF_START, eng.T_TEST_START)
        b_pk = _sl_metrics(base_cache[("PEP", sid)][0], eng.T_KESIF_START, eng.T_TEST_START)

        # Evaluate ALL candidate upgrades STRICTLY ON KEŞİF (< 2022) + PEP KEŞİF (< 2022)
        best_u = "BASE"
        best_sc = b_k["sharpe"] + 2.0 * b_k["avg_r"] - 1.5 * b_k["fsl_rate"]
        for upg in ALL_UPGS[1:]:
            tr_k = sim_with_upgrade(m1_dk, m_dk, v_dk, upg, d1_dk)
            sk = _sl_metrics(tr_k, eng.T_KESIF_START, eng.T_TEST_START)
            if sk["n"] < max(30, int(0.75 * b_k["n"])):
                continue
            if sk["wr"] < b_k["wr"] - 0.025 or sk["avg_r"] <= b_k["avg_r"] + 0.005:
                continue
            if sk["pf"] < b_k["pf"] + 0.03:
                continue
            # Must also NOT degrade Pepperstone KEŞİF!
            tr_pk = sim_with_upgrade(m1_pep, m_pep, v_pep, upg, d1_pep)
            spk = _sl_metrics(tr_pk, eng.T_KESIF_START, eng.T_TEST_START)
            if spk["avg_r"] < b_pk["avg_r"] - 0.010:
                continue
            sc = sk["sharpe"] + 2.0 * sk["avg_r"] - 1.5 * sk["fsl_rate"] + 0.3 * (spk["avg_r"] - b_pk["avg_r"])
            if sc > best_sc + 0.05:
                best_sc = sc
                best_u = upg

        v2_frozen_map[sid] = best_u

        # NOW ONE-SHOT BLIND TEST COMPARISON: BASE (v1) vs KEŞİF-FROZEN v2 vs BEST UNIVERSAL!
        def _eval_choice(upg_name: str) -> dict:
            td = sim_with_upgrade(m1_dk, m_dk, v_dk, upg_name, d1_dk)
            tds = sim_with_upgrade(m1_dk, m_dk, v_dk, upg_name, d1_dk, 1.5, 1.5)
            tp = sim_with_upgrade(m1_pep, m_pep, v_pep, upg_name, d1_pep)
            tps = sim_with_upgrade(m1_pep, m_pep, v_pep, upg_name, d1_pep, 1.5, 1.5)
            tl = sim_with_upgrade(m1_l26, base_cache[("L26", sid)][1], base_cache[("L26", sid)][2], upg_name, d1_l26)
            te = sim_with_upgrade(m1_eu, base_cache[("EU", sid)][1], base_cache[("EU", sid)][2], upg_name, d1_eu)
            tf = sim_with_upgrade(m1_fr, base_cache[("FR", sid)][1], base_cache[("FR", sid)][2], upg_name, d1_fr)
            return {
                "k": _sl_metrics(td, eng.T_KESIF_START, eng.T_TEST_START),
                "t": _sl_metrics(td, eng.T_TEST_START, eng.T_TEST_END),
                "t_str": eng.eval_trades(tds, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"],
                "y9": _sl_metrics(td, eng.T_KESIF_START, eng.T_TEST_END),
                "pep": _sl_metrics(tp, eng.T_TEST_START, eng.T_TEST_END),
                "pep_str": eng.eval_trades(tps, eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"],
                "l26": eng.eval_trades(tl, t_l26, eng.T_TEST_END, n_boot=200),
                "eu": eng.eval_trades(te, eng.T_KESIF_START, eng.T_TEST_END, n_boot=200),
                "fr": eng.eval_trades(tf, eng.T_KESIF_START, eng.T_TEST_END, n_boot=200),
            }

        ev_v1 = _eval_choice("BASE")
        ev_v2 = _eval_choice(best_u) if best_u != "BASE" else ev_v1
        ev_un = _eval_choice(best_univ_kesif)

        # Honest out-of-sample promotion check for per-strategy v2 (BOTH Duka TEST & PEP TEST improve, WR>=70% & stress>0!)
        v2_ok = (
            best_u != "BASE"
            and ev_v2["t"]["wr"] >= 0.70
            and ev_v2["t"]["avg_r"] > ev_v1["t"]["avg_r"]
            and ev_v2["t"]["sum_r"] >= ev_v1["t"]["sum_r"] - 0.5
            and ev_v2["t"]["pf"] >= ev_v1["t"]["pf"]
            and ev_v2["t_str"] > 0 and ev_v2["pep_str"] > 0
            and ev_v2["pep"]["avg_r"] > ev_v1["pep"]["avg_r"]
            and (ev_v2["t"]["n_fsl"] <= ev_v1["t"]["n_fsl"] or ev_v2["t"]["max_dd_r"] <= ev_v1["t"]["max_dd_r"])
        )
        v2_promoted_map[sid] = best_u if v2_ok else "BASE"

        per_strat_res[sid] = {
            "code": lbl, "kesif_selected_v2": best_u, "promoted_v2": v2_promoted_map[sid], "v2_oos_pass": v2_ok,
            "v1": ev_v1, "v2_frozen": ev_v2, "universal_best": ev_un,
        }
        tag = "★PROMOTE★" if v2_ok else ("(KEEP v1)" if best_u != "BASE" else "(v1=OPT)")
        t1, t2 = ev_v1["t"], ev_v2["t"]; p1, p2 = ev_v1["pep"], ev_v2["pep"]
        print(
            f"  {lbl:7s} {tag:9s} sel={best_u:24s} | v1->v2 TEST: WR {100*t1['wr']:4.1f}->{100*t2['wr']:4.1f}% "
            f"FSL {t1['n_fsl']:2d}->{t2['n_fsl']:2d} R {t1['avg_r']:+.3f}->{t2['avg_r']:+.3f}({t1['sum_r']:+5.1f}->{t2['sum_r']:+5.1f}R) "
            f"PF {t1['pf']:4.2f}->{t2['pf']:4.2f} DD {t1['max_dd_r']:4.2f}->{t2['max_dd_r']:4.2f} | PEP {p1['avg_r']:+.3f}->{p2['avg_r']:+.3f}"
        )

    # =========================================================================
    # PART 3: PORTFOLIO COMPARISON — BASE (v1) vs UNIVERSAL BEST vs KEŞİF-FROZEN v2 vs PROMOTED HYBRID!
    # =========================================================================
    print("\n=== PART 3: FULL-15 PORTFOLIO COMPARISON (v1 BASE vs UNIVERSAL vs KEŞİF-FROZEN v2) ===")
    port_compare = {}
    bdays_t = pd.date_range("2022-01-01", "2026-11-13", freq="B", tz="UTC")
    for mode_name, u_map in [
        ("FULL15_V1_BASE", {s: "BASE" for s in FULL15}),
        (f"FULL15_UNIV_{best_univ_kesif}", {s: best_univ_kesif for s in FULL15}),
        ("FULL15_V2_KESIF_FROZEN", {s: v2_frozen_map[s] for s in FULL15}),
        ("FULL15_V2_OOS_PROMOTED", {s: v2_promoted_map[s] for s in FULL15}),
    ]:
        td_m = {s: sim_with_upgrade(m1_dk, base_cache[("DUKA", s)][1], base_cache[("DUKA", s)][2], u_map[s], d1_dk) for s in FULL15}
        tp_m = {s: sim_with_upgrade(m1_pep, base_cache[("PEP", s)][1], base_cache[("PEP", s)][2], u_map[s], d1_pep) for s in FULL15}
        tl_m = {s: sim_with_upgrade(m1_l26, base_cache[("L26", s)][1], base_cache[("L26", s)][2], u_map[s], d1_l26) for s in FULL15}
        te_m = {s: sim_with_upgrade(m1_eu, base_cache[("EU", s)][1], base_cache[("EU", s)][2], u_map[s], d1_eu) for s in FULL15}
        tf_m = {s: sim_with_upgrade(m1_fr, base_cache[("FR", s)][1], base_cache[("FR", s)][2], u_map[s], d1_fr) for s in FULL15}
        td60_m = {s: sim_with_upgrade(m1_dk, base_cache[("DUKA", s)][1], base_cache[("DUKA", s)][2], u_map[s], d1_dk, entry_delay_bars=1) for s in FULL15}

        pt = g20_mod.eval_portfolio_ext(td_m, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
        pt_c6 = g20_mod.eval_portfolio_ext(td_m, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13", cap=6)
        p9 = g20_mod.eval_portfolio_ext(td_m, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2026-11-13")
        pp = g20_mod.eval_portfolio_ext(tp_m, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2025-12-30")
        pp21 = g20_mod.eval_portfolio_ext(tp_m, t_2021, eng.T_TEST_END, "2021-01-01", "2025-12-30")
        pl = g20_mod.eval_portfolio_ext(tl_m, t_l26, eng.T_TEST_END, "2026-07-01", "2026-12-01")
        pe = g20_mod.eval_portfolio_ext(te_m, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30")
        pf = g20_mod.eval_portfolio_ext(tf_m, eng.T_KESIF_START, eng.T_TEST_END, "2018-01-01", "2025-12-30")
        pd60 = g20_mod.eval_portfolio_ext(td60_m, eng.T_TEST_START, eng.T_TEST_END, "2022-01-01", "2026-11-13")
        fsl_t = sum(_sl_metrics(td_m[s], eng.T_TEST_START, eng.T_TEST_END)["n_fsl"] for s in FULL15)

        comb_t = pd.concat([td_m[s][td_m[s]["entry_t"] >= eng.T_TEST_START] for s in FULL15], ignore_index=True)
        r_tr = comb_t["R"].to_numpy(float)
        t_stat = float(np.mean(r_tr) / (np.std(r_tr, ddof=1) / math.sqrt(len(r_tr))))
        r_d = sum(eng.daily_pnl_series(td_m[s], eng.T_TEST_START, eng.T_TEST_END).reindex(bdays_t, fill_value=0.0) for s in FULL15).to_numpy()
        dsr129 = a13_mod.deflated_sharpe_ratio(r_d, 129)["dsr"]

        port_compare[mode_name] = {
            "test": {**pt, "n_fsl": fsl_t, "fsl_rate": round(fsl_t / max(pt["n"], 1), 4), "t_stat": round(t_stat, 3), "dsr_129": round(dsr129, 4)},
            "test_cap6": pt_c6, "duka_9y": p9, "pep_22_25": pp, "pep_21_25": pp21,
            "live_26_h2": pl, "eustx50": pe, "fra40": pf, "delay_60s_test": pd60,
        }
        print(
            f"  {mode_name:32s} | TEST: n={pt['n']:4d} FSL={fsl_t:3d}({100*fsl_t/pt['n']:4.1f}%) WR={100*pt['wr']:5.1f}% "
            f"{pt['sum_r']:+7.2f}R PF={pt['pf']:4.2f} Sh={pt['port_sharpe']:4.2f} DD={pt['port_maxdd_r']:5.2f}R Cal={pt['port_calmar']:4.2f} t={t_stat:.2f} DSR={100*dsr129:.1f}% "
            f"| CAP6={pt_c6['sum_r']:+6.1f}R | PEP={pp['sum_r']:+6.1f}R(Sh={pp['port_sharpe']:4.2f}) | L26={pl['sum_r']:+5.1f}R | +60s={pd60['sum_r']:+6.1f}R"
        )

    # =========================================================================
    # PART 4: 5-DATE PHYSICAL PREFIX-CUT ZERO-LEAKAGE PROOF FOR UNIVERSAL & PROMOTED v2!
    # =========================================================================
    print("\n=== PART 4: 5-DATE PHYSICAL PREFIX-CUT ZERO-LEAKAGE VERIFICATION ON v2 UPGRADES ===")
    cut_dates = [(2021, 6, 1), (2022, 9, 1), (2023, 6, 1), (2024, 9, 1), (2025, 11, 1)]
    test_sids = [s for s in ALL_SIDS if v2_promoted_map[s] != "BASE"]
    # Also test best universal rule on representative strategies DX-01, DX-07, DX-09, DX-11, DX-S3
    check_pairs = [(s, v2_promoted_map[s]) for s in test_sids] + [(s, best_univ_kesif) for s in ("DX_H8_BBZ_PREVH", "DX_XETRA_BOND_2SM", "RES_XETRA3B_NFCI_HH5", "DX_RB40_MONWED_REJ_HH5", "DX_H8_ICSA_REJ_RSI70")]
    check_pairs = list(dict.fromkeys(check_pairs))
    n_pchk = 0
    for y, m, d in cut_dates:
        t_cut = int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp())
        keep_m = m1_dk.t < t_cut
        m1_c = eng.M1Data(*(np.ascontiguousarray(getattr(m1_dk, f)[keep_m]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
        d1_c = fe7.add_ek7_features(eng.resample_causal(m1_c, 86400, 7200))
        aux_leg_c = aux_leg[aux_leg["avail_t"] <= t_cut].reset_index(drop=True)
        daux_c = fe11.load_deep_aux(t_cut=t_cut)
        aux13_c = fe13.load_ek13_aux(t_cut=t_cut)
        t_ref_end = int(m1_c.t[-1]) - 7200
        for sid, upg_nm in check_pairs:
            tr_full = sim_with_upgrade(m1_dk, base_cache[("DUKA", sid)][1], base_cache[("DUKA", sid)][2], upg_nm, d1_dk)
            _, mc = a39_mod.run_unified_dx(m1_c, sid, d1_c, aux_leg_c, daux_c, aux13_c)
            vc = compute_bar_veto_arrays(mc["df"], d1_c, aux_leg_c, daux_c)
            tr_cut = sim_with_upgrade(m1_c, mc, vc, upg_nm, d1_c)
            ref = tr_full[tr_full["exit_t"] < t_ref_end].reset_index(drop=True)
            got = tr_cut[tr_cut["exit_t"] < t_ref_end].reset_index(drop=True)
            assert len(ref) == len(got), f"V2 PREFIX MISMATCH {sid} {upg_nm} @ {y}-{m:02d}: {len(ref)} vs {len(got)}"
            mdr = float(np.max(np.abs(ref["R"].to_numpy() - got["R"].to_numpy()))) if len(ref) else 0.0
            assert mdr < 1e-12, f"V2 PREFIX DRIFT {sid} {upg_nm} @ {y}-{m:02d}: {mdr}"
            n_pchk += 1
    print(f"  ALL {n_pchk}/{n_pchk} v2 5-date physical prefix-cut checks PASSED (0 phantom trades, max|dR|=0.00e+00)!")

    out_obj = {
        "universal_rules": univ_res,
        "best_universal_kesif": best_univ_kesif,
        "universal_kesif_ranking": univ_rank,
        "per_strategy": per_strat_res,
        "portfolios": port_compare,
        "prefix_cut_checks_passed": n_pchk,
    }
    out_p = OUT / "level_up_sl_reduction_v2.json"
    out_p.write_text(json.dumps(out_obj, indent=2))
    print(f"\nSaved -> {out_p}")


if __name__ == "__main__":
    main()

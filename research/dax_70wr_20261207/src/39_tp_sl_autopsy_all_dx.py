"""DEEP TP-vs-SL ANATOMY & INTRA-TRADE PATH AUTOPSY ACROSS ALL VERIFIED DAX STRATEGIES (UPGRADE-V2, STAGE A):
  - STRICTLY DISCOVERS TP-vs-SL differences ON KEŞİF (< 2022-01-01 ONLY!) — ZERO BLIND TEST TOUCH!
  - Splits every strategy's trades into:
      * TP / WIN   (R > 0)
      * SOFT LOSS  (-0.85 < R <= 0)
      * FULL SL    (R <= -0.85 or how == 2 — full catastrophe stop hits!)
  - Computes 28 strictly causal decision-time features at exact bar_t_close (Volatility/VIX/MOVE,
    Falling-Knife Depth vs D1 EMA200/50/DD20, Entry Bar Quality/IBS/Wick/Relative Volume rvol,
    Berlin Hour/Friday/Thin-Hour) + Exact 1-Minute Intra-Trade Path Autopsy (MFE_R, MAE_R,
    Whipsaw Post-SL Rebound within 48h, PnL at 24h/48h, Intrade Volume Ratio, Entry-Low Break).
  - Ranks Universal (Portfolio-Wide) AND Per-Strategy WIN-vs-SL discriminators by Mann-Whitney AUC,
    SL-Rate Lift, and Leave-One-Year-Out KEŞİF stability (2018-2021)!
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from importlib.machinery import SourceFileLoader

import numpy as np
import pandas as pd
from scipy import stats

import engine as eng
import features_ek7 as fe7
import features_ek11_deep as fe11
import features_ek13_final4 as fe13

a29_mod = SourceFileLoader("a29_mod", str(Path(__file__).resolve().parent / "29_zero_leakage_audit_dx9.py")).load_module()
a34_mod = SourceFileLoader("a34_mod", str(Path(__file__).resolve().parent / "34_zero_leakage_audit_final.py")).load_module()
a38_mod = SourceFileLoader("a38_mod", str(Path(__file__).resolve().parent / "38_audit_ek13_winners.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)

ALL15_IDS = [
    # Core 12 (6/6)
    "DX_H8_BBZ_PREVH",          # DX-01
    "DX_RB35_CCI_2S",           # DX-02
    "DX_H6X_TSOUP_PREVH",       # DX-03
    "DX_RB50_PWL_HH7",          # DX-04
    "DX_H6X_STOCH_H2",          # DX-05
    "DX_H6X_BBRE_RSI70",        # DX-06
    "DX_XETRA_BOND_2SM",        # DX-07
    "DX_XETRA2B_CURVE_PREVH",   # DX-08
    "RES_XETRA3B_NFCI_HH5",     # DX-09
    "DX_H4X_C30Y5Y_REJ_2S",     # DX-10
    "DX_RB40_MONWED_REJ_HH5",   # DX-11
    "DX_RB40_CFTC_OSC_HH7",     # DX-12
    # Snipers (5/6)
    "DX_RB75_TSOUP20_EMA5",     # DX-S1
    "DX_RB65_ULT35_PREVH",      # DX-S2
    "DX_H8_ICSA_REJ_RSI70",     # DX-S3
    # 4th EK-13 Reserve (5/6)
    "RES_RB40_TGA_OSC_2SM",     # RES-TGA
]

LABELS = {
    "DX_H8_BBZ_PREVH": "DX-01", "DX_RB35_CCI_2S": "DX-02", "DX_H6X_TSOUP_PREVH": "DX-03",
    "DX_RB50_PWL_HH7": "DX-04", "DX_H6X_STOCH_H2": "DX-05", "DX_H6X_BBRE_RSI70": "DX-06",
    "DX_XETRA_BOND_2SM": "DX-07", "DX_XETRA2B_CURVE_PREVH": "DX-08", "RES_XETRA3B_NFCI_HH5": "DX-09",
    "DX_H4X_C30Y5Y_REJ_2S": "DX-10", "DX_RB40_MONWED_REJ_HH5": "DX-11", "DX_RB40_CFTC_OSC_HH7": "DX-12",
    "DX_RB75_TSOUP20_EMA5": "DX-S1", "DX_RB65_ULT35_PREVH": "DX-S2", "DX_H8_ICSA_REJ_RSI70": "DX-S3",
    "RES_RB40_TGA_OSC_2SM": "RES-TGA",
}


def run_unified_dx(
    m1: eng.M1Data, sid: str, d1: pd.DataFrame, aux_leg: pd.DataFrame,
    deep_aux: dict[str, pd.DataFrame], aux13: dict[str, pd.DataFrame],
    spread_mult: float = 1.0, swap_mult: float = 1.0,
) -> tuple[pd.DataFrame, dict]:
    if sid in a29_mod.FULL9:
        return a29_mod.run_any_dx(m1, sid, aux_leg, d1_override=d1, spread_mult=spread_mult, swap_mult=swap_mult)
    elif sid in ("DX_XETRA2B_CURVE_PREVH", "RES_XETRA3B_NFCI_HH5", "DX_H8_ICSA_REJ_RSI70"):
        return a34_mod.run_ek11_dx(m1, sid, deep_aux, d1_override=d1, spread_mult=spread_mult, swap_mult=swap_mult)
    else:
        return a38_mod.run_ek13_dx(m1, sid, aux13, d1_override=d1, spread_mult=spread_mult, swap_mult=swap_mult)


def build_decision_feature_table(
    m1: eng.M1Data,
    tr: pd.DataFrame,
    meta: dict,
    d1: pd.DataFrame,
    aux_leg: pd.DataFrame,
    deep_aux: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Enrich every trade with 28 strictly causal decision-time features + exact 1m intra-trade path autopsy."""
    df = meta["df"]
    idx = meta["idx"]
    sd_arr = meta["sd"]

    # Build causal D1 macro/trend lookup table indexed by d1_t_close
    d1_tc = d1["t_close"].to_numpy(np.int64)
    d1_c = d1["c"].to_numpy(float)
    d1_e50 = d1["ema50"].to_numpy(float)
    d1_e200 = d1["ema200"].to_numpy(float)
    d1_atr = d1["atr14"].to_numpy(float)
    d1_hh20 = d1["h"].rolling(20).max().to_numpy(float)
    d1_r5 = (d1["c"] - d1["c"].shift(5)).to_numpy(float)
    d1_red = (d1["c"] < d1["o"]).astype(int).to_numpy()
    d1_vmed = d1["v"].rolling(20, min_periods=10).median().shift(1).replace(0.0, np.nan).to_numpy(float)
    d1_rvol = d1["v"].to_numpy(float) / d1_vmed
    d1_slope20 = ((d1["ema20"] - d1["ema20"].shift(5)) / d1["atr14"].replace(0.0, np.nan)).to_numpy(float)

    # Causal aux lookups (avail_t <= bar_t_close)
    aux_t = aux_leg["avail_t"].to_numpy(np.int64)
    us_df = deep_aux["us"]; us_t = us_df["avail_t_us"].to_numpy(np.int64)
    fw_df = deep_aux["fred_w"]; fw_t = fw_df["avail_t_fred_w"].to_numpy(np.int64)

    m1_t = m1.t; m1_o = m1.o; m1_h = m1.h; m1_l = m1.l; m1_c = m1.c; m1_v = m1.v; m1_spr = m1.spr_pts
    n_m1 = len(m1_t)

    # Precompute bar-level econophysics / volume features causally on df
    o_b = df["o"].to_numpy(float); h_b = df["h"].to_numpy(float)
    l_b = df["l"].to_numpy(float); c_b = df["c"].to_numpy(float)
    rng_b = np.maximum(h_b - l_b, 1e-9)
    ibs_b = df["ibs"].to_numpy(float)
    body_b = (c_b - o_b) / rng_b
    lwick_b = np.maximum(np.minimum(o_b, c_b) - l_b, 0.0) / rng_b
    uwick_b = np.maximum(h_b - np.maximum(o_b, c_b), 0.0) / rng_b
    rvol_b = df["rvol"].to_numpy(float) if "rvol" in df.columns else np.full(len(df), np.nan)
    atr_rat_b = df["atr_ratio"].to_numpy(float) if "atr_ratio" in df.columns else np.full(len(df), np.nan)
    atr_p60_b = df["atr_p60"].to_numpy(float) if "atr_p60" in df.columns else np.full(len(df), np.nan)
    adx_b = df["adx14"].to_numpy(float) if "adx14" in df.columns else np.full(len(df), np.nan)
    chop_b = df["chop14"].to_numpy(float) if "chop14" in df.columns else np.full(len(df), np.nan)
    r3a_b = df["r3_atr"].to_numpy(float) if "r3_atr" in df.columns else np.full(len(df), np.nan)
    r6a_b = df["r6_atr"].to_numpy(float) if "r6_atr" in df.columns else np.full(len(df), np.nan)

    # Garman-Klass ratio on df
    hl_l = np.log(np.maximum(h_b / np.maximum(l_b, 1e-6), 1.0))
    co_l = np.log(np.maximum(c_b / np.maximum(o_b, 1e-6), 1e-6))
    gk_v = pd.Series(np.maximum(0.5 * hl_l**2 - (2.0 * np.log(2.0) - 1.0) * co_l**2, 0.0))
    gk_rat_b = (np.sqrt(gk_v.rolling(5, min_periods=5).mean()) / np.sqrt(gk_v.rolling(20, min_periods=15).mean()).replace(0.0, np.nan)).to_numpy(float)

    rows = []
    for row in tr.itertuples(index=False):
        k = int(row.sig_i)
        bi = int(idx[k])
        bar_tc = int(df["t_close"].iloc[bi])
        en_t = int(row.entry_t); ex_t = int(row.exit_t)
        r_val = float(row.R); how = int(row.how)
        sd = float(sd_arr[k])
        d1_a = float(df["d1_atr14"].iloc[bi])

        # Strictly causal D1 lookup (d1_t_close <= bar_tc)
        di = int(np.searchsorted(d1_tc, bar_tc, side="right") - 1)
        if di >= 0:
            dist200 = (c_b[bi] - d1_e200[di]) / max(d1_a, 1e-6)
            dist50 = (c_b[bi] - d1_e50[di]) / max(d1_a, 1e-6)
            d1_blw50 = float(d1_c[di] < d1_e50[di])
            d1_r5a = d1_r5[di] / max(d1_a, 1e-6)
            d1_dd20 = (c_b[bi] - d1_hh20[di]) / max(d1_a, 1e-6)
            d1_rv = float(d1_rvol[di])
            d1_slp = float(d1_slope20[di])
            d1_cr = int(d1_red[di] + (d1_red[di - 1] if di >= 1 and d1_red[di] else 0))
        else:
            dist200 = dist50 = d1_blw50 = d1_r5a = d1_dd20 = d1_rv = d1_slp = np.nan; d1_cr = 0

        # Strictly causal macro lookups (avail_t <= bar_tc)
        ai = int(np.searchsorted(aux_t, bar_tc, side="right") - 1)
        vix = float(aux_leg["vix"].iloc[ai]) if ai >= 0 else np.nan
        vix_rat = float(aux_leg["vix_ratio"].iloc[ai]) if (ai >= 0 and "vix_ratio" in aux_leg.columns) else np.nan
        vix_c5 = float(aux_leg["vix_chg5"].iloc[ai]) if (ai >= 0 and "vix_chg5" in aux_leg.columns) else np.nan
        spy_r5 = float(aux_leg["spy_r5"].iloc[ai]) if (ai >= 0 and "spy_r5" in aux_leg.columns) else np.nan
        tlt_r5 = float(aux_leg["tlt_r5"].iloc[ai]) if (ai >= 0 and "tlt_r5" in aux_leg.columns) else np.nan

        ui = int(np.searchsorted(us_t, bar_tc, side="right") - 1)
        move_v = float(us_df["move"].iloc[ui]) if (ui >= 0 and "move" in us_df.columns) else np.nan
        fi = int(np.searchsorted(fw_t, bar_tc, side="right") - 1)
        nfci_v = float(fw_df["nfci"].iloc[fi]) if (fi >= 0 and "nfci" in fw_df.columns) else np.nan

        # Berlin time
        dt_b = pd.Timestamp(bar_tc, unit="s", tz="UTC").tz_convert("Europe/Berlin")
        b_hr = int(dt_b.hour); b_dow = int(dt_b.dayofweek)

        # Exact 1m intra-trade path autopsy
        ei = int(np.searchsorted(m1_t, en_t, side="left"))
        xi = int(np.searchsorted(m1_t, ex_t - 60, side="left"))
        xi = min(max(xi, ei), n_m1 - 1)
        en_px = float(m1_o[ei]) + float(m1_spr[ei]) * 0.5
        en_spr = float(m1_spr[ei])

        mfe_r = float((np.max(m1_h[ei:xi + 1]) - en_px) / sd)
        mae_r = float((np.min(m1_l[ei:xi + 1]) - en_px) / sd)
        hold_h = (ex_t - en_t) / 3600.0

        # Intrade relative volume vs prior 120m median
        v_pre = float(np.median(m1_v[max(0, ei - 120):ei])) if ei >= 20 else np.nan
        v_in = float(np.mean(m1_v[ei:xi + 1]))
        v_ratio_in = (v_in / v_pre) if (np.isfinite(v_pre) and v_pre > 0) else np.nan

        # PnL at 24h / 48h if still open
        pnl24 = np.nan; pnl48 = np.nan
        if hold_h > 24.0:
            i24 = int(np.searchsorted(m1_t, en_t + 24 * 3600, side="left"))
            if ei <= i24 < xi:
                pnl24 = float((m1_c[i24] - en_px) / sd)
        if hold_h > 48.0:
            i48 = int(np.searchsorted(m1_t, en_t + 48 * 3600, side="left"))
            if ei <= i48 < xi:
                pnl48 = float((m1_c[i48] - en_px) / sd)

        # Post-SL 48h whipsaw rebound check (for FULL SLs!)
        is_full_sl = int((how == 2) or (r_val <= -0.85))
        post_sl_reb = np.nan
        if is_full_sl:
            i_end48 = int(np.searchsorted(m1_t, ex_t + 48 * 3600, side="left"))
            i_end48 = min(i_end48, n_m1 - 1)
            if i_end48 > xi + 1:
                post_sl_reb = float(np.max(m1_h[xi + 1:i_end48 + 1]) >= (en_px + 0.30 * sd))

        # Did price break below entry bar's low in first 24h?
        i_24e = min(int(np.searchsorted(m1_t, en_t + 24 * 3600, side="left")), xi)
        broke_en_low24 = float(np.min(m1_l[ei:i_24e + 1]) < l_b[bi])

        rows.append({
            "entry_t": en_t, "exit_t": ex_t, "yr": int(dt_b.year),
            "R": r_val, "how": how, "is_win": int(r_val > 0), "is_full_sl": is_full_sl,
            # Decision-time causal features (28)
            "vix": vix, "vix_ratio": vix_rat, "vix_chg5": vix_c5, "move": move_v, "nfci": nfci_v,
            "spy_r5": spy_r5, "tlt_r5": tlt_r5,
            "d1_atr_pct": d1_a / max(c_b[bi], 1e-6), "atr_ratio": float(atr_rat_b[bi]), "atr_p60": float(atr_p60_b[bi]),
            "bar_rng_atr": float(rng_b[bi] / max(d1_a, 1e-6)), "gk_ratio": float(gk_rat_b[bi]), "entry_spr": en_spr,
            "dist_e200": dist200, "dist_e50": dist50, "d1_blw50": d1_blw50, "d1_r5_atr": d1_r5a,
            "d1_dd20_atr": d1_dd20, "d1_slope20": d1_slp, "d1_consec_red": float(d1_cr),
            "r3_atr": float(r3a_b[bi]), "r6_atr": float(r6a_b[bi]), "adx14": float(adx_b[bi]), "chop14": float(chop_b[bi]),
            "ibs": float(ibs_b[bi]), "body_ratio": float(body_b[bi]), "lwick_frac": float(lwick_b[bi]),
            "uwick_frac": float(uwick_b[bi]), "rvol": float(rvol_b[bi]), "d1_rvol": d1_rv,
            "berlin_hr": float(b_hr), "berlin_dow": float(b_dow), "is_fri": float(b_dow == 4),
            "is_thin_hr": float((b_hr < 8) or (b_hr >= 21)),
            # Intra-trade path autopsy
            "mfe_r": mfe_r, "mae_r": mae_r, "hold_h": hold_h, "v_ratio_in": v_ratio_in,
            "pnl24_r": pnl24, "pnl48_r": pnl48, "post_sl_reb": post_sl_reb, "broke_en_low24": broke_en_low24,
        })
    return pd.DataFrame(rows)


def _auc_win_vs_sl(vals: np.ndarray, y_sl: np.ndarray) -> float:
    """ROC-AUC for predicting FULL_SL (or LOSS) from feature value (>0.5 means higher value -> MORE SL)."""
    m = np.isfinite(vals)
    v = vals[m]; y = y_sl[m]
    n1 = int(np.sum(y == 1)); n0 = int(np.sum(y == 0))
    if n1 < 5 or n0 < 5:
        return 0.5
    u, _ = stats.mannwhitneyu(v[y == 1], v[y == 0], alternative="two-sided")
    return float(u / (n1 * n0))


def main() -> None:
    print("=== UPGRADE-V2 STAGE A: STRICT KEŞİF (< 2022) TP-vs-SL AUTOPSY ACROSS ALL 16 STRATEGIES ===")
    m1 = eng.load_dax_duka_m1(2018)
    d1 = fe7.add_ek7_features(eng.resample_causal(m1, 86400, 7200))
    aux_leg = eng.load_daily_aux()
    deep_aux = fe11.load_deep_aux(None)
    aux13 = fe13.load_ek13_aux(None)

    feat_cols = [
        "vix", "vix_ratio", "vix_chg5", "move", "nfci", "spy_r5", "tlt_r5",
        "d1_atr_pct", "atr_ratio", "atr_p60", "bar_rng_atr", "gk_ratio", "entry_spr",
        "dist_e200", "dist_e50", "d1_blw50", "d1_r5_atr", "d1_dd20_atr", "d1_slope20", "d1_consec_red",
        "r3_atr", "r6_atr", "adx14", "chop14", "ibs", "body_ratio", "lwick_frac", "uwick_frac",
        "rvol", "d1_rvol", "berlin_hr", "is_fri", "is_thin_hr",
    ]

    all_k_tables = []
    report = {"per_strategy_kesif": {}, "pooled_kesif": {}}

    for sid in ALL15_IDS:
        tr, meta = run_unified_dx(m1, sid, d1, aux_leg, deep_aux, aux13)
        ft = build_decision_feature_table(m1, tr, meta, d1, aux_leg, deep_aux)
        # STRICTLY KEŞİF (< 2022-01-01) FOR AUTOPSY & DISCOVERY!
        fk = ft[ft["entry_t"] < eng.T_TEST_START].copy()
        fk["sid"] = sid
        all_k_tables.append(fk)

        w = fk[fk["is_win"] == 1]
        ls = fk[fk["is_win"] == 0]
        fsl = fk[fk["is_full_sl"] == 1]

        y_loss = (1 - fk["is_win"].to_numpy()).astype(int)
        y_fsl = fk["is_full_sl"].to_numpy().astype(int)

        top_feats = []
        for col in feat_cols:
            auc_l = _auc_win_vs_sl(fk[col].to_numpy(float), y_loss)
            auc_f = _auc_win_vs_sl(fk[col].to_numpy(float), y_fsl)
            w_med = float(np.nanmedian(w[col])) if len(w) else np.nan
            s_med = float(np.nanmedian(fsl[col])) if len(fsl) else float(np.nanmedian(ls[col]))
            top_feats.append({"feat": col, "auc_loss": round(auc_l, 3), "auc_fsl": round(auc_f, 3), "win_med": round(w_med, 4) if np.isfinite(w_med) else None, "sl_med": round(s_med, 4) if np.isfinite(s_med) else None})
        top_feats.sort(key=lambda x: -max(abs(x["auc_loss"] - 0.5), abs(x["auc_fsl"] - 0.5)))

        fsl_mfe30 = float(np.mean(fsl["mfe_r"] >= 0.30)) if len(fsl) else 0.0
        fsl_mfe50 = float(np.mean(fsl["mfe_r"] >= 0.50)) if len(fsl) else 0.0
        fsl_reb = float(np.nanmean(fsl["post_sl_reb"])) if len(fsl) else 0.0
        win_mae_p90 = float(np.nanpercentile(w["mae_r"], 10)) if len(w) else np.nan  # 10th pct = worst 10% dip of winners!
        win_v = float(np.nanmedian(w["v_ratio_in"])) if len(w) else np.nan
        sl_v = float(np.nanmedian(fsl["v_ratio_in"])) if len(fsl) else np.nan
        hold_w = float(np.nanmedian(w["hold_h"])) if len(w) else np.nan
        hold_sl = float(np.nanmedian(fsl["hold_h"])) if len(fsl) else np.nan

        rec = {
            "code": LABELS[sid], "n_kesif": int(len(fk)), "n_win": int(len(w)),
            "n_loss": int(len(ls)), "n_full_sl": int(len(fsl)),
            "wr_k": round(float(len(w) / max(len(fk), 1)), 4),
            "full_sl_rate_k": round(float(len(fsl) / max(len(fk), 1)), 4),
            "win_avg_r": round(float(w["R"].mean()), 4) if len(w) else 0.0,
            "loss_avg_r": round(float(ls["R"].mean()), 4) if len(ls) else 0.0,
            "fsl_reached_030R": round(fsl_mfe30, 3), "fsl_reached_050R": round(fsl_mfe50, 3),
            "fsl_whipsaw_rebound_48h": round(fsl_reb, 3),
            "win_mae_p90": round(win_mae_p90, 3) if np.isfinite(win_mae_p90) else None,
            "hold_h_win_vs_fsl": [round(hold_w, 1), round(hold_sl, 1)],
            "intrade_rvol_win_vs_fsl": [round(win_v, 3) if np.isfinite(win_v) else None, round(sl_v, 3) if np.isfinite(sl_v) else None],
            "top_5_discriminators": top_feats[:5],
        }
        report["per_strategy_kesif"][sid] = rec
        t1 = top_feats[0]; t2 = top_feats[1]
        print(
            f"  {LABELS[sid]:7s} (n={len(fk):3d} W={len(w):2d} L={len(ls):2d} FSL={len(fsl):2d}): "
            f"FSL_mfe>=0.3R={100*fsl_mfe30:4.0f}% whipsaw={100*fsl_reb:4.0f}% winMAE90={win_mae_p90:+.2f}R "
            f"hold={hold_w:4.0f}h/{hold_sl:4.0f}h | TOP: {t1['feat']}({t1['auc_loss']:.2f}/{t1['auc_fsl']:.2f}), {t2['feat']}({t2['auc_loss']:.2f}/{t2['auc_fsl']:.2f})"
        )

    # Pooled KEŞİF analysis across ALL 16 strategies (high statistical power, N ~ 1,100 KEŞİF trades!)
    pool = pd.concat(all_k_tables, ignore_index=True)
    y_pl = (1 - pool["is_win"].to_numpy()).astype(int)
    y_pf = pool["is_full_sl"].to_numpy().astype(int)
    pw = pool[pool["is_win"] == 1]; pfsl = pool[pool["is_full_sl"] == 1]; pls = pool[pool["is_win"] == 0]

    pooled_feats = []
    for col in feat_cols:
        al = _auc_win_vs_sl(pool[col].to_numpy(float), y_pl)
        af = _auc_win_vs_sl(pool[col].to_numpy(float), y_pf)
        # Leave-one-year-out sign consistency across 2018-2021!
        yr_signs = []
        for yr in (2018, 2019, 2020, 2021):
            sub = pool[pool["yr"] == yr]
            ay = _auc_win_vs_sl(sub[col].to_numpy(float), (1 - sub["is_win"].to_numpy()).astype(int))
            yr_signs.append(round(ay, 3))
        same_dir = sum(1 for a in yr_signs if (a - 0.5) * (al - 0.5) > 0)
        # Top-20% vs Bottom-80% SL rate difference
        v = pool[col].to_numpy(float)
        ok = np.isfinite(v)
        q80 = np.nanpercentile(v[ok], 80); q20 = np.nanpercentile(v[ok], 20)
        if al >= 0.5:
            hi_m = ok & (v >= q80); lo_m = ok & (v < q80)
        else:
            hi_m = ok & (v <= q20); lo_m = ok & (v > q20)
        sl_hi = float(np.mean(y_pf[hi_m])) if hi_m.any() else 0.0
        sl_lo = float(np.mean(y_pf[lo_m])) if lo_m.any() else 0.0
        r_hi = float(np.mean(pool["R"].to_numpy()[hi_m])) if hi_m.any() else 0.0
        r_lo = float(np.mean(pool["R"].to_numpy()[lo_m])) if lo_m.any() else 0.0
        pooled_feats.append({
            "feat": col, "auc_loss": round(al, 4), "auc_fsl": round(af, 4),
            "yr_aucs_18_21": yr_signs, "yr_consistent": same_dir,
            "win_med": round(float(np.nanmedian(pw[col])), 4),
            "fsl_med": round(float(np.nanmedian(pfsl[col])), 4),
            "bad20_fsl_rate": round(sl_hi, 4), "good80_fsl_rate": round(sl_lo, 4),
            "bad20_avgR": round(r_hi, 4), "good80_avgR": round(r_lo, 4),
        })
    pooled_feats.sort(key=lambda x: -max(abs(x["auc_loss"] - 0.5), abs(x["auc_fsl"] - 0.5)))

    report["pooled_kesif"] = {
        "n_total": int(len(pool)), "n_win": int(len(pw)), "n_loss": int(len(pls)), "n_full_sl": int(len(pfsl)),
        "wr": round(float(len(pw) / len(pool)), 4), "full_sl_rate": round(float(len(pfsl) / len(pool)), 4),
        "fsl_reached_030R": round(float(np.mean(pfsl["mfe_r"] >= 0.30)), 3),
        "fsl_reached_050R": round(float(np.mean(pfsl["mfe_r"] >= 0.50)), 3),
        "fsl_whipsaw_rebound_48h": round(float(np.nanmean(pfsl["post_sl_reb"])), 3),
        "win_mae_p90": round(float(np.nanpercentile(pw["mae_r"], 10)), 3),
        "win_mae_p95": round(float(np.nanpercentile(pw["mae_r"], 5)), 3),
        "intrade_rvol_win_vs_fsl": [round(float(np.nanmedian(pw["v_ratio_in"])), 3), round(float(np.nanmedian(pfsl["v_ratio_in"])), 3)],
        "broke_en_low24_win_vs_fsl": [round(float(np.mean(pw["broke_en_low24"])), 3), round(float(np.mean(pfsl["broke_en_low24"])), 3)],
        "pnl24_under_m025_fsl_rate": round(float(np.mean(pool[pool["pnl24_r"] < -0.25]["is_full_sl"])), 3) if (pool["pnl24_r"] < -0.25).any() else None,
        "pnl48_under_m025_fsl_rate": round(float(np.mean(pool[pool["pnl48_r"] < -0.25]["is_full_sl"])), 3) if (pool["pnl48_r"] < -0.25).any() else None,
        "top_15_features": pooled_feats[:15],
    }

    print(f"\n=== POOLED KEŞİF AUTOPSY (N={len(pool)} trades: W={len(pw)}, L={len(pls)}, FULL_SL={len(pfsl)} [{100*len(pfsl)/len(pool):.1f}%]) ===")
    pk = report["pooled_kesif"]
    print(f"  FULL_SL path: reached +0.30R={100*pk['fsl_reached_030R']:.1f}%, +0.50R={100*pk['fsl_reached_050R']:.1f}%, 48h whipsaw rebound={100*pk['fsl_whipsaw_rebound_48h']:.1f}%")
    print(f"  WIN MAE: 90% above {pk['win_mae_p90']:+.3f}R, 95% above {pk['win_mae_p95']:+.3f}R | Intrade RVOL WIN vs FSL: {pk['intrade_rvol_win_vs_fsl']}")
    print(f"  Broke entry-bar low in 24h: WIN={100*pk['broke_en_low24_win_vs_fsl'][0]:.1f}% vs FSL={100*pk['broke_en_low24_win_vs_fsl'][1]:.1f}%")
    print(f"  Underwater < -0.25R at 24h -> FSL rate={pk['pnl24_under_m025_fsl_rate']} | at 48h -> FSL rate={pk['pnl48_under_m025_fsl_rate']}")
    print("\n  TOP 15 POOLED KEŞİF TP-vs-SL DISCRIMINATORS (2018-2021):")
    for f in pooled_feats[:15]:
        print(
            f"    {f['feat']:15s}: AUC_L={f['auc_loss']:.3f} AUC_FSL={f['auc_fsl']:.3f} yr_ok={f['yr_consistent']}/4 {f['yr_aucs_18_21']} "
            f"| med W={f['win_med']} vs FSL={f['fsl_med']} | bad20 FSL={100*f['bad20_fsl_rate']:4.1f}%({f['bad20_avgR']:+.3f}R) vs good80={100*f['good80_fsl_rate']:4.1f}%({f['good80_avgR']:+.3f}R)"
        )

    out_p = OUT / "tp_sl_autopsy_all_dx.json"
    out_p.write_text(json.dumps(report, indent=2))
    print(f"\nSaved -> {out_p}")


if __name__ == "__main__":
    main()

"""ONE-SHOT BLIND TEST (2022-01-01 -> 2026-11-13) + Independent Multi-Source (Pepperstone GER40,
Live 2026 H2, EUSTX50, FRA40 clean, UK100) + 9/9 Plateau + Correlation with Locked Champions
(EK1_H8_BBZ12_PREVH & EK2_RB35_CCI_2S) for all 5 frozen EK-3 KEŞİF survivors."""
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
m10_mod = SourceFileLoader("m10_mod", str(Path(__file__).resolve().parent / "10_multisource_plateau_kasa.py")).load_module()
ek3_mod = SourceFileLoader("ek3_mod", str(Path(__file__).resolve().parent / "11_kesif_ek3_broker_invariant.py")).load_module()

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def load_mt5_eu_clean(sym: str, min_year: int = 2017) -> eng.M1Data:
    """Load MT5 EU sibling index filtering out corrupted zero/spike ticks (e.g. FRA40 2021-09-14 price=0)."""
    m = eng.load_mt5_eu_m1(sym, min_year)
    med = float(np.median(m.c))
    ok = (m.o > 0.2 * med) & (m.h > 0.2 * med) & (m.l > 0.2 * med) & (m.c > 0.2 * med) & (m.h < 3.0 * med)
    if ok.all():
        return m
    dropped = int((~ok).sum())
    print(f"  [CLEAN {sym}] Dropped {dropped} corrupted price ticks (<20% or >300% of median {med:.1f})")
    return eng.M1Data(*(np.ascontiguousarray(getattr(m, f)[ok]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))


def run_ek3_spec(
    m1: eng.M1Data,
    aux: pd.DataFrame,
    spec_id: str,
    d1_override: pd.DataFrame | None = None,
    param: dict | None = None,
    spread_mult: float = 1.0,
    swap_mult: float = 1.0,
    optimistic: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    p = param or {}
    d1 = d1_override if d1_override is not None else ek3_mod.add_ek3_extra(eng.resample_causal(m1, 86400, day_offset_sec=7200))

    if spec_id == "EK3_XETRA_DN2_2S":
        dn_k = int(p.get("dn_k", 2))
        sl_m = float(p.get("sl_m", 1.4))
        df = ek2_mod.build_xetra_daily(m1, d1, aux)
        bull = df["d1_bull200"].to_numpy() == 1
        mask = bull & (df["dn_streak"].to_numpy() >= dn_k)
        ek, mh = "TWOSTAGE", 168.0
    elif spec_id in ("EK3_H6X_TSOUP10_PREVH", "EK3_H6X_TSOUP10_EMA5"):
        lb = int(p.get("lb", 10))
        ibs_th = float(p.get("ibs_th", 0.45))
        sl_m = float(p.get("sl_m", 1.8 if "PREVH" in spec_id else 2.0))
        raw = eng.resample_causal(m1, 21600, day_offset_sec=2 * 3600)
        df = eng.attach_d1_context(ek3_mod.add_ek3_extra(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        ll_prev = df["l"].shift(1).rolling(lb).min().to_numpy(float)
        mask = bull & (df["l"].to_numpy(float) < ll_prev) & (df["c"].to_numpy(float) > ll_prev) & (df["ibs"].to_numpy(float) > ibs_th)
        ek = "DYN_PREVH" if "PREVH" in spec_id else "DYN_EMA5"
        mh = 168.0 if "PREVH" in spec_id else 144.0
    elif spec_id in ("EK3_H6X_STOCH25_PREVH", "EK3_H6X_STOCH25_EMA5"):
        st_th = float(p.get("st_th", 25.0))
        sl_m = float(p.get("sl_m", 1.8 if "PREVH" in spec_id else 2.0))
        raw = eng.resample_causal(m1, 21600, day_offset_sec=2 * 3600)
        df = eng.attach_d1_context(ek3_mod.add_ek3_extra(raw), d1)
        bull = df["d1_bull200"].to_numpy() == 1
        mask = bull & (df["stoch_k"].to_numpy(float) < st_th) & (df["stoch_k"].to_numpy(float) > df["stoch_d"].to_numpy(float))
        ek = "DYN_PREVH" if "PREVH" in spec_id else "DYN_EMA5"
        mh = 168.0 if "PREVH" in spec_id else 144.0
    else:
        raise ValueError(spec_id)

    sd_full = df["d1_atr14"].to_numpy(float) * sl_m
    min_sd = 0.0005 * df["c"].to_numpy(float)
    idx = np.flatnonzero(mask & np.isfinite(sd_full) & (sd_full > min_sd))
    if len(idx) == 0:
        return pd.DataFrame(columns=["sig_i", "entry_t", "exit_t", "R", "bp", "how"]), df, bull

    tc = df["t_close"].to_numpy(np.int64)[idx]
    da = np.ones(len(idx), np.int8)
    sd = sd_full[idx]
    op = df["c"].to_numpy(float)[idx]
    if ek == "TWOSTAGE":
        tr = t9_mod.run_2s_full(m1, tc, da, sd, op, mh, spread_mult, swap_mult, int(optimistic), 300)
    elif ek == "DYN_PREVH":
        c = df["c"].to_numpy(float)
        hp = pd.Series(df["h"]).shift(1).to_numpy(float)
        de = ek2_mod.compute_dyn_exit_times(df, c > hp)[idx]
        tr = eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(idx)), de, np.full(len(idx), int(mh * 3600), np.int64), spread_mult, swap_mult, True, optimistic, op, 300)
    elif ek == "DYN_EMA5":
        de = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["ema5"].to_numpy(float))[idx]
        tr = eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(idx)), de, np.full(len(idx), int(mh * 3600), np.int64), spread_mult, swap_mult, True, optimistic, op, 300)
    else:
        raise ValueError(ek)
    return tr, df, bull


def run_placebo(m1: eng.M1Data, df: pd.DataFrame, bull: np.ndarray, spec_id: str) -> tuple[float, float]:
    sl_m = 1.4 if "2S" in spec_id else (1.8 if "PREVH" in spec_id else 2.0)
    mh = 168.0 if ("PREVH" in spec_id or "2S" in spec_id) else 144.0
    sd_full = df["d1_atr14"].to_numpy(float) * sl_m
    min_sd = 0.0005 * df["c"].to_numpy(float)
    r_idx = np.flatnonzero(bull & np.isfinite(sd_full) & (sd_full > min_sd))
    r_idx = r_idx[::max(1, len(r_idx) // 700)]
    a_idx = np.flatnonzero(np.isfinite(sd_full) & (sd_full > min_sd))
    a_idx = a_idx[::max(1, len(a_idx) // 700)]

    def _sim(ii):
        tc = df["t_close"].to_numpy(np.int64)[ii]
        da = np.ones(len(ii), np.int8)
        sd = sd_full[ii]
        op = df["c"].to_numpy(float)[ii]
        if "2S" in spec_id:
            return t9_mod.run_2s_full(m1, tc, da, sd, op, mh, 1.0, 1.0, 0, 300)
        elif "PREVH" in spec_id:
            de = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > pd.Series(df["h"]).shift(1).to_numpy(float))[ii]
            return eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(ii)), de, np.full(len(ii), int(mh * 3600), np.int64), 1.0, 1.0, True, False, op, 300)
        else:
            de = ek2_mod.compute_dyn_exit_times(df, df["c"].to_numpy(float) > df["ema5"].to_numpy(float))[ii]
            return eng.run_dynamic_sim(m1, tc, da, sd, np.zeros(len(ii)), de, np.full(len(ii), int(mh * 3600), np.int64), 1.0, 1.0, True, False, op, 300)

    rr = eng.eval_trades(_sim(r_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
    ar = eng.eval_trades(_sim(a_idx), eng.T_TEST_START, eng.T_TEST_END, n_boot=200)["avg_r"]
    return rr, ar


def main() -> None:
    print("=== EK-3 ONE-SHOT BLIND TEST + DUAL-BROKER + EU SIBLINGS + PLATEAU ===")
    aux = eng.load_daily_aux()
    m1_dk = eng.load_dax_duka_m1(2018)
    d1_dk = ek3_mod.add_ek3_extra(eng.resample_causal(m1_dk, 86400, day_offset_sec=7200))

    m1_pep = eng.load_mt5_eu_m1("GER40", 2020)
    d1_pep = ek3_mod.add_ek3_extra(eng.resample_causal(m1_pep, 86400, day_offset_sec=7200))

    m1_l26 = eng.load_broker_2026_m1()
    d1_l26 = m10_mod.build_warmed_d1_for_2026(m1_dk, m1_l26)
    t_l26_eval = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp())

    eu_feeds = {}
    for sym in ("EUSTX50", "FRA40", "UK100"):
        m_eu = load_mt5_eu_clean(sym, 2017)
        eu_feeds[sym] = (m_eu, ek3_mod.add_ek3_extra(eng.resample_causal(m_eu, 86400, day_offset_sec=7200)))

    # Locked champions on Dukascopy for TEST correlation
    tr_c1, _ = m10_mod.run_strategy_on_m1(m1_dk, "EK1_H8_BBZ12_PREVH", d1_override=d1_dk)
    tr_c2, _ = m10_mod.run_strategy_on_m1(m1_dk, "EK2_RB35_CCI_2S", d1_override=d1_dk)
    s_c1 = eng.daily_pnl_series(tr_c1, eng.T_TEST_START, eng.T_TEST_END)
    s_c2 = eng.daily_pnl_series(tr_c2, eng.T_TEST_START, eng.T_TEST_END)

    specs = [
        "EK3_XETRA_DN2_2S",
        "EK3_H6X_TSOUP10_PREVH",
        "EK3_H6X_TSOUP10_EMA5",
        "EK3_H6X_STOCH25_PREVH",
        "EK3_H6X_STOCH25_EMA5",
    ]
    grids = {
        "EK3_XETRA_DN2_2S": [("dn_k", [1, 2, 3]), ("sl_m", [1.2, 1.4, 1.6])],
        "EK3_H6X_TSOUP10_PREVH": [("lb", [8, 10, 12]), ("sl_m", [1.5, 1.8, 2.1])],
        "EK3_H6X_TSOUP10_EMA5": [("lb", [8, 10, 12]), ("sl_m", [1.7, 2.0, 2.3])],
        "EK3_H6X_STOCH25_PREVH": [("st_th", [20.0, 25.0, 30.0]), ("sl_m", [1.5, 1.8, 2.1])],
        "EK3_H6X_STOCH25_EMA5": [("st_th", [20.0, 25.0, 30.0]), ("sl_m", [1.7, 2.0, 2.3])],
    }

    out_res = {}
    for sid in specs:
        tr, df_dk, bull = run_ek3_spec(m1_dk, aux, sid, d1_override=d1_dk)
        tr_s, _, _ = run_ek3_spec(m1_dk, aux, sid, d1_override=d1_dk, spread_mult=1.5, swap_mult=1.5)
        tr_o, _, _ = run_ek3_spec(m1_dk, aux, sid, d1_override=d1_dk, optimistic=True)

        sk = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_START, n_boot=1000)
        st = eng.eval_trades(tr, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        s9 = eng.eval_trades(tr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=2000)
        sts = eng.eval_trades(tr_s, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        sto = eng.eval_trades(tr_o, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)
        reg_r, all_r = run_placebo(m1_dk, df_dk, bull, sid)

        c1 = (st["n"] >= 150) or (s9["n"] >= 120 and st["n"] >= 50)
        c2 = (st["avg_r"] > 0) and (st["p_ev"] >= 0.90)
        c3 = (st["h1_r"] >= 0) and (st["h2_r"] >= 0)
        c4 = sts["avg_r"] > 0
        ed = abs(sto["avg_r"] - st["avg_r"])
        c5 = (st["avg_r"] > 0) and (ed < 0.5 * abs(st["avg_r"]))
        c6 = st["avg_r"] > 0
        score = int(c1) + int(c2) + int(c3) + int(c4) + int(c5) + int(c6)

        s_test = eng.daily_pnl_series(tr, eng.T_TEST_START, eng.T_TEST_END)
        rho1 = eng.corr_active_days(s_test, s_c1)
        rho2 = eng.corr_active_days(s_test, s_c2)

        # Pepperstone GER40 22-25 + stress
        tr_p, _, _ = run_ek3_spec(m1_pep, aux, sid, d1_override=d1_pep)
        tr_ps, _, _ = run_ek3_spec(m1_pep, aux, sid, d1_override=d1_pep, spread_mult=1.5, swap_mult=1.5)
        st_p = eng.eval_trades(tr_p, eng.T_TEST_START, eng.T_TEST_END, n_boot=2000)
        st_ps = eng.eval_trades(tr_ps, eng.T_TEST_START, eng.T_TEST_END, n_boot=500)

        # Live 2026 H2
        tr_26, _, _ = run_ek3_spec(m1_l26, aux, sid, d1_override=d1_l26)
        st_26 = eng.eval_trades(tr_26, t_l26_eval, eng.T_TEST_END, n_boot=1000)

        # EU Siblings
        eu_res = {}
        for sym, (m_eu, d1_eu) in eu_feeds.items():
            tr_eu, _, _ = run_ek3_spec(m_eu, aux, sid, d1_override=d1_eu)
            eu_res[sym] = {
                "all_18_25": eng.eval_trades(tr_eu, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000),
                "test_22_25": eng.eval_trades(tr_eu, eng.T_TEST_START, eng.T_TEST_END, n_boot=1000),
            }

        # 9/9 Plateau
        (k1, v1s), (k2, v2s) = grids[sid]
        p_pos, p_wr70, p_9y = 0, 0, 0
        cells = []
        for a in v1s:
            for b in v2s:
                trg, _, _ = run_ek3_spec(m1_dk, aux, sid, d1_override=d1_dk, param={k1: a, k2: b})
                gt = eng.eval_trades(trg, eng.T_TEST_START, eng.T_TEST_END, n_boot=300)
                g9 = eng.eval_trades(trg, eng.T_KESIF_START, eng.T_TEST_END, n_boot=300)
                if gt["avg_r"] > 0:
                    p_pos += 1
                if gt["avg_r"] > 0 and gt["wr"] >= 0.70:
                    p_wr70 += 1
                if g9["avg_r"] > 0:
                    p_9y += 1
                cells.append({k1: a, k2: b, "t_n": gt["n"], "t_wr": gt["wr"], "t_r": gt["avg_r"], "t_pf": gt["pf"], "y9_r": g9["avg_r"]})

        out_res[sid] = {
            "card_score": score,
            "checks": {"1_vol": c1, "2_ev": c2, "3_stab": c3, "4_fric": c4, "5_exec": c5, "6_seq": c6},
            "kesif": sk, "test": st, "all9y": s9,
            "test_stress_r": sts["avg_r"], "test_opt_r": sto["avg_r"], "exec_diff": round(ed, 4),
            "reg_pay": round(reg_r - all_r, 4), "trig_pay": round(st["avg_r"] - reg_r, 4),
            "rho_vs_H8": round(rho1, 3), "rho_vs_RB35": round(rho2, 3),
            "pepperstone_ger40_22_25": st_p, "pepperstone_stress_r": st_ps["avg_r"],
            "broker_live_2026_h2": st_26,
            "eu_siblings": eu_res,
            "plateau_9x9": {"test_pos": f"{p_pos}/9", "test_pos_wr70": f"{p_wr70}/9", "all9y_pos": f"{p_9y}/9", "cells": cells},
        }
        print(
            f"\n[{sid}] CARD={score}/6 | rho(H8={rho1:+.3f}, RB35={rho2:+.3f}) | Plato={p_pos}/9 (WR>=70: {p_wr70}/9)\n"
            f"  DUKA TEST  : n={st['n']:3d} WR={100*st['wr']:5.1f}% avgR={st['avg_r']:+.4f} ({st['avg_bp']:+5.1f}bp) sumR={st['sum_r']:+5.1f} PF={st['pf']:4.2f} P={st['p_ev']:.3f} Sh={st['sharpe']:4.2f} DD={st['max_dd_r']:4.1f} H1/H2={st['h1_r']:+.3f}/{st['h2_r']:+.3f} str={sts['avg_r']:+.4f} trig={st['avg_r']-reg_r:+.4f} L4={st['last4_pos']}/4 | yrs={st['by_yr']}\n"
            f"  DUKA 9y    : n={s9['n']:3d} WR={100*s9['wr']:5.1f}% avgR={s9['avg_r']:+.4f} sumR={s9['sum_r']:+5.1f} PF={s9['pf']:4.2f} P={s9['p_ev']:.4f}\n"
            f"  PEP GER40  : n={st_p['n']:3d} WR={100*st_p['wr']:5.1f}% avgR={st_p['avg_r']:+.4f} ({st_p['avg_bp']:+5.1f}bp) sumR={st_p['sum_r']:+5.1f} PF={st_p['pf']:4.2f} P={st_p['p_ev']:.3f} str={st_ps['avg_r']:+.4f} | yrs={st_p['by_yr']}\n"
            f"  LIVE 26 H2 : n={st_26['n']:2d} WR={100*st_26['wr']:5.1f}% avgR={st_26['avg_r']:+.4f} sumR={st_26['sum_r']:+5.2f} PF={st_26['pf']:4.2f}\n"
            f"  EUSTX50    : 18-25 n={eu_res['EUSTX50']['all_18_25']['n']:3d} WR={100*eu_res['EUSTX50']['all_18_25']['wr']:5.1f}% R={eu_res['EUSTX50']['all_18_25']['avg_r']:+.4f} PF={eu_res['EUSTX50']['all_18_25']['pf']:4.2f} | 22-25 R={eu_res['EUSTX50']['test_22_25']['avg_r']:+.4f} WR={100*eu_res['EUSTX50']['test_22_25']['wr']:5.1f}%\n"
            f"  FRA40      : 18-25 n={eu_res['FRA40']['all_18_25']['n']:3d} WR={100*eu_res['FRA40']['all_18_25']['wr']:5.1f}% R={eu_res['FRA40']['all_18_25']['avg_r']:+.4f} PF={eu_res['FRA40']['all_18_25']['pf']:4.2f} | 22-25 R={eu_res['FRA40']['test_22_25']['avg_r']:+.4f} WR={100*eu_res['FRA40']['test_22_25']['wr']:5.1f}%\n"
            f"  UK100      : 18-25 n={eu_res['UK100']['all_18_25']['n']:3d} WR={100*eu_res['UK100']['all_18_25']['wr']:5.1f}% R={eu_res['UK100']['all_18_25']['avg_r']:+.4f} PF={eu_res['UK100']['all_18_25']['pf']:4.2f} | 22-25 R={eu_res['UK100']['test_22_25']['avg_r']:+.4f} WR={100*eu_res['UK100']['test_22_25']['wr']:5.1f}%"
        )

    # Also re-check FRA40 clean on our 2 locked champions!
    print("\n=== LOCKED CHAMPIONS ON CLEAN FRA40 (2021-09-14 zero-tick dropped) ===")
    m_fr, d1_fr = eu_feeds["FRA40"]
    for cid in ("EK1_H8_BBZ12_PREVH", "EK2_RB35_CCI_2S"):
        tr_fr, _ = m10_mod.run_strategy_on_m1(m_fr, cid, d1_override=d1_fr)
        s_a = eng.eval_trades(tr_fr, eng.T_KESIF_START, eng.T_TEST_END, n_boot=1000)
        s_t = eng.eval_trades(tr_fr, eng.T_TEST_START, eng.T_TEST_END, n_boot=1000)
        out_res[f"CLEAN_FRA40_{cid}"] = {"all_18_25": s_a, "test_22_25": s_t}
        print(f"  {cid:20s}: FRA40 18-25 n={s_a['n']:3d} WR={100*s_a['wr']:5.1f}% R={s_a['avg_r']:+.4f} PF={s_a['pf']:4.2f} P={s_a['p_ev']:.3f} | 22-25 R={s_t['avg_r']:+.4f} WR={100*s_t['wr']:5.1f}% PF={s_t['pf']:4.2f}")

    (OUT / "oneshot_blind_test_ek3.json").write_text(json.dumps(out_res, indent=2))
    print("\nSaved oneshot_blind_test_ek3.json")


if __name__ == "__main__":
    main()

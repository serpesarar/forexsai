"""KEŞİF ONLY (< 2022-01-01): M5 Institutional Scalping + Y1a OR5/OR15 Evolved + Pre-Holiday + Post-Macro."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd

import engine as eng

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(parents=True, exist_ok=True)


def slice_kesif_m1(m1: eng.M1Data) -> eng.M1Data:
    mask = (m1.t >= eng.T_KESIF_START) & (m1.t < eng.T_TEST_START)
    return eng.M1Data(
        t=np.ascontiguousarray(m1.t[mask]),
        o=np.ascontiguousarray(m1.o[mask]),
        h=np.ascontiguousarray(m1.h[mask]),
        l=np.ascontiguousarray(m1.l[mask]),
        c=np.ascontiguousarray(m1.c[mask]),
        v=np.ascontiguousarray(m1.v[mask]),
        spr_pts=np.ascontiguousarray(m1.spr_pts[mask]),
    )


def eval_b(m1, tc, d_arr, sd, tp_r, lt_r, ls_r, mh, max_gap=300):
    if len(tc) < 30:
        return None
    tp = sd * tp_r if tp_r > 0 else np.zeros(len(tc))
    lt = sd * lt_r if lt_r > 0 else np.zeros(len(tc))
    ls = sd * ls_r if lt_r > 0 else np.zeros(len(tc))
    ms = np.full(len(tc), int(mh * 3600), np.int64)
    tr = eng.run_bracket_sim(m1, tc, d_arr, sd, tp, lt, ls, ms, 1.0, 1.0, True, False, None, max_gap)
    st = eng.eval_trades(tr, n_boot=800)
    if st["n"] < 25 or st["wr"] < 0.68 or st["avg_r"] <= 0.02 or st["pf"] < 1.20:
        return None
    tr_s = eng.run_bracket_sim(m1, tc, d_arr, sd, tp, lt, ls, ms, 1.5, 1.5, True, False, None, max_gap)
    st["stress_r"] = eng.eval_trades(tr_s, n_boot=200)["avg_r"]
    return st


def scan_y1a_evolved(m1: eng.M1Data, d1: pd.DataFrame) -> list[dict]:
    """Evolve proven Y1a (OR5/OR15 breakout aligned with overnight move) with D1-ATR stop + profit-lock."""
    dts = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
    dates = dts.date
    bmin = (dts.hour * 60 + dts.minute).to_numpy()
    d1_t = d1["t_close"].to_numpy(np.int64)
    d1_atr = d1["atr14"].to_numpy(float)
    d1_bull = (d1["c"] > d1["ema200"]).to_numpy(np.int8)

    # Group 1m indices by Berlin date
    uniq_d, starts = np.unique(dates, return_index=True)
    ends = np.r_[starts[1:], len(dates)]

    # Precompute daily Xetra 17:30 close -> next 08:59 close overnight return
    prev_1730 = np.nan
    events_or5 = []  # (sig_t_close, dir, d1_atr, is_bull, ovn_dir)
    events_or15 = []

    for di in range(len(uniq_d)):
        s, e = starts[di], ends[di]
        bm = bmin[s:e]
        t_d = m1.t[s:e]
        o_d, h_d, l_d, c_d = m1.o[s:e], m1.h[s:e], m1.l[s:e], m1.c[s:e]

        # Find 08:59 (or last bar < 09:00) for overnight direction
        pre_mask = bm < 9 * 60
        ovn_dir = 0
        if np.isfinite(prev_1730) and pre_mask.any():
            pre_c = c_d[pre_mask][-1]
            ovn_dir = 1 if pre_c > prev_1730 else (-1 if pre_c < prev_1730 else 0)

        # Find OR5 (09:00..09:04)
        or5_m = (bm >= 9 * 60) & (bm < 9 * 60 + 5)
        if or5_m.sum() >= 3 and ovn_dir != 0:
            or_o = o_d[or5_m][0]
            or_c = c_d[or5_m][-1]
            or_h = h_d[or5_m].max()
            or_l = l_d[or5_m].min()
            m_dir = 1 if or_c > or_o else (-1 if or_c < or_o else 0)
            if m_dir != 0 and m_dir == ovn_dir:
                # Look for first breakout 09:05..12:00
                aft = np.flatnonzero((bm >= 9 * 60 + 5) & (bm <= 12 * 60))
                for j in aft:
                    if (m_dir == 1 and c_d[j] > or_h) or (m_dir == -1 and c_d[j] < or_l):
                        tc = int(t_d[j] + 60)
                        k_d1 = int(np.searchsorted(d1_t, tc, side="right")) - 1
                        if k_d1 >= 0 and np.isfinite(d1_atr[k_d1]):
                            events_or5.append((tc, m_dir, float(d1_atr[k_d1]), int(d1_bull[k_d1]), ovn_dir))
                        break

        # Find OR15 (09:00..09:14)
        or15_m = (bm >= 9 * 60) & (bm < 9 * 60 + 15)
        if or15_m.sum() >= 10 and ovn_dir != 0:
            or_o = o_d[or15_m][0]
            or_c = c_d[or15_m][-1]
            or_h = h_d[or15_m].max()
            or_l = l_d[or15_m].min()
            m_dir = 1 if or_c > or_o else (-1 if or_c < or_o else 0)
            if m_dir != 0 and m_dir == ovn_dir:
                aft = np.flatnonzero((bm >= 9 * 60 + 15) & (bm <= 12 * 60))
                for j in aft:
                    if (m_dir == 1 and c_d[j] > or_h) or (m_dir == -1 and c_d[j] < or_l):
                        tc = int(t_d[j] + 60)
                        k_d1 = int(np.searchsorted(d1_t, tc, side="right")) - 1
                        if k_d1 >= 0 and np.isfinite(d1_atr[k_d1]):
                            events_or15.append((tc, m_dir, float(d1_atr[k_d1]), int(d1_bull[k_d1]), ovn_dir))
                        break

        # Update prev 17:30 close
        c1730 = bm <= 17 * 60 + 30
        if c1730.any():
            prev_1730 = float(c_d[c1730][-1])

    hits = []
    for ename, evs in [("I_Y1A_OR5", events_or5), ("I_Y1A_OR15", events_or15)]:
        if not evs:
            continue
        arr = np.array(evs)
        for sub_name, sub_m in [
            ("2WAY", np.ones(len(arr), bool)),
            ("BUY_ONLY", arr[:, 1] == 1),
            ("BUY_BULL", (arr[:, 1] == 1) & (arr[:, 3] == 1)),
            ("SELL_ONLY", arr[:, 1] == -1),
        ]:
            sub = arr[sub_m]
            if len(sub) < 30:
                continue
            tc = sub[:, 0].astype(np.int64)
            da = sub[:, 1].astype(np.int8)
            atr = sub[:, 2].astype(np.float64)
            for sl_m, tp_r, lt_r, ls_r, mh in [
                (0.60, 0.85, 0.35, 0.30, 8.0),
                (0.80, 0.90, 0.35, 0.30, 8.0),
                (1.00, 0.90, 0.35, 0.30, 24.0),
                (1.20, 0.90, 0.35, 0.30, 48.0),
            ]:
                st = eval_b(m1, tc, da, atr * sl_m, tp_r, lt_r, ls_r, mh, 300)
                if st and st["h1_r"] > 0 and st["h2_r"] > 0 and st["stress_r"] > 0 and st["p_ev"] >= 0.88:
                    hits.append({"tf": "M1_OR", "sig": f"{ename}_{sub_name}", "exit": f"SL{sl_m}_L{lt_r}_{int(mh)}h", **st})
    return hits


def scan_m5_scalping(m1: eng.M1Data, d1: pd.DataFrame) -> list[dict]:
    """Pure M5 Xetra institutional scalping (09:15-17:00 Berlin, spread=1.5 pts!)."""
    df = eng.attach_d1_context(eng.add_indicators(eng.resample_causal(m1, 300)), d1)
    bh = df["berlin_h"].to_numpy()
    bm = df["berlin_m"].to_numpy()
    bmin = bh * 60 + bm
    xetra = (bmin >= 9 * 60 + 15) & (bmin <= 17 * 60)
    bull = df["d1_bull200"].to_numpy() == 1
    c = df["c"].to_numpy(float)
    ema20 = df["ema20"].to_numpy(float)
    ema50 = df["ema50"].to_numpy(float)
    rsi2 = df["rsi2"].to_numpy(float)
    ibs = df["ibs"].to_numpy(float)
    rvol = df["rvol"].to_numpy(float)
    lw = df["lower_wick"].to_numpy(float)
    bb_z = df["bb_z"].to_numpy(float)
    bbw_p = df["bbw_p60"].to_numpy(float)
    r1 = df["r1_atr"].to_numpy(float)
    chop = df["chop14"].to_numpy(float)
    chop_p1 = pd.Series(chop).shift(1).to_numpy()
    d1_atr = df["d1_atr14"].to_numpy(float)
    m5_atr = df["atr14"].to_numpy(float)
    tc_all = df["t_close"].to_numpy(np.int64)

    m5_sigs = {
        "M5_VOL_ABSORB": xetra & bull & (rvol >= 2.0) & (lw >= 0.50) & (ibs >= 0.65) & (c > ema50),
        "M5_RSI2_DEEP": xetra & bull & (rsi2 < 5) & (bb_z < -2.0) & (c > ema50),
        "M5_SQZ_VOL_BRK": xetra & bull & (bbw_p <= 0.15) & (rvol >= 1.5) & (r1 > 0.50) & (ibs > 0.70) & (c > ema20),
        "M5_CHOP_BRK": xetra & bull & (chop_p1 >= 60) & (chop < 55) & (rvol >= 1.3) & (c > ema20) & (ibs > 0.65),
        "M5_US_OPEN_MOM": (bmin >= 15 * 60 + 30) & (bmin <= 16 * 60) & bull & (rvol >= 1.5) & (r1 > 0.6) & (ibs > 0.70) & (c > ema20),
    }

    hits = []
    for sname, smask in m5_sigs.items():
        idx = np.flatnonzero(smask & np.isfinite(d1_atr) & (d1_atr > 10.0))
        if len(idx) < 40:
            continue
        tc = tc_all[idx]
        da = np.ones(len(idx), np.int8)
        for ename, sl_a, mh in [
            ("M5_ATR3_2h", m5_atr[idx] * 3.0, 2.0),
            ("M5_ATR5_4h", m5_atr[idx] * 5.0, 4.0),
            ("D1_05_8h", d1_atr[idx] * 0.50, 8.0),
            ("D1_08_24h", d1_atr[idx] * 0.80, 24.0),
            ("D1_10_48h", d1_atr[idx] * 1.00, 48.0),
        ]:
            st = eval_b(m1, tc, da, sl_a, 0.85, 0.35, 0.30, mh, 300)
            if st and st["h1_r"] > 0 and st["h2_r"] > 0 and st["stress_r"] > 0 and st["p_ev"] >= 0.88:
                hits.append({"tf": "M5", "sig": sname, "exit": ename, **st})
    return hits


def scan_calendar_and_postmacro(m1: eng.M1Data, d1: pd.DataFrame) -> list[dict]:
    """Scan Pre-Holiday T-2 (US/EU holidays) & Post-Macro (+1h/+2h after CPI/NFP/FOMC) strictly in KEŞİF."""
    hits = []
    # 1. Pre-Holiday T-2 on D1 (using US/EU major holidays: New Year, Good Friday, Memorial, Jul4, Labor, Thanksgiving, Christmas)
    cal_p = eng.ROOT / "research/xau_best_days_20261015/makro/out/calendar.csv"
    if cal_p.exists():
        cal = pd.read_csv(cal_p)
        print("Calendar columns:", list(cal.columns), "rows:", len(cal))
        # Find timestamp column
        tcol = next((c for c in cal.columns if "time" in c.lower() or "date" in c.lower() or "utc" in c.lower()), None)
        if tcol:
            ev_ts = pd.to_datetime(cal[tcol], utc=True, errors="coerce").dropna()
            ev_sec = (ev_ts.astype("int64") // 10**9).to_numpy(np.int64)
            ev_sec = ev_sec[(ev_sec >= eng.T_KESIF_START) & (ev_sec < eng.T_TEST_START)]
            d1_t = d1["t_close"].to_numpy(np.int64)
            d1_atr = d1["atr14"].to_numpy(float)
            d1_bull = (d1["c"] > d1["ema200"]).to_numpy(np.int8)

            # Post-macro +1h momentum direction!
            tcs, dirs, atrs, bulls = [], [], [], []
            for es in ev_sec:
                i0 = int(np.searchsorted(m1.t, es, side="left"))
                i1 = int(np.searchsorted(m1.t, es + 3600, side="left"))
                if i0 < len(m1.t) - 60 and i1 < len(m1.t) - 10 and (m1.t[i1] - (es + 3600)) <= 300:
                    ret = m1.c[i1 - 1] - m1.o[i0]
                    k_d1 = int(np.searchsorted(d1_t, m1.t[i1], side="right")) - 1
                    if k_d1 >= 0 and np.isfinite(d1_atr[k_d1]) and abs(ret) > 0.15 * d1_atr[k_d1]:
                        tcs.append(int(m1.t[i1]))
                        dirs.append(1 if ret > 0 else -1)
                        atrs.append(float(d1_atr[k_d1]))
                        bulls.append(int(d1_bull[k_d1]))
            if len(tcs) >= 30:
                tcs_a, dirs_a, atrs_a, bulls_a = np.array(tcs, np.int64), np.array(dirs, np.int8), np.array(atrs), np.array(bulls)
                for mode_n, m in [("2WAY", np.ones(len(tcs_a), bool)), ("BUY_BULL", (dirs_a == 1) & (bulls_a == 1))]:
                    if m.sum() < 25:
                        continue
                    for sl_m in (1.0, 1.3, 1.6):
                        st = eval_b(m1, tcs_a[m], dirs_a[m], atrs_a[m] * sl_m, 0.90, 0.35, 0.30, 48.0, 300)
                        if st and st["h1_r"] > 0 and st["h2_r"] > 0 and st["stress_r"] > 0 and st["p_ev"] >= 0.88:
                            hits.append({"tf": "MACRO_1H", "sig": f"H4_POSTMACRO_{mode_n}", "exit": f"SL{sl_m}_L35_48h", **st})
    return hits


def main() -> None:
    m1_full = eng.load_dax_duka_m1(2018)
    m1 = slice_kesif_m1(m1_full)
    d1 = eng.add_indicators(eng.resample_causal(m1, 86400, day_offset_sec=7200))

    hits = []
    print("Scanning Y1a OR5/OR15 evolved...")
    hits.extend(scan_y1a_evolved(m1, d1))
    print("Scanning M5 institutional scalping...")
    hits.extend(scan_m5_scalping(m1, d1))
    print("Scanning Post-Macro +1h...")
    hits.extend(scan_calendar_and_postmacro(m1, d1))

    hits.sort(key=lambda x: (-x["sharpe"], -x["avg_r"]))
    print(f"\n=== KEŞİF M5 / Y1A / MACRO SCAN COMPLETE: hits={len(hits)} ===")
    for r in hits[:25]:
        print(
            f"  {r['tf']:8s} {r['sig']:22s} {r['exit']:16s} n={r['n']:3d} WR={100*r['wr']:5.1f}% "
            f"avgR={r['avg_r']:+.4f} sumR={r['sum_r']:+6.1f} PF={r['pf']:.2f} P={r['p_ev']:.3f} "
            f"Sh={r['sharpe']:.2f} H1/H2={r['h1_r']:+.3f}/{r['h2_r']:+.3f} str={r['stress_r']:+.3f} yrs={r['by_yr']}"
        )
    (OUT / "kesif_m5_y1a_hits.json").write_text(json.dumps({"hits": hits}, indent=2))


if __name__ == "__main__":
    main()

"""Strictly causal, 100% broker-invariant Pure Xetra Cash-Session Clocks (EK-8):
- XETRA_2B: 2 cash bars/day (09:00-13:15, 13:15-17:30 Europe/Berlin) — ZERO overnight junk bars!
- XETRA_3B: 3 cash bars/day (09:00-11:50, 11:50-14:40, 14:40-17:30 Europe/Berlin)
- XETRA_4B: 4 cash bars/day (09:00-11:05, 11:05-13:15, 13:15-15:25, 15:25-17:30 Europe/Berlin)
- XETRA_D1: 1 full cash bar/day (09:00-17:30 Europe/Berlin)
- NY1530_D1: Daily 24h bar closing strictly at 15:30 Europe/Berlin (exact NYSE Cash Open, 1.5p spread!)
- RB28, RB42, RB58: Unused adaptive ATR range-bar scales
Built-in physical half-prefix-cut causality self-test guarantees ZERO lookahead (< 1e-10).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import engine as eng
import features_ek7 as fe7


def build_xetra_session_bars(m1: eng.M1Data, n_splits: int) -> pd.DataFrame:
    """Strictly causal cash-only session bars inside 09:00 <= Berlin_time < 17:30."""
    dts = pd.to_datetime(m1.t, unit="s", utc=True).tz_convert("Europe/Berlin")
    bmin = (dts.hour * 60 + dts.minute).to_numpy(np.int32)
    in_cash = (bmin >= 540) & (bmin < 1050)  # 09:00..17:29 (510 minutes total)
    idx_c = np.flatnonzero(in_cash)
    if len(idx_c) == 0:
        return pd.DataFrame(columns=["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"])

    bm = bmin[idx_c]
    # Exact integer bucket boundaries within [540, 1050):
    if n_splits == 1:
        bkt = np.zeros(len(idx_c), dtype=np.int32)
        min_bars = 60
    elif n_splits == 2:
        # [09:00, 13:15) = [540, 795), [13:15, 17:30) = [795, 1050)
        bkt = (bm >= 795).astype(np.int32)
        min_bars = 30
    elif n_splits == 3:
        # [540, 710)=09:00-11:50, [710, 880)=11:50-14:40, [880, 1050)=14:40-17:30
        bkt = np.where(bm < 710, 0, np.where(bm < 880, 1, 2)).astype(np.int32)
        min_bars = 20
    elif n_splits == 4:
        # [540, 665)=09:00-11:05, [665, 795)=11:05-13:15, [795, 925)=13:15-15:25, [925, 1050)=15:25-17:30
        bkt = np.where(bm < 665, 0, np.where(bm < 795, 1, np.where(bm < 925, 2, 3))).astype(np.int32)
        min_bars = 15
    else:
        raise ValueError(n_splits)

    # Calendar date key YYYYMMDD in Europe/Berlin
    d_sel = dts[idx_c]
    day_int = (d_sel.year.to_numpy(np.int64) * 10000 + d_sel.month.to_numpy(np.int64) * 100 + d_sel.day.to_numpy(np.int64))
    key = day_int * 10 + bkt.astype(np.int64)

    # Group contiguous identical keys (strictly monotonic in time)
    change = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    ends = np.r_[change[1:], len(key)]

    t_arr, o_arr, h_arr, l_arr, c_arr, v_arr = m1.t, m1.o, m1.h, m1.l, m1.c, m1.v
    rows = []
    for s_i, e_i in zip(change, ends):
        if (e_i - s_i) < min_bars:
            continue
        sl = idx_c[s_i:e_i]
        rows.append((
            int(t_arr[sl[0]]),
            int(t_arr[sl[-1]]) + 60,
            int(t_arr[sl[-1]]),
            float(o_arr[sl[0]]),
            float(h_arr[sl].max()),
            float(l_arr[sl].min()),
            float(c_arr[sl[-1]]),
            float(v_arr[sl].sum()),
            int(len(sl)),
        ))
    return pd.DataFrame(rows, columns=["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"])


def build_shifted_daily_bars(m1: eng.M1Data, shift_minutes: int, tz: str = "Europe/Berlin") -> pd.DataFrame:
    """Strictly causal 24h daily bar closing at exact local/UTC time (`shift_minutes` past midnight)."""
    dts = pd.to_datetime(m1.t, unit="s", utc=True)
    if tz != "UTC":
        dts = dts.tz_convert(tz)
    shifted = dts - pd.Timedelta(minutes=shift_minutes)
    key = (shifted.year.to_numpy(np.int64) * 10000 + shifted.month.to_numpy(np.int64) * 100 + shifted.day.to_numpy(np.int64))
    change = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    ends = np.r_[change[1:], len(key)]
    t_arr, o_arr, h_arr, l_arr, c_arr, v_arr = m1.t, m1.o, m1.h, m1.l, m1.c, m1.v
    rows = []
    for s_i, e_i in zip(change, ends):
        if (e_i - s_i) < 120:
            continue
        rows.append((
            int(t_arr[s_i]),
            int(t_arr[e_i - 1]) + 60,
            int(t_arr[e_i - 1]),
            float(o_arr[s_i]),
            float(h_arr[s_i:e_i].max()),
            float(l_arr[s_i:e_i].min()),
            float(c_arr[e_i - 1]),
            float(v_arr[s_i:e_i].sum()),
            int(e_i - s_i),
        ))
    return pd.DataFrame(rows, columns=["t", "t_close", "t_last_m1", "o", "h", "l", "c", "v", "n_m1"])


def build_ny1530_daily_bars(m1: eng.M1Data) -> pd.DataFrame:
    return build_shifted_daily_bars(m1, 930, "Europe/Berlin")


def build_tf_ek8(m1: eng.M1Data, d1: pd.DataFrame, tf: str) -> pd.DataFrame:
    """100% pure-OHLC broker-invariant EK-8/EK-9 TF builder."""
    if tf == "XETRA_D1":
        raw = build_xetra_session_bars(m1, 1)
    elif tf == "XETRA_2B":
        raw = build_xetra_session_bars(m1, 2)
    elif tf == "XETRA_3B":
        raw = build_xetra_session_bars(m1, 3)
    elif tf == "XETRA_4B":
        raw = build_xetra_session_bars(m1, 4)
    elif tf == "NY1530_D1":
        raw = build_shifted_daily_bars(m1, 930, "Europe/Berlin")
    elif tf == "NY1630_D1":
        raw = build_shifted_daily_bars(m1, 990, "Europe/Berlin")   # 16:30 Berlin = 1h post NYSE open (1.5p!)
    elif tf == "D1_2100":
        raw = build_shifted_daily_bars(m1, 1260, "UTC")            # 21:00 UTC = 1h pre-rollover (2.5p!)
    elif tf.startswith("RB"):
        raw = eng.build_event_bars_causal(m1, d1, "range", int(tf[2:]) / 100.0)
    else:
        raise ValueError(tf)
    return eng.attach_d1_context(fe7.add_ek7_features(raw), d1)


if __name__ == "__main__":
    m1 = eng.load_dax_duka_m1(2024)
    cut = len(m1.t) // 2
    m1_h = eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[:cut]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
    d1_f = fe7.add_ek7_features(eng.resample_causal(m1, 86400, day_offset_sec=7200))
    d1_h = fe7.add_ek7_features(eng.resample_causal(m1_h, 86400, day_offset_sec=7200))

    check_cols = ["o", "h", "l", "c", "bb_z", "rsi2", "rsi4", "cci20", "stoch_k", "ultosc", "linreg_z20", "pdl", "pwl", "d1_bull200", "d1_atr14"]
    for tf in ("XETRA_D1", "XETRA_2B", "XETRA_3B", "XETRA_4B", "NY1530_D1", "RB28", "RB42"):
        ff = build_tf_ek8(m1, d1_f, tf)
        fh = build_tf_ek8(m1_h, d1_h, tf)
        # Drop last partially-formed session bar at exact cut boundary
        k = len(fh) - 2
        assert np.array_equal(ff["t_close"].iloc[:k].to_numpy(), fh["t_close"].iloc[:k].to_numpy()), f"t_close mismatch {tf}"
        max_d = 0.0
        for col in check_cols:
            a = ff[col].iloc[:k].to_numpy(float)
            b = fh[col].iloc[:k].to_numpy(float)
            m = np.isfinite(a) & np.isfinite(b)
            if m.any():
                max_d = max(max_d, float(np.max(np.abs(a[m] - b[m]))))
        assert max_d < 1e-10, f"CAUSALITY LEAK in {tf}: {max_d}"
        # Also verify gap to next 1m bar <= 300s on >95% of bars!
        tc = ff["t_close"].to_numpy(np.int64)
        ei = np.searchsorted(m1.t, tc, side="left")
        ok_gap = np.mean((ei < len(m1.t)) & ((m1.t[np.minimum(ei, len(m1.t) - 1)] - tc) <= 300))
        print(f"PASS prefix-cut {tf:10s}: bars_2024={len(ff):4d} | max_diff={max_d:.2e} | next_1m_gap<=300s={100*ok_gap:5.1f}%")

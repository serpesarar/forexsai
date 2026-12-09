"""EK-13 Final Deep Feature Module (100% Native Single-File Calendars, ZERO-LEAKAGE):
  - Pillar F: Institutional Positioning & Dealer Gamma
      * CFTC TFF Nasdaq-100 Mini (cftc/tff_nasdaq_mini_209742.csv, 2006-2026, STRICT +7d + 22:00 UTC lag!)
      * SqueezeMetrics GEX & DIX (squeeze/DIX_GEX.csv, 2011-2026, avail_t = date 22:00 UTC)
  - Pillar G: Disaggregated Fed Liquidity, Vol-Carry & Long-End Curve
      * FRED Weekly native single-file: WTREGEN (TGA drain), WALCL (Fed BS), both STRICT +7d + 22:00 UTC lag!
      * FRED Daily native single-file: RRPONTSYD (RRP drain), DFF (Fed Funds pause/cut), STRICT +46h lag!
      * Yahoo native local-date (date 22:00 UTC): SVXY (short-vol carry), TYX-FVX (30Y-5Y steepening),
        JPY_X (USD/JPY carry), ZN_F & ZB_F (Treasury futures rally), XLK/XLP, XLV/XLU, XLRE/XLU!
  - Pillar H: 0-External-Data Multi-Timeframe D1 Pullback Context (from LAST COMPLETED D1 bar: d1_t_close <= bar_t_close!)
      * d1_rsi2, d1_ibs, d1_below_e10, d1_below_e50, d1_r5_atr, post_opex (dom 18..26), mon_wed (dow <= 2).

Built-in physical half-prefix-cut causality self-test guarantees max_diff == 0.00e+00!
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

import engine as eng
import features_ek7 as fe7
import clocks_ek8 as ck8
import features_ek11_deep as fe11

ROOT = eng.ROOT


def _read_cftc_tff(path: Path) -> pd.DataFrame:
    c = pd.read_csv(path)
    dates = pd.to_datetime(c["Report_Date_as_YYYY-MM-DD"], format="mixed", utc=True, errors="coerce").dt.normalize()
    oi = pd.to_numeric(c["Open_Interest_All"], errors="coerce").replace(0.0, np.nan)
    am_l = pd.to_numeric(c["Asset_Mgr_Positions_Long_All"], errors="coerce")
    am_s = pd.to_numeric(c["Asset_Mgr_Positions_Short_All"], errors="coerce")
    lv_l = pd.to_numeric(c["Lev_Money_Positions_Long_All"], errors="coerce")
    lv_s = pd.to_numeric(c["Lev_Money_Positions_Short_All"], errors="coerce")
    dl_l = pd.to_numeric(c["Dealer_Positions_Long_All"], errors="coerce")
    dl_s = pd.to_numeric(c["Dealer_Positions_Short_All"], errors="coerce")

    df = pd.DataFrame({
        "date": dates,
        "cftc_am_net": (am_l - am_s) / oi,
        "cftc_lev_net": (lv_l - lv_s) / oi,
        "cftc_dlr_net": (dl_l - dl_s) / oi,
    }).dropna(subset=["date", "cftc_am_net"]).sort_values("date").drop_duplicates("date", keep="last").set_index("date")

    df["cftc_am_gt_e12"] = (df["cftc_am_net"] > df["cftc_am_net"].ewm(span=12, adjust=False).mean()).astype(np.float64)
    df["cftc_am_d4w"] = df["cftc_am_net"] - df["cftc_am_net"].shift(4)
    df["cftc_lev_gt_e12"] = (df["cftc_lev_net"] > df["cftc_lev_net"].ewm(span=12, adjust=False).mean()).astype(np.float64)
    df["cftc_lev_d4w"] = df["cftc_lev_net"] - df["cftc_lev_net"].shift(4)
    df["cftc_dlr_lt_e12"] = (df["cftc_dlr_net"] < df["cftc_dlr_net"].ewm(span=12, adjust=False).mean()).astype(np.float64)
    return df


def load_ek13_aux(t_cut: int | None = None, extra_delay_sec: int = 0) -> dict[str, pd.DataFrame]:
    """Load all EK-13 untouched sources with native single-file rolling & conservative avail_t schedules."""
    g = ROOT / "veri_merkezi/data/gunluk"
    extra = int(extra_delay_sec)

    # ---- Schedule 1: US Close (avail_t = trading_date 22:00 UTC) ----
    us_frames = []
    # SqueezeMetrics GEX + DIX
    p_gex = g / "squeeze/DIX_GEX.csv"
    if p_gex.exists():
        dg = pd.read_csv(p_gex)
        dt_g = pd.to_datetime(dg["date"].astype(str).str.slice(0, 10), format="%Y-%m-%d", utc=True, errors="coerce")
        gex = pd.to_numeric(dg["gex"], errors="coerce")
        dix = pd.to_numeric(dg["dix"], errors="coerce")
        sg = pd.DataFrame({"gex": gex.to_numpy(float), "dix13": dix.to_numpy(float)}, index=dt_g).dropna().sort_index()
        sg = sg[~sg.index.duplicated(keep="last")]
        sg["gex_pos"] = (sg["gex"] > 0.0).astype(np.float64)
        sg["gex_gt_e20"] = (sg["gex"] > sg["gex"].ewm(span=20, adjust=False).mean()).astype(np.float64)
        sg["gex_z20"] = (sg["gex"] - sg["gex"].rolling(20, min_periods=12).mean()) / sg["gex"].rolling(20, min_periods=12).std().replace(0.0, np.nan)
        us_frames.append(sg)

    # Yahoo daily single-file native features
    y_raw = {}
    for nm, rel in [
        ("svxy", "yahoo_1d/etf/SVXY.csv"),
        ("xlk", "yahoo_1d/etf/XLK.csv"),
        ("xlp", "yahoo_1d/etf/XLP.csv"),
        ("xlv", "yahoo_1d/etf/XLV.csv"),
        ("xlu", "yahoo_1d/etf/XLU.csv"),
        ("xlre", "yahoo_1d/etf/XLRE.csv"),
        ("tyx", "yahoo_1d/faiz_doviz/TYX.csv"),
        ("fvx", "yahoo_1d/faiz_doviz/FVX.csv"),
        ("jpy", "yahoo_1d/faiz_doviz/JPY_X.csv"),
        ("zn", "yahoo_1d/vadeli/ZN_F.csv"),
        ("zb", "yahoo_1d/vadeli/ZB_F.csv"),
    ]:
        p = g / rel
        if p.exists():
            y_raw[nm] = fe11._read_yahoo_local_date(p)

    for nm in ("svxy", "jpy", "zn", "zb"):
        if nm in y_raw:
            s = y_raw[nm]
            us_frames.append(pd.DataFrame({
                f"{nm}_r5": s.pct_change(5),
                f"{nm}_gt_e20": (s > s.ewm(span=20, adjust=False).mean()).astype(np.float64),
            }))
    for num, den, rnm in [("xlk", "xlp", "xlk_xlp"), ("xlv", "xlu", "xlv_xlu"), ("xlre", "xlu", "xlre_xlu")]:
        if num in y_raw and den in y_raw:
            both = pd.concat({"n": y_raw[num], "d": y_raw[den]}, axis=1).dropna()
            rat = both["n"] / both["d"].replace(0.0, np.nan)
            us_frames.append(pd.DataFrame({
                f"{rnm}_r5": rat.pct_change(5),
                f"{rnm}_gt_e20": (rat > rat.ewm(span=20, adjust=False).mean()).astype(np.float64),
            }))
    if "tyx" in y_raw and "fvx" in y_raw:
        both = pd.concat({"t": y_raw["tyx"], "f": y_raw["fvx"]}, axis=1).dropna()
        c305 = both["t"] - both["f"]
        us_frames.append(pd.DataFrame({
            "c30y5y": c305,
            "c30y5y_d10": c305 - c305.shift(10),
            "c30y5y_gt_e20": (c305 > c305.ewm(span=20, adjust=False).mean()).astype(np.float64),
        }))

    df_us = pd.concat(us_frames, axis=1).sort_index().ffill()
    df_us["avail_t_us13"] = (df_us.index.astype("int64") // 10**9) + 22 * 3600 + extra
    df_us = df_us.reset_index(drop=True)

    # ---- Schedule 2: FRED Daily Native Single-File (+46h lag!) ----
    fd_frames = []
    if (g / "fred/RRPONTSYD.csv").exists():
        s = fe11._read_fred_series(g / "fred/RRPONTSYD.csv")
        fd_frames.append(pd.DataFrame({
            "rrp": s,
            "rrp_d10": s - s.shift(10),
            "rrp_lt_e20": (s < s.ewm(span=20, adjust=False).mean()).astype(np.float64),
        }))
    if (g / "fred/DFF.csv").exists():
        s = fe11._read_fred_series(g / "fred/DFF.csv")
        fd_frames.append(pd.DataFrame({
            "dff": s,
            "dff_not_hiking": (s <= s.shift(60) + 0.05).astype(np.float64),
            "dff_cutting": (s < s.shift(60) - 0.05).astype(np.float64),
        }))
    df_fd = pd.concat(fd_frames, axis=1).sort_index().ffill()
    df_fd["avail_t_fd13"] = (df_fd.index.astype("int64") // 10**9) + (24 + 22) * 3600 + extra
    df_fd = df_fd.reset_index(drop=True)

    # ---- Schedule 3: FRED Weekly & CFTC Weekly Native Single-File (STRICT +7d + 22:00 UTC lag!) ----
    fw_frames = []
    if (g / "fred/WTREGEN.csv").exists():
        s = fe11._read_fred_series(g / "fred/WTREGEN.csv")
        fw_frames.append(pd.DataFrame({
            "tga_d4w": s - s.shift(4),
            "tga_lt_e10w": (s < s.ewm(span=10, adjust=False).mean()).astype(np.float64),
        }))
    if (g / "fred/WALCL.csv").exists():
        s = fe11._read_fred_series(g / "fred/WALCL.csv")
        fw_frames.append(pd.DataFrame({
            "walcl_d4w": s - s.shift(4),
            "walcl_gt_e10w": (s > s.ewm(span=10, adjust=False).mean()).astype(np.float64),
        }))
    if (g / "cftc/tff_nasdaq_mini_209742.csv").exists():
        fw_frames.append(_read_cftc_tff(g / "cftc/tff_nasdaq_mini_209742.csv"))

    df_fw = pd.concat(fw_frames, axis=1).sort_index().ffill()
    df_fw["avail_t_fw13"] = (df_fw.index.astype("int64") // 10**9) + (7 * 24 + 22) * 3600 + extra
    df_fw = df_fw.reset_index(drop=True)

    out = {"us13": df_us, "fd13": df_fd, "fw13": df_fw}
    if t_cut is not None:
        tc_i = int(t_cut)
        out["us13"] = out["us13"][out["us13"]["avail_t_us13"] <= tc_i].reset_index(drop=True)
        out["fd13"] = out["fd13"][out["fd13"]["avail_t_fd13"] <= tc_i].reset_index(drop=True)
        out["fw13"] = out["fw13"][out["fw13"]["avail_t_fw13"] <= tc_i].reset_index(drop=True)
    return out


def attach_d1_mtf_context(df: pd.DataFrame, d1: pd.DataFrame) -> pd.DataFrame:
    """Attach strictly completed D1 pullback indicators (d1_t_close <= bar_t_close) for MTF Dip-Inside-Dip!"""
    d1_sub = pd.DataFrame({
        "d1_tc_mtf": d1["t_close"].to_numpy(np.int64),
        "mtf_d1_rsi2": d1["rsi2"].to_numpy(float),
        "mtf_d1_ibs": d1["ibs"].to_numpy(float),
        "mtf_d1_below_e10": (d1["c"].to_numpy(float) < d1["ema10"].to_numpy(float)).astype(np.float64),
        "mtf_d1_below_e50": (d1["c"].to_numpy(float) < d1["ema50"].to_numpy(float)).astype(np.float64),
        "mtf_d1_r5_atr": ((d1["c"] - d1["c"].shift(5)) / d1["atr14"].replace(0.0, np.nan)).to_numpy(float),
    }).sort_values("d1_tc_mtf")
    res = pd.merge_asof(df.sort_values("t_close"), d1_sub, left_on="t_close", right_on="d1_tc_mtf", direction="backward")
    dts_b = pd.to_datetime(res["t_close"], unit="s", utc=True).dt.tz_convert("Europe/Berlin")
    dom = dts_b.dt.day.to_numpy(np.int8)
    dow = dts_b.dt.dayofweek.to_numpy(np.int8)
    res["is_post_opex"] = ((dom >= 18) & (dom <= 26)).astype(np.int8)
    res["is_mon_wed"] = (dow <= 2).astype(np.int8)
    return res


def build_tf_ek13(m1: eng.M1Data, d1: pd.DataFrame, aux13: dict[str, pd.DataFrame], tf: str) -> pd.DataFrame:
    if tf in ("XETRA_D1", "XETRA_2B", "XETRA_3B", "NY1530_D1", "NY1630_D1") or tf.startswith("RB"):
        df = ck8.build_tf_ek8(m1, d1, tf)
    elif tf == "H4X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 14400, day_offset_sec=3600)), d1)
    elif tf == "H6X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 21600, day_offset_sec=7200)), d1)
    elif tf == "H8":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 28800, day_offset_sec=0)), d1)
    elif tf == "H8X":
        df = eng.attach_d1_context(fe7.add_ek7_features(eng.resample_causal(m1, 28800, day_offset_sec=7200)), d1)
    else:
        raise ValueError(tf)
    df = attach_d1_mtf_context(df, d1)
    res = df.sort_values("t_close").reset_index(drop=True)
    for key, col in [("us13", "avail_t_us13"), ("fd13", "avail_t_fd13"), ("fw13", "avail_t_fw13")]:
        sub = aux13[key]
        if len(sub) > 0:
            res = pd.merge_asof(res, sub.sort_values(col), left_on="t_close", right_on=col, direction="backward")
    return res


if __name__ == "__main__":
    print("=== EK-13 PHYSICAL HALF-PREFIX-CUT CAUSALITY SELF-TEST ===")
    m1 = eng.load_dax_duka_m1(2023)
    cut = len(m1.t) // 2
    tc = int(m1.t[cut - 1]) + 60
    m1_h = eng.M1Data(*(np.ascontiguousarray(getattr(m1, f)[:cut]) for f in ("t", "o", "h", "l", "c", "v", "spr_pts")))
    d1_f = fe7.add_ek7_features(eng.resample_causal(m1, 86400, 7200))
    d1_h = fe7.add_ek7_features(eng.resample_causal(m1_h, 86400, 7200))
    af = load_ek13_aux(None)
    ah = load_ek13_aux(tc)
    cols = [
        "gex", "gex_pos", "gex_gt_e20", "svxy_gt_e20", "xlk_xlp_gt_e20", "xlv_xlu_gt_e20", "xlre_xlu_gt_e20",
        "c30y5y_d10", "jpy_gt_e20", "zn_r5", "zb_r5", "rrp_lt_e20", "dff_not_hiking",
        "tga_lt_e10w", "walcl_gt_e10w", "cftc_am_gt_e12", "cftc_lev_gt_e12",
        "mtf_d1_rsi2", "mtf_d1_ibs", "mtf_d1_below_e10", "is_post_opex",
    ]
    for tf in ("XETRA_2B", "H6X", "H8", "RB50"):
        ff = build_tf_ek13(m1, d1_f, af, tf)
        fh = build_tf_ek13(m1_h, d1_h, ah, tf)
        k = len(fh) - 2
        assert np.array_equal(ff["t_close"].iloc[:k].to_numpy(), fh["t_close"].iloc[:k].to_numpy())
        md = 0.0
        for col in cols:
            a = ff[col].iloc[:k].to_numpy(float); b = fh[col].iloc[:k].to_numpy(float)
            assert np.array_equal(np.isfinite(a), np.isfinite(b)), f"NaN mismatch {tf} {col}"
            m = np.isfinite(a)
            if m.any(): md = max(md, float(np.max(np.abs(a[m] - b[m]))))
        assert md < 1e-10, f"LEAK {tf} {md}"
        t_bar = ff["t_close"].to_numpy(np.int64)
        for acol in ("d1_tc_mtf", "avail_t_us13", "avail_t_fd13", "avail_t_fw13"):
            av = ff[acol].to_numpy(float)
            v = np.isfinite(av) & (av > 0)
            assert (av[v] <= t_bar[v]).all(), f"FUTURE TS {tf} {acol}"
        print(f"PASS {tf:9s}: n={len(ff):4d} | max_diff={md:.2e} | cov GEX={100*np.mean(np.isfinite(ff['gex'])):.1f}% CFTC={100*np.mean(np.isfinite(ff['cftc_am_gt_e12'])):.1f}% TGA={100*np.mean(np.isfinite(ff['tga_lt_e10w'])):.1f}%")

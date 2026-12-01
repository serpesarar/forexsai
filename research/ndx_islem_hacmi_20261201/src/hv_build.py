"""HV-01 özellik üretimi: işlem içi hacim toplamları/ortalamaları (PROTOCOL.md). Replay MT5 + NQ 5m + canlı NDX."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SH = ROOT / "research/sl_sert_hareket_20261201"
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SH / "src"))
import sh_core as C  # noqa: E402
from scripts.islem_otopsi import data as D  # noqa: E402

RES = HERE.parent / "results"; RES.mkdir(exist_ok=True)
KS = [5, 10, 15, 30]
MET = ["M1_ort", "M2_toplam", "M3_lehte_pay", "M4_clv_akis", "M5_emilim", "M6_egilim", "M7_sicrama",
       "M8_hacim_konum", "M9_kar_zarar_orani", "M10_obv", "M11_once30", "M12_ilk_dk", "M13_kuruma", "M14_vwap_fark"]


def seasonal(t: np.ndarray, vol: np.ndarray, slot_min: int) -> np.ndarray:
    """vol / aynı NY dilimindeki önceki 20 işlem gününün medyanı (nedensel)."""
    ts = pd.to_datetime(t, unit="s", utc=True).tz_convert("America/New_York")
    day = ts.normalize().tz_localize(None)
    slot = (ts.hour * 60 + ts.minute) // slot_min
    df = pd.DataFrame({"d": day, "s": slot, "v": vol})
    piv = df.pivot_table(index="d", columns="s", values="v", aggfunc="sum")
    base = piv.rolling(20, min_periods=3).median().shift(1)
    b = base.stack().rename("b").reset_index()
    m = df.merge(b, on=["d", "s"], how="left")["b"].to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        out = vol / np.where(m > 0, m, np.nan)
    return out


def feats(o, h, l, c, vs, a: int, b: int, e0: float, sgn: int, sl: float, atr1: float, pre: float) -> dict:
    """[a, b) aralığındaki barlar (b hariç)."""
    if b <= a:
        return {}
    O, H, L, Cc, V = o[a:b], h[a:b], l[a:b], c[a:b], vs[a:b]
    V = np.where(np.isfinite(V), V, np.nan)
    if np.all(np.isnan(V)):
        return {}
    Vn = np.nan_to_num(V, nan=np.nanmedian(V))
    n = b - a
    tot = Vn.sum() or 1e-9
    fav = (sgn * (Cc - O) > 0)
    rng = np.maximum(H - L, 1e-9)
    clv = sgn * ((Cc - L) - (H - Cc)) / rng
    s = sgn * (Cc - e0) / sl
    prev_c = np.r_[e0, Cc[:-1]]
    path = np.abs(Cc - prev_c).sum() / max(atr1, 1e-9)
    third = max(1, n // 3)
    win = s > 0
    vw = np.convolve(Vn, np.ones(5) / 5, mode="valid") if n >= 5 else np.array([Vn.mean()])
    typ = (H + L + Cc) / 3
    vwap = (typ * Vn).sum() / tot
    return {
        "M1_ort": Vn.mean(), "M2_toplam": tot, "M3_lehte_pay": Vn[fav].sum() / tot,
        "M4_clv_akis": (clv * Vn).sum() / tot, "M5_emilim": tot / max(path, 0.05),
        "M6_egilim": Vn[-third:].mean() / max(Vn[:third].mean(), 1e-9), "M7_sicrama": (Vn >= 3).sum() / n,
        "M8_hacim_konum": (s * Vn).sum() / tot,
        "M9_kar_zarar_orani": (Vn[win].mean() if win.any() else 0.0) / max(Vn[~win].mean() if (~win).any() else 1e-9, 1e-9),
        "M10_obv": (np.sign(sgn * (Cc - prev_c)) * Vn).sum() / tot, "M11_once30": pre,
        "M12_ilk_dk": Vn[0] / max(pre, 1e-9) if np.isfinite(pre) else np.nan, "M13_kuruma": vw.min(),
        "M14_vwap_fark": sgn * (vwap - Cc[-1]) / sl, "dur": n,
    }


def trade_rows(o, h, l, c, vs, tr: dict, exit_px, minutes_per_bar: int = 1) -> list[dict]:
    a, je = tr["i_first"], tr["j_res"]
    pre = float(np.nanmean(vs[max(0, a - 30 // minutes_per_bar):a])) if a > 0 else np.nan
    base = {k: tr[k] for k in ("pid", "grp", "day", "period", "year", "outcome", "R", "tp_r", "src")}
    out = []
    f = feats(o, h, l, c, vs, a, je, tr["e0"], tr["sgn"], tr["sl"], tr["atr1"], pre)
    if f:
        out.append({**base, "pencere": "TUM", "s": np.nan, "p0": np.nan, "r_cut": np.nan, **f})
    for k in KS:
        nb = k // minutes_per_bar
        if nb < 1:
            continue
        b = a + nb
        if b > je or b >= len(o):        # işlem k dk dolmadan bitti
            continue
        s = tr["sgn"] * (c[b - 1] - tr["e0"]) / tr["sl"]
        f = feats(o, h, l, c, vs, a, b, tr["e0"], tr["sgn"], tr["sl"], tr["atr1"], pre)
        if f:
            out.append({**base, "pencere": f"k{k}", "s": s, "p0": C.p_mart(s, tr["tp_r"]),
                        "r_cut": tr["sgn"] * (exit_px(b) - tr["e0"]) / tr["sl"], **f})
    return out


def replay() -> pd.DataFrame:
    m = pd.read_parquet(SH / "data/nas100_m1.parquet")
    t = m["t"].to_numpy(np.int64)
    o, h, l, c, v = (m[k].to_numpy(float) for k in ("open", "high", "low", "close", "vol"))
    vs = seasonal(t, v, 1)
    bars = C.Bars(o, h, l, c, v)
    d = pd.read_parquet(SH / "data/dc_m1_trades.parquet")
    d = d[d.why.isin(["TP", "SL"]) & d.fam.isin(["DC", "RE"])]
    out = []
    for r in d.itertuples():
        k = int(r.k_ent)
        tr = {"pid": f"{r.fam}{k}", "grp": f"REPLAY {r.fam}", "day": r.day, "period": r.split, "year": r.year,
              "outcome": r.why, "R": float(r.R), "tp_r": r.tp_pts / r.sl_pts, "src": "MT5", "i_first": k,
              "j_res": int(r.j_exit), "e0": float(r.entry_px), "sgn": 1, "sl": float(r.sl_pts), "atr1": C.atr_pre(bars, k)}
        out += trade_rows(o, h, l, c, vs, tr, lambda j: o[j])
    return pd.DataFrame(out)


def nq() -> pd.DataFrame:
    """Aynı replay işlemlerinin zaman pencerelerinde CME NQ 5m gerçek hacmi (2019-08→2024)."""
    q = pd.read_parquet(ROOT / "research/ndx_tf_yapilandirma_20261117/out/ek/NQ_kalibre.parquet").sort_values("t")
    t = q["t"].to_numpy(np.int64)
    o, h, l, c, v = (q[k].to_numpy(float) for k in ("open", "high", "low", "close", "vol"))
    vs = seasonal(t, v, 5)
    bars = C.Bars(o, h, l, c, v)
    m = pd.read_parquet(SH / "data/nas100_m1.parquet", columns=["t"])["t"].to_numpy(np.int64)
    d = pd.read_parquet(SH / "data/dc_m1_trades.parquet")
    d = d[d.why.isin(["TP", "SL"]) & d.fam.isin(["DC", "RE"])]
    out = []
    for r in d.itertuples():
        t_ent, t_ex = int(m[int(r.k_ent)]), int(m[int(r.j_exit)])
        a = int(np.searchsorted(t, (t_ent // 300) * 300 + (300 if t_ent % 300 else 0)))  # ilk tam 5m bar
        je = int(np.searchsorted(t, t_ex - 300, side="right"))                            # çıkıştan önce biten bar sayısı
        if a >= len(t) or a < 40 or abs(t[a] - t_ent) > 600 or je <= a:
            continue
        e0 = o[a]; scale = e0 / float(r.entry_px)
        tr = {"pid": f"{r.fam}{int(r.k_ent)}", "grp": f"NQ {r.fam}", "day": r.day, "period": r.split, "year": r.year,
              "outcome": r.why, "R": float(r.R), "tp_r": r.tp_pts / r.sl_pts, "src": "NQ", "i_first": a, "j_res": je,
              "e0": e0, "sgn": 1, "sl": float(r.sl_pts) * scale, "atr1": C.atr_pre(bars, a) / 5 ** 0.5}
        out += trade_rows(o, h, l, c, vs, tr, lambda j: o[j], minutes_per_bar=5)
    return pd.DataFrame(out)


def live() -> pd.DataFrame:
    lr = pd.read_pickle(SH / "results/live_rows.pkl")
    lr = lr[lr.get("skip").isna() & lr.match.fillna(False) & (lr.symbol == "NDX.INDX")]
    lt = pd.read_csv(ROOT / "output/islem_otopsi/2026-12-01_2215_all/islemler.csv").set_index("pid")
    raw = D.load_bars_raw("NDX.INDX", pd.Timestamp("2026-05-01", tz="UTC"), pd.Timestamp("2026-12-02", tz="UTC"))
    bb = D.normalize_snapshot_clock(raw)
    t = (bb.index.asi8 // 10**9).astype(np.int64)
    o, h, l, c, v = (bb[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    vs = seasonal(t, v, 1)
    bars = C.Bars(o, h, l, c, v)
    out = []
    for r in lr.itertuples():
        x = lt.loc[r.pid]
        sgn = 1 if x.direction == "BUY" else -1
        e0 = float(x.open_price); sl = abs(e0 - x.sl0); tp = abs(x.tp0 - e0); spr = 1.5
        i0 = int(bb.index.searchsorted(pd.Timestamp(x.entry_utc).floor("min")))
        ie = int(bb.index.searchsorted(pd.Timestamp(x.exit_utc).floor("min")))
        e_eff = e0 - spr if sgn < 0 else e0
        S, T = e_eff - sgn * sl, e_eff + sgn * tp
        j_res = None
        for j in range(i0 + 1, min(ie + 3, len(t))):
            if (sgn > 0 and (l[j] <= S or h[j] >= T)) or (sgn < 0 and (h[j] >= S or l[j] <= T)):
                j_res = j; break
        if j_res is None:
            continue
        per = "A" if pd.Timestamp(x.entry_utc) < pd.Timestamp("2026-09-15", tz="UTC") else "B"
        tr = {"pid": r.pid, "grp": r.grp, "day": r.day, "period": per, "year": 2026, "outcome": r.outcome, "R": r.R,
              "tp_r": tp / sl, "src": "CANLI", "i_first": i0 + 1, "j_res": j_res, "e0": e0, "sgn": sgn, "sl": sl,
              "atr1": C.atr_pre(bars, i0)}
        out += trade_rows(o, h, l, c, vs, tr, lambda j, s=sgn: o[j] + (spr if s < 0 else 0.0))
    return pd.DataFrame(out)


if __name__ == "__main__":
    for name, fn in (("replay", replay), ("nq", nq), ("canli", live)):
        df = fn(); df.to_pickle(RES / f"hv_{name}.pkl")
        print(name, df.shape, df.pencere.value_counts().to_dict(), flush=True)

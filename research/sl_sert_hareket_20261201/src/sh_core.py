"""SH-01 çekirdek: işlem yolunu 1m barlarla yürüt, sert-hareket olaylarını ve kesme/tutma farkını ölç (PROTOCOL.md)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

CELLS = [("K2", "K", 2.0, 0), ("K3", "K", 3.0, 0), ("K4", "K", 4.0, 0),
         ("H.3/1", "H", 0.3, 1), ("H.3/3", "H", 0.3, 3), ("H.5/3", "H", 0.5, 3), ("H.5/5", "H", 0.5, 5),
         ("KV3", "KV", 3.0, 0)]
LEVELS = np.round(np.arange(-0.1, -0.95, -0.1), 2)


@dataclass
class Bars:
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray


def atr_pre(b: Bars, i0: int, n: int = 14) -> float:
    a = max(1, i0 - n)
    prev_c = b.c[a - 1:i0 - 1]
    hh, ll = b.h[a:i0], b.l[a:i0]
    if len(hh) == 0 or len(prev_c) != len(hh):
        return float(np.mean(b.h[a:i0] - b.l[a:i0])) if i0 > a else np.nan
    tr = np.maximum(hh - ll, np.maximum(abs(hh - prev_c), abs(ll - prev_c)))
    return float(np.mean(tr))


def walk(b: Bars, i_start: int, i_end: int, e0: float, sgn: int, sl: float, tp: float,
         atr1: float, vmed: float, exit_side_open=None) -> dict:
    """i_start..i_end (dahil) barlarını yürüt. Dönen: yeniden çözülmüş sonuç + hücre olayları + derinlik geçişleri.

    exit_side_open(j) → j barının açılışında çıkış fiyatı (varsayılan o[j])."""
    o, h, l, c, v = b.o, b.h, b.l, b.c, b.v
    S = e0 - sgn * sl
    T = e0 + sgn * tp
    res = {"res": None, "j_res": None, "events": {}, "cross": {}}
    s_hist = [0.0]                       # s_{-1}=0 (giriş fiyatı)
    for j in range(i_start, i_end + 1):
        if sgn > 0:
            hit_sl, hit_tp = l[j] <= S, h[j] >= T
        else:
            hit_sl, hit_tp = h[j] >= S, l[j] <= T
        if hit_sl or hit_tp:
            res["res"] = "SL" if hit_sl else "TP"
            res["j_res"] = j
            break
        s = sgn * (c[j] - e0) / sl
        s_hist.append(s)
        for L in LEVELS:
            if L not in res["cross"] and s <= L:
                res["cross"][L] = j
        if j + 1 > len(o) - 1:
            continue
        adv_body = sgn * (o[j] - c[j])
        for name, kind, x, w in CELLS:
            if name in res["events"]:
                continue
            hit = False
            if kind in ("K", "KV") and atr1 > 0 and adv_body >= x * atr1:
                hit = kind == "K" or (vmed > 0 and v[j] >= 2 * vmed)
            elif kind == "H" and len(s_hist) > w:
                hit = (s_hist[-1 - w] - s) >= x
            if hit:
                px = exit_side_open(j + 1) if exit_side_open else o[j + 1]
                res["events"][name] = {"j": j, "s": s, "r_cut": sgn * (px - e0) / sl}
    return res


def p_mart(s: float, tp_r: float) -> float:
    return float(np.clip((tp_r - s) / (tp_r + 1.0), 0.0, 1.0))


def boot_p(delta: np.ndarray, day: np.ndarray, n: int = 2000, seed: int = 7) -> tuple[float, float, float]:
    """Gün kümeli bootstrap: (ortalama, P(ort>0), %5 alt sınır)."""
    if len(delta) == 0:
        return np.nan, np.nan, np.nan
    df = pd.DataFrame({"d": delta, "g": day})
    g = df.groupby("g")["d"].agg(["sum", "count"])
    sums, cnts = g["sum"].to_numpy(), g["count"].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(n, len(g)))
    means = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(delta.mean()), float((means > 0).mean()), float(np.quantile(means, 0.05))


def event_table(rows: pd.DataFrame, cell: str) -> pd.DataFrame:
    """rows: işlem başına walk() sonucu + meta. Olayı olan işlemler için satır üret."""
    out = []
    for r in rows.itertuples():
        ev = r.events.get(cell)
        if ev is None:
            continue
        out.append({"pid": r.pid, "day": r.day, "period": r.period, "outcome": r.outcome, "R": r.R,
                    "tp_r": r.tp_r, "s": ev["s"], "r_cut": ev["r_cut"], "delta": ev["r_cut"] - r.R,
                    "p0": p_mart(ev["s"], r.tp_r), "sl": int(r.outcome == "SL")})
    return pd.DataFrame(out)


def depth_placebo(rows: pd.DataFrame, ev: pd.DataFrame, cell: str) -> tuple[float, int]:
    """Olay görmeyen işlemlerin aynı derinlik seviyesini ilk geçişindeki SL payı ile olaylı SL payı farkı (ağırlıklı)."""
    non = rows[[cell not in e for e in rows.events]]
    diffs, w = [], []
    for L in LEVELS:
        lo = L - 0.1
        evL = ev[(ev.s <= L) & (ev.s > lo)]
        if len(evL) < 3:
            continue
        crossed = non[[L in cr for cr in non.cross]]
        if len(crossed) < 10:
            continue
        diffs.append(evL.sl.mean() - (crossed.outcome == "SL").mean())
        w.append(len(evL))
    if not w:
        return np.nan, 0
    return float(np.average(diffs, weights=w)), int(sum(w))


def summarize(rows: pd.DataFrame, label: str, periods=None) -> list[dict]:
    out = []
    base_sl = (rows.outcome == "SL").mean()
    for name, *_ in CELLS:
        ev = event_table(rows, name)
        if ev.empty:
            out.append({"grup": label, "hucre": name, "n_islem": len(rows), "n_olay": 0})
            continue
        m, p, lo = boot_p(ev.delta.to_numpy(), ev.day.to_numpy())
        plc, nplc = depth_placebo(rows, ev, name)
        d = {"grup": label, "hucre": name, "n_islem": len(rows), "taban_SL": round(base_sl, 3),
             "n_olay": len(ev), "olay_pay": round(len(ev) / len(rows), 3),
             "olay_SL": round(ev.sl.mean(), 3), "olay_TP_n": int((ev.outcome == "TP").sum()),
             "s_ort": round(ev.s.mean(), 2), "P0_ort": round(ev.p0.mean(), 3),
             "fazla_SL": round(ev.sl.mean() - ev.p0.mean(), 3),
             "derinlik_plasebo_fark": None if np.isnan(plc) else round(plc, 3), "n_plasebo_eslesen": nplc,
             "kes_dR_ort": round(m, 3), "P_dR>0": round(p, 3), "dR_%5": round(lo, 3),
             "kurtarilan_SL_R": round(ev.loc[ev.sl == 1, "delta"].sum(), 2),
             "kaybedilen_TP_R": round(ev.loc[ev.sl == 0, "delta"].sum(), 2)}
        if periods:
            for pn in periods:
                e2 = ev[ev.period == pn]
                d[f"dR_{pn}"] = round(e2.delta.mean(), 3) if len(e2) else None
                d[f"n_{pn}"] = len(e2)
        out.append(d)
    return out

"""gx01.py — GX-01 gamma rejimi × QQQ strike duvarı vekili (PROTOCOL.md §2).

python research/gex_drift_20261128/src/gx01.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "research/fitil_gece_20261118/src"))
import gece as G  # noqa: E402

HERE = Path(__file__).resolve().parents[1]
NY = "America/New_York"
EV_START, EV_END, SESSION_END = 9 * 60 + 45, 15 * 60 + 30, 16 * 60
HORIZON = 120
GRIDS = {  # ad: (adım $, gerçek ofsetler, hayalet ofsetler)
    "g10": (10.0, (0.0,), (3.0, 7.0)),
    "g5": (5.0, (0.0,), (1.5, 3.5)),
}
M_LIST = (0.0025, 0.0015, 0.0040)
BOOT_N = 4000


def qqq_close() -> pd.Series:
    d = pd.read_parquet(ROOT / "research/nq_yapi2_20261118/data/QQQ.parquet")
    d.index = pd.to_datetime(d.index).tz_localize(None).normalize()
    return d.Close.astype(float).dropna()


def gex_prev() -> pd.Series:
    d = pd.read_csv(ROOT / "research/yon_lab_20261114/data/DIX.csv", parse_dates=["date"]).set_index("date")
    g = d.gex.astype(float)
    lo = g.rolling(252, min_periods=120).quantile(1 / 3)
    hi = g.rolling(252, min_periods=120).quantile(2 / 3)
    return pd.DataFrame({"gex": g, "lo": lo, "hi": hi})


def race(o, h, l, c, sp, j, L, side, m, jend):
    """Seviyeden ±m yarışı (tuttu=1) + işlem R'si; j = dokunuş barı, giriş j+1 açılışı."""
    if j + 1 > jend:
        return None
    up, dn = L * (1 + m), L * (1 - m)
    hold = None
    for i in range(j + 1, jend + 1):
        hu, hd = h[i] >= up, l[i] <= dn
        if hu and hd:
            hold = 0
            break
        if hu or hd:
            hold = int(hu) if side > 0 else int(hd)
            break
    if hold is None:
        hold = int((c[jend] > L) if side > 0 else (c[jend] < L))
    # işlem: destekte AL, dirençte SAT
    e = o[j + 1] + sp[j + 1] if side > 0 else o[j + 1]
    tp, sl = (e * (1 + m), e * (1 - m)) if side > 0 else (e * (1 - m), e * (1 + m))
    px = None
    for i in range(j + 1, jend + 1):
        if side > 0:
            if l[i] <= sl:
                px = min(sl, o[i]) if i > j + 1 else sl
                break
            if h[i] >= tp:
                px = tp
                break
        else:
            if h[i] + sp[i] >= sl:
                px = sl
                break
            if l[i] + sp[i] <= tp:
                px = tp
                break
    if px is None:
        px = c[jend] if side > 0 else c[jend] + sp[jend]
    r = side * (px - e) / (e * m)
    return hold, r


def events(b: pd.DataFrame) -> pd.DataFrame:
    x = G._local(b, NY)
    x = x[(x.mn >= 9 * 60 + 30) & (x.mn <= SESSION_END)]
    q = qqq_close()
    gx = gex_prev()
    rows = []
    prev_k = None
    for d, g in x.groupby("day"):
        ts = pd.Timestamp(d)
        mn = g.mn.values
        o, h, l, c, sp = g.o.values, g.h.values, g.l.values, g.c.values, g.sp.values
        i1 = np.flatnonzero(mn == SESSION_END)
        k_today = q.get(ts, np.nan) / o[i1[0]] if i1.size and ts in q.index else None
        gprev = gx[gx.index < ts].tail(1)
        if prev_k is not None and d.weekday() < 5 and G.nyse_ok(d) and len(gprev) and np.isfinite(gprev.lo.iloc[0]):
            gv, glo, ghi = float(gprev.gex.iloc[0]), float(gprev.lo.iloc[0]), float(gprev.hi.iloc[0])
            terc = "low" if gv <= glo else ("high" if gv >= ghi else "mid")
            last = len(mn) - 1
            seen = set()
            for j in range(1, len(mn)):
                if not (EV_START <= mn[j] <= EV_END):
                    continue
                pq, lq, hq = c[j - 1] * prev_k, l[j] * prev_k, h[j] * prev_k
                jend = min(last, j + HORIZON)
                for gname, (step, real, ghost) in GRIDS.items():
                    for kind, offs in (("gercek", real), ("hayalet", ghost)):
                        for off in offs:
                            # destek: önceki kapanış üstte, low seviyeye değdi
                            n_lo, n_hi = np.ceil((lq - off) / step), np.floor((pq - off) / step)
                            for n in np.arange(n_lo, n_hi + 1):
                                K = n * step + off
                                if not (lq <= K < pq):
                                    continue
                                key = (gname, kind, off, K, 1)
                                if key in seen:
                                    continue
                                seen.add(key)
                                for m in M_LIST:
                                    res = race(o, h, l, c, sp, j, K / prev_k, 1, m, jend)
                                    if res:
                                        rows.append((d, gname, kind, off, K, 1, m, gv, terc, *res))
                            # direnç: önceki kapanış altta, high seviyeye değdi
                            n_lo, n_hi = np.ceil((pq - off) / step), np.floor((hq - off) / step)
                            for n in np.arange(n_lo, n_hi + 1):
                                K = n * step + off
                                if not (pq < K <= hq):
                                    continue
                                key = (gname, kind, off, K, -1)
                                if key in seen:
                                    continue
                                seen.add(key)
                                for m in M_LIST:
                                    res = race(o, h, l, c, sp, j, K / prev_k, -1, m, jend)
                                    if res:
                                        rows.append((d, gname, kind, off, K, -1, m, gv, terc, *res))
        prev_k = k_today if k_today and np.isfinite(k_today) else None
    return pd.DataFrame(rows, columns=["d", "grid", "kind", "off", "K", "side", "m", "gex", "terc", "hold", "r"])


def _boot_days(df: pd.DataFrame, stat, n: int = BOOT_N, seed: int = 7) -> np.ndarray:
    days = df.d.unique()
    idx = {d: g.index.values for d, g in df.groupby("d")}
    rng = np.random.default_rng(seed)
    out = np.empty(n)
    for b in range(n):
        pick = rng.choice(days, len(days))
        out[b] = stat(df.loc[np.concatenate([idx[d] for d in pick])])
    return out


def edge(df: pd.DataFrame) -> float:
    g, p = df[df.kind == "gercek"], df[df.kind == "hayalet"]
    if len(g) == 0 or len(p) == 0:
        return np.nan
    return g.hold.mean() - p.hold.mean()


def summarize(ev: pd.DataFrame) -> dict:
    out = {}
    for gname in GRIDS:
        for m in M_LIST:
            z = ev[(ev.grid == gname) & (ev.m == m)].reset_index(drop=True)
            key = f"{gname}_m{m}"
            rec = {}
            for regname, mask_pos in (("isaret", z.gex > 0), ("ucte_bir", z.terc == "high")):
                mask_neg = (z.gex <= 0) if regname == "isaret" else (z.terc == "low")
                zp, zn = z[mask_pos].reset_index(drop=True), z[mask_neg].reset_index(drop=True)
                ep, en = edge(zp), edge(zn)
                bp = _boot_days(zp, edge, 1500)
                bn = _boot_days(zn, edge, 1500)
                rec[regname] = {
                    "G+": {"n_gercek": int((zp.kind == "gercek").sum()), "gun": int(zp.d.nunique()),
                           "tutma_gercek": round(float(zp[zp.kind == "gercek"].hold.mean()), 4),
                           "tutma_hayalet": round(float(zp[zp.kind == "hayalet"].hold.mean()), 4),
                           "fark": round(float(ep), 4), "P_fark>0": round(float((bp > 0).mean()), 4)},
                    "G-": {"n_gercek": int((zn.kind == "gercek").sum()), "gun": int(zn.d.nunique()),
                           "tutma_gercek": round(float(zn[zn.kind == "gercek"].hold.mean()), 4),
                           "tutma_hayalet": round(float(zn[zn.kind == "hayalet"].hold.mean()), 4),
                           "fark": round(float(en), 4), "P_fark<0": round(float((bn < 0).mean()), 4)},
                    "H3_etkilesim": round(float(ep - en), 4),
                    "H3_P": round(float(((bp[: len(bn)] - bn) > 0).mean()), 4),
                }
            # işlem kuralı: G+ (işaret) içinde destekte AL + dirençte SAT
            t = z[(z.gex > 0)]
            tg, th = t[t.kind == "gercek"].reset_index(drop=True), t[t.kind == "hayalet"].reset_index(drop=True)
            if len(tg) >= 20:
                bt = _boot_days(tg, lambda s: s.r.mean(), 2000)
                days = np.sort(tg.d.unique())
                half = days[len(days) // 2]
                rec["islem_Gplus"] = {
                    "n": int(len(tg)), "ortR": round(float(tg.r.mean()), 4), "P_EV>0": round(float((bt > 0).mean()), 4),
                    "yari1": round(float(tg[tg.d < half].r.mean()), 4), "yari2": round(float(tg[tg.d >= half].r.mean()), 4),
                    "hayalet_ortR": round(float(th.r.mean()), 4),
                    "destek_AL": round(float(tg[tg.side == 1].r.mean()), 4),
                    "direnc_SAT": round(float(tg[tg.side == -1].r.mean()), 4),
                }
            tn = z[(z.gex <= 0) & (z.kind == "gercek")]
            rec["islem_Gminus_ayni_kural"] = {"n": int(len(tn)), "ortR": round(float(tn.r.mean()), 4) if len(tn) else None}
            out[key] = rec
    return out


def main() -> None:
    ev = events(G.ndx_bars())
    (HERE / "results").mkdir(exist_ok=True)
    ev.to_parquet(HERE / "results/gx01_events.parquet")
    print("olay:", len(ev), "gün:", ev.d.nunique(), "G- gün:", ev[ev.gex <= 0].d.nunique())
    res = summarize(ev)
    (HERE / "results/gx01.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

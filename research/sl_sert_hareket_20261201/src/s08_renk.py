"""SH EK-4: yeşil/kırmızı 1m mum sayıları — TP vs SL, strateji bazında + mekanik taban + ilk k mum (PROTOCOL.md EK-4)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT))
import sh_core as C  # noqa: E402
from s01_run import ORDER  # noqa: E402
from scripts.islem_otopsi import data as D  # noqa: E402

RES = HERE.parent / "results"
SPR = {"NDX.INDX": 1.5, "GDAXI.INDX": 1.5, "USOIL.FOREX": 0.03, "XAUUSD": 0.3}
KS = [3, 5, 10, 15]
RNG = np.random.default_rng(12)


def longest(mask: np.ndarray) -> int:
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def counts(o, c, sgn) -> dict:
    col = np.sign(c - o) * sgn
    n = len(col)
    sw = np.count_nonzero(np.diff(col[col != 0]) != 0) if n > 1 else 0
    return {"n_mum": n, "lehte": int((col > 0).sum()), "aleyhte": int((col < 0).sum()), "doji": int((col == 0).sum()),
            "lehte_pay": (col > 0).sum() / max(1, (col != 0).sum()), "max_aleyhte_seri": longest(col < 0),
            "max_lehte_seri": longest(col > 0), "degisim_dk": sw / max(1, n)}


def mech_baseline(c_all: np.ndarray, e0: float, sgn: int, sl: float, tp: float) -> dict | None:
    """Gerçek kapanıştan kapanışa adımlar karıştırılıp aynı braketle yeniden yürütülür (sıra bilgisi yok)."""
    inc = np.diff(np.r_[e0, c_all]) * sgn / sl
    if len(inc) < 5:
        return None
    p = np.cumsum(RNG.permutation(inc))
    hit = np.flatnonzero((p <= -1) | (p >= tp / sl))
    if not len(hit):
        return None
    j = hit[0]; col = np.sign(RNG.permutation(inc)[: j + 1]) if False else np.sign(np.diff(np.r_[0.0, p[: j + 1]]))
    return {"outcome": "SL" if p[j] <= -1 else "TP", "lehte_pay": (col > 0).sum() / max(1, (col != 0).sum()),
            "max_aleyhte_seri": longest(col < 0), "n_mum": j + 1}


def per_trade(o, h, l, c, i_first, j_res, e0, sgn, sl, tp, R, meta, exit_px) -> dict:
    d = {**meta, "R": R, "tp_r": tp / sl, **counts(o[i_first:j_res], c[i_first:j_res], sgn)}
    d["net_dk_atr"] = sgn * (c[j_res - 1] - e0) / max(1, j_res - i_first) if j_res > i_first else np.nan
    mb = mech_baseline(c[i_first:min(len(c), i_first + 480)], e0, sgn, sl, tp)
    if mb:
        d.update({f"mek_{k}": v for k, v in mb.items()})
    for k in KS:
        b = i_first + k
        if b <= j_res and b < len(o):
            ck = counts(o[i_first:b], c[i_first:b], sgn)
            s = sgn * (c[b - 1] - e0) / sl
            d.update({f"k{k}_lehte": ck["lehte"], f"k{k}_seri": ck["max_aleyhte_seri"], f"k{k}_degisim": ck["degisim_dk"],
                      f"k{k}_s": s, f"k{k}_p0": C.p_mart(s, tp / sl), f"k{k}_cut": sgn * (exit_px(b) - e0) / sl})
    return d


def replay() -> pd.DataFrame:
    m = pd.read_parquet(HERE.parent / "data/nas100_m1.parquet")
    o, h, l, c = (m[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    d = pd.read_parquet(HERE.parent / "data/dc_m1_trades.parquet"); d = d[d.why.isin(["TP", "SL"])]
    return pd.DataFrame([per_trade(o, h, l, c, int(r.k_ent), int(r.j_exit), float(r.entry_px), 1, float(r.sl_pts), float(r.tp_pts),
                                   float(r.R), {"grp": f"REPLAY {r.fam}", "day": r.day, "period": r.split, "outcome": r.why},
                                   lambda j: o[j]) for r in d.itertuples()])


def live() -> pd.DataFrame:
    lr = pd.read_pickle(RES / "live_rows.pkl")
    lr = lr[lr.get("skip").isna() & lr.match.fillna(False) & ~lr.in_entry_bar.fillna(False)]
    lt = pd.read_csv(ROOT / "output/islem_otopsi/2026-12-01_2215_all/islemler.csv").set_index("pid")
    out = []
    for sym, g in lr.groupby("symbol"):
        bb = D.normalize_snapshot_clock(D.load_bars_raw(sym, pd.Timestamp("2026-05-01", tz="UTC"), pd.Timestamp("2026-12-02", tz="UTC")))
        o, h, l, c = (bb[k].to_numpy(float) for k in ("open", "high", "low", "close")); spr = SPR[sym]
        for r in g.itertuples():
            x = lt.loc[r.pid]; sgn = 1 if x.direction == "BUY" else -1
            e0 = float(x.open_price); sl = abs(e0 - x.sl0); tp = abs(x.tp0 - e0)
            i0 = int(bb.index.searchsorted(pd.Timestamp(x.entry_utc).floor("min")))
            ie = int(bb.index.searchsorted(pd.Timestamp(x.exit_utc).floor("min")))
            e_eff = e0 - spr if sgn < 0 else e0; S, T = e_eff - sgn * sl, e_eff + sgn * tp
            j_res = next((j for j in range(i0 + 1, min(ie + 3, len(o)))
                          if (sgn > 0 and (l[j] <= S or h[j] >= T)) or (sgn < 0 and (h[j] >= S or l[j] <= T))), None)
            if j_res is None:
                continue
            per = "A" if pd.Timestamp(x.entry_utc) < pd.Timestamp("2026-09-15", tz="UTC") else "B"
            out.append(per_trade(o, h, l, c, i0 + 1, j_res, e0, sgn, sl, tp, float(r.R),
                                 {"grp": r.grp, "day": r.day, "period": per, "outcome": r.outcome, "usd": float(x.net)},
                                 lambda j, s=sgn: o[j] + (spr if s < 0 else 0.0)))
    return pd.DataFrame(out)


def auc(y, x):
    ok = np.isfinite(x)
    return roc_auc_score(y[ok], x[ok]) if len(np.unique(y[ok])) == 2 else np.nan


def table_a(df: pd.DataFrame, groups: list[tuple[str, pd.DataFrame]]) -> pd.DataFrame:
    out = []
    for g, x in groups:
        if len(x) < 10:
            continue
        y = (x.outcome == "SL").to_numpy(int)
        for oc in ("TP", "SL"):
            s = x[x.outcome == oc]
            out.append({"strateji": g, "sonuc": oc, "n": len(s), "ort_mum": round(s.n_mum.mean(), 1),
                        "ort_lehte": round(s.lehte.mean(), 1), "ort_aleyhte": round(s.aleyhte.mean(), 1), "ort_doji": round(s.doji.mean(), 1),
                        "lehte_pay_med": round(s.lehte_pay.median(), 3), "max_aleyhte_seri_med": float(s.max_aleyhte_seri.median()),
                        "max_lehte_seri_med": float(s.max_lehte_seri.median()), "degisim_dk_med": round(s.degisim_dk.median(), 3)})
        mk = x.dropna(subset=["mek_outcome"])
        ym = (mk.mek_outcome == "SL").to_numpy(int)
        out.append({"strateji": g, "sonuc": "AUC (SL=1)", "n": len(x),
                    "lehte_pay_med": round(auc(y, -x.lehte_pay.to_numpy(float)), 3),
                    "max_aleyhte_seri_med": round(auc(y, x.max_aleyhte_seri.to_numpy(float)), 3),
                    "degisim_dk_med": round(auc(y, x.degisim_dk.to_numpy(float)), 3),
                    "mek_AUC_lehte_pay": round(auc(ym, -mk.mek_lehte_pay.to_numpy(float)), 3),
                    "mek_AUC_seri": round(auc(ym, mk.mek_max_aleyhte_seri.to_numpy(float)), 3)})
    return pd.DataFrame(out)


def table_b(df: pd.DataFrame, label: str, periods: list[str], cut_from: str | None) -> list[dict]:
    out = []
    for k in KS:
        x = df.dropna(subset=[f"k{k}_s"])
        e = (x.outcome == "SL").to_numpy(int) - x[f"k{k}_p0"].to_numpy()
        dr = (x[f"k{k}_cut"] - x.R).to_numpy()
        for f in ("lehte", "seri", "degisim"):
            v = x[f"k{k}_{f}"].to_numpy(float)
            ref = v[(x.period == cut_from).to_numpy()] if cut_from else v
            q1, q2 = np.quantile(ref, [1 / 3, 2 / 3])
            hi, lo = (v > q2) if q2 > q1 else (v >= q2), v <= q1
            diff = e[hi].mean() - e[lo].mean(); bad = hi if diff > 0 else lo
            d = {"kaynak": label, "k_mum": k, "olcu": f, "esikler": f"{q1:g}/{q2:g}", "n": len(x), "fazla_ust-alt": round(diff, 3),
                 "kes_dR_kotu": round(dr[bad].mean(), 3)}
            ok = True
            for p in periods:
                pm = (x.period == p).to_numpy()
                if (hi & pm).sum() < 10 or (lo & pm).sum() < 10:
                    d[f"f_{p}"] = None; ok = False; continue
                fp = e[hi & pm].mean() - e[lo & pm].mean()
                d[f"f_{p}"] = round(fp, 3); d[f"dR_{p}"] = round(dr[bad & pm].mean(), 3)
                ok &= bool(np.sign(fp) == np.sign(diff) and abs(fp) >= 0.03 and dr[bad & pm].mean() > 0)
            d["tutarli"] = ok
            out.append(d)
    return out


def main() -> None:
    R = replay(); L = live()
    R.to_pickle(RES / "s08_replay.pkl"); L.to_pickle(RES / "s08_live.pkl")
    groups = [(g, L[L.grp == g]) for g in ORDER] + [("HAVUZ kalan", L[~L.grp.isin(ORDER)]), ("CANLI tümü", L),
                                                   ("REPLAY DC", R[R.grp == "REPLAY DC"]), ("REPLAY RE", R[R.grp == "REPLAY RE"])]
    A = table_a(None, groups); A.to_csv(RES / "s08_renk_A.csv", index=False)
    B = pd.DataFrame(table_b(R, "REPLAY DC+RE", ["TRAIN", "VAL", "OOS"], "TRAIN") + table_b(L, "CANLI", ["A", "B"], None)
                     + sum((table_b(L[L.grp == g], g, ["A", "B"], None) for g in ORDER[:4] + ["XAUUSD DECIDER BUY"]), []))
    B.to_csv(RES / "s08_renk_B.csv", index=False)
    pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30)
    print(A.to_string(index=False)); print(B.to_string(index=False))


if __name__ == "__main__":
    main()

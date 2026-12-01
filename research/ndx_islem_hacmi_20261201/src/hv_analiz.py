"""HV-01 analiz: A geriye bakan ayrım (süre eşli AUC) + B ilk k dk (martingal tabanı, tertil, model, politika)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from hv_build import MET, KS

RES = Path(__file__).resolve().parents[1] / "results"
MEKANIK = {"M3_lehte_pay", "M4_clv_akis", "M8_hacim_konum", "M10_obv", "M14_vwap_fark", "M9_kar_zarar_orani"}


def auc(y, x):
    ok = np.isfinite(x)
    y, x = y[ok], x[ok]
    if len(np.unique(y)) < 2:
        return np.nan
    return roc_auc_score(y, x)


def a_table(df: pd.DataFrame, label: str) -> list[dict]:
    x = df[df.pencere == "TUM"].copy()
    y = (x.outcome == "SL").to_numpy(int)
    x["dq"] = pd.qcut(x.dur.rank(method="first"), 5, labels=False)
    out = []
    for m in MET:
        v = x[m].to_numpy(float)
        am = []
        for q, g in x.groupby("dq"):
            a = auc((g.outcome == "SL").to_numpy(int), g[m].to_numpy(float))
            if np.isfinite(a):
                am.append((a, len(g)))
        d = {"kaynak": label, "olcu": m, "tur": "mekanik" if m in MEKANIK else "bilgi", "n": len(x),
             "SL_medyan": round(float(np.nanmedian(v[y == 1])), 3), "TP_medyan": round(float(np.nanmedian(v[y == 0])), 3),
             "AUC": round(auc(y, v), 3),
             "AUC_sure_esli": round(float(np.average([a for a, _ in am], weights=[w for _, w in am])), 3) if am else None}
        for p, g in x.groupby("period"):
            d[f"AUCse_{p}"] = round(float(np.mean([auc((h.outcome == "SL").to_numpy(int), h[m].to_numpy(float))
                                                   for _, h in g.groupby("dq") if len(h) > 20])), 3)
        out.append(d)
    return out


def boot_diff_p(g: pd.DataFrame, hi: np.ndarray, lo: np.ndarray, sign: int, n: int = 1000) -> float:
    e = (g.outcome == "SL").to_numpy(int) - g.p0.to_numpy()
    df = pd.DataFrame({"d": g.day.to_numpy(), "eh": np.where(hi, e, 0), "nh": hi.astype(int),
                       "el": np.where(lo, e, 0), "nl": lo.astype(int)}).groupby("d").sum()
    A = df.to_numpy(); rng = np.random.default_rng(9)
    S = A[rng.integers(0, len(A), size=(n, len(A)))].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        diff = S[:, 0] / S[:, 1] - S[:, 2] / S[:, 3]
    return float(np.mean(sign * diff <= 0))


def b_table(df: pd.DataFrame, label: str, periods: list[str], cut_period: str | None) -> list[dict]:
    out = []
    for k in KS:
        x = df[df.pencere == f"k{k}"]
        if len(x) < 60:
            continue
        e = (x.outcome == "SL").to_numpy(int) - x.p0.to_numpy()
        dr = (x.r_cut - x.R).to_numpy()
        for m in MET:
            v = x[m].to_numpy(float)
            ref = v[(x.period == cut_period).to_numpy()] if cut_period else v
            q1, q2 = np.nanquantile(ref, [1 / 3, 2 / 3])
            hi, lo = v >= q2, v <= q1
            diff = e[hi].mean() - e[lo].mean()
            sign = 1 if diff > 0 else -1
            bad = hi if sign > 0 else lo
            d = {"kaynak": label, "k": k, "olcu": m, "tur": "mekanik" if m in MEKANIK else "bilgi", "n": len(x),
                 "fazla_ust_eksi_alt": round(diff, 3), "kotu_uc": "ust" if sign > 0 else "alt",
                 "kes_dR_kotu_uc": round(float(dr[bad].mean()), 3)}
            for p in periods:
                pm = (x.period == p).to_numpy()
                d[f"fark_{p}"] = round(float(e[hi & pm].mean() - e[lo & pm].mean()), 3) if (hi & pm).sum() > 9 and (lo & pm).sum() > 9 else None
                d[f"dR_{p}"] = round(float(dr[bad & pm].mean()), 3) if (bad & pm).sum() > 9 else None
            if cut_period:
                bm = x.period.isin(["VAL", "OOS"]).to_numpy()
                d["p_kor"] = round(boot_diff_p(x[bm], hi[bm], lo[bm], sign), 4)
            out.append(d)
    return out


def model_table(df: pd.DataFrame) -> pd.DataFrame:
    out = []
    for k in KS:
        x = df[df.pencere == f"k{k}"]
        tr = (x.period == "TRAIN").to_numpy()
        X = x[MET + ["s"]].astype(float).replace([np.inf, -np.inf], np.nan)
        X = np.log1p(X.clip(lower=-0.99)) .where(~X.columns.isin(["s", "M8_hacim_konum", "M10_obv", "M4_clv_akis", "M14_vwap_fark"]), X) \
            if False else X
        X = X.fillna(X[tr].median())
        y = (x.outcome == "SL").to_numpy(int)
        full = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=3000)).fit(X[tr], y[tr])
        base = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000)).fit(X[["s"]][tr], y[tr])
        p = full.predict_proba(X)[:, 1]; pb = base.predict_proba(X[["s"]])[:, 1]
        dr = (x.r_cut - x.R).to_numpy()
        edge = p - pb
        grid = np.quantile(edge[tr], np.linspace(0.5, 0.98, 25))
        best = max(grid, key=lambda e_: dr[tr & (edge > e_)].sum())
        d = {"k": k, "esik": round(float(best), 4)}
        for per in ("TRAIN", "VAL", "OOS"):
            mm = (x.period == per).to_numpy()
            d[f"AUC_hacim+s_{per}"] = round(auc(y[mm], p[mm]), 3); d[f"AUC_s_{per}"] = round(auc(y[mm], pb[mm]), 3)
            sel = mm & (edge > best)
            d[f"kes_n_{per}"] = int(sel.sum()); d[f"kes_dR_{per}"] = round(float(dr[sel].sum()), 2)
        out.append(d)
    return pd.DataFrame(out)


def main() -> None:
    R = pd.read_pickle(RES / "hv_replay.pkl"); Q = pd.read_pickle(RES / "hv_nq.pkl"); L = pd.read_pickle(RES / "hv_canli.pkl")
    Q["period"] = np.where(Q.year <= 2022, "TRAIN", "VAL")          # NQ 2019-08→2024
    A = []
    A += a_table(R, "MT5 replay DC+RE"); A += a_table(R[R.year != 2024], "MT5 replay (2024 hariç)")
    A += a_table(Q, "CME NQ 5m (2019–24)"); A += a_table(L, "CANLI NDX tüm")
    for g in ["NDX VIXREG SELL", "NDX DECIDER SELL", "NDX DAYCOMBO BUY"]:
        A += a_table(L[L.grp == g], g)
    pd.DataFrame(A).to_csv(RES / "hv_A_geriye.csv", index=False)
    B = []
    B += b_table(R, "MT5 replay", ["TRAIN", "VAL", "OOS"], "TRAIN")
    B += b_table(Q, "CME NQ", ["TRAIN", "VAL"], None)
    B += b_table(L, "CANLI NDX", ["A", "B"], None)
    Bt = pd.DataFrame(B)
    mt = Bt[Bt.kaynak == "MT5 replay"].copy()
    pv = mt.p_kor.sort_values()
    mt.loc[pv.index, "p_holm"] = np.minimum(1, np.maximum.accumulate(pv.to_numpy() * (len(pv) - np.arange(len(pv)))))
    def yon(r, cols):
        return all(r[c] is not None and np.isfinite(r[c]) and np.sign(r[c]) == np.sign(r.fazla_ust_eksi_alt) and abs(r[c]) >= 0.03 for c in cols)
    mt["uc_donem"] = mt.apply(lambda r: yon(r, ["fark_TRAIN", "fark_VAL", "fark_OOS"]), axis=1)
    key = ["k", "olcu"]
    nqs = Bt[Bt.kaynak == "CME NQ"].set_index(key)["fazla_ust_eksi_alt"]
    lvs = Bt[Bt.kaynak == "CANLI NDX"].set_index(key)[["fark_A", "fark_B"]]
    mt["NQ_ayni_yon"] = [np.sign(nqs.get((r.k, r.olcu), np.nan)) == np.sign(r.fazla_ust_eksi_alt) for r in mt.itertuples()]
    mt["canli_iki_yari"] = [bool((r.k, r.olcu) in lvs.index and all(np.sign(lvs.loc[(r.k, r.olcu)]) == np.sign(r.fazla_ust_eksi_alt)))
                            for r in mt.itertuples()]
    mt["gecti"] = mt.uc_donem & mt.NQ_ayni_yon & mt.canli_iki_yari & (mt.p_holm < 0.05)
    pd.concat([mt, Bt[Bt.kaynak != "MT5 replay"]]).to_csv(RES / "hv_B_ilk_k.csv", index=False)
    M = model_table(R); M.to_csv(RES / "hv_model.csv", index=False)
    print("B geçen:", int(mt.gecti.sum()), "| üç dönem tutarlı:", int(mt.uc_donem.sum()), "/", len(mt),
          "| +NQ:", int((mt.uc_donem & mt.NQ_ayni_yon).sum()), "| +canlı:", int((mt.uc_donem & mt.NQ_ayni_yon & mt.canli_iki_yari).sum()),
          "| Holm<0,05:", int((mt.p_holm < 0.05).sum()))
    print(M.to_string(index=False))


if __name__ == "__main__":
    main()

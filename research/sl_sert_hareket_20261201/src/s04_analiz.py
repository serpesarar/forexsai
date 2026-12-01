"""SH EK-2 analiz: 180 ön kayıtlı mum/fitil işareti + kronolojik model (PROTOCOL.md EK-2)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sh_core as C  # noqa: E402
from s03_mtf_fitil import TFS, FEATS  # noqa: E402

RES = HERE.parent / "results"
CPS = ["C0", "C5", "C15", "D3", "D5"]
SIGNS = {"W1_savunma_fitili": ("sav", lambda x: x >= 0.5, -1), "W2_aleyhte_uc_kapanis": ("cpos", lambda x: x <= 0.15, 1),
         "W3_ret_fitili": ("ret", lambda x: x >= 0.5, 1), "W4_aleyhte_yutan": ("engulf", lambda x: x == 1, 1),
         "W5_3_aleyhte_mum": ("adv3", lambda x: x == 3, 1), "W6_genis_aleyhte": (None, None, 1)}


def flag(df: pd.DataFrame, w: str, m: int) -> np.ndarray:
    f, fn, _ = SIGNS[w]
    if w == "W6_genis_aleyhte":
        return ((df[f"rngatr_{m}"] >= 2) & (df[f"body_{m}"] < 0)).to_numpy()
    return fn(df[f"{f}_{m}"]).to_numpy()


def excess(df: pd.DataFrame, fl: np.ndarray) -> float:
    e = (df.outcome == "SL").to_numpy(int) - df.p0.to_numpy()
    if fl.sum() < 5 or (~fl).sum() < 5:
        return np.nan
    return float(e[fl].mean() - e[~fl].mean())


def boot_excess_p(df: pd.DataFrame, fl: np.ndarray, sign: int, n: int = 1000, seed: int = 3) -> float:
    """Gün kümeli bootstrap: P(sign·fazla ≤ 0) — tek yönlü."""
    e = (df.outcome == "SL").to_numpy(int) - df.p0.to_numpy()
    g = pd.DataFrame({"d": df.day.to_numpy(), "e": e, "f": fl})
    days = g.d.unique()
    by = {d: x for d, x in g.groupby("d")}
    rng = np.random.default_rng(seed)
    agg = g.groupby("d").apply(lambda x: pd.Series({"sf": x.e[x.f].sum(), "nf": x.f.sum(),
                                                    "sn": x.e[~x.f].sum(), "nn": (~x.f).sum()}), include_groups=False)
    A = agg.to_numpy()
    idx = rng.integers(0, len(A), size=(n, len(A)))
    S = A[idx].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        ex = S[:, 0] / S[:, 1] - S[:, 2] / S[:, 3]
    return float(np.mean(sign * ex <= 0))


def cells(df: pd.DataFrame, label: str, periods: list[str], blind: list[str] | None) -> pd.DataFrame:
    out = []
    for cp in CPS:
        x = df[df.cp == cp]
        if len(x) < 30:
            continue
        for w, (_, _, sign) in SIGNS.items():
            for m in TFS:
                fl = flag(x, w, m)
                d = {"grup": label, "nokta": cp, "isaret": w, "tf": m, "n": len(x), "n_bayrak": int(fl.sum()),
                     "SL_bayrak": round((x.outcome[fl] == "SL").mean(), 3) if fl.sum() else None,
                     "SL_diger": round((x.outcome[~fl] == "SL").mean(), 3) if (~fl).sum() else None,
                     "fazla_SL": round(excess(x, fl), 3)}
                dr = (-x.R if cp == "C0" else x.r_cut - x.R).to_numpy()
                d["kes_dR"] = round(float(dr[fl].mean()), 3) if fl.sum() else None
                for p in periods:
                    xm = (x.period == p).to_numpy()
                    d[f"fazla_{p}"] = round(excess(x[xm], fl[xm]), 3)
                    d[f"dR_{p}"] = round(float(dr[fl & xm].mean()), 3) if (fl & xm).sum() >= 5 else None
                if blind:
                    bm = x.period.isin(blind).to_numpy()
                    d["p_kor"] = round(boot_excess_p(x[bm], fl[bm], sign), 4) if fl[bm].sum() >= 10 else None
                d["beklenen_yon"] = sign
                out.append(d)
    return pd.DataFrame(out)


def passed(t: pd.DataFrame, periods: list[str]) -> pd.Series:
    ok = pd.Series(True, index=t.index)
    for p in periods:
        ok &= (np.sign(t[f"fazla_{p}"]) == np.sign(t["fazla_SL"])) & (t[f"fazla_{p}"].abs() >= 0.03)
        ok &= (t[f"dR_{p}"] > 0) | (t.beklenen_yon < 0)
    return ok


def models(df: pd.DataFrame) -> pd.DataFrame:
    cols = [f"{f}_{m}" for m in TFS for f in FEATS]
    out = []
    for cp in CPS:
        x = df[df.cp == cp].copy()
        X = x[cols + ["s"]].astype(float)
        X = X.fillna(X[x.period == "TRAIN"].median())
        y = (x.outcome == "SL").to_numpy(int)
        tr = (x.period == "TRAIN").to_numpy()
        lr = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000)).fit(X[tr], y[tr])
        gb = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.03, num_leaves=15, min_child_samples=40,
                                subsample=0.8, subsample_freq=1, colsample_bytree=0.7, verbose=-1).fit(X[tr], y[tr])
        for name, mdl in (("lojistik", lr), ("lgbm", gb)):
            p = mdl.predict_proba(X)[:, 1]
            dr = (-x.R if cp == "C0" else x.r_cut - x.R).to_numpy()
            edge = p - x.p0.to_numpy()
            # eşik TRAIN'de: kes(edge > e) toplam ΔR en büyük
            grid = np.quantile(edge[tr], np.linspace(0.5, 0.98, 25))
            best = max(grid, key=lambda e: dr[tr & (edge > e)].sum())
            d = {"nokta": cp, "model": name, "esik": round(float(best), 3)}
            for per in ("TRAIN", "VAL", "OOS"):
                mm = (x.period == per).to_numpy()
                d[f"AUC_{per}"] = round(roc_auc_score(y[mm], p[mm]), 3)
                d[f"AUC_s_{per}"] = round(roc_auc_score(y[mm], -x.s.to_numpy()[mm]), 3) if cp != "C0" else 0.5
                sel = mm & (edge > best)
                d[f"kes_n_{per}"] = int(sel.sum()); d[f"kes_dR_{per}"] = round(float(dr[sel].sum()), 2)
            out.append(d)
    return pd.DataFrame(out)


def main() -> None:
    R = pd.read_pickle(RES / "s03_replay.pkl")
    L = pd.read_pickle(RES / "s03_live.pkl")
    per = ["TRAIN", "VAL", "OOS"]
    tR = cells(R, "REPLAY DC+RE", per, ["VAL", "OOS"])
    m = tR.p_kor.notna()
    pv = tR.loc[m, "p_kor"].sort_values()
    holm = pd.Series(np.minimum(1, np.maximum.accumulate(pv.to_numpy() * (len(pv) - np.arange(len(pv))))), index=pv.index)
    tR["p_kor_holm"] = holm.round(4)
    tR["gecti"] = passed(tR, per)
    tR.to_csv(RES / "s04_replay_hucre.csv", index=False)
    tDC = cells(R[R.grp == "REPLAY DC"], "REPLAY DC", per, None); tDC["gecti"] = passed(tDC, per)
    tRE = cells(R[R.grp == "REPLAY RE"], "REPLAY RE", per, None); tRE["gecti"] = passed(tRE, per)
    pd.concat([tDC, tRE]).to_csv(RES / "s04_replay_dc_re.csv", index=False)
    lv = [cells(L, "CANLI havuz", ["A", "B"], None)]
    for g in ["NDX VIXREG SELL", "NDX DAYCOMBO BUY", "USOIL MOMSR BUY", "NDX REENTRY BUY", "XAUUSD DECIDER BUY"]:
        lv.append(cells(L[L.grp == g], g, ["A", "B"], None))
    tL = pd.concat(lv); tL["gecti"] = passed(tL, ["A", "B"])
    tL.to_csv(RES / "s04_canli_hucre.csv", index=False)
    M = models(R); M.to_csv(RES / "s04_model.csv", index=False)
    print("replay geçen:", int(tR.gecti.sum()), "/", len(tR), "| Holm<0,05:", int((tR.p_kor_holm < 0.05).sum()))
    print("DC geçen:", int(tDC.gecti.sum()), "RE geçen:", int(tRE.gecti.sum()), "| canlı geçen:", int(tL.gecti.sum()), "/", len(tL))
    print(M.to_string(index=False))


if __name__ == "__main__":
    main()

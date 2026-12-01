"""EK-2b: şans kontrolü + iki ailenin platosu."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import s04_analiz as A  # noqa
RES = HERE.parent / "results"
R = pd.read_pickle(RES / "s03_replay.pkl"); L = pd.read_pickle(RES / "s03_live.pkl")
per = ["TRAIN", "VAL", "OOS"]

def n_pass_random(df, rng):
    n = 0
    for cp in A.CPS:
        x = df[df.cp == cp]
        e = (x.outcome == "SL").to_numpy(int) - x.p0.to_numpy()
        dr = (-x.R if cp == "C0" else x.r_cut - x.R).to_numpy()
        P = x.period.to_numpy()
        for w, (_, _, sign) in A.SIGNS.items():
            for m in A.TFS:
                k = int(A.flag(x, w, m).sum())
                if k < 5 or k > len(x) - 5:
                    continue
                fl = np.zeros(len(x), bool); fl[rng.choice(len(x), k, replace=False)] = True
                tot = e[fl].mean() - e[~fl].mean(); ok = True
                for p in per:
                    mm = P == p
                    if (fl & mm).sum() < 5 or (~fl & mm).sum() < 5: ok = False; break
                    ex = e[fl & mm].mean() - e[~fl & mm].mean()
                    ok &= np.sign(ex) == np.sign(tot) and abs(ex) >= 0.03
                    if sign > 0 and tot > 0: ok &= dr[fl & mm].mean() > 0
                    if sign > 0 and tot < 0: ok = False
                n += ok
    return n

rng = np.random.default_rng(5)
null = np.array([n_pass_random(R, rng) for _ in range(200)])
print("şans: geçen hücre sayısı ort %.1f, %%95 %d, max %d (gerçek 11)" % (null.mean(), np.quantile(null, .95), null.max()))
pd.Series(null).to_csv(RES / "s05_sans_null.csv", index=False)

rows = []
def stat(x, fl, lab, cp, extra):
    e = (x.outcome == "SL").to_numpy(int) - x.p0.to_numpy()
    dr = (-x.R if cp == "C0" else x.r_cut - x.R).to_numpy()
    d = {"grup": lab, "nokta": cp, **extra, "n": int(fl.sum()), "fazla": round(e[fl].mean() - e[~fl].mean(), 3) if fl.sum() > 4 else None,
         "dR": round(dr[fl].mean(), 3) if fl.sum() > 4 else None, "toplamR": round(dr[fl].sum(), 1)}
    for p in sorted(x.period.unique()):
        mm = (x.period == p).to_numpy()
        d[f"dR_{p}"] = round(dr[fl & mm].mean(), 3) if (fl & mm).sum() > 4 else None
    rows.append(d)
groups = [("REPLAY DC", R[R.grp == "REPLAY DC"]), ("REPLAY RE", R[R.grp == "REPLAY RE"])] + \
         [(g, L[L.grp == g]) for g in ["NDX VIXREG SELL", "NDX DAYCOMBO BUY", "USOIL MOMSR BUY", "NDX REENTRY BUY", "XAUUSD DECIDER BUY"]] + [("CANLI havuz", L)]
for lab, df in groups:
    x = df[df.cp == "D3"]
    for m in (1, 3, 5, 15):
        for th in (0.4, 0.5, 0.6):
            stat(x, (x[f"ret_{m}"] >= th).to_numpy(), lab, "D3", {"aile": "ret_fitili", "tf": m, "esik": th})
    x = df[df.cp == "C0"]
    for th in (0.10, 0.15, 0.25):
        stat(x, (x["cpos_1"] <= th).to_numpy(), lab, "C0", {"aile": "aleyhte_uc_kapanis", "tf": 1, "esik": th})
    for k in (2, 3):
        stat(x, (x["adv3_1"] >= k).to_numpy(), lab, "C0", {"aile": "aleyhte_mum_sayisi", "tf": 1, "esik": k})
    for m in (3, 5):
        stat(x, (x[f"cpos_{m}"] <= 0.15).to_numpy(), lab, "C0", {"aile": "aleyhte_uc_kapanis", "tf": m, "esik": 0.15})
pd.DataFrame(rows).to_csv(RES / "s05_plato.csv", index=False)
print(pd.DataFrame(rows).to_string(index=False))

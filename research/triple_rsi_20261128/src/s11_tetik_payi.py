"""s10 eki: T3b tetik payı (işlem − aynı piyasa/dönem rejim-içi rastgele ort.) için ay-kümeli P + T3b'nin C3b ile örtüşmesi."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"; R = {}
def rand_mean(f, mask, holds, n, cost, a, b, reps=3000, seed=9):
    S = f.S.to_numpy(); ix = np.flatnonzero(mask & (f.index >= a) & (f.index < b)); H = int(holds.max()) + 1; ix = ix[ix < len(S) - H]
    rng = np.random.default_rng(seed)
    return float(np.mean([((S[(i := rng.choice(ix, n)) + (h := rng.choice(holds, n))] / S[i] - 1) * 1e4 - cost - FIN_BP * h).mean() for _ in range(reps)]))
SPL = {"KESIF": ("1993-01-29", "2010-01-01", "Y"), "TEST": ("2010-01-01", "2018-01-01", "Y"), "KOR": ("2018-05-25", "2026-12-01", "B")}
for sp, (a, b, src) in SPL.items():
    syms = ["SPY", "QQQ", "DIA", "IWM", "NDX"] if src == "Y" else ["NAS100", "US500", "US30", "US2000"]; X = []; ov = []
    for s in syms:
        f, cost = (yahoo_frame(s, a, b) if src == "Y" else mt5_frame(s)); g = ind(f); E = exits(f, g); ok = f.S.rolling(200).mean().notna().to_numpy()
        below = (~g.up.to_numpy()) & ok
        t, _ = sim(f, g.tri_core.to_numpy() & below, E["tri"], cost, a=a); t = t[t.sig < b]
        tc, _ = sim(f, g.c3b.to_numpy(), E["c3b"], cost, a=a)
        ov += [bool(((tc.sig <= d) & (tc.ext >= d)).any()) for d in t.sig]
        base = rand_mean(f, below, t.days.to_numpy(), len(t), cost, a, b); X.append(t.assign(ret=t.ret - base, sym=s))
    X = pd.concat(X, ignore_index=True)
    R[sp] = dict(n=len(X), tetik_payi=round(X.ret.mean(), 1), P=round(boot_mean(X), 3), artı_piyasa=int((X.groupby("sym").ret.mean() > 0).sum()), piyasa=len(syms),
                 ruselsiz=round(X[~X.sym.isin(["IWM", "US2000"])].ret.mean(), 1), P_ruselsiz=round(boot_mean(X[~X.sym.isin(["IWM", "US2000"])]), 3),
                 c3b_icinde=round(float(np.mean(ov)), 3))
    print(sp, R[sp])
json.dump(R, open(OUT / "s11_tetik_payi.json", "w"), indent=1)

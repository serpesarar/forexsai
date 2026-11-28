"""EK-3: donmuş Üçlü RSI vs C3b, 7 görülmemiş endeks (kapanış→kapanış, 4 bp + 2 bp/gece)."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"; R = {}; DT, DC, TT, TC = [], [], [], []
for s in ["FCHI", "STOXX50E", "FTSE", "AEX", "IBEX", "SSMI", "N225"]:
    df = load(s); f = pd.DataFrame({"S": df.Close, "O": df.Open}); g = ind(f); E = exits(f, g); a = str(f.index[200].date())
    tt, dt = sim(f, g.tri.to_numpy(), E["tri"], 4.0, a=a); tc, dc = sim(f, g.c3b.to_numpy(), E["c3b"], 4.0, a=a)
    R[s] = dict(tri=dict(n=len(tt), ort=round(tt.ret.mean(), 1), isabet=round((tt.ret > 0).mean(), 3), sharpe=round(sharpe(dt), 3),
                         once2010=round(tt[tt.sig < "2010"].ret.mean(), 1) if (tt.sig < "2010").any() else None, sonra2010=round(tt[tt.sig >= "2010"].ret.mean(), 1)),
                c3b=dict(n=len(tc), ort=round(tc.ret.mean(), 1), isabet=round((tc.ret > 0).mean(), 3), sharpe=round(sharpe(dc), 3)))
    print(s, R[s]); DT.append(dt.rename(s)); DC.append(dc.rename(s)); TT.append(tt.assign(sym=s)); TC.append(tc.assign(sym=s))
T = pd.concat(TT, ignore_index=True); pt = pd.concat(DT, axis=1); pc = pd.concat(DC, axis=1)
live = pt.notna(); pt = pt.fillna(0); pc = pc.fillna(0)
PT = pt.sum(1) / live.sum(1).clip(lower=1); PC = pc.sum(1) / live.sum(1).clip(lower=1)
R["havuz"] = dict(n=len(T), ort=round(T.ret.mean(), 1), isabet=round((T.ret > 0).mean(), 3), P=round(boot_mean(T), 3),
                  arti_endeks=int(sum(R[s]["tri"]["ort"] > 0 for s in R)), once2010=round(T[T.sig < "2010"].ret.mean(), 1), sonra2010=round(T[T.sig >= "2010"].ret.mean(), 1),
                  y2023=round(T[T.sig >= "2023"].ret.mean(), 1), n2023=int((T.sig >= "2023").sum()),
                  sharpe_tri=round(sharpe(PT), 3), sharpe_c3b=round(sharpe(PC), 3), P_sharpe=round(boot_sharpe_diff(PT, PC), 3),
                  en_kotu=round(T.ret.min(), 1), en_iyi5_haric=round(T.ret.sort_values().iloc[:-5].mean(), 1))
print("HAVUZ", R["havuz"])
json.dump(R, open(OUT / "s08_ek3_kor.json", "w"), indent=1, default=str)

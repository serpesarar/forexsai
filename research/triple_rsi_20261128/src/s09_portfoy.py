"""Portföy katkısı (betimsel — veri görülmüş): broker NAS100 C3b (canlı kural vekili) + GER40 kolu, eşit oynaklık ağırlığı.
Kıyas: yalnız C3b · C3b + GER40 C3b · C3b + GER40 Üçlü RSI. Ortak aktif gün korelasyonu (E118)."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"; R = {}
nf, nc = mt5_frame("NAS100"); gf, gc = mt5_frame("GER40"); a = "2019-09-18"
ng = ind(nf); gg = ind(gf); En = exits(nf, ng); Eg = exits(gf, gg)
_, c3n = sim(nf, ng.c3b.to_numpy(), En["c3b"], nc, a=a); _, c3g = sim(gf, gg.c3b.to_numpy(), Eg["c3b"], gc, a=a)
tg, trg = sim(gf, gg.tri.to_numpy(), Eg["tri"], gc, a=a); _, trn = sim(nf, ng.tri.to_numpy(), En["tri"], nc, a=a)
D = pd.concat([c3n.rename("c3b_nas"), c3g.rename("c3b_ger"), trg.rename("tri_ger"), trn.rename("tri_nas")], axis=1).fillna(0)
vol = D[D != 0].std(); W = 1 / vol
def combo(cols):
    p = sum(D[c] * W[c] for c in cols) / sum(W[c] for c in cols); return p
for k, cols in {"yalniz_c3b_nas": ["c3b_nas"], "c3b_nas+c3b_ger": ["c3b_nas", "c3b_ger"], "c3b_nas+tri_ger": ["c3b_nas", "tri_ger"],
                "c3b_nas+tri_nas": ["c3b_nas", "tri_nas"]}.items():
    p = combo(cols); eq = (1 + p).cumprod(); R[k] = dict(sharpe=round(sharpe(p), 3), yillik=round(p.mean() * 252 * 100, 2), maxdd=round(float((eq / eq.cummax() - 1).min() * 100), 1))
    if len(cols) > 1: R[k]["P_vs_c3b"] = round(boot_sharpe_diff(p, combo(["c3b_nas"])), 3)
both = (D.c3b_nas != 0) & (D.tri_ger != 0); R["ortak_gun"] = int(both.sum()); R["ortak_kor"] = round(float(D.c3b_nas[both].corr(D.tri_ger[both])), 3)
R["tum_kor"] = round(float(D.c3b_nas.corr(D.tri_ger)), 3); R["tri_ger_islem"] = dict(n=len(tg), ort=round(tg.ret.mean(), 1), en_kotu=round(tg.ret.min(), 1))
R["tri_ger_c3b_icinde"] = round(float(np.mean([((D.c3b_nas.index >= s) & (D.c3b_nas.index <= e) & (D.c3b_nas != 0)).any() for s, e in zip(tg.sig, tg.ext)])), 3)
for k, v in R.items(): print(k, v)
json.dump(R, open(OUT / "s09_portfoy.json", "w"), indent=1, default=str)

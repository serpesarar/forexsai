"""Kullanıcı sorusu (2026-11-28): "rastgele giriş" plasebosu rejimi (SMA200 altı) zaten biliyordu. Kâr tetikten mi rejimden mi?
A) T3b kârının üç katmana ayrılması: işlem başı = [rastgele her gün (sürüklenme)] + [rejim payı] + [tetik payı], aynı tutuş dağılımı.
B) Rejimin kendisi strateji mi: "S < SMA200 iken uzun" (günlük), uzun tarih + dönemler + yabancı endeksler + broker.
C) Sistemdeki rejim tanıyıcı: VIX ≥ 18,4 (VIXREG/CAPREV) ile SMA200-altı örtüşmesi ve VIX rejimi altında aynı ayrıştırma."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"; R = {}
vix = load("VIX").Close

def rand_mean(f, mask, holds, n, cost, a, b, reps=3000, seed=9):
    S = f.S.to_numpy(); ix = np.flatnonzero(mask & (f.index >= a) & (f.index < b)); H = int(holds.max()) + 1; ix = ix[ix < len(S) - H]
    if len(ix) < 20: return float("nan")
    rng = np.random.default_rng(seed)
    return float(np.mean([((S[(i := rng.choice(ix, n)) + (h := rng.choice(holds, n))] / S[i] - 1) * 1e4 - cost - FIN_BP * h).mean() for _ in range(reps)]))

# ---- A: ayrıştırma
SPL = {"KESIF": ("1993-01-29", "2010-01-01", "Y"), "TEST": ("2010-01-01", "2018-01-01", "Y"), "KOR": ("2018-05-25", "2026-12-01", "B")}
A = {}
for sp, (a, b, src) in SPL.items():
    syms = ["SPY", "QQQ", "DIA", "IWM", "NDX"] if src == "Y" else ["NAS100", "US500", "US30", "US2000"]
    for s in syms:
        f, cost = (yahoo_frame(s, a, b) if src == "Y" else mt5_frame(s)); g = ind(f); E = exits(f, g); sma_ok = f.S.rolling(200).mean().notna().to_numpy()
        below = (~g.up.to_numpy()) & sma_ok
        t, _ = sim(f, (g.tri_core.to_numpy() & below), E["tri"], cost, a=a); t = t[t.sig < b] if len(t) else t
        if len(t) < 3: continue
        h = t.days.to_numpy(); allm = sma_ok
        r_all = rand_mean(f, allm, h, len(t), cost, a, b); r_reg = rand_mean(f, below, h, len(t), cost, a, b)
        A[f"{sp}|{s}"] = dict(n=len(t), T3b=round(t.ret.mean(), 1), rastgele_her_gun=round(r_all, 1), rastgele_rejimde=round(r_reg, 1),
                              rejim_payi=round(r_reg - r_all, 1), tetik_payi=round(t.ret.mean() - r_reg, 1))
    rows = [v for k, v in A.items() if k.startswith(sp)]
    A[f"{sp}|ORT"] = {k: round(float(np.average([r[k] for r in rows], weights=[r["n"] for r in rows])), 1) for k in rows[0] if k != "n"} | {"n": sum(r["n"] for r in rows)}
for k, v in A.items(): print("A", k, v)
R["A_ayristirma"] = A

# ---- B: rejim tek başına — günlük pozisyon, karar S_t, getiri S_t→S_{t+1}; geçişte maliyet, gece finansmanı
def regime_daily(f, pos, cost):
    r = f.S.pct_change().shift(-1).fillna(0).to_numpy(); p = pos.astype(float)
    sw = np.abs(np.diff(np.r_[0, p])) > 0
    net = p * (r - FIN_BP / 1e4) - sw * cost / 2 / 1e4
    return pd.Series(net, index=f.index)
def stats(d, f, pos):
    d = d[f.S.rolling(200).mean().notna().to_numpy()]
    return dict(maruz=round(float(pos[f.S.rolling(200).mean().notna().to_numpy()].mean()), 3), yillik=round(float(d.mean() * 252 * 100), 2),
                gunluk_bp_maruzken=round(float(d[d != 0].mean() * 1e4), 2) if (d != 0).any() else None, sharpe=round(sharpe(d), 2))
B = {}
def regime_block(name, f, cost, eras):
    sma = f.S.rolling(200).mean(); below = (f.S < sma).to_numpy() & sma.notna().to_numpy(); above = (f.S >= sma).to_numpy()
    for lab, (a, b) in eras.items():
        m = (f.index >= a) & (f.index < b); ff = f[m]
        if len(ff) < 300: continue
        out = {}
        for nm, p in (("SMA200_alti_uzun", below[m]), ("SMA200_ustu_uzun", above[m]), ("al_tut", np.ones(m.sum(), bool))):
            out[nm] = stats(regime_daily(ff, p, cost), ff, p)
        B[f"{name}|{lab}"] = out; print("B", name, lab, {k: (v["gunluk_bp_maruzken"], v["sharpe"], v["maruz"]) for k, v in out.items()})
gs = load("GSPC"); fg = pd.DataFrame({"S": gs.Close, "O": gs.Open})
regime_block("GSPC", fg, 4.0, {"1951-1969": ("1951", "1970"), "1970-1989": ("1970", "1990"), "1990-2009": ("1990", "2010"), "2010-2026": ("2010", "2027")})
for s in ["NDX", "GDAXI", "FCHI", "FTSE", "IBEX", "SSMI", "AEX", "N225"]:
    d = load(s); regime_block(s, pd.DataFrame({"S": d.Close, "O": d.Open}), 4.0, {"<2010": ("1900", "2010"), "2010+": ("2010", "2027")})
for s in ["NAS100", "US500", "US30", "US2000"]:
    f, c = mt5_frame(s); regime_block(s, f, c, {"2018-26": ("2018", "2027")})
R["B_rejim"] = B

# ---- C: VIX ≥ 18,4 (sistemin rejim tanıyıcısı) ile örtüşme ve ayrıştırma (SPY 1993+, QQQ 1999+)
C = {}
for s in ["SPY", "QQQ"]:
    d = load(s); f = pd.DataFrame({"S": d.Close, "O": d.Open}); v = vix.reindex(f.index).ffill()
    sma = f.S.rolling(200).mean(); below = (f.S < sma) & sma.notna(); hv = v >= 18.4
    C[s] = dict(sma_alti_gun=int(below.sum()), bunlarin_vix_ustu_orani=round(float(hv[below].mean()), 3), vix_ustu_gunlerin_sma_alti_orani=round(float(below[hv].mean()), 3))
    g = ind(f); E = exits(f, g); h_all = []
    for nm, m in (("SMA200_alti", below.to_numpy()), ("VIX>=18.4", hv.to_numpy()), ("VIX>=18.4_ve_SMA_ustu", (hv & ~below & sma.notna()).to_numpy())):
        t, _ = sim(f, g.tri_core.to_numpy() & m, E["tri"], 4.0, a="1994-01-01")
        if len(t) < 3: continue
        hh = t.days.to_numpy(); C[s][nm] = dict(n=len(t), tetikli=round(t.ret.mean(), 1), rastgele_rejimde=round(rand_mean(f, m, hh, len(t), 4.0, "1994", "2027"), 1),
                                                 rastgele_her_gun=round(rand_mean(f, sma.notna().to_numpy(), hh, len(t), 4.0, "1994", "2027"), 1))
    # rejim tek başına: VIX ≥ 18,4 iken uzun
    for nm, p in (("VIX>=18.4_uzun", hv.to_numpy()), ("VIX<18.4_uzun", (~hv).to_numpy())):
        m = sma.notna().to_numpy(); C[s][nm] = stats(regime_daily(f[m], p[m], 4.0), f[m], p[m])
    print("C", s, C[s])
R["C_vix"] = C
json.dump(R, open(OUT / "s10_rejim.json", "w"), indent=1, default=str)

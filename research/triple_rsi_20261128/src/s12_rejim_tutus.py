"""EK-5: VIX rejim tutuş stratejileri V1–V4 + kontroller. Karar t−1 VIX, pozisyon S_t→S_{t+1}."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"; R = {}
VIX = load("VIX").Close

def rv20(S): return S.pct_change().rolling(20).std() * np.sqrt(252)

def daily(f, size, cost):
    """size: pozisyon (0..1,5) S_t→S_{t+1} için t'de bilinen. Geçişte |Δsize|·cost/2, gece finansmanı size·2 bp."""
    r = (f.S.shift(-1) / f.S - 1).fillna(0).to_numpy(); s = np.nan_to_num(np.asarray(size, float))
    sw = np.abs(np.diff(np.r_[0, s])); net = s * (r - FIN_BP / 1e4) - sw * cost / 2 / 1e4
    return pd.Series(net, index=f.index)

def rules(f, v):
    """v: t−1 korku göstergesi (VIX ya da vekil), f.index'e hizalı, t−1 kaydırılmış."""
    hv = v >= 18.4; rv = rv20(f.S); vt = (0.15 / rv).clip(upper=1.5)
    return {"V1": hv.astype(float), "V2": (hv * vt).astype(float), "V3": (hv & (v < v.shift(5))).astype(float),
            "V4": (hv & (v >= v.shift(5))).astype(float), "dusuk_VIX": (~hv & v.notna()).astype(float), "al_tut": pd.Series(1.0, index=f.index)}

def summarize(D, P):
    out = {}
    for k, d in D.items():
        p = P[k]; eq = (1 + d).cumprod(); ex = p > 0
        out[k] = dict(maruz=round(float(ex.mean()), 3), yillik_pct=round(float(d.mean() * 252 * 100), 2), sharpe=round(sharpe(d), 2),
                      maxdd=round(float((eq / eq.cummax() - 1).min() * 100), 1), gun_bp_maruz=round(float((d[ex] / p[ex]).mean() * 1e4), 2) if ex.any() else None)
    return out

def boot_day(dr, ex, bh, reps=3000, seed=2):
    """P(rejim günlerinin ort getirisi > tüm günlerin ort getirisi), ay blok."""
    m = dr.index.to_period("M"); u = m.unique(); rng = np.random.default_rng(seed)
    G = [(dr[m == k][ex[m == k]].to_numpy(), bh[m == k].to_numpy()) for k in u]; ok = 0
    for _ in range(reps):
        ix = rng.integers(0, len(u), len(u)); a = np.concatenate([G[i][0] for i in ix]); b = np.concatenate([G[i][1] for i in ix])
        ok += (a.mean() if len(a) else 0) > b.mean()
    return ok / reps

def run_market(name, f, v, cost, eras):
    v = v.reindex(f.index).ffill().shift(1)              # t−1 kapanışı
    P = rules(f, v); res = {}
    for lab, (a, b) in eras.items():
        m = (f.index >= a) & (f.index < b) & v.notna().to_numpy() & f.S.rolling(20).std().notna().to_numpy()
        if m.sum() < 250: continue
        ff = f[m]; PP = {k: p[m] for k, p in P.items()}; D = {k: daily(ff, PP[k], cost) for k in PP}
        s = summarize(D, PP); raw = (ff.S.shift(-1) / ff.S - 1).fillna(0)
        for k in ("V1", "V3", "V4"):
            s[k]["P_gun_gt_altut"] = round(boot_day(raw, PP[k] > 0, raw), 3)
        res[lab] = s; print(name, lab, {k: (s[k]["gun_bp_maruz"], s[k]["sharpe"], s[k]["maxdd"], s[k].get("P_gun_gt_altut")) for k in s})
    R[name] = res; return res

ERAS = {"1990-2009": ("1990", "2010"), "2010-2026": ("2010", "2027")}
for s in ["GSPC", "NDX", "SPY", "QQQ", "DIA", "IWM", "GDAXI"]:
    d = load(s); f = pd.DataFrame({"S": d.Close, "O": d.Open}); run_market(s, f, VIX, 4.0, ERAS)
# 1951–1989 vekil: RV20 eşiği θ — 1990–2026'da rejim gün oranı VIX ≥ 18,4 oranına eşit
g = load("GSPC"); fg = pd.DataFrame({"S": g.Close, "O": g.Open}); rv = rv20(fg.S) * 100
vv = VIX.reindex(fg.index); m = (fg.index >= "1990") & vv.notna().to_numpy() & rv.notna().to_numpy()
share = float((vv[m] >= 18.4).mean()); theta = float(np.quantile(rv[m], 1 - share)); R["vekil"] = dict(vix_ustu_oran=round(share, 3), theta_rv_pct=round(theta, 2))
print("vekil", R["vekil"])
proxy = rv * 18.4 / theta                                  # θ'yı 18,4'e ölçekle → aynı kurallar
run_market("GSPC_RVvekil", fg, proxy, 4.0, {"1951-1969": ("1951", "1970"), "1970-1989": ("1970", "1990"), "1990-2026_kontrol": ("1990", "2027")})
for s in ["NAS100", "US500", "US30", "US2000"]:
    f, c = mt5_frame(s); run_market(s, f, VIX, c, {"2018-2026": ("2018", "2027")})
json.dump(R, open(OUT / "s12_rejim_tutus.json", "w"), indent=1, default=str)

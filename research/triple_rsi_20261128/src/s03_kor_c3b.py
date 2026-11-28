"""Adım 3: kör veri (^GSPC 1960-92, QQQ, DIA, IWM, ^NDX, ^GDAXI) + dönem plasebosu + C3b örtüşmesi (SPY)."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from cekirdek import *
import json
OUT = Path(__file__).parents[1] / "results"; R = {}

def placebo(df, t, a=None, b=None, reps=5000, seed=7):
    C = df.Close.to_numpy(); ok = (df.Close > df.Close.rolling(200).mean()).to_numpy(); ix = df.index
    m = ok.copy(); m[-(int(t.days.max()) + 2):] = False
    if a: m &= (ix >= a)
    if b: m &= (ix < b)
    up = np.flatnonzero(m); rng = np.random.default_rng(seed); h = t.days.to_numpy(); n = len(t)
    pm = np.array([((C[(i := rng.choice(up, n)) + (hh := rng.choice(h, n))] / C[i] - 1) * 100 - 0.02).mean() for _ in range(reps)])
    return round(pm.mean(), 3), round((pm < t.ret.mean()).mean() * 100, 1)

SETS = [("GSPC", "1960-01-01", "1993-01-29", "close"), ("QQQ", None, None, "both"), ("DIA", None, None, "both"),
        ("IWM", None, None, "both"), ("NDX", "1986-01-01", None, "both"), ("GDAXI", None, None, "both")]
for sym, a, b, md in SETS:
    df = load(sym); df = df[(df.index >= (a or "1900")) & (df.index < (b or "2100"))]
    e, x = signals(df); tc = trades(df, e, x, "close", 2); s = summ(tc); pb = placebo(df, tc)
    row = dict(close=s, plasebo_ort=pb[0], yuzdelik=pb[1])
    if md == "both": row["open"] = summ(trades(df, e, x, "open", 2))
    for k, (aa, bb) in dict(once2010=("1900", "2010"), sonra2010=("2010", "2100"), y2023=("2023", "2100")).items():
        q = tc[(tc.sig >= aa) & (tc.sig < bb)]; row[k] = dict(n=len(q), avg=round(q.ret.mean(), 3) if len(q) else None, wr=round((q.ret > 0).mean() * 100, 1) if len(q) else None)
    R[sym] = row; print(sym, row)
    if sym == "GSPC":
        print(tc.sort_values("ret").head(8)[["sig", "ext", "days", "ret", "mae"]].round(2).to_string())
        for d0, d1 in (("1960", "1970"), ("1970", "1980"), ("1980", "1993")):
            q = tc[(tc.sig >= d0) & (tc.sig < d1)]; R[f"GSPC_{d0}s"] = summ(q); print(d0, R[f"GSPC_{d0}s"])
        q = tc[~tc.sig.dt.year.eq(1987)]; R["GSPC_1987_haric"] = summ(q); print("1987 hariç", R["GSPC_1987_haric"])
        g2 = load("GSPC"); g2 = g2[g2.index >= "1993-01-29"]; ee, xx = signals(g2); R["GSPC_1993+_saglama"] = summ(trades(g2, ee, xx, "close", 2)); print("GSPC 1993+ sağlama", R["GSPC_1993+_saglama"])
# SPY dönem plasebosu
spy = load("SPY"); e, x = signals(spy); tc = trades(spy, e, x, "close", 2)
for k, (a, b) in dict(yari1=("1993", "2010"), yari2=("2010", "2027"), y2023=("2023", "2027")).items():
    q = tc[(tc.sig >= a) & (tc.sig < b)]; R[f"SPY_plasebo_{k}"] = dict(n=len(q), avg=round(q.ret.mean(), 3), plasebo=placebo(spy, q, a, b))
    print(k, R[f"SPY_plasebo_{k}"])
# C3b (RSI2<10 → ilk yükselen kapanış ≤5 g) aynı SPY'de, kapanış→kapanış 2 bp
C = spy.Close.to_numpy(); r2 = rsi(spy.Close, 2).to_numpy(); n = len(C); c3 = []; i = 0
while i < n - 1:
    if r2[i] < 10:
        j = next((k for k in range(i + 1, min(i + 6, n)) if C[k] > C[k - 1]), min(i + 5, n - 1))
        c3.append(dict(sig=spy.index[i], ext=spy.index[j], ret=(C[j] / C[i] - 1) * 100 - 0.02, days=j - i)); i = j + 1; continue
    i += 1
c3 = pd.DataFrame(c3); R["C3b_SPY"] = summ(c3.assign(mae=0))
# örtüşme: Üçlü RSI girişi, açık bir C3b pozisyonunun içinde veya aynı gün mü?
inside = tc.sig.apply(lambda d: bool(((c3.sig <= d) & (c3.ext >= d)).any()))
R["ortusme"] = dict(triple_n=len(tc), c3b_icinde=int(inside.sum()), oran=round(inside.mean() * 100, 1),
                    ortak_avg=round(tc[inside].ret.mean(), 3), yalniz_triple_n=int((~inside).sum()),
                    yalniz_triple_avg=round(tc[~inside].ret.mean(), 3), yalniz_triple_wr=round((tc[~inside].ret > 0).mean() * 100, 1))
# C3b'nin SMA200 üstü alt kümesi (E117 kontrolü: Üçlü RSI = C3b ∧ trend mi?)
sma = spy.Close.rolling(200).mean(); c3u = c3[c3.sig.map(lambda d: spy.Close[d] > sma[d])]
R["C3b_SMA200_ustu"] = summ(c3u.assign(mae=0)); R["C3b_SMA200_alti"] = summ(c3[~c3.index.isin(c3u.index)].assign(mae=0))
for k in ("C3b_SPY", "ortusme", "C3b_SMA200_ustu", "C3b_SMA200_alti"): print(k, R[k])
json.dump(R, open(OUT / "s03_kor_c3b.json", "w"), indent=1, default=str)

"""Adım 4 (EK-1, sonuç görüldükten sonra eklendi — keşif niteliğinde): girişler %96 C3b içinde; tek olası yeni bilgi çıkış.
Aynı Üçlü RSI girişlerinde çıkış: RSI5>50 (QS) vs C3b ilk yükselen kapanış (≤5 g) vs sabit 5 g. Ayrıca C3b girişlerinde RSI5>50 çıkışı.
Kapanış→kapanış, 2 bp. Bootstrap P(EV>0) (yıl-kümeli)."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from cekirdek import *
import json
OUT = Path(__file__).parents[1] / "results"; R = {}
def run(df, ent, exit_fn):
    C = df.Close.to_numpy(); n = len(C); out = []; i = 0
    while i < n:
        if ent[i]:
            j = exit_fn(i)
            if j is None or j >= n: break
            out.append(dict(sig=df.index[i], days=j - i, ret=(C[j] / C[i] - 1) * 100 - 0.02)); i = j + 1; continue
        i += 1
    return pd.DataFrame(out)
def boot(t, reps=5000):
    y = t.sig.dt.year.to_numpy(); u = np.unique(y); rng = np.random.default_rng(1); g = {k: t.ret.to_numpy()[y == k] for k in u}
    return round(np.mean([np.concatenate([g[k] for k in rng.choice(u, len(u))]).mean() > 0 for _ in range(reps)]) * 100, 1)
for sym, a in (("SPY", "1993"), ("QQQ", "1999"), ("IWM", "2000"), ("DIA", "1998"), ("NDX", "1986"), ("GDAXI", "1988"), ("GSPC", "1960")):
    df = load(sym); df = df[df.index >= a]
    if sym == "GSPC": df = df[df.index < "1993-01-29"]
    C = df.Close.to_numpy(); n = len(C); r5 = rsi(df.Close, 5).to_numpy(); r2 = rsi(df.Close, 2).to_numpy()
    e, _ = signals(df)
    ex_rsi = lambda i: next((k for k in range(i + 1, n) if r5[k] > 50), None)
    ex_up = lambda i: next((k for k in range(i + 1, min(i + 6, n)) if C[k] > C[k - 1]), i + 5)
    ex_5 = lambda i: i + 5
    row = {}
    for nm, fn in (("rsi5>50", ex_rsi), ("ilk_yukselen", ex_up), ("sabit5", ex_5)):
        t = run(df, e, fn); s = summ(t.assign(mae=0)); row[f"triple|{nm}"] = dict(n=s["n"], wr=s["wr"], avg=s["avg"], days=s["days"], tot=s["tot"], dd=s["dd"], P=boot(t))
    c3 = (r2 < 10)
    for nm, fn in (("ilk_yukselen", ex_up), ("rsi5>50", ex_rsi)):
        t = run(df, c3, fn); s = summ(t.assign(mae=0)); row[f"c3b_giris|{nm}"] = dict(n=s["n"], wr=s["wr"], avg=s["avg"], days=s["days"], tot=s["tot"], dd=s["dd"], P=boot(t))
    R[sym] = row; print(sym); [print("  ", k, v) for k, v in row.items()]
json.dump(R, open(OUT / "s04_cikis.json", "w"), indent=1, default=str)

"""EK-1b: C3b girişinde çıkış kıyası, günlük seri Sharpe (maruziyet farkını eşitlemek için) — SPY/QQQ/NDX/GSPC<1993."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from cekirdek import *
import json
R = {}
def daily(df, ent, fn):
    C = df.Close.to_numpy(); n = len(C); pos = np.zeros(n); i = 0
    while i < n:
        if ent[i]:
            j = fn(i)
            if j is None or j >= n: break
            pos[i + 1:j + 1] = 1; i = j + 1; continue
        i += 1
    r = df.Close.pct_change().fillna(0).to_numpy() * pos
    return dict(maruz=round(pos.mean() * 100, 1), yillik=round(r.mean() * 252 * 100, 2), sharpe=round(r.mean() / r.std() * np.sqrt(252), 2))
for sym, a, b in (("SPY", "1993", "2027"), ("QQQ", "1999", "2027"), ("NDX", "1986", "2027"), ("SPY", "2018", "2027"), ("GSPC", "1960", "1993-01-29")):
    df = load(sym); df = df[(df.index >= a) & (df.index < b)]; C = df.Close.to_numpy(); n = len(C)
    r5 = rsi(df.Close, 5).to_numpy(); r2 = rsi(df.Close, 2).to_numpy(); e, _ = signals(df)
    ex_rsi = lambda i: next((k for k in range(i + 1, n) if r5[k] > 50), None)
    ex_up = lambda i: next((k for k in range(i + 1, min(i + 6, n)) if C[k] > C[k - 1]), i + 5)
    row = {"triple|rsi5": daily(df, e, ex_rsi), "c3b|ilk_yukselen": daily(df, r2 < 10, ex_up), "c3b|rsi5>50": daily(df, r2 < 10, ex_rsi),
           "al_tut": dict(maruz=100, yillik=round(df.Close.pct_change().mean() * 252 * 100, 2), sharpe=round(df.Close.pct_change().mean() / df.Close.pct_change().std() * np.sqrt(252), 2))}
    R[f"{sym}_{a}"] = row; print(sym, a); [print("  ", k, v) for k, v in row.items()]
json.dump(R, open(Path(__file__).parents[1] / "results/s05_sharpe.json", "w"), indent=1)

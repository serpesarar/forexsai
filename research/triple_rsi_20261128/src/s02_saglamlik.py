"""Adım 2: maliyet, icra, plasebo, yarılar, yayın sonrası, kuyruk, parametre platosu, maruziyet/Sharpe."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from cekirdek import *
import json, itertools
OUT = Path(__file__).parents[1] / "results"; R = {}
df = load("SPY"); e, x = signals(df)
tc = trades(df, e, x, "close", 2); to = trades(df, e, x, "open", 2)
R["close_2bp"] = summ(tc); R["open_2bp"] = summ(to)
R["close_10bp"] = summ(trades(df, e, x, "close", 10)); R["open_10bp"] = summ(trades(df, e, x, "open", 10))
R["icra_farki_pp"] = round(tc.ret.mean() - to.ret.mean(), 3)
for a, b, k in (("1993", "2010", "yari1"), ("2010", "2027", "yari2"), ("2023", "2027", "yayin_sonrasi_2023+"), ("2022", "2027", "2022+")):
    for nm, t in (("close", tc), ("open", to)):
        s = t[(t.sig >= a) & (t.sig < b)]; R[f"{k}_{nm}"] = summ(s)
print(json.dumps({k: v for k, v in R.items()}, indent=0, default=str)[:3000])
# yıllık
print(tc.groupby(tc.sig.dt.year).ret.agg(["size", "mean", lambda q: (q > 0).mean()]).round(2).T.to_string())
print("kayıplar:\n", tc[tc.ret < 0][["sig", "ext", "days", "ret", "mae"]].round(2).to_string())
# plasebo: SMA200 üstü günlerde rastgele giriş, gerçek tutuş dağılımı, kapanış→kapanış, 2 bp
C = df.Close.to_numpy(); up = np.flatnonzero((df.Close > df.Close.rolling(200).mean()).to_numpy()[:-15])
rng = np.random.default_rng(7); hold = tc.days.to_numpy(); n = len(tc); pm = np.empty(5000); pw = np.empty(5000)
for k in range(5000):
    i = rng.choice(up, n); h = rng.choice(hold, n); r = (C[i + h] / C[i] - 1) * 100 - 0.02; pm[k] = r.mean(); pw[k] = (r > 0).mean()
R["plasebo"] = dict(ort_ort=round(pm.mean(), 3), ort_p95=round(np.quantile(pm, .95), 3), wr_ort=round(pw.mean() * 100, 1),
                    yuzdelik_ort=round((pm < tc.ret.mean()).mean() * 100, 2), yuzdelik_wr=round((pw < (tc.ret > 0).mean()).mean() * 100, 2))
print("plasebo", R["plasebo"])
# maruziyet + Sharpe (günlük seri, kapanış modu, 2 bp)
dr = df.Close.pct_change().fillna(0); pos = pd.Series(0.0, index=df.index)
for _, t in tc.iterrows(): pos.loc[(pos.index > t.ent) & (pos.index <= t.ext)] = 1
sr = dr * pos; yrs = len(df) / 252
R["maruziyet_pct"] = round(pos.mean() * 100, 1); R["cagr_strat"] = round(((1 + sr).prod() ** (1 / yrs) - 1) * 100, 2)
R["cagr_bh"] = round(((1 + dr).prod() ** (1 / yrs) - 1) * 100, 2)
R["sharpe_strat"] = round(sr.mean() / sr.std() * np.sqrt(252), 2); R["sharpe_bh"] = round(dr.mean() / dr.std() * np.sqrt(252), 2)
eqs = (1 + sr).cumprod(); R["maxdd_strat"] = round((eqs / eqs.cummax() - 1).min() * 100, 1)
eqb = (1 + dr).cumprod(); R["maxdd_bh"] = round((eqb / eqb.cummax() - 1).min() * 100, 1)
# zaman-içi getiri: işlemdeki günlük ort getiri vs SMA200 üstü günlerin ort getirisi
R["islemde_gunluk_bp"] = round(dr[pos == 1].mean() * 1e4, 2); R["sma_ustu_gunluk_bp"] = round(dr[(df.Close > df.Close.rolling(200).mean()).shift(1, fill_value=False)].mean() * 1e4, 2)
print({k: R[k] for k in ("maruziyet_pct", "cagr_strat", "cagr_bh", "sharpe_strat", "sharpe_bh", "maxdd_strat", "maxdd_bh", "islemde_gunluk_bp", "sma_ustu_gunluk_bp")})
# parametre platosu
G = []
for thr, pre, sma, rp in itertools.product((25, 30, 35), (55, 60, 65), (150, 200, 250), (4, 5, 6)):
    ee, xx = signals(df, rp=rp, thr=thr, pre=pre, sma=sma); s = summ(trades(df, ee, xx, "close", 2)); so = summ(trades(df, ee, xx, "open", 2))
    G.append(dict(thr=thr, pre=pre, sma=sma, rp=rp, n=s["n"], wr=s["wr"], avg=s["avg"], avg_open=so["avg"], wr_open=so["wr"]))
G = pd.DataFrame(G); G.to_csv(OUT / "plato.csv", index=False)
R["plato"] = dict(hucre=len(G), arti=int((G.avg > 0).sum()), arti_open=int((G.avg_open > 0).sum()), wr75=int((G.wr >= 75).sum()),
                  wr75_open=int((G.wr_open >= 75).sum()), avg_med=round(G.avg.median(), 3), avg_min=round(G.avg.min(), 3),
                  birincil_sirasi=int((G.avg > G.query("thr==30 & pre==60 & sma==200 & rp==5").avg.iloc[0]).sum()) + 1)
print("plato", R["plato"]); print(G.groupby("rp")[["n", "wr", "avg", "avg_open"]].median().round(2).to_string())
json.dump(R, open(OUT / "s02_saglamlik.json", "w"), indent=1, default=str)

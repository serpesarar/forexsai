"""EK-2 T5: ABD Üçlü RSI sinyali (kapanış / 15:30) → ertesi DAX açılışında AL; ABD çıkış sinyalinin ertesi DAX açılışında SAT.
Yahoo: SPY sinyali → ^GDAXI Open (tarih t+1 ve sonrası ilk DAX günü). Broker: US500 (ve duyarlılık NAS100) 15:30 → GER40 03:00 ET bar açılışı.
Taban: DAX'ın kendi Üçlü RSI'ı (aynı dönem) + plasebo (ABD SMA200-üstü günlerde rastgele sinyal, aynı tutuş)."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"; R = {}
SPL = {"KESIF": ("1993-01-29", "2010-01-01"), "TEST": ("2010-01-01", "2018-01-01"), "KOR": ("2019-09-18", "2026-12-01")}

def ger_open_series():
    x = pd.read_csv(MT5 / "GER40_M30.csv.gz"); x["ts"] = pd.to_datetime(x.t, unit="s") - pd.Timedelta(hours=7)
    x = x[x.ts.dt.dayofweek < 5]; m = x.ts.dt.hour * 60 + x.ts.dt.minute; k = m == 180
    s = pd.Series(x.o[k].to_numpy(), index=x.ts[k].dt.normalize()); return s[~s.index.duplicated()]

def lead(us: pd.DataFrame, dax_open: pd.Series, cost: float, a: str, b: str):
    g = ind(us); E = exits(us, g); tri = g.tri.to_numpy(); idx = us.index; out = []; i = np.searchsorted(idx, pd.Timestamp(a))
    nxt = lambda d: dax_open.index[dax_open.index.searchsorted(d + pd.Timedelta(days=1))] if dax_open.index.searchsorted(d + pd.Timedelta(days=1)) < len(dax_open) else None
    while i < len(idx) and idx[i] < pd.Timestamp(b):
        if tri[i]:
            j = E["tri"](i)
            if j is None: break
            d0, d1 = nxt(idx[i]), nxt(idx[j])
            if d0 is None or d1 is None or d1 <= d0: i = j + 1; continue
            nights = (d1 - d0).days if False else int(((dax_open.index > d0) & (dax_open.index <= d1)).sum())
            out.append(dict(sig=idx[i], days=nights, ret=(dax_open[d1] / dax_open[d0] - 1) * 1e4 - cost - FIN_BP * nights)); i = j + 1; continue
        i += 1
    return pd.DataFrame(out)

def own(dax: pd.DataFrame, cost: float, a: str, b: str):
    g = ind(dax); E = exits(dax, g); t, _ = sim(dax, g.tri.to_numpy(), E["tri"], cost, a=a); return t[t.sig < b] if len(t) else t

def plac(us, dax_open, t, cost, a, b, reps=3000):
    g = ind(us); ok = np.flatnonzero(g.up.to_numpy() & (us.index >= a) & (us.index < b)); rng = np.random.default_rng(4); h = t.days.to_numpy()
    do = dax_open; pos = do.index.searchsorted(us.index[ok] + pd.Timedelta(days=1)); ok = ok[pos < len(do) - 40]; pos = pos[pos < len(do) - 40]
    v = do.to_numpy(); res = []
    for _ in range(reps):
        k = rng.integers(0, len(pos), len(t)); hh = rng.choice(h, len(t)); p0 = pos[k]; res.append(((v[p0 + hh] / v[p0] - 1) * 1e4 - cost - FIN_BP * hh).mean())
    res = np.array(res); return round(float(res.mean()), 1), round(float((res < t.ret.mean()).mean()), 3)

def rep(t):
    return dict(n=len(t), ort_bp=round(float(t.ret.mean()), 1), isabet=round(float((t.ret > 0).mean()), 3), sure=round(float(t.days.mean()), 2), P=round(boot_mean(t), 3)) if len(t) else dict(n=0)

gd = load("GDAXI"); dax_y = pd.DataFrame({"S": gd.Close, "O": gd.Open}); spy = load("SPY"); us_y = pd.DataFrame({"S": spy.Close, "O": spy.Open})
for sp in ("KESIF", "TEST"):
    a, b = SPL[sp]; t = lead(us_y, gd.Open, 4.0, a, b); R[sp] = dict(T5=rep(t), dax_kendi=rep(own(dax_y, 4.0, a, b)), plasebo=plac(us_y, gd.Open, t, 4.0, a, b) if len(t) > 2 else None)
    print(sp, R[sp])
gf, gc = mt5_frame("GER40"); go = ger_open_series(); a, b = SPL["KOR"]
for us_sym in ("US500", "NAS100"):
    uf, _ = mt5_frame(us_sym); t = lead(uf, go, gc, a, b)
    R[f"KOR_{us_sym}"] = dict(T5=rep(t), dax_kendi=rep(own(gf, gc, a, b)), plasebo=plac(uf, go, t, gc, a, b) if len(t) > 2 else None); print("KOR", us_sym, R[f"KOR_{us_sym}"])
json.dump(R, open(OUT / "s07_t5_dax.json", "w"), indent=1, default=str)

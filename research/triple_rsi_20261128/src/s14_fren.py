"""EK-6: çağ freni (V2'nin son 504 gün kümülatif P&L'i < 0 → düz) betimsel sınama + gölge başlangıç geçmişi (seed)."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"; R = {}; VIX = load("VIX").Close
WIN = 504
def v2_series(f, cost):
    v = VIX.reindex(f.index).ffill().shift(1); rv = f.S.pct_change().rolling(20).std() * np.sqrt(252)
    size = ((v >= 18.4) * (0.15 / rv).clip(upper=1.5)).fillna(0)
    r = (f.S.shift(-1) / f.S - 1).fillna(0); sw = size.diff().abs().fillna(size)
    pnl = size * (r - FIN_BP / 1e4) - sw * cost / 2 / 1e4          # t'ye yazılı: S_t→S_{t+1}
    return size, pnl, v
def brake(pnl):
    roll = pnl.rolling(WIN, min_periods=WIN).sum().shift(1)          # t−1'e kadar
    return (roll >= 0) | roll.isna()                                  # geçmiş yetersizse açık
def stats(d):
    eq = (1 + d).cumprod(); return dict(yillik=round(d.mean() * 252 * 100, 2), sharpe=round(sharpe(d), 2), maxdd=round(float((eq / eq.cummax() - 1).min() * 100), 1))
for s in ["NDX", "SPY", "QQQ"]:
    d = load(s); f = pd.DataFrame({"S": d.Close, "O": d.Open}); size, pnl, _ = v2_series(f, 4.0); on = brake(pnl)
    sizeF = size * on; r = (f.S.shift(-1) / f.S - 1).fillna(0); swF = sizeF.diff().abs().fillna(sizeF)
    pnlF = sizeF * (r - FIN_BP / 1e4) - swF * 4.0 / 2 / 1e4; bh = r - FIN_BP / 1e4
    for lab, (a, b) in {"1990-2009": ("1990", "2010"), "2010-2026": ("2010", "2027")}.items():
        m = (f.index >= a) & (f.index < b)
        R[f"{s}|{lab}"] = dict(V2=stats(pnl[m]), V2F=stats(pnlF[m]), al_tut=stats(bh[m]), fren_kapali_oran=round(float((~on[m]).mean()), 3))
        print(s, lab, R[f"{s}|{lab}"])
# seed: broker NAS100, gölgedeki gibi 15:30 E fiyatları
f, c = mt5_frame("NAS100"); x = pd.read_csv(MT5 / "NAS100_M30.csv.gz"); x["ts"] = pd.to_datetime(x.t, unit="s") - pd.Timedelta(hours=7)
x = x[x.ts.dt.dayofweek < 5]; k = (x.ts.dt.hour * 60 + x.ts.dt.minute) == 930
E = pd.Series(x.o[k].to_numpy(), index=x.ts[k].dt.normalize()); E = E[~E.index.duplicated()]; f = f.join(E.rename("E")).dropna()
spread_bp = 1.3 / f.E.median() * 1e4
v = VIX.reindex(f.index).ffill().shift(1); rv = f.S.pct_change().rolling(20).std() * np.sqrt(252)
size = ((v >= 18.4) * (0.15 / rv).clip(upper=1.5)).fillna(0); rE = (f.E.shift(-1) / f.E - 1).fillna(0)
pnl = (size * (rE - FIN_BP / 1e4) - size.diff().abs().fillna(size) * spread_bp / 2 / 1e4).iloc[:-1]
seed = {"kaynak": "research/triple_rsi_20261128/src/s14_fren.py", "pencere": WIN, "son_gun": str(pnl.index[-1].date()),
        "pnl": {str(d.date()): round(float(p) * 1e4, 3) for d, p in pnl.iloc[-WIN:].items()},
        "son504_toplam_bp": round(float(pnl.iloc[-WIN:].sum() * 1e4), 1)}
Path(__file__).resolve().parents[3].joinpath("yeni deneme/vix_rejim_seed.json").write_text(json.dumps(seed, ensure_ascii=False, indent=0))
R["seed"] = {k: v for k, v in seed.items() if k != "pnl"}; print("seed", R["seed"], "spread_bp", round(spread_bp, 2))
json.dump(R, open(OUT / "s14_fren.json", "w"), indent=1)

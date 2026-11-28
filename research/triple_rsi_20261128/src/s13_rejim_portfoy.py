"""EK-5 ölçüt 4: canlı C3b vekili + rejim tutuşu (V1–V4), eşit oynaklık. Broker NAS100 2018-26 ve QQQ 1999-2009 / 2010-26."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"; R = {}; VIX = load("VIX").Close
def daily_pos(f, size, cost):
    r = (f.S.shift(-1) / f.S - 1).fillna(0).to_numpy(); s = np.nan_to_num(np.asarray(size, float)); sw = np.abs(np.diff(np.r_[0, s]))
    return pd.Series(s * (r - FIN_BP / 1e4) - sw * cost / 2 / 1e4, index=f.index)
def sets(f, cost, a, b):
    v = VIX.reindex(f.index).ffill().shift(1); hv = v >= 18.4; rv = f.S.pct_change().rolling(20).std() * np.sqrt(252)
    P = {"V1": hv.astype(float), "V2": (hv * (0.15 / rv).clip(upper=1.5)).astype(float), "V3": (hv & (v < v.shift(5))).astype(float), "V4": (hv & (v >= v.shift(5))).astype(float)}
    g = ind(f); E = exits(f, g); _, c3 = sim(f, g.c3b.to_numpy(), E["c3b"], cost, a=a)
    D = pd.DataFrame({k: daily_pos(f, p, cost) for k, p in P.items()}); D["C3b"] = c3.reindex(D.index).fillna(0)
    # sim'in günlük serisi giriş t+1..j günlerine yazar (S_{k-1}→S_k); rejim serisi S_t→S_{t+1}'i t'ye yazar → hizala
    D[["V1", "V2", "V3", "V4"]] = D[["V1", "V2", "V3", "V4"]].shift(1)
    return D[(D.index >= a) & (D.index < b)].fillna(0)
def combo(D, cols):
    vol = D[cols].std(); return sum(D[c] / vol[c] for c in cols) / len(cols)
for lab, (sym, a, b, src) in {"broker_NAS100_2018-26": ("NAS100", "2018-06-01", "2027", "B"), "QQQ_1999-2009": ("QQQ", "2000-01-01", "2010", "Y"),
                              "QQQ_2010-26": ("QQQ", "2010-01-01", "2027", "Y")}.items():
    f, c = mt5_frame(sym) if src == "B" else yahoo_frame(sym, a, b); D = sets(f, c, a, b); base = D["C3b"]; row = {"C3b": round(sharpe(base), 3)}
    for k in ("V1", "V2", "V3", "V4"):
        p = combo(D, ["C3b", k]); row[k] = dict(tek=round(sharpe(D[k]), 3), C3b_ile=round(sharpe(p), 3), P=round(boot_sharpe_diff(p, combo(D, ["C3b"])), 3),
                                               kor=round(float(D.C3b.corr(D[k])), 3))
    R[lab] = row; print(lab, row)
json.dump(R, open(OUT / "s13_rejim_portfoy.json", "w"), indent=1)

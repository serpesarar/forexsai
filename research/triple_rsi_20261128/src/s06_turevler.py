"""EK-2 koşucu: T1a/T1b/T2/T3/T4/T6 KEŞİF (Yahoo 1993-2009) / TEST (2010-2017) / KÖR (broker M30 2018-26). T5 ayrı (s07)."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from turev import *
OUT = Path(__file__).parents[1] / "results"
YH = ["SPY", "QQQ", "DIA", "IWM", "NDX"]; BR = ["NAS100", "US500", "US30", "US2000"]
SPLITS = {"KESIF": ("1993-01-29", "2010-01-01"), "TEST": ("2010-01-01", "2018-01-01"), "KOR": ("2018-05-25", "2026-12-01")}

def frames(split):
    a, b = SPLITS[split]
    if split == "KOR": return {s: mt5_frame(s) for s in BR}, a
    return {s: yahoo_frame(s, a, b) for s in YH}, a

def placebo(f, mask, t, side, cost, a, reps=3000, seed=9):
    S = f.S.to_numpy(); ix = np.flatnonzero(mask & (f.index >= a)); h = t.days.to_numpy(); H = int(h.max()) + 1
    ix = ix[ix < len(S) - H]; rng = np.random.default_rng(seed); n = len(t)
    pm = [(side * (S[(i := rng.choice(ix, n)) + (hh := rng.choice(h, n))] / S[i] - 1) * 1e4 - cost - FIN_BP * hh).mean() for _ in range(reps)]
    return float(np.mean(pm)), float((np.array(pm) < t.ret.mean()).mean())

def variant(f, g, cost, a, name):
    E = exits(f, g); c3 = g.c3b.to_numpy(); tri = g.tri.to_numpy()
    if name == "C3b": return sim(f, c3, E["c3b"], cost, a=a)
    if name == "T1a": return sim(f, c3, E["rsi50"], cost, a=a)
    if name == "T1a_45": return sim(f, c3, E["rsi45"], cost, a=a)
    if name == "T1a_55": return sim(f, c3, E["rsi55"], cost, a=a)
    if name == "T1b": return sim(f, c3, E["hyb40"], cost, a=a)
    if name == "T1b_35": return sim(f, c3, E["hyb35"], cost, a=a)
    if name == "T1b_45": return sim(f, c3, E["hyb45"], cost, a=a)
    if name.startswith("T2"):
        L = float(name.split("_")[1]) if "_" in name else 1.5
        return sim(f, c3, E["c3b"], cost, a=a, lot=np.where(g.tri_core.to_numpy() & g.up.to_numpy(), L, 1.0))
    if name == "TRI": return sim(f, tri, E["tri"], cost, a=a)
    if name == "T3a": return sim(f, g.tri_core.to_numpy(), E["tri"], cost, a=a)
    if name == "T3b": return sim(f, (g.tri_core & ~g.up & f.S.rolling(200).mean().notna()).to_numpy(), E["tri"], cost, a=a)
    if name == "T4a": return sim(f, tri, E["tri"], cost, a=a, mode="night")
    if name == "T4b": return sim(f, tri, E["tri"], cost, a=a, mode="day")
    if name == "T6": return sim(f, g.mirror.to_numpy(), E["mir"], cost, a=a, side=-1)
    raise KeyError(name)

NAMES = ["C3b", "T1a", "T1a_45", "T1a_55", "T1b", "T1b_35", "T1b_45", "T2", "T2_1.25", "T2_2.0", "TRI", "T3a", "T3b", "T4a", "T4b", "T6"]
R = {}
for split in SPLITS:
    F, a = frames(split); D = {k: [] for k in NAMES}; T = {k: [] for k in NAMES}; pl = {}
    for sym, (f, cost) in F.items():
        g = ind(f)
        for k in NAMES:
            t, d = variant(f, g, cost, a, k); b = SPLITS[split][1]; d = d[d.index < b]; t = t[t.sig < b] if len(t) else t
            D[k].append(d.rename(sym)); T[k].append(t.assign(sym=sym))
        for k, mask, side in (("T3b", (~g.up & f.S.rolling(200).mean().notna()).to_numpy(), 1), ("T6", (~g.up & f.S.rolling(200).mean().notna()).to_numpy(), -1), ("TRI", g.up.to_numpy(), 1)):
            tt = T[k][-1]
            if len(tt) >= 3: pl.setdefault(k, []).append((sym,) + placebo(f, mask, tt, side, cost, a))
    row = {}
    for k in NAMES:
        port = pd.concat(D[k], axis=1).fillna(0).mean(axis=1); tt = pd.concat([x for x in T[k] if len(x)], ignore_index=True) if any(len(x) for x in T[k]) else pd.DataFrame(columns=["sig", "ret", "days"])
        row[k] = dict(sharpe=round(sharpe(port), 3), n=len(tt), ort_bp=round(float(tt.ret.mean()), 1) if len(tt) else None,
                      isabet=round(float((tt.ret > 0).mean()), 3) if len(tt) else None, sure=round(float(tt.days.mean()), 2) if len(tt) else None,
                      P_ort=round(boot_mean(tt), 3) if len(tt) >= 3 else None, maruz=round(float((pd.concat(D[k], axis=1) != 0).mean().mean()), 3),
                      yillik_pct=round(float(port.mean() * 252 * 100), 2), _port=port)
    for k, base in (("T1a", "C3b"), ("T1a_45", "C3b"), ("T1a_55", "C3b"), ("T1b", "C3b"), ("T1b_35", "C3b"), ("T1b_45", "C3b"), ("T2", "C3b"),
                    ("T2_1.25", "C3b"), ("T2_2.0", "C3b"), ("T3a", "TRI"), ("T4a", "TRI"), ("T4b", "TRI")):
        row[k]["dSharpe_vs_" + base] = round(row[k]["sharpe"] - row[base]["sharpe"], 3)
        row[k]["P_dSharpe"] = round(boot_sharpe_diff(row[k]["_port"], row[base]["_port"]), 3)
    row["plasebo"] = {k: [(s, round(m, 1), round(p, 3)) for s, m, p in v] for k, v in pl.items()}
    for k in NAMES: row[k].pop("_port")
    R[split] = row
    print(f"===== {split}")
    for k in NAMES: print(f"  {k:8s}", {kk: vv for kk, vv in row[k].items()})
    print("  plasebo", row["plasebo"])
json.dump(R, open(OUT / "s06_turevler.json", "w"), indent=1, default=str)

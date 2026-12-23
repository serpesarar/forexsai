"""RJ-01 özeti: kümelerde Δ (taban: sembol×yıl×saat×yön) + dairesel kaydırma plasebosu. Kullanım: ozet.py <cache>"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parents[1]; CACHE = Path(sys.argv[1]); N = 500; SPLIT = 1640995200
SYMS = ["NDX", "DAX", "XAU", "USOIL"]
rng = np.random.default_rng(20261223)


def sets(old, y2, di):
    """Küme → engellenen yönün işareti (0 = kümede değil)."""
    return {"UYUM": np.where((old != 0) & (old == di), -old, 0), "CELISKI": np.where((old != 0) & (old != di), -old, 0),
            "EK": np.where((y2 != 0) & (y2 != old), -y2, 0), "ESKI_TUM": -old, "Y2_TUM": -y2, "Y1_TUM": np.where(old == di, -old, 0)}


def load(geo):
    D = {}
    for s in SYMS:
        r = pd.read_parquet(CACHE / f"{s}.parquet").dropna(subset=["r_buy", "z_buy"])
        dt = pd.to_datetime(r.t, unit="s"); g = [dt.dt.year, dt.dt.hour]
        for k in ("buy", "sell"): r[f"q_{k}"] = r[f"{geo}_{k}"] - r[f"{geo}_{k}"].groupby(g).transform("mean")
        D[s] = r
    return D


def stat(blk, qb, qs, mask):
    b, s = (blk > 0) & mask, (blk < 0) & mask
    return qb[b].sum() + qs[s].sum(), b.sum() + s.sum()


rows = []
for geo in ("r", "z"):
    D = load(geo); obs, plc = {}, {}
    for s, r in D.items():
        A = [r[k].to_numpy() for k in ("old", "y2", "di")]; qb, qs, t = r.q_buy.to_numpy(), r.q_sell.to_numpy(), r.t.to_numpy()
        M = {"TUM": np.ones(len(t), bool), "<=2021": t < SPLIT, ">=2022": t >= SPLIT}
        raw = lambda b, m: np.r_[r[f"{geo}_buy"].to_numpy()[(b > 0) & m], r[f"{geo}_sell"].to_numpy()[(b < 0) & m]]
        for k, b in sets(*A).items():
            for p, m in M.items(): obs[s, k, p] = (*stat(b, qb, qs, m), raw(b, m).sum())
        for i in range(N):
            sh = int(rng.integers(200, len(t) - 200)); S = sets(*[np.roll(a, sh) for a in A])
            for k, b in S.items():
                for p, m in M.items(): plc.setdefault((s, k, p), []).append(stat(b, qb, qs, m))
    for k in ("UYUM", "CELISKI", "EK", "ESKI_TUM", "Y1_TUM", "Y2_TUM"):
        for p in ("TUM", "<=2021", ">=2022"):
            for grp in [[s] for s in SYMS] + [SYMS]:
                o = np.array([obs[s, k, p] for s in grp], float).sum(0)
                if o[1] == 0: continue
                q = sum(np.array(plc[s, k, p], float) for s in grp); d = q[:, 0] / np.maximum(q[:, 1], 1)
                rows.append(dict(geo={"r": "TP/SL 1ATR", "z": "zaman 4s"}[geo], kume=k, donem=p, sembol=grp[0] if len(grp) == 1 else "HAVUZ", n=int(o[1]),
                                 ort_R=round(o[2] / o[1], 4), delta_R=round(o[0] / o[1], 4), plasebo_sd=round(d.std(), 4), p=round((1 + (d <= o[0] / o[1]).sum()) / (N + 1), 3)))
T = pd.DataFrame(rows); T.to_csv(HERE / "results/kumeler.csv", index=False)
pd.set_option("display.width", 200); print(T[(T.donem == "TUM") | (T.sembol == "HAVUZ")].to_string(index=False))
# betimsel: etiket sıklığı, süresi, etiket yönü ile son 24 saatin gerçek hareketi
for s, r in load("r").items():
    mv = np.sign(r.close.to_numpy() - r.close.shift(24).to_numpy()); f = lambda c: tuple(round(100 * float((mv[m] == r[c].to_numpy()[m]).mean()), 1) for m in [r[c].to_numpy() != 0])[0]
    c = (r.old != 0) & (r.old != r.di)
    print(s, "ESKİ etiket %", round(100 * (r.old != 0).mean(), 1), "çelişki payı %", round(100 * c.sum() / (r.old != 0).sum(), 1), "Y2 etiket %", round(100 * (r.y2 != 0).mean(), 1),
          "| son 24s hareketiyle uyum: ESKİ", f("old"), "Y2", f("y2"), "çelişkide ESKİ", round(100 * float((mv[c] == r.old[c]).mean()), 1))

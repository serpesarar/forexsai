"""EK-2 türev motoru. Çerçeve: günlük örnek, S = karar fiyatı (Yahoo kapanış / broker 15:30), O = sonraki seans açılışı
(gece/gün ayrıştırması için; Yahoo Open, broker 09:30 bar açılışı). Giriş ve çıkış S fiyatından; maliyet giriş günü, finansman gece başı."""
from __future__ import annotations
import json, numpy as np, pandas as pd
from pathlib import Path
from cekirdek import load, rsi
MT5 = Path(__file__).resolve().parents[2] / "c1_turev_20261105/data/mt5"
META = {**json.loads((MT5 / "meta.json").read_text()), **json.loads((MT5 / "meta2.json").read_text())}
FIN_BP = 2.0

def mt5_frame(sym: str, dm: int = 930) -> tuple[pd.DataFrame, float]:
    """Broker M30 → günlük çerçeve: S = dm (15:30) barının açılışından önceki kapanış, Open = aynı günün 09:30 bar açılışı.
    Saat: sunucu = New York + 7 (broker_time.py)."""
    x = pd.read_csv(MT5 / f"{sym}_M30.csv.gz"); x["ts"] = pd.to_datetime(x.t, unit="s") - pd.Timedelta(hours=7)
    x = x[(x.ts >= "2018-05-25") & (x.ts.dt.dayofweek < 5)].reset_index(drop=True); m = x.ts.dt.hour * 60 + x.ts.dt.minute
    d = x.ts.dt.normalize(); k = m == dm; k0 = m == 570
    S = pd.Series(x.c.shift(1)[k].to_numpy(), index=d[k]); S = S[~S.index.duplicated()]
    O = pd.Series(x.o[k0].to_numpy(), index=d[k0]); O = O[~O.index.duplicated()]
    f = pd.DataFrame({"S": S}).join(O.rename("O")).dropna(); sp_bp = float((x.sp * META[sym]["point"]).median() * 1.5 / f.S.median() * 1e4)
    return f, sp_bp   # gidiş-dönüş maliyet = bir spread (bp), medyan × 1,5

def yahoo_frame(sym: str, a: str, b: str) -> tuple[pd.DataFrame, float]:
    df = load(sym); df = df[(df.index >= "1990-01-01")]
    f = pd.DataFrame({"S": df.Close, "O": df.Open}); f = f[(f.index < b)]
    return f, 4.0   # bp gidiş-dönüş; dönem kesimi sim'de (ısınma için önceki veri tutulur)

def ind(f: pd.DataFrame) -> pd.DataFrame:
    s = f.S; r5 = rsi(s, 5); r2 = rsi(s, 2); sma = s.rolling(200).mean(); g = pd.DataFrame(index=f.index)
    g["r2"], g["r5"], g["up"] = r2, r5, s > sma
    dn3 = (r5 < r5.shift(1)) & (r5.shift(1) < r5.shift(2)) & (r5.shift(2) < r5.shift(3))
    up3 = (r5 > r5.shift(1)) & (r5.shift(1) > r5.shift(2)) & (r5.shift(2) > r5.shift(3))
    g["tri_core"] = (r5 < 30) & dn3 & (r5.shift(3) < 60)
    g["tri"] = g.tri_core & g.up
    g["mirror"] = (r5 > 70) & up3 & (r5.shift(3) > 40) & ~g.up & sma.notna()
    g["c3b"] = r2 < 10
    return g.fillna(False)

def sim(f: pd.DataFrame, ent: np.ndarray, exit_fn, cost_bp: float, side: int = 1, lot: np.ndarray | None = None,
        a: str | None = None, mode: str = "full") -> tuple[pd.DataFrame, pd.Series]:
    """Tek pozisyon. Döner: işlem tablosu + günlük getiri serisi (bp değil, kesir; lot ağırlıklı).
    mode full: S_i → S_j; night: her gece S_k → O_{k+1}; day: her gün O_k → S_k (k = i+1..j)."""
    S, O, idx = f.S.to_numpy(), f.O.to_numpy(), f.index; n = len(S); daily = np.zeros(n); tr = []; i = 0
    start = np.searchsorted(idx, pd.Timestamp(a)) if a else 0
    i = start
    while i < n:
        if ent[i]:
            j = exit_fn(i)
            if j is None or j >= n: break
            L = lot[i] if lot is not None else 1.0; c = cost_bp / 1e4
            if mode == "full":
                seg = side * (S[i + 1:j + 1] / S[i:j] - 1) - FIN_BP / 1e4
                daily[i + 1:j + 1] += L * seg; daily[i + 1] -= L * c; ret = side * (S[j] / S[i] - 1) * 1e4 - cost_bp - FIN_BP * (j - i)
            elif mode == "night":
                seg = side * (O[i + 1:j + 1] / S[i:j] - 1) - FIN_BP / 1e4 - c
                daily[i + 1:j + 1] += L * seg; ret = seg.sum() * 1e4
            else:
                seg = side * (S[i + 1:j + 1] / O[i + 1:j + 1] - 1) - c
                daily[i + 1:j + 1] += L * seg; ret = seg.sum() * 1e4
            tr.append(dict(sig=idx[i], ext=idx[j], days=j - i, ret=L * ret, lot=L)); i = j + 1; continue
        i += 1
    d = pd.Series(daily, index=idx)
    return pd.DataFrame(tr), d.iloc[start:]

def exits(f: pd.DataFrame, g: pd.DataFrame):
    S = f.S.to_numpy(); r5 = g.r5.to_numpy(); n = len(S)
    first_up = lambda i, mh=5: next((k for k in range(i + 1, min(i + mh + 1, n)) if S[k] > S[k - 1]), i + mh if i + mh < n else None)
    rsi_gt = lambda thr, mh: (lambda i: next((k for k in range(i + 1, min(i + mh + 1, n)) if r5[k] > thr), i + mh if i + mh < n else None))
    rsi_lt = lambda thr, mh: (lambda i: next((k for k in range(i + 1, min(i + mh + 1, n)) if r5[k] < thr), i + mh if i + mh < n else None))
    hyb = lambda thr, mh: (lambda i: next((k for k in range(i + 1, min(i + mh + 1, n)) if S[k] > S[k - 1] and r5[k] >= thr), i + mh if i + mh < n else None))
    return dict(c3b=first_up, rsi50=rsi_gt(50, 15), tri=rsi_gt(50, 30), hyb40=hyb(40, 10), hyb35=hyb(35, 10), hyb45=hyb(45, 10),
                rsi45=rsi_gt(45, 15), rsi55=rsi_gt(55, 15), mir=rsi_lt(50, 30))

def sharpe(d: pd.Series) -> float:
    return float(d.mean() / d.std() * np.sqrt(252)) if d.std() > 0 else 0.0

def boot_sharpe_diff(d1: pd.Series, d0: pd.Series, reps: int = 5000, seed: int = 11) -> float:
    """Ay blok bootstrap: P(Sharpe(d1) − Sharpe(d0) > 0)."""
    m = d1.index.to_period("M"); u = m.unique(); g1 = [d1[m == k].to_numpy() for k in u]; g0 = [d0[m == k].to_numpy() for k in u]
    rng = np.random.default_rng(seed); ok = 0
    for _ in range(reps):
        ix = rng.integers(0, len(u), len(u)); a = np.concatenate([g1[i] for i in ix]); b = np.concatenate([g0[i] for i in ix])
        sa = a.mean() / a.std() if a.std() > 0 else 0; sb = b.mean() / b.std() if b.std() > 0 else 0; ok += sa > sb
    return ok / reps

def boot_mean(t: pd.DataFrame, reps: int = 5000, seed: int = 5) -> float:
    if len(t) < 3: return float("nan")
    m = t.sig.dt.to_period("M"); u = m.unique(); g = [t.ret[m == k].to_numpy() for k in u]; rng = np.random.default_rng(seed)
    return float(np.mean([np.concatenate([g[i] for i in rng.integers(0, len(u), len(u))]).mean() > 0 for _ in range(reps)]))

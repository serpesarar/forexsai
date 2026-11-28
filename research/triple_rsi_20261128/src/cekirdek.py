"""Üçlü RSI çekirdeği — saf fonksiyonlar. Sızıntı yok: sinyal gün t kapanışına kadar olan veriyle; çıkış koşulu
yalnız giriş gününden SONRAKİ kapanışlarda aranır."""
from __future__ import annotations
import numpy as np, pandas as pd
from pathlib import Path
D = Path(__file__).resolve().parents[1] / "data"

def load(sym: str, adj: bool = True) -> pd.DataFrame:
    return pd.read_csv(D / f"{sym.replace('^','')}_{'adj' if adj else 'raw'}.csv", index_col=0, parse_dates=True)

def rsi(c: pd.Series, n: int, kind: str = "wilder") -> pd.Series:
    g = c.diff(); up = g.clip(lower=0); dn = (-g).clip(lower=0)
    if kind == "wilder":   # AmiBroker/Wilder: ilk değer SMA, sonra 1/n üstel
        au = up.ewm(alpha=1 / n, adjust=False, min_periods=n).mean(); ad = dn.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    else:                  # Cutler
        au = up.rolling(n).mean(); ad = dn.rolling(n).mean()
    r = 100 - 100 / (1 + au / ad.replace(0, np.nan))
    return r.where(ad > 0, 100.0).where(au.notna())

def signals(df: pd.DataFrame, rp: int = 5, thr: float = 30, pre: float = 60, sma: int = 200, ndown: int = 3,
            kind: str = "wilder") -> tuple[np.ndarray, np.ndarray]:
    c = df.Close; r = rsi(c, rp, kind)
    down = pd.Series(True, index=c.index)
    for k in range(ndown):
        down &= r.shift(k) < r.shift(k + 1)
    ent = (r < thr) & down & (r.shift(ndown) < pre) & (c > c.rolling(sma).mean())
    ext = r > 50
    return ent.fillna(False).to_numpy(), ext.fillna(False).to_numpy()

def trades(df: pd.DataFrame, ent: np.ndarray, ext: np.ndarray, mode: str = "close", cost_bp: float = 2.0,
           max_hold: int | None = None) -> pd.DataFrame:
    """mode close: sinyal kapanışı→çıkış kapanışı (QS). mode open: sonraki açılış→çıkış sinyalinin sonraki açılışı."""
    O, C, idx = df.Open.to_numpy(), df.Close.to_numpy(), df.index; n = len(C); out = []; i = 0
    while i < n:
        if ent[i]:
            j = next((k for k in range(i + 1, n) if ext[k] or (max_hold and k - i >= max_hold)), None)
            if j is None: break                       # açık pozisyon: sayılmaz
            if mode == "close": pi, po, di, do = C[i], C[j], i, j
            else:
                if j + 1 >= n: break
                pi, po, di, do = O[i + 1], O[j + 1], i + 1, j + 1
            seg = df.Low.to_numpy()[di:do + 1].min() if do > di else pi
            out.append(dict(sig=idx[i], ent=idx[di], ext=idx[do], days=do - di, ret=(po / pi - 1) * 100 - cost_bp / 100,
                            mae=(seg / pi - 1) * 100))
            i = j + (0 if mode == "close" else 1); i += 1 if mode == "close" else 0
            continue
        i += 1
    return pd.DataFrame(out)

def summ(t: pd.DataFrame) -> dict:
    if len(t) == 0: return dict(n=0)
    r = t.ret; eq = (1 + r / 100).cumprod(); dd = (eq / eq.cummax() - 1).min() * 100
    return dict(n=len(t), wr=round((r > 0).mean() * 100, 1), avg=round(r.mean(), 3), med=round(r.median(), 3),
                days=round(t.days.mean(), 2), tot=round((eq.iloc[-1] - 1) * 100, 1), worst=round(r.min(), 2),
                best=round(r.max(), 2), dd=round(dd, 1), pf=round(r[r > 0].sum() / -r[r < 0].sum(), 2) if (r < 0).any() else np.inf,
                ex_top5=round(r.sort_values().iloc[:-5].mean(), 3) if len(r) > 5 else np.nan, worst_mae=round(t.mae.min(), 2))

"""RJ-01 (PROTOCOL.md): ESKİ / Y1 / Y2 rejim yönü — geçmiş veri ölçümü. Kullanım: rejim.py <SEMBOL> | ozet"""
from __future__ import annotations
import sys, json
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
MAIN = Path("/Users/melihcanodacioglu/Desktop/panel")
CACHE = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "cache"
sys.path.insert(0, str(REPO / "backend"))
from services.market_regime_service import _calculate_adx, _detect_swing_structure  # canlı fonksiyonlar

SETS = {  # sembol: (dosya, spread)
    "NDX": ("research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet", 1.2),
    "DAX": ("veri_merkezi/data/mt5_m1/GER40.parquet", 1.5),
    "XAU": ("research/fibo_altin_bolge_20261116/cache/XAU_1m_raw.parquet", 0.20),
    "USOIL": ("veri_merkezi/data/mt5_m1/SpotCrude.parquet", 0.03),
}
W, P, HOLD = 100, 14, 240


def wilder(x: np.ndarray, p: int) -> np.ndarray:
    """Pencere başına Wilder (satır=pencere); servisteki tohumlama ile aynı."""
    out = np.zeros_like(x)
    out[:, p - 1] = x[:, :p].mean(1)
    for i in range(p, x.shape[1]):
        out[:, i] = out[:, i - 1] - out[:, i - 1] / p + x[:, i] / p
    return out


def adx_di(h, l, c):
    """Son W mumluk pencerelerde ADX, +DI, -DI (H×W matrisleri)."""
    tr = np.maximum(h[:, 1:] - l[:, 1:], np.maximum(abs(h[:, 1:] - c[:, :-1]), abs(l[:, 1:] - c[:, :-1])))
    up, dn = h[:, 1:] - h[:, :-1], l[:, :-1] - l[:, 1:]
    pdm, mdm = np.where((up > dn) & (up > 0), up, 0), np.where((dn > up) & (dn > 0), dn, 0)
    a, p_, m_ = wilder(tr, P), wilder(pdm, P), wilder(mdm, P)
    with np.errstate(divide="ignore", invalid="ignore"):
        pdi, mdi = np.where(a > 0, 100 * p_ / a, 0), np.where(a > 0, 100 * m_ / a, 0)
        s = pdi + mdi
        dx = np.where(s > 0, 100 * abs(pdi - mdi) / s, 0)
    return wilder(dx[:, P - 1:], P)[:, -1], pdi[:, -1], mdi[:, -1], tr[:, -P:].mean(1)


def labels(adx, pdi, mdi, struct, ath):
    """ESKİ ve Y2 yön etiketi: +1 / -1 / 0."""
    di = np.sign(pdi - mdi)
    old = np.where(adx >= 30, struct, 0)
    old = np.where(ath & (struct >= 0) & (adx >= 22), 1, old)
    y2 = np.where(adx >= 30, di, 0)
    y2 = np.where(ath & (struct >= 0) & (adx >= 22) & (di > 0), 1, y2)
    return old.astype(int), y2.astype(int), di.astype(int)


def regime_frame(b: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    H, L, C = (np.lib.stride_tricks.sliding_window_view(b[k].to_numpy(float), W) for k in ("high", "low", "close"))
    r = b.iloc[W - 1:].copy()
    r["adx"], r["pdi"], r["mdi"], r["atr"] = adx_di(H, L, C)
    mp = {"bullish": 1, "bearish": -1, "neutral": 0}
    r["struct"] = [mp[_detect_swing_structure(H[i], L[i], 30)] if a >= 22 else 0 for i, a in enumerate(r.adx)]
    for i in np.linspace(0, len(r) - 1, 200).astype(int):  # sadakat: canlı fonksiyonla birebir
        assert abs(_calculate_adx(H[i], L[i], C[i]) - r.adx.iloc[i]) < 1e-9
    prev = daily["high"].rolling(59, min_periods=30).max().shift(1)     # önceki 59 gün
    day = r.t // 86400
    r["ath_px"] = np.maximum(day.map(prev).to_numpy(float), r.high.groupby(day).cummax())
    r["ath"] = r.close >= r.ath_px * 0.985
    r["old"], r["y2"], r["di"] = labels(r.adx.to_numpy(), r.pdi.to_numpy(), r.mdi.to_numpy(), r.struct.to_numpy(), r.ath.to_numpy())
    return r


def race(m: dict, t_dec: np.ndarray, atr: np.ndarray, spr: float, step: int = 60):
    """Karardan sonraki ilk bar açılışında AL ve SAT; dönen: (r_buy, r_sell, z_buy, z_sell), giriş yoksa NaN."""
    n = HOLD * 60 // step
    i0 = np.searchsorted(m["t"], t_dec)
    out = np.full((4, len(t_dec)), np.nan)
    ok = (i0 + n < len(m["t"])) & (atr > 0)
    ok[ok] &= m["t"][i0[ok]] - t_dec[ok] <= 600
    idx = np.flatnonzero(ok)
    for ch in np.array_split(idx, max(1, len(idx) // 4000)):
        j = i0[ch][:, None] + np.arange(n)
        live = m["t"][j] < t_dec[ch][:, None] + HOLD * 60
        e, a = m["open"][i0[ch]], atr[ch]
        hi, lo = np.where(live, m["high"][j], -np.inf), np.where(live, m["low"][j], np.inf)
        last = m["close"][i0[ch] + live.sum(1) - 1]
        for k, s in ((0, 1), (1, -1)):
            tp = (hi >= (e + a)[:, None]) if s > 0 else (lo <= (e - a)[:, None])
            sl = (lo <= (e - a)[:, None]) if s > 0 else (hi >= (e + a)[:, None])
            ft = np.where(tp.any(1), tp.argmax(1), 10**6); fs = np.where(sl.any(1), sl.argmax(1), 10**6)
            z = s * (last - e) / a
            out[k, ch] = np.where(fs <= ft, np.where(fs < 10**6, -1.0, z), 1.0) - spr / a
            out[k + 2, ch] = z - spr / a
    return out


def main(sym: str) -> None:
    f, spr = SETS[sym]
    d = pd.read_parquet(MAIN / f, columns=["t", "open", "high", "low", "close", "vol"]).drop_duplicates("t").sort_values("t")
    hr = d.t // 3600 * 3600
    y = pd.to_datetime(d.t, unit="s").dt.year
    vol = [dict(sembol=sym, yil=int(k), rho=round(g.vol.corr(g.high - g.low, method="spearman"), 3), bos=round(float((g.vol.fillna(0) <= 0).mean()), 4)) for k, g in d.groupby(y)]
    pd.DataFrame(vol).to_csv(HERE / f"results/hacim_{sym}.csv", index=False)
    b = d.groupby(hr).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last")).rename_axis("t").reset_index()
    daily = b.groupby(b.t // 86400).agg(high=("high", "max"))
    r = regime_frame(b, daily)
    m = {k: d[k].to_numpy(float) for k in ("t", "open", "high", "low", "close")}
    r["r_buy"], r["r_sell"], r["z_buy"], r["z_sell"] = race(m, r.t.to_numpy() + 3600, r.atr.to_numpy(), spr)
    r["sym"] = sym
    CACHE.mkdir(exist_ok=True, parents=True); r.to_parquet(CACHE / f"{sym}.parquet")
    print(sym, len(r), "çelişki", int(((r.old != 0) & (r.old != r.di)).sum()), "etiketli", int((r.old != 0).sum()), "ek", int(((r.y2 != 0) & (r.old != r.y2)).sum()))


if __name__ == "__main__":
    main(sys.argv[1])

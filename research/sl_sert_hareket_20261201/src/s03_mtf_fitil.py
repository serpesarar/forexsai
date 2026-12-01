"""SH EK-2: işlem içi çoklu-TF mum + fitil anatomisi (PROTOCOL.md EK-2). Özellik tablosu üretir → results/s03_*.pkl."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT))
import sh_core as C  # noqa: E402
from scripts.islem_otopsi import data as D  # noqa: E402

RES = HERE.parent / "results"
TFS = [1, 3, 5, 15, 30, 60]
FEATS = ["body", "ret", "sav", "cpos", "rngatr", "volrel", "adv3", "engulf"]
SPR = {"NDX.INDX": 1.5, "GDAXI.INDX": 1.5, "USOIL.FOREX": 0.03, "XAUUSD": 0.3}


class TF:
    """Saat eksenine hizalı TF barları + her bar için işaretsiz özellikler."""

    def __init__(self, t: np.ndarray, o, h, l, c, v, m: int):
        b = t // (m * 60)
        df = pd.DataFrame({"b": b, "o": o, "h": h, "l": l, "c": c, "v": v})
        g = df.groupby("b", sort=True).agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), v=("v", "sum"))
        self.end = (g.index.to_numpy() + 1) * m * 60
        O, H, L, Cc, V = (g[k].to_numpy(float) for k in "ohlcv")
        rng = np.maximum(H - L, 1e-9)
        self.body = (Cc - O) / rng
        self.up = (H - np.maximum(O, Cc)) / rng
        self.lo = (np.minimum(O, Cc) - L) / rng
        self.cpos = (Cc - L) / rng
        pc = np.r_[Cc[0], Cc[:-1]]
        tr = np.maximum(H - L, np.maximum(abs(H - pc), abs(L - pc)))
        atr = pd.Series(tr).rolling(14, min_periods=5).mean().to_numpy()
        self.rngatr = (H - L) / np.where(atr > 0, atr, np.nan)
        vm = pd.Series(V).shift(1).rolling(20, min_periods=5).mean().to_numpy()
        self.volrel = V / np.where(vm > 0, vm, np.nan)
        col = np.sign(Cc - O)
        red, grn = (col < 0).astype(float), (col > 0).astype(float)
        self.red3 = pd.Series(red).rolling(3, min_periods=1).sum().to_numpy()
        self.grn3 = pd.Series(grn).rolling(3, min_periods=1).sum().to_numpy()
        pO, pC = np.r_[O[0], O[:-1]], np.r_[Cc[0], Cc[:-1]]
        self.bear_eng = ((Cc < O) & (pC > pO) & (O >= pC) & (Cc <= pO)).astype(float)
        self.bull_eng = ((Cc > O) & (pC < pO) & (O <= pC) & (Cc >= pO)).astype(float)

    def feats(self, tau: float, sgn: int) -> list:
        q = int(np.searchsorted(self.end, tau, side="right")) - 1
        if q < 1:
            return [np.nan] * len(FEATS)
        if sgn > 0:
            return [self.body[q], self.up[q], self.lo[q], self.cpos[q], self.rngatr[q], self.volrel[q],
                    self.red3[q], self.bear_eng[q]]
        return [-self.body[q], self.lo[q], self.up[q], 1 - self.cpos[q], self.rngatr[q], self.volrel[q],
                self.grn3[q], self.bull_eng[q]]


def checkpoints(t, o, c, i_first: int, j_res: int, e0: float, sgn: int, sl: float) -> dict:
    """{ad: j} — j = karar anındaki son kapanmış M1 barı (C0 için girişten önceki bar)."""
    cp = {"C0": i_first - 1}
    for name, n in (("C5", 5), ("C15", 15)):
        j = i_first + n - 1
        if j < j_res:
            cp[name] = j
    js = np.arange(i_first, j_res)
    if len(js):
        s = sgn * (c[js] - e0) / sl
        for name, lv in (("D3", -0.3), ("D5", -0.5)):
            idx = np.flatnonzero(s <= lv)
            if len(idx):
                cp[name] = int(js[idx[0]])
    return cp


def rows_for(t, o, h, l, c, v, tfs: dict, trade: dict, exit_px) -> list:
    out = []
    cp = checkpoints(t, o, c, trade["i_first"], trade["j_res"], trade["e0"], trade["sgn"], trade["sl"])
    for name, j in cp.items():
        if j < 60 or j + 1 >= len(o):
            continue
        tau = t[j] + 60
        s = 0.0 if name == "C0" else trade["sgn"] * (c[j] - trade["e0"]) / trade["sl"]
        d = {**{k: trade[k] for k in ("pid", "grp", "day", "period", "outcome", "R", "tp_r")},
             "cp": name, "s": s, "p0": C.p_mart(s, trade["tp_r"]),
             "r_cut": -0.0 if name == "C0" else trade["sgn"] * (exit_px(j + 1) - trade["e0"]) / trade["sl"]}
        for m, tf in tfs.items():
            for f, val in zip(FEATS, tf.feats(tau, trade["sgn"])):
                d[f"{f}_{m}"] = val
        out.append(d)
    return out


def replay() -> pd.DataFrame:
    m = pd.read_parquet(HERE.parent / "data/nas100_m1.parquet")
    t = m["t"].to_numpy(np.int64)
    o, h, l, c, v = (m[k].to_numpy(float) for k in ("open", "high", "low", "close", "vol"))
    tfs = {mm: TF(t, o, h, l, c, v, mm) for mm in TFS}
    d = pd.read_parquet(HERE.parent / "data/dc_m1_trades.parquet")
    d = d[d.why.isin(["TP", "SL"])]
    out = []
    for r in d.itertuples():
        tr = {"pid": f"{r.fam}{int(r.k_ent)}", "grp": f"REPLAY {r.fam}", "day": r.day, "period": r.split,
              "outcome": r.why, "R": float(r.R), "tp_r": r.tp_pts / r.sl_pts, "i_first": int(r.k_ent),
              "j_res": int(r.j_exit), "e0": float(r.entry_px), "sgn": 1, "sl": float(r.sl_pts)}
        out += rows_for(t, o, h, l, c, v, tfs, tr, lambda j: o[j])
    return pd.DataFrame(out)


def live() -> pd.DataFrame:
    lr = pd.read_pickle(RES / "live_rows.pkl")
    lr = lr[lr.get("skip").isna() & lr.match.fillna(False) & ~lr.in_entry_bar.fillna(False)]
    lt = pd.read_csv(ROOT / "output/islem_otopsi/2026-12-01_2215_all/islemler.csv").set_index("pid")
    out = []
    for sym, g in lr.groupby("symbol"):
        tt = lt.loc[g.pid]
        raw = D.load_bars_raw(sym, pd.Timestamp(tt.entry_utc.min()) - pd.Timedelta(days=3),
                              pd.Timestamp(tt.exit_utc.max()) + pd.Timedelta(hours=2))
        bb = D.normalize_snapshot_clock(raw)
        t = (bb.index.asi8 // 10**9).astype(np.int64)
        o, h, l, c, v = (bb[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
        tfs = {mm: TF(t, o, h, l, c, v, mm) for mm in TFS}
        spr = SPR[sym]
        for r in g.itertuples():
            x = lt.loc[r.pid]
            sgn = 1 if x.direction == "BUY" else -1
            e0 = float(x.open_price); sl = abs(e0 - x.sl0); tp = abs(x.tp0 - e0)
            i0 = int(bb.index.searchsorted(pd.Timestamp(x.entry_utc).floor("min")))
            ie = int(bb.index.searchsorted(pd.Timestamp(x.exit_utc).floor("min")))
            e_eff = e0 - spr if sgn < 0 else e0
            S, T = e_eff - sgn * sl, e_eff + sgn * tp
            j_res = None
            for j in range(i0 + 1, min(ie + 3, len(t))):
                if (sgn > 0 and (l[j] <= S or h[j] >= T)) or (sgn < 0 and (h[j] >= S or l[j] <= T)):
                    j_res = j; break
            if j_res is None:
                continue
            per = "A" if pd.Timestamp(x.entry_utc) < pd.Timestamp("2026-09-15", tz="UTC") else "B"
            tr = {"pid": r.pid, "grp": r.grp, "day": r.day, "period": per, "outcome": r.outcome, "R": r.R,
                  "tp_r": tp / sl, "i_first": i0 + 1, "j_res": j_res, "e0": e0, "sgn": sgn, "sl": sl}
            out += rows_for(t, o, h, l, c, v, tfs, tr, lambda j, s=sgn: o[j] + (spr if s < 0 else 0.0))
    return pd.DataFrame(out)


if __name__ == "__main__":
    R = replay(); R.to_pickle(RES / "s03_replay.pkl"); print("replay", R.shape, R.cp.value_counts().to_dict())
    L = live(); L.to_pickle(RES / "s03_live.pkl"); print("canlı", L.shape, L.cp.value_counts().to_dict())

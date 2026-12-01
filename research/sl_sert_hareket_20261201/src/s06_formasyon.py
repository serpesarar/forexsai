"""SH EK-3: TA-Lib 61 mum formasyonu × 5 TF × 5 karar anı — açık işlemin SL habercisi mi? (PROTOCOL.md EK-3)
Çalıştırma: scratchpad'deki talibenv python'u ile (TA-Lib 0.6.4)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import talib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT))
import sh_core as C  # noqa: E402
from s03_mtf_fitil import checkpoints  # noqa: E402
from scripts.islem_otopsi import data as D  # noqa: E402

RES = HERE.parent / "results"
TFS = [1, 5, 15, 30, 60]
CDL = sorted(f for f in talib.get_functions() if f.startswith("CDL"))
CPS = ["C0", "C5", "C15", "D3", "D5"]
SPR = {"NDX.INDX": 1.5, "GDAXI.INDX": 1.5, "USOIL.FOREX": 0.03, "XAUUSD": 0.3}


class PatTF:
    def __init__(self, t, o, h, l, c, m):
        b = t // (m * 60)
        g = pd.DataFrame({"b": b, "o": o, "h": h, "l": l, "c": c}).groupby("b").agg(
            o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"))
        self.end = (g.index.to_numpy() + 1) * m * 60
        O, H, L, Cc = (g[k].to_numpy(float) for k in "ohlc")
        self.P = np.stack([getattr(talib, f)(O, H, L, Cc) for f in CDL], axis=1).astype(np.int16)

    def at(self, tau):
        q = int(np.searchsorted(self.end, tau, side="right")) - 1
        return self.P[q] if q >= 0 else np.zeros(len(CDL), np.int16)


def rows(t, o, h, l, c, pats, tr, exit_px):
    out = []
    cp = checkpoints(t, o, c, tr["i_first"], tr["j_res"], tr["e0"], tr["sgn"], tr["sl"])
    for name, j in cp.items():
        if j < 100 or j + 1 >= len(o):
            continue
        tau = t[j] + 60
        s = 0.0 if name == "C0" else tr["sgn"] * (c[j] - tr["e0"]) / tr["sl"]
        vec = np.concatenate([np.sign(p.at(tau)) * tr["sgn"] for p in pats.values()])   # +1 lehte, −1 aleyhte
        out.append({"pid": tr["pid"], "grp": tr["grp"], "day": tr["day"], "period": tr["period"], "outcome": tr["outcome"],
                    "R": tr["R"], "cp": name, "s": s, "p0": C.p_mart(s, tr["tp_r"]),
                    "r_cut": 0.0 if name == "C0" else tr["sgn"] * (exit_px(j + 1) - tr["e0"]) / tr["sl"], "vec": vec.astype(np.int8)})
    return out


def replay():
    SH = HERE.parent
    m = pd.read_parquet(SH / "data/nas100_m1.parquet")
    t = m["t"].to_numpy(np.int64); o, h, l, c = (m[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    pats = {mm: PatTF(t, o, h, l, c, mm) for mm in TFS}
    d = pd.read_parquet(SH / "data/dc_m1_trades.parquet"); d = d[d.why.isin(["TP", "SL"])]
    out = []
    for r in d.itertuples():
        tr = {"pid": f"{r.fam}{int(r.k_ent)}", "grp": f"REPLAY {r.fam}", "day": r.day, "period": r.split, "outcome": r.why,
              "R": float(r.R), "tp_r": r.tp_pts / r.sl_pts, "i_first": int(r.k_ent), "j_res": int(r.j_exit),
              "e0": float(r.entry_px), "sgn": 1, "sl": float(r.sl_pts)}
        out += rows(t, o, h, l, c, pats, tr, lambda j: o[j])
    return pd.DataFrame(out)


def live():
    lr = pd.read_pickle(RES / "live_rows.pkl")
    lr = lr[lr.get("skip").isna() & lr.match.fillna(False) & ~lr.in_entry_bar.fillna(False)]
    lt = pd.read_csv(ROOT / "output/islem_otopsi/2026-12-01_2215_all/islemler.csv").set_index("pid")
    out = []
    for sym, g in lr.groupby("symbol"):
        bb = D.normalize_snapshot_clock(D.load_bars_raw(sym, pd.Timestamp("2026-05-01", tz="UTC"), pd.Timestamp("2026-12-02", tz="UTC")))
        t = (bb.index.asi8 // 10**9).astype(np.int64)
        o, h, l, c = (bb[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        pats = {mm: PatTF(t, o, h, l, c, mm) for mm in TFS}; spr = SPR[sym]
        for r in g.itertuples():
            x = lt.loc[r.pid]; sgn = 1 if x.direction == "BUY" else -1
            e0 = float(x.open_price); sl = abs(e0 - x.sl0); tp = abs(x.tp0 - e0)
            i0 = int(bb.index.searchsorted(pd.Timestamp(x.entry_utc).floor("min")))
            ie = int(bb.index.searchsorted(pd.Timestamp(x.exit_utc).floor("min")))
            e_eff = e0 - spr if sgn < 0 else e0; S, T = e_eff - sgn * sl, e_eff + sgn * tp
            j_res = next((j for j in range(i0 + 1, min(ie + 3, len(t)))
                          if (sgn > 0 and (l[j] <= S or h[j] >= T)) or (sgn < 0 and (h[j] >= S or l[j] <= T))), None)
            if j_res is None:
                continue
            per = "A" if pd.Timestamp(x.entry_utc) < pd.Timestamp("2026-09-15", tz="UTC") else "B"
            tr = {"pid": r.pid, "grp": r.grp, "day": r.day, "period": per, "outcome": r.outcome, "R": r.R, "tp_r": tp / sl,
                  "i_first": i0 + 1, "j_res": j_res, "e0": e0, "sgn": sgn, "sl": sl}
            out += rows(t, o, h, l, c, pats, tr, lambda j, s=sgn: o[j] + (spr if s < 0 else 0.0))
    return pd.DataFrame(out)


def names():
    return [f"{f[3:]}|{m}" for m in TFS for f in CDL]


def cell_stats(df, periods, rng=None, blind=None):
    """Her (nokta, formasyon|TF, taraf) için ölçüler. rng verilirse bayraklar rastgele (şans kontrolü)."""
    out = []
    nm = names()
    for cp in CPS:
        x = df[df.cp == cp]
        if len(x) < 30:
            continue
        V = np.stack(x.vec.to_numpy())
        e = (x.outcome == "SL").to_numpy(int) - x.p0.to_numpy()
        dr = (-x.R if cp == "C0" else x.r_cut - x.R).to_numpy()
        P = x.period.to_numpy(); day = x.day.to_numpy()
        for side, val in (("aleyhte", -1), ("lehte", 1)):
            F = V == val
            cnt = F.sum(0)
            for i in np.flatnonzero(cnt >= 15):
                fl = F[:, i]
                if rng is not None:
                    fl = np.zeros(len(x), bool); fl[rng.choice(len(x), int(cnt[i]), replace=False)] = True
                tot = e[fl].mean() - e[~fl].mean()
                d = {"nokta": cp, "formasyon": nm[i], "taraf": side, "n_bayrak": int(fl.sum()),
                     "SL_bayrak": round(float((x.outcome.to_numpy()[fl] == "SL").mean()), 3), "fazla": round(float(tot), 3),
                     "kes_dR": round(float(dr[fl].mean()), 3)}
                ok = True
                for p in periods:
                    mm = P == p
                    if (fl & mm).sum() < 10:
                        d[f"f_{p}"] = None; ok = False; continue
                    ex = e[fl & mm].mean() - e[~fl & mm].mean()
                    d[f"f_{p}"] = round(float(ex), 3); d[f"dR_{p}"] = round(float(dr[fl & mm].mean()), 3)
                    ok &= bool(np.sign(ex) == np.sign(tot) and abs(ex) >= 0.03)
                    if tot > 0:
                        ok &= bool(dr[fl & mm].mean() > 0)
                d["uc_donem"] = ok
                if blind and ok and rng is None:
                    bm = np.isin(P, blind)
                    g = pd.DataFrame({"d": day[bm], "eh": np.where(fl[bm], e[bm], 0), "nh": fl[bm].astype(int),
                                      "el": np.where(~fl[bm], e[bm], 0), "nl": (~fl[bm]).astype(int)}).groupby("d").sum().to_numpy()
                    bs = np.random.default_rng(4).integers(0, len(g), size=(1000, len(g)))
                    Ssum = g[bs].sum(1)
                    with np.errstate(invalid="ignore", divide="ignore"):
                        diff = Ssum[:, 0] / Ssum[:, 1] - Ssum[:, 2] / Ssum[:, 3]
                    d["p_kor"] = float(np.mean(np.sign(tot) * diff <= 0))
                out.append(d)
    return pd.DataFrame(out)


def main():
    R = replay(); R.to_pickle(RES / "s06_replay.pkl")
    L = live(); L.to_pickle(RES / "s06_live.pkl")
    print("karar anı: replay", len(R), "canlı", len(L), flush=True)
    per = ["TRAIN", "VAL", "OOS"]
    T = cell_stats(R, per, blind=["VAL", "OOS"])
    ntest = len(T)
    T["p_holm"] = np.minimum(1, T.p_kor * ntest)            # Bonferroni üst sınırı (Holm ≤ bu)
    LT = cell_stats(L, ["A", "B"]).set_index(["nokta", "formasyon", "taraf"])
    T["canli_iki_yari"] = [bool((r.nokta, r.formasyon, r.taraf) in LT.index and LT.loc[(r.nokta, r.formasyon, r.taraf), "uc_donem"]
                                and np.sign(LT.loc[(r.nokta, r.formasyon, r.taraf), "fazla"]) == np.sign(r.fazla)) for r in T.itertuples()]
    T["gecti"] = T.uc_donem & T.canli_iki_yari & (T.p_holm < 0.05)
    T.to_csv(RES / "s06_formasyon_replay.csv", index=False)
    LT.reset_index().to_csv(RES / "s06_formasyon_canli.csv", index=False)
    rng = np.random.default_rng(8)
    null = [int(cell_stats(R, per, rng=rng).uc_donem.sum()) for _ in range(50)]
    pd.Series(null).to_csv(RES / "s06_sans.csv", index=False)
    print("test edilebilir hücre", ntest, "| üç dönem tutarlı", int(T.uc_donem.sum()), "| şans ort %.1f %%95 %d max %d"
          % (np.mean(null), np.quantile(null, .95), max(null)), "| +canlı", int((T.uc_donem & T.canli_iki_yari).sum()),
          "| geçti", int(T.gecti.sum()))
    print("canlı test edilebilir", len(LT), "| canlı iki yarı tutarlı", int(LT.uc_donem.sum()))


if __name__ == "__main__":
    main()

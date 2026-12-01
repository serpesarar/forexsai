"""SH-01 koşucu: canlı 1.132 işlem (strateji sırasıyla) + DAYCOMBO/REENTRY 9,5 yıl replay. PROTOCOL.md'ye göre."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
import sh_core as C  # noqa: E402
from scripts.islem_otopsi import data as D  # noqa: E402

RES = HERE.parent / "results"
RES.mkdir(exist_ok=True)
LIVE_CSV = ROOT / "output/islem_otopsi/2026-12-01_2215_all/islemler.csv"
SPREAD = {"NDX.INDX": 1.5, "GDAXI.INDX": 1.5, "USOIL.FOREX": 0.03, "XAUUSD": 0.3}
ORDER = ["NDX VIXREG SELL", "NDX DAYCOMBO BUY", "USOIL MOMSR BUY", "NDX REENTRY BUY", "GDAXI CHREV BUY",
         "GDAXI MOMSR BUY", "USOIL MOMSR SELL", "GDAXI CHREV SELL", "NDX CHREV SELL", "NDX CHREV BUY",
         "NDX MOMSR BUY", "XAUUSD DECIDER BUY"]


def pre_feats(b: C.Bars, i0: int, sgn: int) -> dict:
    if i0 < 75:
        return {}
    rng = b.h - b.l
    atr60 = float(np.mean(rng[i0 - 60:i0]))
    atr1 = C.atr_pre(b, i0)
    vm = float(np.mean(b.v[i0 - 75:i0 - 15])) if np.any(b.v[i0 - 75:i0 - 15]) else np.nan
    return {"P1_max_rng15": float(rng[i0 - 15:i0].max() / atr60) if atr60 > 0 else np.nan,
            "P2_mov15": float(sgn * (b.c[i0 - 1] - b.c[i0 - 16]) / atr1) if atr1 > 0 else np.nan,
            "P3_mov5": float(sgn * (b.c[i0 - 1] - b.c[i0 - 6]) / atr1) if atr1 > 0 else np.nan,
            "P4_last_rng": float(rng[i0 - 1] / atr1) if atr1 > 0 else np.nan,
            "P5_vol15": float(np.mean(b.v[i0 - 15:i0]) / vm) if vm and vm > 0 else np.nan}


def live_rows() -> pd.DataFrame:
    t = pd.read_csv(LIVE_CSV)
    t = t[t.outcome.isin(["TP", "SL"]) & t.sl0.notna() & t.tp0.notna() & (t.sl0 > 0) & (t.tp0 > 0)].copy()
    t["grp"] = t.symbol.str.split(".").str[0] + " " + t.family + " " + t.direction
    t["entry_utc"] = pd.to_datetime(t.entry_utc, utc=True)
    t["exit_utc"] = pd.to_datetime(t.exit_utc, utc=True)
    out = []
    for sym, g in t.groupby("symbol"):
        raw = D.load_bars_raw(sym, g.entry_utc.min() - pd.Timedelta(days=1), g.exit_utc.max() + pd.Timedelta(hours=2))
        bars = D.normalize_snapshot_clock(raw)
        idx = bars.index
        b = C.Bars(*(bars[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume")))
        spr = SPREAD.get(sym, 0.0)
        for r in g.itertuples():
            sgn = 1 if r.direction == "BUY" else -1
            e0 = float(r.open_price)
            sl, tp = abs(e0 - r.sl0), abs(r.tp0 - e0)
            if sl <= 0 or tp <= 0:
                continue
            i0 = int(idx.searchsorted(r.entry_utc.floor("min")))
            ie = int(idx.searchsorted(r.exit_utc.floor("min")))
            if i0 >= len(idx) or abs((idx[i0] - r.entry_utc.floor("min")).total_seconds()) > 120 or i0 < 80:
                out.append({"pid": r.pid, "grp": r.grp, "skip": "bar_yok"})
                continue
            # SELL'in SL/TP'si ask tarafında; bid barlarına spread kadar yakın tetiklenir → seviyeleri kaydır
            e_eff = e0 - spr if sgn < 0 else e0
            atr1 = C.atr_pre(b, i0)
            vmed = float(np.median(b.v[i0 - 60:i0]))
            exit_px = (lambda j, s=sgn: b.o[j] + (spr if s < 0 else 0.0))
            w = C.walk(b, i0 + 1, min(ie + 2, len(idx) - 1), e_eff, sgn, sl, tp, atr1, vmed, exit_px)
            # kesme R'si gerçek giriş fiyatına göre
            for ev in w["events"].values():
                ev["r_cut"] = sgn * (exit_px(ev["j"] + 1) - e0) / sl
            in_entry_bar = r.exit_utc < idx[i0] + pd.Timedelta(minutes=1)
            match = (w["res"] == r.outcome) or in_entry_bar
            out.append({"pid": r.pid, "grp": r.grp, "symbol": sym, "day": r.entry_utc.date().isoformat(),
                        "entry_utc": r.entry_utc, "outcome": r.outcome, "R": float(r.r_exit), "tp_r": tp / sl,
                        "res": w["res"], "match": bool(match), "in_entry_bar": bool(in_entry_bar),
                        "events": {} if in_entry_bar else w["events"], "cross": {} if in_entry_bar else w["cross"],
                        "dur_min": (r.exit_utc - r.entry_utc).total_seconds() / 60, "atr1_R": atr1 / sl,
                        **pre_feats(b, i0, sgn)})
    return pd.DataFrame(out)


def replay_rows() -> pd.DataFrame:
    d = pd.read_parquet(HERE.parent / "data/dc_m1_trades.parquet")
    m = pd.read_parquet(HERE.parent / "data/nas100_m1.parquet")
    b = C.Bars(*(m[k].to_numpy(float) for k in ("open", "high", "low", "close", "vol")))
    d = d[d.why.isin(["TP", "SL"])]
    out = []
    for r in d.itertuples():
        k, je = int(r.k_ent), int(r.j_exit)
        atr1 = C.atr_pre(b, k)
        vmed = float(np.median(b.v[max(0, k - 60):k]))
        w = C.walk(b, k, je + 1, float(r.entry_px), 1, float(r.sl_pts), float(r.tp_pts), atr1, vmed)
        out.append({"pid": f"{r.fam}{k}", "grp": f"REPLAY {r.fam}", "day": r.day, "period": r.split,
                    "year": r.year, "outcome": r.why, "R": float(r.R), "tp_r": r.tp_pts / r.sl_pts, "res": w["res"],
                    "match": w["res"] == r.why and w["j_res"] == je, "events": w["events"], "cross": w["cross"],
                    "atr1_R": atr1 / r.sl_pts, **pre_feats(b, k, 1)})
    return pd.DataFrame(out)


def auc(x: np.ndarray, y: np.ndarray) -> float:
    ok = ~np.isnan(x)
    x, y = x[ok], y[ok]
    if y.sum() == 0 or y.sum() == len(y):
        return np.nan
    r = pd.Series(x).rank().to_numpy()
    n1 = y.sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1)))


def pre_table(rows: pd.DataFrame, label: str, period_col: str) -> list[dict]:
    out = []
    y = (rows.outcome == "SL").to_numpy(int)
    for f in ("P1_max_rng15", "P2_mov15", "P3_mov5", "P4_last_rng", "P5_vol15"):
        if f not in rows:
            continue
        x = rows[f].to_numpy(float)
        d = {"grup": label, "ozellik": f, "n": int((~np.isnan(x)).sum()), "AUC_SL": round(auc(x, y), 3)}
        try:
            q = pd.qcut(rows[f], 3, labels=["alt", "orta", "ust"])
            sr = rows.assign(q=q).groupby("q", observed=True).apply(lambda g: (g.outcome == "SL").mean())
            d.update({f"SL_{k}": round(v, 3) for k, v in sr.items()})
            d["ust-alt"] = round(sr.get("ust", np.nan) - sr.get("alt", np.nan), 3)
            for pn, g in rows.assign(q=q).groupby(period_col):
                s2 = g.groupby("q", observed=True).apply(lambda h: (h.outcome == "SL").mean())
                d[f"ust-alt_{pn}"] = round(s2.get("ust", np.nan) - s2.get("alt", np.nan), 3)
                # en kötü tertili (tam örneklemde SL'si yüksek olan uç) engelle: ΔR = -ΣR(o tertil)
                worst = "ust" if d["ust-alt"] > 0 else "alt"
                d[f"engelle_{worst}_dR_{pn}"] = round(-g.loc[g.q == worst, "R"].sum(), 2)
        except ValueError:
            pass
        out.append(d)
    return out


def main() -> None:
    live = live_rows()
    live.to_pickle(RES / "live_rows.pkl")
    ok = live[live.get("skip").isna()] if "skip" in live else live
    print("canlı: toplam", len(live), "bar_yok", int(live.get("skip").notna().sum()) if "skip" in live else 0,
          "uyum", round(ok.match.mean(), 3), "giriş barında biten", int(ok.in_entry_bar.sum()))
    ok = ok[ok.match].copy()
    in_tab, pre_tab = [], []
    groups = [(g, ok[ok.grp == g]) for g in ORDER] + [("HAVUZ kalan", ok[~ok.grp.isin(ORDER)]), ("HAVUZ tüm canlı", ok)]
    for g, rows in groups:
        rows = rows.sort_values("entry_utc").copy()
        med = rows.entry_utc.iloc[len(rows) // 2] if len(rows) else None
        rows["period"] = np.where(rows.entry_utc < med, "A", "B") if len(rows) else []
        in_tab += C.summarize(rows, g, periods=["A", "B"])
        pre_tab += pre_table(rows, g, "period")
    rep = replay_rows()
    rep.to_pickle(RES / "replay_rows.pkl")
    print("replay: ", len(rep), "uyum", round(rep.match.mean(), 3))
    rep = rep[rep.match]
    for g, rows in [("REPLAY DC", rep[rep.grp == "REPLAY DC"]), ("REPLAY RE", rep[rep.grp == "REPLAY RE"]),
                    ("REPLAY DC+RE", rep)]:
        in_tab += C.summarize(rows, g, periods=["TRAIN", "VAL", "OOS"])
        pre_tab += pre_table(rows, g, "period")
    pd.DataFrame(in_tab).to_csv(RES / "h_in.csv", index=False)
    pd.DataFrame(pre_tab).to_csv(RES / "h_pre.csv", index=False)
    print("yazıldı", RES)


if __name__ == "__main__":
    main()

"""SH-01 EK-1 (ön kayıt PROTOCOL.md §EK-1, s01 sonuçlarından sonra yazıldı → bulgular 'sonradan' sayılır):
(1) SL anatomisi: SL'yi vuran mum büyüklüğü, işlem içi en büyük aleyhte mum, SL/TP'de büyük mum sıklığı
(2) K (tek büyük aleyhte mum) platosu k 2,5…8 × çıkış gecikmesi 1/2/5 bar, replay DC/RE yıl yıl + canlı havuz
(3) düzeltilmiş derinlik plasebosu (yalnız o ana kadar olay yok koşulu, geleceğe bakmaz)
(4) H-PRE geçen 3 hücre için etiket permütasyonu + Holm (70 test)
"""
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
KS = [2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 8.0]
LAGS = [1, 2, 5]


def replay_bars():
    m = pd.read_parquet(HERE.parent / "data/nas100_m1.parquet")
    return C.Bars(*(m[k].to_numpy(float) for k in ("open", "high", "low", "close", "vol"))), m


def path_scan(b, i_start, j_res, e0, sgn, sl, atr1):
    """i_start..j_res-1 açık barlar: aleyhte gövde/ATR1 dizisi, s dizisi; j_res barının aleyhte aralığı."""
    js = np.arange(i_start, j_res)
    adv = sgn * (b.o[js] - b.c[js]) / atr1 if len(js) else np.array([])
    s = sgn * (b.c[js] - e0) / sl if len(js) else np.array([])
    if sgn > 0:
        hit_rng = (b.o[j_res] - b.l[j_res]) / atr1
    else:
        hit_rng = (b.h[j_res] - b.o[j_res]) / atr1
    return js, adv, s, hit_rng


def build(rows: pd.DataFrame, bars_of, meta_of) -> pd.DataFrame:
    out = []
    for r in rows.itertuples():
        b = bars_of(r)
        i_start, j_res, e0, sgn, sl, atr1, exit_fn = meta_of(r)
        if j_res is None or atr1 <= 0 or j_res <= i_start:
            continue
        js, adv, s, hit_rng = path_scan(b, i_start, j_res, e0, sgn, sl, atr1)
        d = {"pid": r.pid, "grp": r.grp, "day": r.day, "period": r.period, "year": getattr(r, "year", None),
             "outcome": r.outcome, "R": r.R, "tp_r": r.tp_r, "dur": j_res - i_start,
             "max_adv_body": float(adv.max()) if len(adv) else 0.0, "hit_bar_adv_rng": float(hit_rng)}
        for k in KS:
            idx = np.flatnonzero(adv >= k)
            if len(idx):
                i = int(idx[0]); j = int(js[i])
                d[f"K{k}_s"] = float(s[i]); d[f"K{k}_t"] = i
                for lag in LAGS:
                    jj = j + lag
                    if jj < j_res:           # çıkış barı hâlâ işlem açıkken
                        d[f"K{k}_cut{lag}"] = sgn * (exit_fn(jj) - e0) / sl
                    else:                    # işlem o arada kendiliğinden bitti → kesme = gerçek sonuç
                        d[f"K{k}_cut{lag}"] = r.R
        # düzeltilmiş plasebo için: her seviyeyi ilk geçiş anı ve o ana kadar K3 olayı var mı
        for L in C.LEVELS:
            idx = np.flatnonzero(s <= L)
            if len(idx):
                i = int(idx[0])
                d[f"cross{L}"] = i
        out.append(d)
    return pd.DataFrame(out)


def k_table(df: pd.DataFrame, label: str, per_col: str) -> list[dict]:
    rows = []
    for k in KS:
        sub = df[df[f"K{k}_s"].notna()] if f"K{k}_s" in df else df.iloc[0:0]
        if sub.empty:
            continue
        p0 = np.array([C.p_mart(s, t) for s, t in zip(sub[f"K{k}_s"], sub.tp_r)])
        sl = (sub.outcome == "SL").to_numpy(int)
        d = {"grup": label, "k": k, "n_olay": len(sub), "olay_pay": round(len(sub) / len(df), 3),
             "olay_SL": round(sl.mean(), 3), "P0": round(p0.mean(), 3), "fazla_SL": round(sl.mean() - p0.mean(), 3)}
        for lag in LAGS:
            dl = (sub[f"K{k}_cut{lag}"] - sub.R).to_numpy()
            m, p, lo = C.boot_p(dl, sub.day.to_numpy())
            d[f"dR_lag{lag}"] = round(m, 3); d[f"P_lag{lag}"] = round(p, 3)
            d[f"topR_lag{lag}"] = round(dl.sum(), 1)
        dl1 = sub[f"K{k}_cut1"] - sub.R
        for pn, g in dl1.groupby(sub[per_col]):
            d[f"dR_{pn}"] = round(g.mean(), 3)
        rows.append(d)
    return rows


def corrected_placebo(df: pd.DataFrame, k: float = 3.0) -> dict:
    """Seviye L'yi ilk kapanışla geçtiği anda: o ana kadar (dahil) K olayı olmuş işlemler vs olmamış işlemler SL payı."""
    diffs, ws = [], []
    for L in C.LEVELS:
        c = f"cross{L}"
        if c not in df:
            continue
        sub = df[df[c].notna()]
        had = sub[f"K{k}_t"].notna() & (sub[f"K{k}_t"] <= sub[c])
        a, bq = sub[had], sub[~had]
        if len(a) < 10 or len(bq) < 10:
            continue
        diffs.append((a.outcome == "SL").mean() - (bq.outcome == "SL").mean()); ws.append(len(a))
    return {"k": k, "fark": round(float(np.average(diffs, weights=ws)), 3) if ws else None, "n": int(sum(ws))}


def main() -> None:
    rep = pd.read_pickle(RES / "replay_rows.pkl")
    rep = rep[rep.match]
    bars, m = replay_bars()
    trades = pd.read_parquet(HERE.parent / "data/dc_m1_trades.parquet")
    trades = trades[trades.why.isin(["TP", "SL"])].copy()
    trades["pid"] = trades.fam + trades.k_ent.astype(int).astype(str)
    tmap = trades.set_index("pid")
    rep = rep.merge(tmap[["k_ent", "j_exit", "entry_px", "sl_pts"]], left_on="pid", right_index=True)

    def meta_rep(r):
        k = int(r.k_ent)
        return k, int(r.j_exit), float(r.entry_px), 1, float(r.sl_pts), C.atr_pre(bars, k), (lambda j: bars.o[j])
    R = build(rep, lambda r: bars, meta_rep)
    R.to_pickle(RES / "s02_replay.pkl")

    live = pd.read_pickle(RES / "live_rows.pkl")
    live = live[live.get("skip").isna() & live.match.fillna(False) & ~live.in_entry_bar.fillna(False)].copy()
    lt = pd.read_csv(ROOT / "output/islem_otopsi/2026-12-01_2215_all/islemler.csv").set_index("pid")
    SPR = {"NDX.INDX": 1.5, "GDAXI.INDX": 1.5, "USOIL.FOREX": 0.03, "XAUUSD": 0.3}
    cache = {}
    for sym in live.symbol.unique():
        g = lt[lt.symbol == sym]
        raw = D.load_bars_raw(sym, pd.Timestamp(g.entry_utc.min()) - pd.Timedelta(days=1),
                              pd.Timestamp(g.exit_utc.max()) + pd.Timedelta(hours=2))
        bb = D.normalize_snapshot_clock(raw)
        cache[sym] = (bb.index, C.Bars(*(bb[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))))
    live["period"] = np.where(pd.to_datetime(live.entry_utc) < pd.Timestamp("2026-09-15", tz="UTC"), "A_≤09-14", "B_≥09-15")

    def meta_live(r):
        idx, b = cache[r.symbol]
        t = lt.loc[r.pid]
        sgn = 1 if t.direction == "BUY" else -1
        e0 = float(t.open_price); sl = abs(e0 - t.sl0); tp = abs(t.tp0 - e0); spr = SPR[r.symbol]
        i0 = int(idx.searchsorted(pd.Timestamp(t.entry_utc).floor("min")))
        ie = int(idx.searchsorted(pd.Timestamp(t.exit_utc).floor("min")))
        e_eff = e0 - spr if sgn < 0 else e0
        S = e_eff - sgn * sl; T = e_eff + sgn * tp
        j_res = None
        for j in range(i0 + 1, min(ie + 3, len(idx))):
            if (sgn > 0 and (b.l[j] <= S or b.h[j] >= T)) or (sgn < 0 and (b.h[j] >= S or b.l[j] <= T)):
                j_res = j; break
        return i0 + 1, j_res, e0, sgn, sl, C.atr_pre(b, i0), (lambda j, s=sgn, bb=b, sp=spr: bb.o[j] + (sp if s < 0 else 0))
    L = build(live, lambda r: cache[r.symbol][1], meta_live)
    L.to_pickle(RES / "s02_live.pkl")

    # (1) anatomi
    an = []
    for lab, df in [("REPLAY DC", R[R.grp == "REPLAY DC"]), ("REPLAY RE", R[R.grp == "REPLAY RE"])] + \
            [(g, L[L.grp == g]) for g in L.grp.value_counts().index[:12]] + [("CANLI havuz", L)]:
        for oc in ("SL", "TP"):
            s = df[df.outcome == oc]
            if s.empty:
                continue
            an.append({"grup": lab, "sonuc": oc, "n": len(s),
                       "isabet_mumu_med_ATR": round(s.hit_bar_adv_rng.median(), 2) if oc == "SL" else None,
                       "isabet_mumu≥3ATR_pay": round((s.hit_bar_adv_rng >= 3).mean(), 3) if oc == "SL" else None,
                       "max_aleyhte_govde_med": round(s.max_adv_body.median(), 2),
                       "K3_gormus_pay": round((s.max_adv_body >= 3).mean(), 3),
                       "K5_gormus_pay": round((s.max_adv_body >= 5).mean(), 3),
                       "sure_med_dk": float(s.dur.median())})
    pd.DataFrame(an).to_csv(RES / "s02_anatomi.csv", index=False)

    # (2) K platosu
    kt = []
    kt += k_table(R[R.grp == "REPLAY DC"], "REPLAY DC", "period")
    kt += k_table(R[R.grp == "REPLAY RE"], "REPLAY RE", "period")
    kt += k_table(R, "REPLAY DC+RE", "period")
    kt += k_table(L, "CANLI havuz", "period")
    for g in ["NDX VIXREG SELL", "USOIL MOMSR BUY", "XAUUSD DECIDER BUY"]:
        kt += k_table(L[L.grp == g], g, "period")
    pd.DataFrame(kt).to_csv(RES / "s02_K_plato.csv", index=False)
    yy = []
    for k in (3.0, 4.0):
        for lab, df in [("DC", R[R.grp == "REPLAY DC"]), ("RE", R[R.grp == "REPLAY RE"])]:
            sub = df[df[f"K{k}_s"].notna()]
            yy.append((sub[f"K{k}_cut1"] - sub.R).groupby(sub.year).sum().round(2).rename(f"{lab} K{k}"))
    pd.concat(yy, axis=1).to_csv(RES / "s02_K_yil.csv")

    # (3) düzeltilmiş plasebo
    pl = []
    for lab, df in [("REPLAY DC", R[R.grp == "REPLAY DC"]), ("REPLAY RE", R[R.grp == "REPLAY RE"]), ("CANLI havuz", L)]:
        for k in (3.0, 4.0):
            pl.append({"grup": lab, **corrected_placebo(df, k)})
    pd.DataFrame(pl).to_csv(RES / "s02_plasebo_duzeltilmis.csv", index=False)

    # (4) H-PRE permütasyon
    live_all = pd.read_pickle(RES / "live_rows.pkl")
    live_all = live_all[live_all.get("skip").isna() & live_all.match.fillna(False)].copy()
    rng = np.random.default_rng(11)
    perm = []
    for g, f in [("NDX VIXREG SELL", "P5_vol15"), ("XAUUSD DECIDER BUY", "P2_mov15"), ("HAVUZ kalan", "P3_mov5")]:
        order = ["NDX VIXREG SELL", "NDX DAYCOMBO BUY", "USOIL MOMSR BUY", "NDX REENTRY BUY", "GDAXI CHREV BUY",
                 "GDAXI MOMSR BUY", "USOIL MOMSR SELL", "GDAXI CHREV SELL", "NDX CHREV SELL", "NDX CHREV BUY",
                 "NDX MOMSR BUY", "XAUUSD DECIDER BUY"]
        sub = live_all[~live_all.grp.isin(order)] if g == "HAVUZ kalan" else live_all[live_all.grp == g]
        sub = sub[sub[f].notna()]
        q = pd.qcut(sub[f], 3, labels=False).to_numpy()
        y = (sub.outcome == "SL").to_numpy(int)
        stat = abs(y[q == 2].mean() - y[q == 0].mean())
        null = np.array([abs((yy := rng.permutation(y))[q == 2].mean() - yy[q == 0].mean()) for _ in range(5000)])
        p = float((null >= stat).mean())
        perm.append({"grup": g, "ozellik": f, "n": len(sub), "ust-alt_abs": round(stat, 3), "perm_p": round(p, 4),
                     "holm_70_esik_en_kucuk": round(0.05 / 70, 5)})
    pd.DataFrame(perm).to_csv(RES / "s02_pre_perm.csv", index=False)
    print("bitti")


if __name__ == "__main__":
    main()

"""HV EK-2: DAX / XAU / USOIL — canlı işlemler + uzun geçmiş sentetik braket (PROTOCOL.md EK-2)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hv_build import ROOT, SH, C, D, RES, seasonal, trade_rows, MET  # noqa: E402
import hv_analiz as A  # noqa: E402

LIVE_CSV = ROOT / "output/islem_otopsi/2026-12-01_2215_all/islemler.csv"
SPR = {"GDAXI.INDX": 1.5, "USOIL.FOREX": 0.03, "XAUUSD": 0.3}
GEO = {"GDAXI.INDX": (2.03, 0.60, range(7, 16)), "USOIL.FOREX": (2.83, 0.88, range(12, 20)),
       "XAUUSD": (1.51, 0.67, range(1, 21))}
SRC = {"GDAXI.INDX": [("MT5 GER40", ROOT / "veri_merkezi/data/mt5_m1/GER40.parquet"),
                      ("Duka DAX", ROOT / "research/fibo_altin_bolge_20261116/cache/DAX_1m_raw.parquet")],
       "USOIL.FOREX": [("MT5 SpotCrude", ROOT / "veri_merkezi/data/mt5_m1/SpotCrude.parquet")],
       "XAUUSD": [("Duka XAU", ROOT / "research/fibo_altin_bolge_20261116/cache/XAU_1m_raw.parquet")]}
MAX_HOLD = 480


def load_1m(p: Path) -> pd.DataFrame:
    d = pd.read_parquet(p, columns=["t", "open", "high", "low", "close", "vol"]).sort_values("t").drop_duplicates("t")
    day = d.t // 86400
    step = d.t.diff().groupby(day).transform("median")
    return d[step == 60].reset_index(drop=True)


def atr5(t, h, l, c) -> np.ndarray:
    """Her 1m bar için son TAMAMLANMIŞ 5m barın ATR14'ü (nedensel)."""
    b = t // 300
    g = pd.DataFrame({"b": b, "h": h, "l": l, "c": c}).groupby("b").agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    pc = g.c.shift(1)
    tr = np.maximum(g.h - g.l, np.maximum((g.h - pc).abs(), (g.l - pc).abs()))
    a = tr.rolling(14, min_periods=10).mean()
    done = a.shift(1)                                   # bar b sırasında yalnız b-1'e kadar tamam
    return done.reindex(b).to_numpy()


def synthetic(sym: str, label: str, path: Path) -> pd.DataFrame:
    d = load_1m(path)
    t = d.t.to_numpy(np.int64)
    o, h, l, c, v = (d[k].to_numpy(float) for k in ("open", "high", "low", "close", "vol"))
    vs = seasonal(t, v, 1)
    a5 = atr5(t, h, l, c)
    k_sl, rr, hours = GEO[sym]
    bars = C.Bars(o, h, l, c, v)
    hr = (t // 3600) % 24
    mins = (t // 60) % 60
    dow = pd.to_datetime(t, unit="s").dayofweek.to_numpy()
    cand = np.flatnonzero((mins == 0) & np.isin(hr, list(hours)) & (dow < 5))
    out = []
    for i in cand:
        k = i + 1
        if k >= len(t) - 2 or t[k] - t[i] != 60 or not np.isfinite(a5[k]) or a5[k] <= 0 or k < 100:
            continue
        sl = k_sl * a5[k]; tp = rr * sl
        end = min(len(t), k + MAX_HOLD)
        yr = pd.Timestamp(int(t[k]), unit="s").year
        per = "TRAIN" if yr <= 2022 else ("VAL" if yr <= 2024 else "OOS")
        for sgn in (1, -1):
            e0 = o[k]
            S, T = e0 - sgn * sl, e0 + sgn * tp
            hs = (l[k:end] <= S) if sgn > 0 else (h[k:end] >= S)
            ht = (h[k:end] >= T) if sgn > 0 else (l[k:end] <= T)
            anyh = hs | ht
            if not anyh.any():
                continue
            off = int(np.argmax(anyh)); j = k + off
            if t[j] - t[k] > MAX_HOLD * 60 * 3:        # hafta sonu / boşluk üstünden çözülen
                continue
            res = "SL" if hs[off] else "TP"
            tr = {"pid": f"{label}{i}{sgn}", "grp": f"{label} {'BUY' if sgn > 0 else 'SELL'}",
                  "day": pd.Timestamp(int(t[k]), unit="s").date().isoformat(), "period": per, "year": yr,
                  "outcome": res, "R": -1.0 if res == "SL" else rr, "tp_r": rr, "src": label, "i_first": k, "j_res": j,
                  "e0": e0, "sgn": sgn, "sl": sl, "atr1": C.atr_pre(bars, k)}
            out += trade_rows(o, h, l, c, vs, tr, lambda jj: o[jj])
    return pd.DataFrame(out)


def live(sym: str) -> pd.DataFrame:
    lr = pd.read_pickle(SH / "results/live_rows.pkl")
    lr = lr[lr.get("skip").isna() & lr.match.fillna(False) & (lr.symbol == sym)]
    lt = pd.read_csv(LIVE_CSV).set_index("pid")
    raw = D.load_bars_raw(sym, pd.Timestamp("2026-05-01", tz="UTC"), pd.Timestamp("2026-12-02", tz="UTC"))
    bb = D.normalize_snapshot_clock(raw)
    t = (bb.index.asi8 // 10**9).astype(np.int64)
    o, h, l, c, v = (bb[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    vs = seasonal(t, v, 1); bars = C.Bars(o, h, l, c, v); spr = SPR[sym]
    out = []
    for r in lr.itertuples():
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
        tr = {"pid": r.pid, "grp": r.grp, "day": r.day, "period": per, "year": 2026, "outcome": r.outcome, "R": r.R,
              "tp_r": tp / sl, "src": "CANLI", "i_first": i0 + 1, "j_res": j_res, "e0": e0, "sgn": sgn, "sl": sl,
              "atr1": C.atr_pre(bars, i0)}
        out += trade_rows(o, h, l, c, vs, tr, lambda j, s=sgn: o[j] + (spr if s < 0 else 0.0))
    return pd.DataFrame(out)


def main() -> None:
    allA, allB, allM = [], [], []
    for sym in ("GDAXI.INDX", "XAUUSD", "USOIL.FOREX"):
        L = live(sym); L.to_pickle(RES / f"hv2_canli_{sym}.pkl")
        srcs = []
        for label, p in SRC[sym]:
            S = synthetic(sym, label, p); S.to_pickle(RES / f"hv2_{label.replace(' ', '_')}.pkl")
            srcs.append((label, S))
            print(sym, label, S.shape, (S[S.pencere == 'TUM'].outcome == 'SL').mean().round(3), flush=True)
        main_label, M = srcs[0]
        allA += A.a_table(M, main_label)
        for lab, S in srcs[1:]:
            allA += A.a_table(S, lab)
        allA += A.a_table(L, f"CANLI {sym}")
        for g in L.grp.value_counts()[lambda s: s >= 60].index:
            allA += A.a_table(L[L.grp == g], g)
        B = A.b_table(M, main_label, ["TRAIN", "VAL", "OOS"], "TRAIN")
        sec = srcs[1] if len(srcs) > 1 else (f"CANLI {sym}", L)
        Bs = A.b_table(sec[1], sec[0], ["TRAIN", "VAL", "OOS"] if sec[0] != f"CANLI {sym}" else ["A", "B"], None)
        Bl = A.b_table(L, f"CANLI {sym}", ["A", "B"], None)
        mt = pd.DataFrame(B)
        pv = mt.p_kor.sort_values()
        mt.loc[pv.index, "p_holm"] = np.minimum(1, np.maximum.accumulate(pv.to_numpy() * (len(pv) - np.arange(len(pv)))))
        sd = pd.DataFrame(Bs).set_index(["k", "olcu"])["fazla_ust_eksi_alt"]
        ld = pd.DataFrame(Bl).set_index(["k", "olcu"])
        mt["uc_donem"] = mt.apply(lambda r: all(pd.notna(r[c]) and np.sign(r[c]) == np.sign(r.fazla_ust_eksi_alt) and abs(r[c]) >= 0.03
                                                for c in ["fark_TRAIN", "fark_VAL", "fark_OOS"]), axis=1)
        mt["ikinci_kaynak_ayni"] = [np.sign(sd.get((r.k, r.olcu), np.nan)) == np.sign(r.fazla_ust_eksi_alt) for r in mt.itertuples()]
        mt["canli_iki_yari"] = [bool((r.k, r.olcu) in ld.index and all(np.sign(ld.loc[(r.k, r.olcu), ["fark_A", "fark_B"]].astype(float))
                                                                        == np.sign(r.fazla_ust_eksi_alt))) for r in mt.itertuples()]
        mt["kes_uc_donem_arti"] = (mt[["dR_TRAIN", "dR_VAL", "dR_OOS"]] > 0).all(axis=1)
        mt["gecti"] = mt.uc_donem & mt.ikinci_kaynak_ayni & mt.canli_iki_yari & (mt.p_holm < 0.05)
        mt["sembol"] = sym
        allB += [mt, pd.DataFrame(Bs).assign(sembol=sym), pd.DataFrame(Bl).assign(sembol=sym)]
        allM.append(A.model_table(M).assign(sembol=sym, kaynak=main_label))
        print(sym, "geçen", int(mt.gecti.sum()), "| üç dönem", int(mt.uc_donem.sum()), "| +2. kaynak",
              int((mt.uc_donem & mt.ikinci_kaynak_ayni).sum()), "| +canlı", int((mt.uc_donem & mt.ikinci_kaynak_ayni & mt.canli_iki_yari).sum()),
              "| Holm<0,05", int((mt.p_holm < 0.05).sum()), "| kes üç dönem artı", int(mt.kes_uc_donem_arti.sum()), flush=True)
    pd.DataFrame(allA).to_csv(RES / "hv2_A_geriye.csv", index=False)
    pd.concat(allB).to_csv(RES / "hv2_B_ilk_k.csv", index=False)
    pd.concat(allM).to_csv(RES / "hv2_model.csv", index=False)
    print(pd.concat(allM).to_string(index=False))


if __name__ == "__main__":
    main()

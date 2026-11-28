"""İS — NQ "günün tepesi/dibi ilk saatte" iddiası: yeniden üretim, şans tabanı, P1 işlem kuralı.

Ön kayıt: ../PROTOCOL.md. Çalıştırma: .venv/bin/python research/ilk_saat_ucu_20261128/src/is_lab.py
Çıktı: ../results/*.csv, ../results/ozet.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / "results"
NY = "America/New_York"

MT5_PATH = ROOT / "research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet"
DUKA_PATH = ROOT / "research/nom_20261113/data/ndx_1m_v3_duka.parquet"
NQ_PATH = ROOT / "research/ndx_tf_yapilandirma_20261117/out/ek/NQ_kalibre.parquet"
VIX_PATH = ROOT / "research/triple_rsi_20261128/data/VIX_adj.csv"

RTH_MIN = 390                 # 09:30–16:00
IS_MIN = 60                   # ilk saat
TRIG_END_MIN = 330            # 15:00 → tetik 10:30–14:59
MIN_BARS_1M, MIN_BARS_5M = 370, 74
CURVE_MIN = (15, 30, 60, 90, 120)
N_SHUFFLE = 200
N_PLACEBO = 50
N_BOOT = 10_000
VIX_TH = 18.4
NQ_TICK = 0.25
TEST_START = pd.Timestamp("2022-01-01").date()
RNG = np.random.default_rng(20261128)


# ── veri ────────────────────────────────────────────────────────────────────
def _rth(df: pd.DataFrame, step: int) -> pd.DataFrame:
    """UTC epoch `t` → NY; yalnız RTH barları; `off` = 09:30'dan dakika."""
    ny = pd.to_datetime(df["t"], unit="s", utc=True).dt.tz_convert(NY)
    off = (ny.dt.hour * 60 + ny.dt.minute) - (9 * 60 + 30)
    df = df.assign(date=ny.dt.date, off=off.values)
    df = df[(df.off >= 0) & (df.off < RTH_MIN) & (df.off % step == 0)]
    return df.reset_index(drop=True)


def load_feed(name: str) -> tuple[pd.DataFrame, int]:
    if name == "MT5":
        d = pd.read_parquet(MT5_PATH, columns=["t", "open", "high", "low", "close", "spr", "seg"])
        d = d[d.seg >= 3].drop(columns="seg")
        return _rth(d, 1), 1
    if name == "DUKA":
        d = pd.read_parquet(DUKA_PATH, columns=["t", "open", "high", "low", "close", "spr"])
        return _rth(d, 1), 1
    d = pd.read_parquet(NQ_PATH, columns=["t", "open", "high", "low", "close"])
    d["spr"] = 0.0
    return _rth(d, 5), 5


def to_5m(df: pd.DataFrame) -> pd.DataFrame:
    g = df.assign(b=df.off // 5).groupby(["date", "b"], sort=True)
    out = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                close=("close", "last"), spr=("spr", "mean"), n=("off", "size")).reset_index()
    out["off"] = out.b * 5
    return out


def days(df: pd.DataFrame, step: int) -> dict:
    need = MIN_BARS_1M if step == 1 else MIN_BARS_5M
    res = {}
    for dt, g in df.groupby("date", sort=True):
        if len(g) < need or g.off.iloc[0] != 0:
            continue
        res[dt] = g
    return res


# ── istatistik ──────────────────────────────────────────────────────────────
def extreme_offsets(g: pd.DataFrame) -> dict:
    h, l, off = g.high.values, g.low.values, g.off.values
    ih, il = int(np.argmax(h)), int(np.argmin(l))
    ih_last = len(h) - 1 - int(np.argmax(h[::-1]))
    il_last = len(l) - 1 - int(np.argmin(l[::-1]))
    return {"hi_off": off[ih], "lo_off": off[il], "hi_off_last": off[ih_last], "lo_off_last": off[il_last]}


def stat_table(dd: dict) -> pd.DataFrame:
    rows = [{"date": d, **extreme_offsets(g)} for d, g in dd.items()]
    t = pd.DataFrame(rows)
    t["hi_is"] = t.hi_off < IS_MIN
    t["lo_is"] = t.lo_off < IS_MIN
    t["s1"] = t.hi_is | t.lo_is
    t["s2"] = t.hi_is & t.lo_is
    t["s1_last"] = (t.hi_off_last < IS_MIN) | (t.lo_off_last < IS_MIN)
    t["year"] = pd.to_datetime(t.date).dt.year
    return t


def shuffle_base(dd5: dict) -> pd.Series:
    """B-KAR: günün 5m barlarının (h-o, l-o, c-o) göreli hareketleri karıştırılır, yol yeniden kurulur."""
    out = {}
    for d, g in dd5.items():
        o = g.open.values
        rel = np.stack([g.high.values - o, g.low.values - o, g.close.values - o], 1)
        n = len(rel)
        is_n = int((g.off.values < IS_MIN).sum())
        hits = 0
        for _ in range(N_SHUFFLE):
            p = rel[RNG.permutation(n)]
            base = np.concatenate([[0.0], np.cumsum(p[:-1, 2])])
            hi, lo = base + p[:, 0], base + p[:, 1]
            hits += (np.argmax(hi) < is_n) or (np.argmin(lo) < is_n)
        out[d] = hits / N_SHUFFLE
    return pd.Series(out)


def rw_base(n_days: int = 200_000, chunk: int = 20_000) -> dict:
    """B-RW: 390 adımlı rastgele yürüyüş (1m), uç ilk 60 adımda mı."""
    s1 = s2 = 0
    for _ in range(n_days // chunk):
        x = np.cumsum(RNG.standard_normal((chunk, RTH_MIN)), axis=1)
        hi, lo = np.argmax(x, 1) < IS_MIN, np.argmin(x, 1) < IS_MIN
        s1 += int((hi | lo).sum()); s2 += int((hi & lo).sum())
    return {"S1": s1 / n_days, "S2": s2 / n_days}


# ── P1 işlem kuralı ─────────────────────────────────────────────────────────
def _exit(o, h, l, c, spr, i0, d, stop, k):
    """i0 girişten itibaren stop/kapanış. Bid besleme: AL bid'de çıkar, SAT ask'te (bid+spr) kapatır."""
    if d > 0:
        hit = np.nonzero(l[i0:] <= stop)[0]
        if len(hit):
            i = i0 + hit[0]
            return min(stop, o[i]) if i > i0 else stop
        return c[-1]
    ask_h = h[i0:] + k * spr[i0:]
    hit = np.nonzero(ask_h >= stop)[0]
    if len(hit):
        i = i0 + hit[0]
        return max(stop, o[i] + k * spr[i]) if i > i0 else stop
    return c[-1] + k * spr[-1]


def trade_day(g: pd.DataFrame, step: int, k: float, nq: bool, stop_mode: str = "opp",
              tp_r: float | None = None, placebo: bool = False):
    o, h, l, c = (g[x].values for x in ("open", "high", "low", "close"))
    spr = g.spr.values if not nq else np.zeros(len(o))
    off = g.off.values
    is_m = off < IS_MIN
    H, L = h[is_m].max(), l[is_m].min()
    win = np.where((off >= IS_MIN) & (off < TRIG_END_MIN))[0]
    trig = d = None
    for i in win:
        if c[i] > H:
            trig, d = i, 1; break
        if c[i] < L:
            trig, d = i, -1; break
    if trig is None or trig + 1 >= len(o):
        return None
    slip = NQ_TICK if nq else 0.0

    def one(ie: int, stop_dist: float | None):
        if d > 0:
            entry = o[ie] + k * spr[ie] + slip
            stop = (L if stop_mode == "opp" else (H + L) / 2) if stop_dist is None else entry - stop_dist
        else:
            entry = o[ie] - slip
            stop = (H if stop_mode == "opp" else (H + L) / 2) if stop_dist is None else entry + stop_dist
        risk = (entry - stop) * d
        if risk <= 0:
            return None
        if tp_r is not None:
            tgt = entry + d * tp_r * risk
            for i in range(ie, len(o)):
                if (d > 0 and l[i] <= stop) or (d < 0 and h[i] + k * spr[i] >= stop):
                    return (-1.0 - slip / risk, risk)
                if (d > 0 and h[i] >= tgt) or (d < 0 and l[i] + k * spr[i] <= tgt):
                    return (tp_r, risk)
            px = c[-1] if d > 0 else c[-1] + k * spr[-1]
        else:
            px = _exit(o, h, l, c, spr, ie, d, stop, k)
        px = px - slip * d
        return (px - entry) * d / risk, risk

    r = one(trig + 1, None)
    if r is None:
        return None
    R, risk = (r if isinstance(r, tuple) else (r, None))
    row = {"dir": d, "R": R, "trig_off": off[trig], "risk_pts": risk, "is_rng": H - L}
    if placebo and risk is not None:
        cand = np.where((np.arange(len(o)) > trig) & (off < TRIG_END_MIN))[0]
        if len(cand):
            pr = []
            for ie in RNG.choice(cand, N_PLACEBO):
                x = one(int(ie), risk)
                if x is not None:
                    pr.append(x[0] if isinstance(x, tuple) else x)
            row["R_plc"] = float(np.mean(pr)) if pr else np.nan
    return row


def run_p1(dd: dict, step: int, nq: bool, k: float = 1.0, **kw) -> pd.DataFrame:
    rows = []
    for dt, g in dd.items():
        r = trade_day(g, step, k, nq, **kw)
        if r is not None:
            rows.append({"date": dt, **r})
    return pd.DataFrame(rows)


def boot_p(x: np.ndarray) -> float:
    if len(x) < 5:
        return float("nan")
    m = RNG.choice(x, (N_BOOT, len(x))).mean(1)
    return float((m > 0).mean())


def summarize(t: pd.DataFrame, col: str = "R") -> dict:
    x = t[col].dropna().values
    return {"n": int(len(x)), "ortR": round(float(x.mean()), 4) if len(x) else None,
            "isabet": round(float((x > 0).mean()), 3) if len(x) else None, "P": round(boot_p(x), 3)}


# ── ana akış ────────────────────────────────────────────────────────────────
def main() -> None:
    OUT.mkdir(exist_ok=True)
    vix = pd.read_csv(VIX_PATH, parse_dates=["Date"]).set_index("Date").Close
    vix_prev = vix.shift(1)
    summary: dict = {"RW": rw_base()}
    print("B-RW", summary["RW"])
    yearly, curves, hours = [], [], []
    for name in ("MT5", "DUKA", "NQ"):
        raw, step = load_feed(name)
        dd = days(raw, step)
        dd5 = dd if step == 5 else days(to_5m(raw), 5)
        t1 = stat_table(dd)
        t5 = stat_table(dd5)
        base = shuffle_base(dd5)
        t5["base"] = t5.date.map(base)
        s = {"gun": len(t1), "ilk": str(t1.date.min()), "son": str(t1.date.max()),
             "S1_1m" if step == 1 else "S1": round(t1.s1.mean(), 4),
             "S1_5m": round(t5.s1.mean(), 4), "S1_son_olusum_5m": round(t5.s1_last.mean(), 4),
             "S2_5m": round(t5.s2.mean(), 4), "tepe_IS": round(t5.hi_is.mean(), 4),
             "dip_IS": round(t5.lo_is.mean(), 4), "B_KAR": round(t5.base.mean(), 4)}
        from scipy.stats import binomtest
        s["p_vs_KAR"] = float(binomtest(int(t5.s1.sum()), len(t5), t5.base.mean(), alternative="greater").pvalue)
        for m in CURVE_MIN:
            curves.append({"feed": name, "dk": m,
                           "P_uc": round(((t5.hi_off < m) | (t5.lo_off < m)).mean(), 4)})
        for hb in range(7):
            hours.append({"feed": name, "saat": f"{9 + (hb * 60 + 30) // 60:02d}:{(hb * 60 + 30) % 60:02d}",
                          "P_tepe": round((t5.hi_off // 60 == hb).mean(), 4),
                          "P_dip": round((t5.lo_off // 60 == hb).mean(), 4)})
        y = t5.groupby("year").agg(gun=("s1", "size"), S1=("s1", "mean"), B_KAR=("base", "mean"))
        y["feed"] = name
        yearly.append(y.reset_index())
        s["yil_S1_gt_KAR"] = f"{int((y.S1 > y.B_KAR).sum())}/{len(y)}"

        # P1
        pr = {}
        tr = run_p1(dd, step, name == "NQ", placebo=True)
        tr["test"] = pd.to_datetime(tr.date).dt.date >= TEST_START
        tr["vix"] = vix_prev.reindex(pd.to_datetime(tr.date), method="ffill").values
        tr.to_csv(OUT / f"p1_islemler_{name}.csv", index=False)
        pr["P1_tum"] = summarize(tr)
        pr["P1_KESIF"] = summarize(tr[~tr.test])
        pr["P1_TEST"] = summarize(tr[tr.test])
        pr["P1_TEST_plasebo"] = summarize(tr[tr.test], "R_plc")
        dlt = (tr.R - tr.R_plc)[tr.test].dropna().values
        pr["P1_TEST_fark"] = {"ort": round(float(dlt.mean()), 4) if len(dlt) else None, "P": round(boot_p(dlt), 3)}
        pr["P1_KESIF_plasebo"] = summarize(tr[~tr.test], "R_plc")
        pr["AL_TEST"] = summarize(tr[tr.test & (tr.dir > 0)])
        pr["SAT_TEST"] = summarize(tr[tr.test & (tr.dir < 0)])
        pr["AL_tum"] = summarize(tr[tr.dir > 0]); pr["SAT_tum"] = summarize(tr[tr.dir < 0])
        pr["VIX_ust_tum"] = summarize(tr[tr.vix >= VIX_TH]); pr["VIX_alt_tum"] = summarize(tr[tr.vix < VIX_TH])
        pr["stop_dokunma_orani"] = round(float((tr.R <= -0.99).mean()), 3)
        if name != "NQ":
            st = run_p1(dd, step, False, k=1.5)
            st["test"] = pd.to_datetime(st.date).dt.date >= TEST_START
            pr["P1_TEST_spr15"] = summarize(st[st.test])
        mid = run_p1(dd, step, name == "NQ", stop_mode="mid")
        pr["stop_orta_tum"] = summarize(mid)
        tp2 = run_p1(dd, step, name == "NQ", tp_r=2.0)
        pr["cikis_2R_tum"] = summarize(tp2)
        tr["year"] = pd.to_datetime(tr.date).dt.year
        pr["yil"] = {int(k): round(float(v), 3) for k, v in tr.groupby("year").R.mean().items()}
        s["P1"] = pr
        summary[name] = s
        print(name, json.dumps(s, ensure_ascii=False, default=str, indent=1))
    pd.concat(yearly).to_csv(OUT / "yillik_S1.csv", index=False)
    pd.DataFrame(curves).to_csv(OUT / "egri.csv", index=False)
    pd.DataFrame(hours).to_csv(OUT / "saat_dagilimi.csv", index=False)
    (OUT / "ozet.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()

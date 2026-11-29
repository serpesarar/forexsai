"""gx03.py — GX-03 GERÇEK QQQ GEX duvarları (d−1 kapanış zinciri) × gamma flip rejimi (PROTOCOL.md EK-1).

python research/gex_drift_20261128/src/gx03.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from services.gex_drift_service import compute_profile  # noqa: E402
import gx01  # noqa: E402

G = gx01.G
HERE = Path(__file__).resolve().parents[1]
DATA = ROOT / "research/options_market_data/qqq"
NY = "America/New_York"
MAX_DTE = 35
M = 0.0025
GHOST = (-3.0, 3.0)
import os
YEARS = tuple(int(y) for y in os.getenv("GX_YEARS", "2023-2025").split("-"))
TAG = os.getenv("GX_TAG", "gx03")
COLS = ["date", "expiration", "strike", "type", "open_interest", "implied_volatility", "volume", "last", "mark"]


def load_chains() -> pd.DataFrame:
    parts = [pd.read_parquet(p, columns=COLS) for p in sorted(DATA.glob("options_20*.parquet"))
             if YEARS[0] <= int(p.stem[-4:]) <= YEARS[1]]
    d = pd.concat(parts, ignore_index=True)
    d = d[(d.strike * 2 == np.round(d.strike * 2))]  # standart strike (ayarlı kontratları dışla)
    return d


def walls_for(day_rows: pd.DataFrame, d_prev: str, spot: float) -> dict:
    t0 = datetime.strptime(d_prev, "%Y-%m-%d") + timedelta(hours=16)
    exp = pd.to_datetime(day_rows.expiration) + pd.Timedelta(hours=16)
    hrs = (exp - t0).dt.total_seconds() / 3600
    x = day_rows[(hrs > 1) & (hrs <= MAX_DTE * 24)]
    df = pd.DataFrame({"typ": np.where(x.type.str.lower().str.startswith("c"), "C", "P"), "strike": x.strike.values,
                       "oi": x.open_interest.astype(float).values, "iv": x.implied_volatility.values,
                       "t_years": (hrs[x.index] / (365 * 24)).values})
    prof = compute_profile(df, spot)
    sgn = np.sign((x["last"] - x["mark"]).values)
    flow = sgn * x.volume.values * x["mark"].values * 100
    isc = df.typ.values == "C"
    prof["call_flow"], prof["put_flow"] = float(flow[isc].sum()), float(flow[~isc].sum())
    return prof


def daily_walls() -> pd.DataFrame:
    ch = load_chains()
    u = pd.read_parquet(DATA / "underlying_prices.parquet").set_index("date").close
    rows = []
    for d_prev, g in ch.groupby("date"):
        if d_prev not in u.index:
            continue
        p = walls_for(g, d_prev, float(u[d_prev]))
        if not p.get("ok"):
            continue
        flip = p["gamma_flip"]
        rows.append({"d_prev": d_prev, "spot": float(u[d_prev]), "call_wall": p["call_wall"], "put_wall": p["put_wall"],
                     "flip": flip, "total_gex": p["total_gex"],
                     "regime": None if flip is None else ("above_flip" if u[d_prev] >= flip else "below_flip"),
                     "call_flow": p["call_flow"], "put_flow": p["put_flow"]})
    return pd.DataFrame(rows)


def events(walls: pd.DataFrame) -> pd.DataFrame:
    b = G.ndx_bars()
    x = G._local(b, NY)
    x = x[(x.mn >= 570) & (x.mn <= gx01.SESSION_END)]
    q = gx01.qqq_close()
    wmap = {pd.Timestamp(r.d_prev): r for r in walls.itertuples()}
    days = sorted(wmap)
    rows, prev_k, prev_day = [], None, None
    for d, g in x.groupby("day"):
        ts = pd.Timestamp(d)
        mn = g.mn.values
        o, h, l, c, sp = g.o.values, g.h.values, g.l.values, g.c.values, g.sp.values
        i1 = np.flatnonzero(mn == gx01.SESSION_END)
        k_today = q.get(ts, np.nan) / o[i1[0]] if i1.size and ts in q.index else None
        w = wmap.get(prev_day) if prev_day is not None else None
        if w is not None and prev_k is not None and d.weekday() < 5 and G.nyse_ok(d):
            rows += _day_events(d, w, prev_k, mn, o, h, l, c, sp)
        prev_k = k_today if k_today and np.isfinite(k_today) else None
        prev_day = ts
    return pd.DataFrame(rows)


def _day_events(d, w, k, mn, o, h, l, c, sp) -> list:
    levels = []
    for wall, side, lvl in (("put", 1, w.put_wall), ("call", -1, w.call_wall)):
        if lvl is None or not np.isfinite(lvl):
            continue
        levels.append((wall, side, "gercek", lvl))
        levels += [(wall, side, "hayalet", lvl + off) for off in GHOST]
    out, seen, last = [], set(), len(mn) - 1
    flow_state = ("A_HOLD" if w.call_flow > w.put_flow else "BREAK")
    for j in range(1, len(mn)):
        if not (gx01.EV_START <= mn[j] <= gx01.EV_END):
            continue
        pq, lq, hq = c[j - 1] * k, l[j] * k, h[j] * k
        for wall, side, kind, K in levels:
            key = (wall, kind, K)
            if key in seen:
                continue
            hit = (lq <= K < pq) if side > 0 else (pq < K <= hq)
            if not hit:
                continue
            seen.add(key)
            res = gx01.race(o, h, l, c, sp, j, K / k, side, M, min(last, j + gx01.HORIZON))
            if res:
                st = flow_state if wall == "put" else ("A_HOLD" if w.put_flow > w.call_flow else "BREAK")
                out.append({"d": d, "wall": wall, "side": side, "kind": kind, "K": K, "regime": w.regime,
                            "flow_state": st, "hold": res[0], "r": res[1]})
    return out


def _boot(df: pd.DataFrame, stat, n: int = 3000, seed: int = 5) -> np.ndarray:
    days = df.d.unique()
    idx = {d: g.index.values for d, g in df.groupby("d")}
    rng = np.random.default_rng(seed)
    return np.array([stat(df.loc[np.concatenate([idx[x] for x in rng.choice(days, len(days))])]) for _ in range(n)])


def summarize(ev: pd.DataFrame) -> dict:
    out = {}
    edge = gx01.edge
    reg = {}
    for rg in ("above_flip", "below_flip"):
        z = ev[ev.regime == rg].reset_index(drop=True)
        bs = _boot(z, edge)
        reg[rg] = (z, bs)
        out[rg] = {"n_gercek": int((z.kind == "gercek").sum()), "gun": int(z.d.nunique()),
                   "tutma_gercek": round(float(z[z.kind == "gercek"].hold.mean()), 4),
                   "tutma_hayalet": round(float(z[z.kind == "hayalet"].hold.mean()), 4),
                   "fark": round(float(edge(z)), 4), "P_fark>0": round(float((bs > 0).mean()), 4)}
    out["H3_etkilesim"] = round(out["above_flip"]["fark"] - out["below_flip"]["fark"], 4)
    out["H3_P"] = round(float(((reg["above_flip"][1] - reg["below_flip"][1]) > 0).mean()), 4)
    for rg in ("above_flip", "below_flip"):
        t = ev[(ev.regime == rg) & (ev.kind == "gercek")].reset_index(drop=True)
        th = ev[(ev.regime == rg) & (ev.kind == "hayalet")]
        bt = _boot(t, lambda s: s.r.mean(), 2000)
        days = np.sort(t.d.unique())
        half = days[len(days) // 2]
        out[f"islem_{rg}"] = {"n": int(len(t)), "ortR": round(float(t.r.mean()), 4), "P_EV>0": round(float((bt > 0).mean()), 4),
                              "yari1": round(float(t[t.d < half].r.mean()), 4), "yari2": round(float(t[t.d >= half].r.mean()), 4),
                              "hayalet_ortR": round(float(th.r.mean()), 4),
                              "put_AL": round(float(t[t.wall == "put"].r.mean()), 4),
                              "call_SAT": round(float(t[t.wall == "call"].r.mean()), 4)}
    g = ev[ev.kind == "gercek"]
    out["ikincil_dun_drift"] = g.groupby(["flow_state", "wall"]).agg(n=("hold", "size"), tutma=("hold", "mean"),
                                                                     ortR=("r", "mean")).round(4).reset_index().to_dict("records")
    return out


def main() -> None:
    walls = daily_walls()
    (HERE / "results").mkdir(exist_ok=True)
    walls.to_csv(HERE / f"results/{TAG}_walls.csv", index=False)
    print("duvar günü:", len(walls), walls.regime.value_counts(dropna=False).to_dict())
    print(walls.tail(5).to_string())
    ev = events(walls)
    ev.to_parquet(HERE / f"results/{TAG}_events.parquet")
    res = summarize(ev)
    (HERE / f"results/{TAG}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

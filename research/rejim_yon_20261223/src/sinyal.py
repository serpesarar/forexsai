"""RJ-01 madde 4: gerçek panel sinyalleri (2026-06-22→) kümelere göre. Kullanım: sinyal.py <cache>"""
import sys, os
from pathlib import Path
import numpy as np, pandas as pd
sys.argv = [sys.argv[0], *sys.argv[1:]]
HERE = Path(__file__).resolve().parents[1]; CACHE = Path(sys.argv[1])
sys.path.insert(0, str(HERE / "src")); sys.argv = ["x", "-", str(CACHE)]
import rejim as R
from dotenv import load_dotenv; load_dotenv(R.MAIN / "backend/.env")
from concurrent.futures import ThreadPoolExecutor
import requests
URL = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/"; KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
HD = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}
SYM = {"NDX.INDX": 1.2, "GDAXI.INDX": 1.5, "XAUUSD": .2, "USOIL.FOREX": .03}


def page(tbl, q, order):
    out, i = [], 0
    while True:
        x = requests.get(f"{URL}{tbl}?{q}&order={order}&limit=1000&offset={i}", headers=HD, timeout=60); x.raise_for_status(); x = x.json()
        out += x; i += 1000
        if len(x) < 1000: return out


def fetch(s):
    f = CACHE / f"canli_{s}"
    if not Path(f"{f}_b.parquet").exists():
        mons = [f"2026-{m:02d}-01" for m in range(6, 13)] + ["2027-01-01"]
        with ThreadPoolExecutor(3) as ex:
            L = list(ex.map(lambda ab: page("indicator_snapshots", f"select=candle_time,open,high,low,close&symbol=eq.{s}&timeframe=eq.5m&candle_time=gte.{ab[0]}&candle_time=lt.{ab[1]}", "candle_time.asc"), zip(mons, mons[1:])))
        b = pd.DataFrame(sum(L, [])); b["t"] = pd.to_datetime(b.candle_time, utc=True).astype("datetime64[s, UTC]").astype("int64")
        b.drop(columns="candle_time").astype(float).drop_duplicates("t").sort_values("t").to_parquet(f"{f}_b.parquet")
        g = page("prediction_logs", f"select=created_at,model_type,ml_direction&symbol=eq.{s}&created_at=gte.2026-06-22&ml_direction=in.(BUY,SELL)&model_type=in.(pulse1,pulse2,pulse3,emel,smc,meta)", "created_at.asc")
        pd.DataFrame(g).to_parquet(f"{f}_s.parquet")
    return pd.read_parquet(f"{f}_b.parquet"), pd.read_parquet(f"{f}_s.parquet")


rows = []
for s, spr in SYM.items():
    b, g = fetch(s); m = {k: b[k].to_numpy(float) for k in ("t", "open", "high", "low", "close")}
    h = b.groupby(b.t // 3600 * 3600).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last")).rename_axis("t").reset_index()
    r = R.regime_frame(h, h.groupby(h.t // 86400).agg(high=("high", "max")))
    g["ts"] = pd.to_datetime(g.created_at, utc=True, format="ISO8601").astype("datetime64[s, UTC]").astype("int64")
    g["hr"] = g.ts // 3600; g = g.drop_duplicates(["hr", "model_type", "ml_direction"])
    g = pd.merge_asof(g.sort_values("ts"), r.assign(ts=(r.t + 3600).astype("int64"))[["ts", "atr", "old", "y2", "di"]], on="ts", tolerance=7200).dropna()
    q = R.race(m, (g.ts // 300 * 300 + 300).to_numpy(), g.atr.to_numpy(), spr, 300)
    g["d"] = np.where(g.ml_direction == "BUY", 1, -1); g["R"] = np.where(g.d > 0, q[0], q[1]); g["sym"] = s; rows.append(g.dropna(subset=["R"]))
g = pd.concat(rows); g["day"] = g.sym + (g.ts // 86400).astype(str); rng = np.random.default_rng(1)


def ln(name, x):
    if len(x) < 20: return print(f"{name:46s} n={len(x)} (az)")
    k = x.groupby("day").R.agg(["sum", "count"]).to_numpy(); i = rng.integers(0, len(k), (2000, len(k))); q = k[i].sum(1); q = np.quantile(q[:, 0] / q[:, 1], [.05, .95])
    print(f"{name:46s} n={len(x):5d} gün={len(k):4d} ort R={x.R.mean():+.3f} [%90 {q[0]:+.3f},{q[1]:+.3f}]")


for lab, G in (("FİLTRESİZ (smc+emel+meta)", g[g.model_type.isin(["smc", "emel", "meta"])]), ("PULSE 1-3", g[g.model_type.str.startswith("pulse")])):
    print("==", lab); ln("tümü", G)
    U = (G.old != 0) & (G.old == G.di); C = (G.old != 0) & (G.old != G.di); E = (G.y2 != 0) & (G.y2 != G.old)
    ln("UYUM: ESKİ'nin engellediği yön", G[U & (G.d == -G.old)]); ln("UYUM: izin verilen yön", G[U & (G.d == G.old)])
    ln("ÇELİŞKİ: ESKİ'nin engellediği yön", G[C & (G.d == -G.old)]); ln("ÇELİŞKİ: izin verilen yön", G[C & (G.d == G.old)])
    ln("EK: Y2'nin ek engelleyeceği yön", G[E & (G.d == -G.y2)]); ln("EK: Y2'nin izin vereceği yön", G[E & (G.d == G.y2)])
    for s in SYM: ln(f"  {s} EK engellenecek", G[E & (G.d == -G.y2) & (G.sym == s)])

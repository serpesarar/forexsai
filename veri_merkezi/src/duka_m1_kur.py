"""Dukascopy günlük 1 dk bi5 mumları → HACİMLİ + spread'li UTC M1 parquet (2026-11-29).

Kayıt: 24 bayt big-endian (saniye, open, close, low, high : int ×1e-3 ; hacim : float). Tik olmayan dakikalar
(hacim 0 ve aralık 0) atılır. ASK varsa: ask_open/ask_close ve spr = ask_open − bid_open eklenir.
Çıktı: veri_merkezi/data/duka_m1/<SYM>.parquet   (t, open, high, low, close, vol, vol_ask, ask_open, ask_close, spr)
  python veri_merkezi/src/duka_m1_kur.py USATECHIDXUSD USA500IDXUSD ...
"""
from __future__ import annotations

import datetime as D
import json
import os
import lzma
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = Path(os.getenv("DUKA_OUT_DIR") or ROOT / "veri_merkezi/data/duka")
OUT = ROOT / "veri_merkezi/data/duka_m1"
SCALE = 1e-3
DT = np.dtype([("s", ">i4"), ("o", ">i4"), ("c", ">i4"), ("l", ">i4"), ("h", ">i4"), ("v", ">f4")])


def read_side(sym: str, side: str) -> pd.DataFrame:
    rows = []
    for f in sorted((RAW / sym / side).glob("*.bi5")):
        b = f.read_bytes()
        if not b:
            continue
        a = np.frombuffer(lzma.decompress(b), dtype=DT)
        day = int(D.datetime.strptime(f.stem, "%Y%m%d").replace(tzinfo=D.timezone.utc).timestamp())
        rows.append(pd.DataFrame({"t": day + a["s"].astype(np.int64), "open": a["o"] * SCALE, "high": a["h"] * SCALE,
                                  "low": a["l"] * SCALE, "close": a["c"] * SCALE, "vol": a["v"].astype(float)}))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def kur(sym: str) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    bid = read_side(sym, "BID")
    if bid.empty:
        return {"sembol": sym, "hata": "BID yok"}
    bid = bid[~((bid.vol <= 0) & (bid.high == bid.low))]
    ask = read_side(sym, "ASK")
    if not ask.empty:
        ask = ask.rename(columns={"open": "ask_open", "close": "ask_close", "vol": "vol_ask"})[["t", "ask_open", "ask_close", "vol_ask"]]
        bid = bid.merge(ask, on="t", how="left")
        bid["spr"] = bid.ask_open - bid.open
    bid = bid.drop_duplicates("t").sort_values("t").reset_index(drop=True)
    bid.to_parquet(OUT / f"{sym}.parquet", index=False)
    ts = pd.to_datetime(bid.t, unit="s", utc=True)
    rho = bid.assign(r=bid.high - bid.low)[["vol", "r"]].corr("spearman").iloc[0, 1]
    return {"sembol": sym, "bar": int(len(bid)), "ilk": str(ts.min()), "son": str(ts.max()), "ask_var": not ask.empty,
            "rho_hacim_aralik": round(float(rho), 3), "hacim0_%": round(100 * float((bid.vol <= 0).mean()), 2)}


def main() -> None:
    res = [kur(s) for s in sys.argv[1:]]
    p = OUT / "ozet.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update({r["sembol"]: r for r in res}); p.write_text(json.dumps(old, ensure_ascii=False, indent=1))
    for r in res:
        print(r)


if __name__ == "__main__":
    main()

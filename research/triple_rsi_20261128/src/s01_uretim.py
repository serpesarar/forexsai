"""Adım 1: SPY yeniden üretim + belirsizlik varyantları."""
import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from cekirdek import *
import json
R = {}
for adj in (True, False):
    df = load("SPY", adj)
    for kind in ("wilder", "cutler"):
        for nd in (3, 2):
            for mode in ("close", "open"):
                e, x = signals(df, kind=kind, ndown=nd); t = trades(df, e, x, mode, cost_bp=0)
                key = f"{'adj' if adj else 'raw'}|{kind}|down{nd}|{mode}"; R[key] = summ(t); print(key, R[key])
# iddiaya en yakın (veri kesimi ~2022/23) için kesik dönemler
df = load("SPY"); e, x = signals(df)
for end in ("2021-12-31", "2022-12-31", "2023-12-31", "2026-11-28"):
    t = trades(df, e, x, "close", 0); t = t[t.ext <= end]; print("bitiş", end, summ(t)); R[f"bitis_{end}"] = summ(t)
t = trades(df, e, x, "close", 0); t.to_csv(Path(__file__).parents[1] / "results/spy_islemler.csv", index=False)
json.dump(R, open(Path(__file__).parents[1] / "results/s01_uretim.json", "w"), indent=1, default=str)

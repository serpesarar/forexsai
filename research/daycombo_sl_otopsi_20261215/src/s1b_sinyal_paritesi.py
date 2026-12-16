"""DSO-01 S1b — sinyal düzeyinde parite: her canlı DC girişi için motorun ham DC sinyal listesinde (sıralı zincirden
bağımsız) karşılık var mı, giriş − sinyal kapanışı kaç dakika? (probasyon canlı mı, zincir mi, sinyal tanımı mı)."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s1_s2_sadakat_ileri as S  # noqa: E402

m1, last_t, _, _ = S.load_m1_ext()
mkt = S.E.DCREMarket(m1)
sig = mkt.signals.copy()
sig_end = sig["end_sec"].to_numpy(np.int64)
lv = pd.read_csv(S.LIVE_CSV, parse_dates=["entry_utc"])
lv = lv[lv.magic == S.DC_MAGIC].copy()
lv["t"] = lv.entry_utc.astype("int64") // 10**9
rows = []
for _, r in lv.iterrows():
    c = sig_end[(sig_end <= r.t + 60) & (sig_end >= r.t - 20 * 60)]
    # probasyon reddi motorda: aynı sinyal için adv>band mı?
    dts = sorted(((r.t - c) / 60).round(2).tolist())
    rows.append({"entry_utc": r.entry_utc, "outcome": r.outcome, "sl0_dist": round(abs(r.open_price - r.sl0), 1),
                 "n_sig_20dk": len(c), "dt_son_sinyal_dk": dts[0] if dts else None, "dts": dts[:4]})
d = pd.DataFrame(rows)
def cls(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "sinyal_yok"
    if x < 2.5:
        return "probasyonsuz (0–2,5 dk)"
    if x <= 8:
        return "probasyonlu (2,5–8 dk)"
    return "geç (>8 dk)"
d["sinif"] = d.dt_son_sinyal_dk.map(cls)
d["ay"] = d.entry_utc.dt.strftime("%Y-%m")
d.to_csv(HERE.parent / "results/s1b_sinyal_paritesi.csv", index=False)
print(d.groupby(["ay", "sinif"]).size().unstack(fill_value=0))
print(d[d.sinif == "sinyal_yok"][["entry_utc", "outcome", "sl0_dist"]].to_string())
print(d.groupby("sinif").outcome.value_counts().unstack(fill_value=0))

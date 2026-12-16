"""DSO-01 S0 — VERİ KURALI hacim karnesi (research/veri_kalitesi_20261129/src/hacim_denetimi.py çekirdeği).

Kullanılan iki veri dilimi:
  * MT5 NAS100 M1 birleşik 2017-06 → 2026-11-27 (araştırma motoru verisi; ana checkout'ta, git dışı)
  * Broker indicator_snapshots NDX 1m 2026-07-16 → 2026-12-15 (islem_otopsi önbelleği; kasa penceresi)
"""
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
WT = HERE.parents[2]
sys.path.insert(0, str(WT / "research/veri_kalitesi_20261129/src"))
import hacim_denetimi as H  # noqa: E402

MAIN = Path("/Users/melihcanodacioglu/Desktop/panel")
SETS = {
    "MT5_NAS100_M1_2017_2026": MAIN / "research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet",
    "broker_snapshots_NDX_1m": WT / "output/islem_otopsi/_cache/NDX_INDX_1m_raw.parquet",
}


def main() -> None:
    out = []
    for ad, p in SETS.items():
        d = H.load(p)
        if "candle_time" in d.columns:  # tz'li datetime → epoch saniye (norm() tz dtype'ı tanımıyor)
            d = d.assign(t=d["candle_time"].astype("int64") // 10**9).drop(columns=["candle_time"])
        n = H.norm(d)
        a = H.audit(n)
        a.insert(0, "set", ad)
        out.append(a)
    r = pd.concat(out, ignore_index=True)
    r.to_csv(HERE.parent / "results/s0_hacim_karnesi.csv", index=False)
    print(r.to_string(index=False))


if __name__ == "__main__":
    main()

"""DAYCOMBO+REENTRY 9,5 yıl M1 replay (Tur 6 kilitli motor, M1 = taban) işlem listesini + M1 mumlarını diske döker."""
import sys
from pathlib import Path
import pandas as pd
SRC = Path(__file__).resolve().parents[2] / "ndx_sl_derin_20261128" / "src"
sys.path.insert(0, str(SRC))
import tur6_locked_val_oos_multimarket as L  # noqa
OUT = Path(__file__).resolve().parents[1] / "data"
OUT.mkdir(exist_ok=True)
m1 = L.DC.build_or_load_unified_mt5_m1()
mkt = L.E.DCREMarket(m1); arr = L.Tur6FullArrays(m1, mkt)
d = L.run_seq_u_model(mkt, arr, {}, 1.0)
print(d.columns.tolist()); print(d.head(3).T)
d.to_parquet(OUT / "dc_m1_trades.parquet")
(m1 if isinstance(m1, pd.DataFrame) else pd.DataFrame(m1)).to_parquet(OUT / "nas100_m1.parquet")
print(type(m1), getattr(m1, "columns", None), len(m1))

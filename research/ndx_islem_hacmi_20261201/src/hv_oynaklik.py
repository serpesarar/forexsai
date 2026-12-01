"""HV-01 EK (sonradan): işlem içi ortalama hacim, işlem içi oynaklığın gölgesi mi? Süre eşli AUC: oynaklık, hacim, oynaklıktan arındırılmış hacim."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hv_build import SH, C, RES
from sklearn.metrics import roc_auc_score
m = pd.read_parquet(SH / "data/nas100_m1.parquet"); h, l = m.high.to_numpy(float), m.low.to_numpy(float)
bars = C.Bars(m.open.to_numpy(float), h, l, m.close.to_numpy(float), m.vol.to_numpy(float))
d = pd.read_parquet(SH / "data/dc_m1_trades.parquet"); d = d[d.why.isin(["TP", "SL"])]
d["pid"] = d.fam + d.k_ent.astype(int).astype(str)
d["rv"] = [np.mean(h[int(k):int(j)] - l[int(k):int(j)]) / C.atr_pre(bars, int(k)) if j > k else np.nan for k, j in zip(d.k_ent, d.j_exit)]
R = pd.read_pickle(RES / "hv_replay.pkl"); R = R[R.pencere == "TUM"].merge(d[["pid", "rv"]], on="pid")
R = R[np.isfinite(R.rv) & np.isfinite(R.M1_ort) & (R.M1_ort > 0)]
x, y = np.log(R.rv), np.log(R.M1_ort)
b = np.polyfit(x, y, 1); R["vol_arin"] = y - np.polyval(b, x)
R["dq"] = pd.qcut(R.dur.rank(method="first"), 5, labels=False)
def se(col, g=R):
    return np.average([roc_auc_score((q.outcome == "SL").astype(int), q[col]) for _, q in g.groupby("dq")], weights=g.groupby("dq").size())
print("rho(log oynaklık, log hacim) = %.2f" % np.corrcoef(x, y)[0, 1])
for p in ["TRAIN", "VAL", "OOS", None]:
    g = R if p is None else R[R.period == p]
    print(p or "HEPSİ", "süre eşli AUC → oynaklık %.3f | hacim %.3f | oynaklıktan arındırılmış hacim %.3f" % (se("rv", g), se("M1_ort", g), se("vol_arin", g)))

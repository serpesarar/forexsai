"""DSO-01 S1d — duyarlılık (2026-12-16): S1c'nin aynısı, ama veri = onarılmış birleşik MT5 dosyası (kutu dökümü
2026-12-16, 11-19/20/23 MT5'in kendisiyle dolu; broker boşluk doldurması ve kapalı saat barı YOK), kesim eski dosyanın
sonu 2026-11-27 11:15 UTC'de sabit → kasa penceresi okunmaz. Amaç: S1c sonucunun boşluk doldurma yönteminden bağımsız
olduğunu göstermek.

Eski açıklama: DSO-01 S1c — motor ↔ canlı DC paritesi, düzeltilmiş: braket dönemi canlı SL > 120 p ile (dolum sapması 107–112 p),
dönem kırılımı (Eylül öncesi canlı probasyonsuz / Cuma açık), boşluk doldurulmuş veri. YALNIZ motor verisi sonuna kadar
(kasa penceresi okunmaz)."""
from __future__ import annotations
import ast
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s1_s2_sadakat_ileri as S  # noqa: E402

ESKI_SON_T = int(pd.Timestamp("2026-11-27 11:15", tz="UTC").timestamp())
m1 = pd.read_parquet(S.M1_PATH)[["t", "open", "high", "low", "close", "vol", "spr", "seg"]]
m1["t"] = m1["t"].astype(np.int64)
last_t = ESKI_SON_T
m1 = m1[m1.t <= last_t].reset_index(drop=True)
mkt = S.E.DCREMarket(m1)
runs = {vb: S.E.run_sequential(mkt, vol_bracket=vb, lag=1) for vb in (False, True)}
lv = pd.read_csv(S.LIVE_CSV, parse_dates=["entry_utc"])
lv = lv[(lv.magic == S.DC_MAGIC)].copy()
lv["t"] = lv.entry_utc.astype("int64") // 10**9
lv = lv[lv.t <= last_t]
lv["sl_d"] = (lv.open_price - lv.sl0).abs()
lv["donem"] = np.where(lv.entry_utc < pd.Timestamp("2026-09-01", tz="UTC"), "A_Tem-Ağu", "B_Eyl-Kas")
sig_end = mkt.signals["end_sec"].to_numpy(np.int64)
rows = []
for _, r in lv.iterrows():
    df = runs[bool(r.sl_d > 120)]
    d = df[(df.fam == "DC") & ((df.t_ent - r.t).abs() <= S.MATCH_MIN * 60)]
    mm = d.iloc[(d.t_ent - r.t).abs().argmin()] if len(d) else None
    c = sig_end[(sig_end <= r.t + 60) & (sig_end >= r.t - 20 * 60)]
    dts = sorted(((r.t - c) / 60).round(2).tolist())
    sinif = ("sinyal_yok" if not dts else "probasyonla_uyumlu" if any(4.5 <= x <= 8 for x in dts)
             else "yalniz_aninda" if any(x < 2.5 for x in dts) else "diger")
    rows.append({"pid": r.pid, "entry_utc": r.entry_utc, "donem": r.donem, "dow": r.entry_utc.day_name(),
                 "live_why": r.outcome, "live_R": r.r_exit, "live_sl": round(r.sl_d, 1), "sinyal_sinifi": sinif,
                 "dts": dts[:4], "matched": mm is not None,
                 "eng_why": None if mm is None else mm.why, "eng_R": None if mm is None else mm.R,
                 "entry_px_diff": None if mm is None else round(r.open_price - mm.entry_px, 1)})
p = pd.DataFrame(rows)
p.to_csv(HERE.parent / "results/s1d_parite.csv", index=False)
out = {}
for dn, g in p.groupby("donem"):
    m = g[g.matched]
    out[dn] = {"live_n": len(g), "matched": int(g.matched.sum()), "match_rate": round(g.matched.mean(), 3),
               "outcome_agree": round(float((m.live_why == m.eng_why).mean()), 3) if len(m) else None,
               "live_R_matched": round(float(m.live_R.sum()), 2), "eng_R_matched": round(float(m.eng_R.sum()), 2),
               "entry_px_diff_median": float(m.entry_px_diff.median()) if len(m) else None,
               "sinyal_sinifi": g.sinyal_sinifi.value_counts().to_dict(),
               "cuma": int((g.dow == "Friday").sum())}
# motorda olup canlıda olmayan, dönem bazında
lo = int(S.LIVE_FROM.timestamp())
eo = []
for vb, df in runs.items():
    sel = df[(df.fam == "DC") & (df.t_ent >= lo)]
    sel = sel[(pd.to_datetime(sel.t_ent, unit="s", utc=True) >= pd.Timestamp("2026-11-24", tz="UTC")) == vb]
    for _, e in sel.iterrows():
        if not ((lv.t - e.t_ent).abs() <= S.MATCH_MIN * 60).any():
            ts = pd.Timestamp(e.t_ent, unit="s", tz="UTC")
            eo.append({"t": ts, "donem": "A_Tem-Ağu" if ts < pd.Timestamp("2026-09-01", tz="UTC") else "B_Eyl-Kas",
                       "why": e.why, "R": e.R})
eo = pd.DataFrame(eo)
eo.to_csv(HERE.parent / "results/s1d_motor_var_canli_yok.csv", index=False)
for dn, g in eo.groupby("donem"):
    out[dn]["eng_only_n"] = len(g)
    out[dn]["eng_only_R"] = round(float(g.R.sum()), 2)
    out[dn]["eng_only_SL_TP"] = f"{int((g.why=='SL').sum())}/{int((g.why=='TP').sum())}"
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
(HERE.parent / "results/s1d_parite_ozet.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
print(p[~p.matched][["entry_utc", "dow", "live_why", "sinyal_sinifi", "dts"]].to_string())

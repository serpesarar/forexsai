"""Hacim kalitesi denetimi (2026-11-29): projedeki ana 1m/5m veri setlerinde hacim var mı, gerçek mi, tekrarlıyor mu?

Ölçüler (yıl başına): vol yok/0 payı · vol==1 payı · önceki barla birebir aynı vol payı · benzersiz değer sayısı ·
Spearman(vol, high−low) — gerçek hacim hareketli dakikada belirgin yüksek olur (tipik ρ ≥ 0,4).
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / "results"; OUT.mkdir(exist_ok=True)

SETS = {
 "MT5_NAS100_birlesik_2017_26 (Gemini)": "research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet",
 "MT5_NAS100_hcc_m1": "research/ndx_tf_yapilandirma_20261117/out/ek/mt5_hcc_m1.parquet",
 "MT5_NAS100_ek_gunler": "research/ndx_tf_yapilandirma_20261117/out/ek/mt5_m1_ek_gunler.parquet",
 "Duka_NDX_1m (nom v3)": "research/nom_20261113/data/ndx_1m_v3_duka.parquet",
 "Duka_NDX_2025_tik_1m": "research/ndx_tf_yapilandirma_20261117/out/ek/duka_2025_tik_1m.parquet",
 "Duka_DAX_1m": "research/fibo_altin_bolge_20261116/cache/DAX_1m_raw.parquet",
 "Duka_XAU_1m": "research/fibo_altin_bolge_20261116/cache/XAU_1m_raw.parquet",
 "Duka_CAC_1m": "research/fibo_altin_bolge_20261116/cache/CAC_1m_raw.parquet",
 "broker_snapshots_NDX_1m (indicator_snapshots)": "output/islem_otopsi/_cache/NDX_INDX_1m_raw.parquet",
 "broker_snapshots_XAU_1m": "output/islem_otopsi/_cache/XAUUSD_1m_raw.parquet",
 "haber_derin_NDX_1m": "research/haber_derin_20261105/data/NDX_1m.parquet",
 "nom_cache_ndx_1m": "backend/data/nom_cache/ndx_1m.parquet",
 "CME_NQ_kalibre": "research/ndx_tf_yapilandirma_20261117/out/ek/NQ_kalibre.parquet",
 "MT5_GER40_M1": "research/yon_lab_20261114/data/mt5/GER40_M1.csv.gz",
 "MT5_US500_M1": "research/yon_lab_20261114/data/mt5/US500_M1.csv.gz",
 "MT5_US30_M1": "research/yon_lab_20261114/data/mt5/US30_M1.csv.gz",
 "Downloads_USATECHIDXUSD_M1": str(Path.home() / "Downloads/USATECHIDXUSD_M1.csv"),
}
VOLC = ("vol", "volume", "v", "tick_volume", "real_volume", "Volume")
TC = ("t", "time", "candle_time", "ts", "datetime", "Date", "date")


def load(p: Path) -> pd.DataFrame:
    if p.suffix == ".parquet":
        return pd.read_parquet(p)
    if p.name == "USATECHIDXUSD_M1.csv":
        return pd.read_csv(p, header=None, names=["time", "open", "high", "low", "close", "vol"])
    return pd.read_csv(p)


def norm(d: pd.DataFrame) -> pd.DataFrame | None:
    cols = {c.lower(): c for c in d.columns}
    tcol = next((cols[c.lower()] for c in TC if c.lower() in cols), None)
    vcol = next((cols[c.lower()] for c in VOLC if c.lower() in cols), None)
    hi = cols.get("high") or cols.get("h"); lo = cols.get("low") or cols.get("l")
    if tcol is None or hi is None:
        return None
    t = d[tcol]
    ts = pd.to_datetime(t, unit="s", utc=True) if np.issubdtype(t.dtype, np.number) else pd.to_datetime(t, utc=True, errors="coerce")
    return pd.DataFrame({"ts": ts, "rng": d[hi] - d[lo], "vol": d[vcol] if vcol else np.nan, "has_vcol": vcol is not None})


def audit(d: pd.DataFrame) -> pd.DataFrame:
    d = d.dropna(subset=["ts"]).sort_values("ts")
    d["yil"] = d.ts.dt.year
    rows = []
    for y, g in d.groupby("yil"):
        v = g.vol.astype(float)
        pos = v[(v > 0) & v.notna()]
        rep = (v.diff() == 0) & (v > 0)
        rho = g.loc[v.notna() & (v > 0), ["vol", "rng"]].corr("spearman").iloc[0, 1] if len(pos) > 100 else np.nan
        rows.append({"yil": int(y), "bar": len(g), "vol_yok_veya_0_%": round(100 * float(((v <= 0) | v.isna()).mean()), 1),
                     "vol_1_%": round(100 * float((v == 1).mean()), 1), "tekrar_%": round(100 * float(rep.mean()), 1),
                     "benzersiz": int(pos.nunique()), "rho_vol_aralik": round(float(rho), 2) if pd.notna(rho) else None})
    return pd.DataFrame(rows)


def main() -> None:
    allres = {}
    sets = dict(SETS)
    for sub in ("veri_merkezi/data/mt5_m1", "veri_merkezi/data/duka_m1"):      # veri merkezi kurulanları da kapsa
        for f in sorted((ROOT / sub).glob("*.parquet")):
            sets[f"{sub.split('/')[-1]}/{f.stem}"] = str(f.relative_to(ROOT))
    for name, rel in sets.items():
        p = ROOT / rel if not rel.startswith("/") else Path(rel)
        if not p.exists():
            print(f"\n## {name}: YOK ({rel})"); continue
        try:
            d = norm(load(p))
        except Exception as e:
            print(f"\n## {name}: okunamadı {e}"); continue
        if d is None:
            print(f"\n## {name}: zaman/fiyat sütunu yok"); continue
        a = audit(d)
        allres[name] = {"dosya": rel, "hacim_sutunu": bool(d.has_vcol.iloc[0]), "yillar": a.to_dict("records")}
        print(f"\n## {name}  ({rel})  hacim sütunu: {bool(d.has_vcol.iloc[0])}")
        print(a.to_string(index=False))
    (OUT / "hacim_denetimi.json").write_text(json.dumps(allres, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()

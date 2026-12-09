"""VERİ KURALI (E172) Volume, Spread, Clock-Axis & Gap audit for all DAX & European index datasets + real-volume ETF/index download."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "research" / "dax_70wr_20261207" / "data"
OUT = ROOT / "research" / "dax_70wr_20261207" / "results"
DATA.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)


def audit_parquet(name: str, path: Path, time_col: str = "t", vol_col: str = "vol", spr_col: str | None = None) -> dict:
    df = pd.read_parquet(path)
    if time_col == "t":
        ts = pd.to_datetime(df[time_col], unit="s", utc=True)
    else:
        ts = pd.to_datetime(df[time_col], utc=True)
    df = df.copy()
    df["ts"] = ts
    df["year"] = ts.dt.year
    df["rng"] = (df["high"] - df["low"]).astype(float)
    df["vol_f"] = df[vol_col].astype(float)
    df["berlin_hour"] = ts.dt.tz_convert("Europe/Berlin").dt.hour

    print(f"\n=== VOLUME & CLOCK AUDIT: {name} ({path.name}, n={len(df):,}) ===")
    print(f"Range: {ts.min()} -> {ts.max()}")
    # Verify clock axis via Berlin hour median bar range (Xetra open = 09:00 Berlin!)
    hr_rng = df.groupby("berlin_hour")["rng"].median()
    top_hrs = hr_rng.sort_values(ascending=False).head(4)
    print("Top Berlin hours by median 1m range (Xetra open should be 09 or 15):", {int(k): round(float(v), 2) for k, v in top_hrs.items()})

    yearly = {}
    for yr, g in df.groupby("year"):
        v = g["vol_f"].to_numpy()
        r = g["rng"].to_numpy()
        zero_pct = float(np.mean((v <= 0) | np.isnan(v)) * 100.0)
        # Repeat pct (consecutive identical volume)
        rep_pct = float(np.mean(v[1:] == v[:-1]) * 100.0) if len(v) > 1 else 0.0
        valid = np.isfinite(v) & np.isfinite(r) & (v > 0)
        rho = float(spearmanr(v[valid], r[valid]).statistic) if valid.sum() > 50 else float("nan")
        # Cap check: share of bars equal to max volume in year
        cap_pct = float(np.mean(v[valid] >= np.percentile(v[valid], 99.5)) * 100.0) if valid.sum() > 50 else 0.0
        spr_info = ""
        spr_med = None
        if spr_col and spr_col in g.columns:
            sp = g[spr_col].dropna().astype(float)
            if len(sp) > 0:
                spr_med = float(sp.median())
                spr_info = f" spr_med={spr_med:.2f} (p90={float(sp.quantile(0.9)):.2f}, >0={100*float((sp>0).mean()):.1f}%)"
        ok = (rho >= 0.40) and (zero_pct <= 5.0)
        print(
            f"  {int(yr)}: n={len(g):7d} zero={zero_pct:4.1f}% rep={rep_pct:4.1f}% "
            f"rho(v,r)={rho:.3f} {'PASS' if ok else 'FAIL'}{spr_info}"
        )
        yearly[int(yr)] = {
            "n": int(len(g)), "zero_pct": round(zero_pct, 2), "rep_pct": round(rep_pct, 2),
            "rho": round(rho, 4), "pass": bool(ok), "spr_med": round(spr_med, 3) if spr_med is not None else None,
        }
    return {"name": name, "rows": int(len(df)), "yearly": yearly}


def audit_yahoo_gdaxi() -> dict:
    p = ROOT / "veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv"
    df = pd.read_csv(p)
    tc = df.columns[0]
    df["ts"] = pd.to_datetime(df[tc], utc=True, errors="coerce")
    df = df.dropna(subset=["ts", "Close"]).sort_values("ts")
    for c in ("Open", "High", "Low", "Close", "Volume"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["rng"] = df["High"] - df["Low"]
    df["year"] = df["ts"].dt.year
    print(f"\n=== YAHOO ^GDAXI 1D ({len(df):,} rows: {df['ts'].min().date()} -> {df['ts'].max().date()}) ===")
    yearly = {}
    for yr, g in df.groupby("year"):
        if yr < 2000:
            continue
        v = g["Volume"].to_numpy()
        r = g["rng"].to_numpy()
        zero_pct = float(np.mean((v <= 0) | np.isnan(v)) * 100.0)
        valid = np.isfinite(v) & np.isfinite(r) & (v > 0)
        rho = float(spearmanr(v[valid], r[valid]).statistic) if valid.sum() > 20 else float("nan")
        ok = (rho >= 0.40) and (zero_pct <= 5.0)
        yearly[int(yr)] = {"n": int(len(g)), "zero_pct": round(zero_pct, 2), "rho": round(rho, 4) if np.isfinite(rho) else None, "pass": bool(ok)}
    pass_cnt = sum(1 for v in yearly.values() if v["pass"])
    print(f"  2000-2026 years passing rho>=0.40: {pass_cnt}/{len(yearly)}")
    for y in sorted(yearly)[-12:]:
        v = yearly[y]
        print(f"    {y}: n={v['n']:3d} zero={v['zero_pct']:4.1f}% rho={v['rho']} {'PASS' if v['pass'] else 'FAIL'}")
    return yearly


def download_eu_real_volume() -> None:
    """Download real-exchange German/EU equity & Bund/FX hourly & daily data via yfinance."""
    import yfinance as yf
    targets = [
        ("^GDAXI", "GDAXI_1h.csv", "730d", "1h"),
        ("EXS1.DE", "EXS1_DE_1d.csv", "max", "1d"),   # iShares Core DAX UCITS ETF (Xetra real volume!)
        ("EXS1.DE", "EXS1_DE_1h.csv", "730d", "1h"),
        ("EWG", "EWG_1d.csv", "max", "1d"),            # iShares MSCI Germany ETF (NYSE real volume, 1996->!)
        ("EWG", "EWG_1h.csv", "730d", "1h"),
        ("^STOXX50E", "STOXX50E_1h.csv", "730d", "1h"),
        ("VGK", "VGK_1d.csv", "max", "1d"),            # Vanguard FTSE Europe ETF
        ("FEZ", "FEZ_1d.csv", "max", "1d"),            # SPDR Euro Stoxx 50 ETF
        ("EURUSD=X", "EURUSD_1h.csv", "730d", "1h"),
        ("IBGL.L", "IBGL_L_1d.csv", "max", "1d"),      # iShares Euro Govt Bond 15-30yr (Bund proxy)
        ("EXVM.DE", "EXVM_DE_1d.csv", "max", "1d"),    # German govt bond ETF
        ("SXRQ.DE", "SXRQ_DE_1d.csv", "max", "1d"),
        ("SAP", "SAP_1d.csv", "max", "1d"),            # DAX #1 weight (~15%)
        ("SIEGY", "SIEGY_1d.csv", "max", "1d"),        # Siemens ADR
    ]
    print("\n=== DOWNLOADING REAL-EXCHANGE EU/DAX AUXILIARY DATA ===")
    for sym, fname, period, interval in targets:
        p = DATA / fname
        if p.exists():
            print(f"  Exists: {fname}")
            continue
        try:
            df = yf.download(sym, period=period, interval=interval, progress=False, auto_adjust=False)
            if df is not None and len(df) > 50:
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = [c[0] for c in df.columns]
                df.reset_index().to_csv(p, index=False)
                print(f"  Downloaded {fname}: {len(df):,} rows")
            else:
                print(f"  Empty/short {sym} {interval}")
        except Exception as e:
            print(f"  Failed {sym} {interval}: {e}")


if __name__ == "__main__":
    report = {}
    report["dax_duka_1m"] = audit_parquet(
        "Dukascopy DAX 1m", ROOT / "research/fibo_altin_bolge_20261116/cache/DAX_1m_raw.parquet",
        time_col="t", vol_col="vol", spr_col="ask_open",
    )
    report["ger40_mt5_1m"] = audit_parquet(
        "Pepperstone MT5 GER40 1m", ROOT / "veri_merkezi/data/mt5_m1/GER40.parquet",
        time_col="t", vol_col="vol", spr_col="spr_pt",
    )
    report["gdaxi_broker_2026_1m"] = audit_parquet(
        "Pepperstone Live Broker 2026 1m", ROOT / "output/islem_otopsi/_cache/GDAXI_INDX_1m_raw.parquet",
        time_col="candle_time", vol_col="volume", spr_col=None,
    )
    report["eustx50_mt5_1m"] = audit_parquet(
        "Pepperstone MT5 EUSTX50 1m", ROOT / "veri_merkezi/data/mt5_m1/EUSTX50.parquet",
        time_col="t", vol_col="vol", spr_col="spr_pt",
    )
    report["fra40_mt5_1m"] = audit_parquet(
        "Pepperstone MT5 FRA40 1m", ROOT / "veri_merkezi/data/mt5_m1/FRA40.parquet",
        time_col="t", vol_col="vol", spr_col="spr_pt",
    )
    report["uk100_mt5_1m"] = audit_parquet(
        "Pepperstone MT5 UK100 1m", ROOT / "veri_merkezi/data/mt5_m1/UK100.parquet",
        time_col="t", vol_col="vol", spr_col="spr_pt",
    )
    report["yahoo_gdaxi_1d"] = audit_yahoo_gdaxi()
    download_eu_real_volume()
    (OUT / "volume_clock_audit.json").write_text(json.dumps(report, indent=2))
    print("\nSaved volume_clock_audit.json")

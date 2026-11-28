"""Günlük veri indir (yfinance) → data/<sym>_{adj,raw}.csv. Ham veri git'e girmez."""
import sys, yfinance as yf, pandas as pd
from pathlib import Path
D = Path(__file__).resolve().parents[1] / "data"
SYMS = ["SPY", "^GSPC", "QQQ", "DIA", "IWM", "^NDX", "^GDAXI", "^VIX"]
for s in SYMS:
    for adj in (True, False):
        df = yf.Ticker(s).history(start="1950-01-01", end="2026-11-28", auto_adjust=adj)
        df.index = df.index.tz_localize(None).normalize()
        df = df[["Open", "High", "Low", "Close"]].dropna()
        df = df[(df.Open > 0) & (df.Close > 0)]
        df.to_csv(D / f"{s.replace('^','')}_{'adj' if adj else 'raw'}.csv")
        print(s, adj, len(df), df.index[0].date(), df.index[-1].date())

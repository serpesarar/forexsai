import yfinance as yf
from pathlib import Path
D = Path(__file__).resolve().parents[1] / "data"
for s in ["^FCHI", "^STOXX50E", "^FTSE", "^AEX", "^IBEX", "^SSMI", "^N225"]:
    df = yf.Ticker(s).history(start="1950-01-01", end="2026-11-28", auto_adjust=True); df.index = df.index.tz_localize(None).normalize()
    df = df[["Open", "High", "Low", "Close"]].dropna(); df = df[(df.Open > 0) & (df.Close > 0)]
    df.to_csv(D / f"{s.replace('^','')}_adj.csv"); print(s, len(df), df.index[0].date(), df.index[-1].date(), round(float((df.Open == df.Close).mean()), 3))

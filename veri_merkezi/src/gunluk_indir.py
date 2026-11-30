"""Yardımcı veri indiricisi (2026-11-29) — hepsi herkese açık, hesap/anahtar gerektirmez.

Çıktı: veri_merkezi/data/gunluk/<kaynak>/... · özet: veri_merkezi/data/gunluk/ozet.json
  yahoo_1d   : günlük OHLCV, mümkün olan en uzun geçmiş (period=max)
  yahoo_1h   : 1 saat, ~730 gün (Yahoo sınırı) — gerçek borsa hacmi
  yahoo_5m   : 5 dk, 60 gün · yahoo_1m: 1 dk, 7 gün (ileriye dönük biriktirme için düzenli koşulmalı)
  cboe       : VIX ailesi günlük geçmiş + put/call arşivi
  fred       : faiz/kredi/likidite/finansal koşul serileri
  squeeze    : DIX + GEX (SqueezeMetrics)
  cftc       : COT Traders in Financial Futures (futures-only) yıllık arşivler
"""
from __future__ import annotations

import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "veri_merkezi/data/gunluk"
UA = {"User-Agent": "Mozilla/5.0 (research data client)"}

YAHOO = {
    "endeks": ["^NDX", "^GSPC", "^DJI", "^RUT", "^IXIC", "^GDAXI", "^STOXX50E", "^FTSE", "^N225", "^HSI"],
    "vol": ["^VIX", "^VIX9D", "^VIX3M", "^VIX6M", "^VVIX", "^VXN", "^SKEW", "^MOVE"],
    "vadeli": ["NQ=F", "ES=F", "YM=F", "RTY=F", "CL=F", "GC=F", "ZN=F", "ZB=F", "6E=F", "6J=F", "DX=F"],
    "etf": ["QQQ", "SPY", "IWM", "DIA", "TQQQ", "SQQQ", "QQQE", "RSP", "SMH", "SOXX", "XLK", "XLF", "XLE", "XLY", "XLP",
            "XLU", "XLV", "XLI", "XLB", "XLRE", "XLC", "HYG", "LQD", "TLT", "IEF", "SHY", "GLD", "USO", "UUP", "FXY", "VXX", "SVXY"],
    "hisse": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "COST", "NFLX", "AMD", "ADBE", "PEP", "CSCO"],
    "faiz_doviz": ["^TNX", "^IRX", "^FVX", "^TYX", "DX-Y.NYB", "EURUSD=X", "JPY=X", "BTC-USD"],
}
INTRADAY = ["NQ=F", "ES=F", "QQQ", "SPY", "^VIX", "TQQQ", "SQQQ", "NVDA", "AAPL", "MSFT"]
CBOE = ["VIX", "VIX9D", "VIX3M", "VIX6M", "VVIX", "SKEW", "VXN", "VIX1D", "OVX", "GVZ"]
CBOE_PC = ["totalpc", "equitypc", "indexpc", "vixpc"]
FRED = ["DGS10", "DGS2", "DGS3MO", "T10Y2Y", "T10Y3M", "DFF", "SOFR", "BAMLH0A0HYM2", "BAMLC0A0CM", "DTWEXBGS",
        "NFCI", "STLFSI4", "WALCL", "RRPONTSYD", "WTREGEN", "VIXCLS", "DCOILWTICO", "ICSA", "T5YIE", "DFII10"]


def get(url: str, tries: int = 4) -> bytes:
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()
        except Exception as ex:  # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))
    return b""


def yahoo(ozet: dict) -> None:
    import yfinance as yf
    for grup, liste in YAHOO.items():
        d = OUT / "yahoo_1d" / grup; d.mkdir(parents=True, exist_ok=True)
        for t in liste:
            try:
                x = yf.Ticker(t).history(period="max", interval="1d", auto_adjust=False)
                x.to_csv(d / f"{t.replace('^', '').replace('=', '_')}.csv")
                ozet[f"yahoo_1d/{t}"] = {"satir": len(x), "ilk": str(x.index.min())[:10], "son": str(x.index.max())[:10],
                                         "hacim_var": bool("Volume" in x and (x["Volume"] > 0).mean() > 0.5)}
            except Exception as ex:  # noqa: BLE001
                ozet[f"yahoo_1d/{t}"] = {"hata": str(ex)[:120]}
            time.sleep(0.5)
    for itv, per in (("1h", "730d"), ("5m", "60d"), ("1m", "7d")):
        d = OUT / f"yahoo_{itv}"; d.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d")
        for t in INTRADAY:
            try:
                x = yf.Ticker(t).history(period=per, interval=itv, auto_adjust=False, prepost=True)
                x.to_csv(d / f"{t.replace('^', '').replace('=', '_')}_{stamp}.csv")
                ozet[f"yahoo_{itv}/{t}"] = {"satir": len(x), "ilk": str(x.index.min()), "son": str(x.index.max())}
            except Exception as ex:  # noqa: BLE001
                ozet[f"yahoo_{itv}/{t}"] = {"hata": str(ex)[:120]}
            time.sleep(0.5)


def cboe(ozet: dict) -> None:
    d = OUT / "cboe"; d.mkdir(parents=True, exist_ok=True)
    for s in CBOE:
        u = f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{s}_History.csv"
        try:
            b = get(u); (d / f"{s}.csv").write_bytes(b)
            x = pd.read_csv(io.BytesIO(b)); ozet[f"cboe/{s}"] = {"satir": len(x), "ilk": str(x.iloc[0, 0]), "son": str(x.iloc[-1, 0])}
        except Exception as ex:  # noqa: BLE001
            ozet[f"cboe/{s}"] = {"hata": str(ex)[:120]}
    for s in CBOE_PC:
        u = f"https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/{s}.csv"
        try:
            b = get(u); (d / f"pc_{s}.csv").write_bytes(b); ozet[f"cboe/pc_{s}"] = {"bayt": len(b)}
        except Exception as ex:  # noqa: BLE001
            ozet[f"cboe/pc_{s}"] = {"hata": str(ex)[:120]}


def fred(ozet: dict) -> None:
    d = OUT / "fred"; d.mkdir(parents=True, exist_ok=True)
    for s in FRED:
        try:
            b = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}"); (d / f"{s}.csv").write_bytes(b)
            x = pd.read_csv(io.BytesIO(b)); ozet[f"fred/{s}"] = {"satir": len(x), "ilk": str(x.iloc[0, 0]), "son": str(x.iloc[-1, 0])}
        except Exception as ex:  # noqa: BLE001
            ozet[f"fred/{s}"] = {"hata": str(ex)[:120]}
        time.sleep(1)


def squeeze(ozet: dict) -> None:
    d = OUT / "squeeze"; d.mkdir(parents=True, exist_ok=True)
    try:
        b = get("https://squeezemetrics.com/monitor/static/DIX.csv"); (d / "DIX_GEX.csv").write_bytes(b)
        x = pd.read_csv(io.BytesIO(b)); ozet["squeeze/DIX_GEX"] = {"satir": len(x), "ilk": str(x.iloc[0, 0]), "son": str(x.iloc[-1, 0])}
    except Exception as ex:  # noqa: BLE001
        ozet["squeeze/DIX_GEX"] = {"hata": str(ex)[:120]}


def cftc(ozet: dict) -> None:
    d = OUT / "cftc"; d.mkdir(parents=True, exist_ok=True)
    urls = ["https://www.cftc.gov/files/dea/history/fin_fut_txt_2006_2016.zip"] + \
           [f"https://www.cftc.gov/files/dea/history/fut_fin_txt_{y}.zip" for y in range(2017, 2027)]
    frames = []
    for u in urls:
        try:
            z = zipfile.ZipFile(io.BytesIO(get(u)))
            for n in z.namelist():
                frames.append(pd.read_csv(z.open(n), low_memory=False))
        except Exception as ex:  # noqa: BLE001
            ozet[f"cftc/{u.rsplit('/', 1)[-1]}"] = {"hata": str(ex)[:120]}
        time.sleep(1)
    if frames:
        x = pd.concat(frames, ignore_index=True)
        x.to_parquet(d / "tff_futures_only.parquet")
        code_col = next((c for c in x.columns if "CFTC_Contract_Market_Code" in c), None)
        nq = x[x[code_col].astype(str).str.strip() == "209742"] if code_col else x.iloc[:0]
        nq.to_csv(d / "tff_nasdaq_mini_209742.csv", index=False)
        ozet["cftc/tff"] = {"satir": len(x), "nasdaq_mini_satir": len(nq)}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ozet: dict = {"tarih": time.strftime("%Y-%m-%d %H:%M")}
    for f in (cboe, fred, squeeze, cftc, yahoo):
        try:
            f(ozet)
        except Exception as ex:  # noqa: BLE001
            ozet[f.__name__] = {"hata": str(ex)[:200]}
        (OUT / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1))
        print(f.__name__, "tamam", flush=True)


if __name__ == "__main__":
    main()

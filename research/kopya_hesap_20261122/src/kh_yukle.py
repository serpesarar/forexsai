"""İndirilen işlem geçmişlerini tek biçime çevirir (KH, PROTOCOL.md).

Desteklenen girdiler (`data/raw/<sinyal_id>_<T|O>.<uzantı>`):
- CSV / TXT: ayraç otomatik (`;`, `,`, tab). Başlıklar takma ad tablosuyla eşlenir; MQL5'in
  "Time ... Time / Price ... Price" gibi yinelenen başlıkları sırayla açılış/kapanış sayılır.
- MT5 "Trade History Report" HTML (UTF-16/UTF-8): Positions tablosu okunur.

Çıktı kolonları: hesap, grup, open_time, close_time, symbol, side, volume, open_price,
close_price, sl, tp, commission, swap, profit, net. Zamanlar broker SUNUCU saatidir (UTC değil).

Kullanım:  .venv/bin/python -I research/kopya_hesap_20261122/src/kh_yukle.py
"""
from __future__ import annotations

import csv
import html
import io
import re
import sys
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parents[1]
HAM = KOK / "data" / "raw"
CIKTI = KOK / "data" / "pozisyonlar.parquet"

ALANLAR = ["open_time", "close_time", "symbol", "side", "volume", "open_price", "close_price",
           "sl", "tp", "commission", "swap", "profit"]
TAKMA = {
    "open_time": ["open time", "opentime", "time open", "open date", "entry time", "time"],
    "close_time": ["close time", "closetime", "time close", "close date", "exit time"],
    "symbol": ["symbol", "item", "instrument", "pair", "sembol"],
    "side": ["type", "direction", "side", "action", "tip", "yön"],
    "volume": ["volume", "lots", "lot", "size", "hacim"],
    "open_price": ["open price", "openprice", "entry price", "price"],
    "close_price": ["close price", "closeprice", "exit price"],
    "sl": ["s/l", "sl", "stop loss", "stoploss"],
    "tp": ["t/p", "tp", "take profit", "takeprofit"],
    "commission": ["commission", "komisyon"],
    "swap": ["swap"],
    "profit": ["profit", "kâr", "kar", "p/l", "pnl"],
}
ZAMAN_BICIMLERI = ["%Y.%m.%d %H:%M:%S", "%Y.%m.%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                   "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M"]
DOSYA_ADI = re.compile(r"^(?P<hesap>[^_]+)_(?P<grup>[TO])\.", re.I)


def _metin(yol: Path) -> str:
    ham = yol.read_bytes()
    if ham[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return ham.decode("utf-16")
    return ham.decode("utf-8-sig", "replace")


def _sayi(s: pd.Series) -> pd.Series:
    t = s.astype(str).str.replace("\xa0", "", regex=False).str.replace(" ", "", regex=False)
    t = t.where(~t.str.match(r"^-?\d+,\d+$"), t.str.replace(",", ".", regex=False))
    return pd.to_numeric(t, errors="coerce")


def _zaman(s: pd.Series) -> pd.Series:
    s = s.astype(str).str.strip()
    for bicim in ZAMAN_BICIMLERI:
        z = pd.to_datetime(s, format=bicim, errors="coerce")
        if z.notna().mean() > 0.9:
            return z
    return pd.to_datetime(s, errors="coerce")


def _basliklari_esle(basliklar: list[str]) -> dict[int, str]:
    """Başlık sırasına göre sütun → alan. Yinelenen 'time'/'price' ikinci kez kapanış sayılır."""
    esle: dict[int, str] = {}
    gorulen: set[str] = set()
    for i, b in enumerate(basliklar):
        ad = b.strip().lower()
        for alan, adlar in TAKMA.items():
            if ad not in adlar:
                continue
            if alan in gorulen and alan in ("open_time", "open_price"):
                alan = "close_time" if alan == "open_time" else "close_price"
            if alan not in gorulen:
                esle[i] = alan
                gorulen.add(alan)
            break
    return esle


def oku_csv(yol: Path) -> pd.DataFrame:
    metin = _metin(yol)
    ayrac = csv.Sniffer().sniff(metin[:4096], delimiters=";,\t").delimiter
    satirlar = list(csv.reader(io.StringIO(metin), delimiter=ayrac))
    bas = next(i for i, r in enumerate(satirlar) if len(_basliklari_esle(r)) >= 5)
    esle = _basliklari_esle(satirlar[bas])
    eksik = {"open_time", "symbol", "side", "volume", "open_price", "profit"} - set(esle.values())
    if eksik:
        raise ValueError(f"{yol.name}: eşlenemeyen zorunlu alanlar {sorted(eksik)}; başlıklar={satirlar[bas]}")
    govde = [r for r in satirlar[bas + 1:] if len(r) >= len(satirlar[bas]) - 1]
    return pd.DataFrame({alan: [r[i] if i < len(r) else "" for r in govde] for i, alan in esle.items()})


def oku_html(yol: Path) -> pd.DataFrame:
    metin = _metin(yol)
    m = re.search(r"<b>Positions</b>(.*?)<b>(Orders|Deals)</b>", metin, re.S)
    if not m:
        raise ValueError(f"{yol.name}: MT5 raporunda Positions tablosu yok")
    satirlar = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S):
        hucre = [html.unescape(re.sub(r"<[^>]+>", "", b)).replace("\xa0", " ").strip()
                 for a, b in re.findall(r"<td([^>]*)>(.*?)</td>", tr, re.S) if "hidden" not in a]
        if hucre and re.match(r"\d{4}\.\d\d\.\d\d", hucre[0]):
            satirlar.append(hucre[:13])
    kol = ["open_time", "position", "symbol", "side", "volume", "open_price", "sl", "tp",
           "close_time", "close_price", "commission", "swap", "profit"]
    return pd.DataFrame([r + [""] * (13 - len(r)) for r in satirlar], columns=kol).drop(columns="position")


def normallestir(df: pd.DataFrame, hesap: str, grup: str) -> pd.DataFrame:
    for alan in ALANLAR:
        if alan not in df:
            df[alan] = pd.NA
    df = df[ALANLAR].copy()
    df["side"] = df["side"].astype(str).str.strip().str.lower()
    df = df[df["side"].isin(["buy", "sell"])].copy()  # bakiye/kredi/bekleyen emir satırları düşer
    for c in ["volume", "open_price", "close_price", "sl", "tp", "commission", "swap", "profit"]:
        df[c] = _sayi(df[c])
    for c in ["open_time", "close_time"]:
        df[c] = _zaman(df[c])
    df["symbol"] = df["symbol"].astype(str).str.strip()
    df["net"] = df["profit"].fillna(0) + df["swap"].fillna(0) + df["commission"].fillna(0)
    df.insert(0, "grup", grup.upper())
    df.insert(0, "hesap", hesap)
    return df.dropna(subset=["open_time", "open_price", "volume"]).sort_values("open_time").reset_index(drop=True)


def yukle(ham: Path = HAM) -> pd.DataFrame:
    parcalar, hatalar = [], []
    for yol in sorted(ham.iterdir()):
        m = DOSYA_ADI.match(yol.name)
        if not m or yol.name.startswith("manifest"):
            continue
        try:
            df = oku_html(yol) if yol.suffix.lower() in (".html", ".htm") else oku_csv(yol)
            parcalar.append(normallestir(df, m["hesap"], m["grup"]))
        except Exception as exc:  # dosya biçimi bilinmiyorsa hepsini durdurma, raporla
            hatalar.append(f"{yol.name}: {exc}")
    for h in hatalar:
        print("OKUNAMADI", h, file=sys.stderr)
    if not parcalar:
        raise SystemExit(f"{ham} içinde okunabilir dosya yok (ad biçimi: <sinyal_id>_<T|O>.csv|html)")
    return pd.concat(parcalar, ignore_index=True)


if __name__ == "__main__":
    poz = yukle()
    poz.to_parquet(CIKTI)
    ozet = poz.groupby(["hesap", "grup"]).agg(n=("net", "size"), ilk=("open_time", "min"),
                                              son=("open_time", "max"), net=("net", "sum"))
    print(ozet.to_string())
    print(f"→ {CIKTI} ({len(poz)} pozisyon)")

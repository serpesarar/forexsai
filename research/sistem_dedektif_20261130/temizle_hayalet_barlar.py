"""K1 temizliği (2026-11-30): kaydedici offset hatasının yazdığı hayalet/gelecek barları sil.

Kapsam (4 sembol, 1d/1w hariç): (a) candle_time > şimdi+2 dk; (b) son 120 günde Cumartesi veya Pazar 21:00 UTC öncesi
(bu semboller o pencerede işlem görmez); (c) 11-28 Cumartesi partisinin Cuma son gerçek barından sonraki satırları.
Önce kimlikleri listeler ve CSV'ye yedekler (tam satırlar), sonra id ile siler.  --uygula olmadan yalnız sayar.
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SYMS = {"NDX.INDX": "2026-11-27T18:14:00+00:00", "GDAXI.INDX": "2026-11-27T20:59:00+00:00",
        "XAUUSD": "2026-11-27T19:43:00+00:00", "USOIL.FOREX": "2026-11-27T19:44:00+00:00"}
SAT0, SAT1 = "2026-11-28T00:40:00+00:00", "2026-11-28T06:55:00+00:00"


def client():
    s = importlib.util.spec_from_file_location("remote", ROOT / "scripts/remote.py")
    rm = importlib.util.module_from_spec(s); s.loader.exec_module(rm)
    return rm._client()


def bad(row: dict, ts_col: str, now: datetime) -> bool:
    ct = datetime.fromisoformat(row["candle_time"].replace("Z", "+00:00"))
    if ct > now + timedelta(minutes=2):
        return True
    if ct > now - timedelta(days=120) and (ct.weekday() == 5 or (ct.weekday() == 6 and ct.hour < 21)):
        return True
    w = row.get(ts_col)
    return bool(w and SAT0 <= w <= SAT1 and ct > datetime.fromisoformat(SYMS[row["symbol"]]))


def scan(c, table: str, ts_col: str, now: datetime) -> list[dict]:
    hits = []
    since = (now - timedelta(days=121)).isoformat()
    for sym in SYMS:
        start = 0
        while True:
            r = (c.table(table).select("*").eq("symbol", sym).gte("candle_time", since)
                 .not_.in_("timeframe", ["1d", "1w"]).order("id").range(start, start + 999).execute())
            rows = r.data or []
            hits += [x for x in rows if bad(x, ts_col, now)]
            if len(rows) < 1000:
                break
            start += 1000
    return hits


def main() -> None:
    c = client()
    now = datetime.now(timezone.utc)
    for table, ts_col in (("indicator_snapshots", "created_at"), ("candle_cache", "fetched_at")):
        hits = scan(c, table, ts_col, now)
        by = {}
        for h in hits:
            by[(h["symbol"], h["timeframe"])] = by.get((h["symbol"], h["timeframe"]), 0) + 1
        print(table, len(hits), dict(sorted(by.items())), flush=True)
        if not hits:
            continue
        with open(OUT / f"yedek_{table}_{now:%Y%m%d%H%M}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(hits[0].keys()))
            w.writeheader()
            for h in hits:
                w.writerow({k: (str(v) if isinstance(v, (dict, list)) else v) for k, v in h.items()})
        if "--uygula" in sys.argv:
            ids = [h["id"] for h in hits]
            for i in range(0, len(ids), 200):
                c.table(table).delete().in_("id", ids[i:i + 200]).execute()
            print(table, "silindi", len(ids), flush=True)


if __name__ == "__main__":
    main()

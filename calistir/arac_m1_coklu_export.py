"""Kutuda çalışır — SALT OKUMA: çok sembol M1 geçmişini (tik hacmi + spread) yıl yıl çeker, research-xfer'e yükler.

Emir göndermez, terminal ayarına dokunmaz (copy_rates_range ay ay). `t` = MT5 sunucu duvar saati (NY+7);
UTC'ye çevirme Mac tarafında broker_time kuralıyla yapılır. Hesap kontrolü: yalnız Pepperstone (DBG değil).
  python calistir/arac_m1_coklu_export.py liste                         → aday semboller + 2017/2021/2025 bar sayısı
  python calistir/arac_m1_coklu_export.py yukle US500,US30,GER40 2017 2026
Çıktı (Supabase storage research-xfer): m1_<SYM>_<YYYY>.csv.gz  (t,o,h,l,c,v,sp,rv)
"""
from __future__ import annotations

import datetime as dt
import gzip
import io
import sys

sys.path.insert(0, "remote_agent")
import agent_config as cfg  # noqa: E402
import MetaTrader5 as mt5  # noqa: E402

BUCKET = "research-xfer"
ADAY = ("NAS100", "US500", "US30", "US2000", "GER40", "UK100", "JP225", "EUSTX50", "FRA40", "AUS200", "HK50",
        "XAUUSD", "XAGUSD", "SpotCrude", "SpotBrent", "NatGas", "VIX", "USDX", "USDJPY", "EURUSD", "AUDUSD", "BTCUSD")


def month_range(y: int, m: int):
    a = dt.datetime(y, m, 1, tzinfo=dt.timezone.utc)
    return a, dt.datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=dt.timezone.utc)


def fetch(sym: str, y: int, m: int):
    a, b = month_range(y, m)
    r = mt5.copy_rates_range(sym, mt5.TIMEFRAME_M1, a, b)
    return [] if r is None else r


def main() -> None:
    if not mt5.initialize(getattr(cfg, "MT5_TERMINAL_PATH", None)):
        raise SystemExit(f"MT5 başlatılamadı: {mt5.last_error()}")
    acc = mt5.account_info()
    if acc is None or "Pepperstone" not in (acc.server or ""):
        raise SystemExit("beklenmeyen hesap")
    mode = sys.argv[1] if len(sys.argv) > 1 else "liste"
    if mode == "liste":
        names = {s.name for s in (mt5.symbols_get() or [])}
        for s in ADAY:
            if s not in names:
                print(s, "YOK"); continue
            mt5.symbol_select(s, True)
            print(s, " ".join(f"{y}:{len(fetch(s, y, 3))}" for y in (2017, 2019, 2021, 2023, 2025, 2026)), flush=True)
        print("tüm semboller:", len(names))
    else:
        import requests
        syms, y0, y1 = sys.argv[2].split(","), int(sys.argv[3]), int(sys.argv[4])
        url, key = cfg.SUPABASE_URL.rstrip("/"), cfg.SUPABASE_SERVICE_KEY
        h = {"Authorization": f"Bearer {key}", "apikey": key, "x-upsert": "true", "Content-Type": "application/gzip"}
        for sym in syms:
            mt5.symbol_select(sym, True)
            for y in range(y0, y1 + 1):
                buf, n = io.BytesIO(), 0
                with gzip.GzipFile(fileobj=buf, mode="wb") as g:
                    g.write(b"t,o,h,l,c,v,sp,rv\n")
                    for m in range(1, 13):
                        for x in fetch(sym, y, m):
                            g.write(f"{int(x['time'])},{x['open']},{x['high']},{x['low']},{x['close']},"
                                    f"{x['tick_volume']},{x['spread']},{x['real_volume']}\n".encode())
                            n += 1
                if n == 0:
                    print(sym, y, 0, "atlandı", flush=True); continue
                r = requests.post(f"{url}/storage/v1/object/{BUCKET}/m1_{sym}_{y}.csv.gz", headers=h,
                                  data=buf.getvalue(), timeout=900)
                print(sym, y, n, r.status_code, flush=True)
    mt5.shutdown()


if __name__ == "__main__":
    main()

"""
canli_fiyat.py: sitedeki grafiğe ANLIK fiyat gönderir (MT5 kutusunda, botla paralel)
====================================================================================
MT5'ten 4 sembolün alış fiyatını okur, değişeni saniyede en çok 4 kez Redis'e yayınlar.
Grafikteki mumlar da alış (bid) fiyatıyla çizilir, bu yüzden ikisi aynı çizgide durur.

EMİR AÇMAZ, hiçbir dosyaya ya da tabloya yazmaz. Sunucu bu fiyatı yalnız grafikte gösterir;
sinyaller ve botlar eskisi gibi kapanmış mumlarla çalışır.

Çalıştırma:  python canli_fiyat.py
Gerekenler:  pip install redis   ve   REDIS_URL (ortam değişkeni ya da config.py)
"""
from __future__ import annotations

import json
import logging
import os
import sys
import time

import config

try:
    import MetaTrader5 as mt5
    import redis
except ImportError as exc:
    print(f"HATA: eksik paket ({exc.name}). Kutuda: pip install MetaTrader5 redis"); sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger("canli_fiyat")

CHANNEL = "mt5:quote"
POLL_S = 0.25
KEEPALIVE_S = 30            # fiyat değişmese de bağlantı canlı kalsın
STALE_S = 120               # tik bu kadar süredir değişmediyse piyasa kapalı sayılır


def connect_mt5() -> bool:
    path = getattr(config, "MT5_TERMINAL_PATH", None)
    kw = dict(login=config.MT5_ACCOUNT, password=config.MT5_PASSWORD,
              server=config.MT5_SERVER) if config.MT5_ACCOUNT else {}
    if not (mt5.initialize(path, **kw) if path else mt5.initialize(**kw)):
        log.error("MT5'e bağlanılamadı: %s", mt5.last_error()); return False
    info = mt5.account_info()
    server = str(getattr(info, "server", "") or "")
    if info is None or server.upper().startswith("DBG"):     # kutudaki izleme terminali
        log.error("Yanlış terminal: %s", server or "oturum yok"); mt5.shutdown(); return False
    for symbol in config.RECORDER_SYMBOLS.values():
        mt5.symbol_select(symbol, True)
    log.info("MT5 bağlı: %s", server)
    return True


def main() -> None:
    url = os.getenv("REDIS_URL") or getattr(config, "REDIS_URL", "")
    if not url:
        log.error("REDIS_URL yok"); sys.exit(1)
    out = redis.from_url(url, socket_timeout=5, socket_connect_timeout=5)
    while not connect_mt5():
        time.sleep(15)

    seen: dict[str, tuple[int, float]] = {}   # sembol → (tik damgası, değiştiği an)
    sent: dict[str, float] = {}
    last_sent = last_check = time.monotonic()
    while True:
        started = time.monotonic()
        changed: dict[str, float] = {}
        live: dict[str, float] = {}
        for name, symbol in config.RECORDER_SYMBOLS.items():
            tick = mt5.symbol_info_tick(symbol)
            if not tick or tick.bid <= 0:
                continue
            if name not in seen:
                seen[name] = (tick.time_msc, started - STALE_S)   # ilk tik eski olabilir, değişince yayınla
            elif tick.time_msc != seen[name][0]:
                seen[name] = (tick.time_msc, started)
            if started - seen[name][1] >= STALE_S:
                continue
            live[name] = tick.bid
            if tick.bid != sent.get(name):
                changed[name] = tick.bid
        quotes = changed or (live if started - last_sent >= KEEPALIVE_S else {})
        if quotes:
            try:
                out.publish(CHANNEL, json.dumps({"q": quotes}))
                sent.update(quotes)
                last_sent = started
            except redis.RedisError as exc:
                log.warning("Yayın gecikti (%s), yeniden denenecek", type(exc).__name__)
                time.sleep(2)
        if started - last_check >= 15:
            last_check = started
            if mt5.account_info() is None:
                log.warning("MT5 koptu, yeniden bağlanılıyor")
                mt5.shutdown()
                while not connect_mt5():
                    time.sleep(15)
        time.sleep(max(0.0, POLL_S - (time.monotonic() - started)))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        mt5.shutdown()

"""
data_recorder.py — SÜREKLI OHLC + indicator kaydedici  (MT5 kutusunda, botla paralel)
====================================================================================
NEDEN: MT5 bridge 1m yayınlamıyor ve diğer TF'ler de ~periyodik donuyor. Bu script
MT5'ten DOĞRUDAN çekip Supabase'e yazar → veri donması KALICI biter, üstüne her
mum için TÜM indicator değerleri kaydedilir (gelişim/forensik analiz için).

Yazılan tablolar:
  • candle_cache         (OHLC, mevcut tablo — bot/paneller bunu okur)
  • indicator_snapshots  (her kapalı mum için tam indicator seti, ind JSONB)

Zaman: MT5 Python API time'ı UTC kabul edilir (offset 0 — backend/candle_cache
konvansiyonuyla birebir aynı).

Çalıştırma:  python data_recorder.py
Ayar:        config.py  (RECORDER_SYMBOLS / RECORDER_TIMEFRAMES / SUPABASE_*)
"""
from __future__ import annotations
import sys
import time
import logging
from datetime import datetime, timezone

import config
from broker_time import rule_matches_measured, rule_offset_for_utc, rule_offset_sec
from indicators import compute_all

try:
    import MetaTrader5 as mt5
except ImportError:
    print("HATA: MetaTrader5 yok. Bu script MT5 kutusunda çalışır."); sys.exit(1)
try:
    from supabase import create_client
except ImportError:
    print("HATA: pip install supabase"); sys.exit(1)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(levelname)s  %(message)s",
                    handlers=[logging.StreamHandler(),
                              logging.FileHandler("data_recorder.log", encoding="utf-8")])
log = logging.getLogger("recorder")

TF_MAP = {"1m": mt5.TIMEFRAME_M1, "5m": mt5.TIMEFRAME_M5, "15m": mt5.TIMEFRAME_M15,
          "30m": mt5.TIMEFRAME_M30, "1h": mt5.TIMEFRAME_H1}
CHART_TF_MAP = {
    "1m": getattr(mt5, "TIMEFRAME_M1", None),
    "5m": getattr(mt5, "TIMEFRAME_M5", None),
    "15m": getattr(mt5, "TIMEFRAME_M15", None),
    "30m": getattr(mt5, "TIMEFRAME_M30", None),
    "1h": getattr(mt5, "TIMEFRAME_H1", None),
    "4h": getattr(mt5, "TIMEFRAME_H4", None),
    "1d": getattr(mt5, "TIMEFRAME_D1", None),
}
DEFAULT_CHART_EXTRA_SYMBOLS = {
    "EURUSD": "EURUSD",
    "GBPUSD": "GBPUSD",
    "USDJPY": "USDJPY",
    "USDCHF": "USDCHF",
    "AUDUSD": "AUDUSD",
    "USDCAD": "USDCAD",
    "GBPJPY": "GBPJPY",
    "USDTRY": "USDTRY",
    "BTCUSD": "BTCUSD",
    "ETHUSD": "ETHUSD",
    "SOLUSD": "SOLUSD",
    "XAGUSD": "XAGUSD",
    "UKOIL": "SpotBrent",
    "US500": "US500",
    "US30": "US30",
}
CHART_EXTRA_ENABLED = bool(getattr(config, "CHART_EXTRA_ENABLED", True))
CHART_EXTRA_SYMBOLS = dict(getattr(config, "CHART_EXTRA_SYMBOLS", DEFAULT_CHART_EXTRA_SYMBOLS))
CHART_EXTRA_TIMEFRAMES = tuple(getattr(config, "CHART_EXTRA_TIMEFRAMES", ("1m", "5m", "15m", "30m", "1h", "4h", "1d")))
CHART_EXTRA_INITIAL_BARS = {"1m": 120, "5m": 260, "15m": 260, "30m": 260, "1h": 260, "4h": 260, "1d": 260}
CHART_EXTRA_POLL_BARS = {"1m": 6, "5m": 4, "15m": 4, "30m": 4, "1h": 4, "4h": 3, "1d": 3}
HIST_BARS = 320           # steady-state pencere (ema200 + pay)
CACHE_SOURCE = "mt5_box"  # candle_cache.source: gün-içi barların tek yazarı
CC_CHUNK = 1000           # candle_cache upsert batch boyutu


# ── MT5 BAĞLANTI DOĞRULAMASI + KENDİNİ ONARMA (2026-11-23) ──────────────────
# 2026-11-19 05:05 UTC'de Pepperstone terminali yeniden başladı. Kaydedici eski
# terminalin IPC bağlantısında kaldı: tick ve copy_rates sessizce None döndü, döngü
# her dakika "kayıt @" yazdı ama 4,5 gün tek bar yazmadı. Süreç canlı göründüğü için
# izleyici de sağlık denetimi de bir şey görmedi. Şimdi: (a) bağlanılan hesap
# doğrulanır (kutuda ikinci terminal DBG 303733 var, yolsuz initialize ona gidebilir);
# (b) bağlantı her döngüde yoklanır, koparsa yeniden kurulur; kurulamazsa süreç
# çıkar ve izleyici onu yeniden başlatır.
RECONNECT_AFTER_FAILS = int(getattr(config, "RECORDER_RECONNECT_AFTER", 2))
RECONNECT_MAX_FAILS = int(getattr(config, "RECORDER_RECONNECT_MAX_FAILS", 5))
FOREIGN_SERVER_PREFIX = "DBG"


def _expected_login() -> int | None:
    """Beklenen hesap: RECORDER_EXPECTED_LOGIN, yoksa login modundaki MT5_ACCOUNT, yoksa None."""
    value = getattr(config, "RECORDER_EXPECTED_LOGIN", None) or getattr(config, "MT5_ACCOUNT", None)
    try:
        return int(value) if value else None
    except (TypeError, ValueError):
        return None


def account_problem(account, expected_login: int | None) -> str | None:
    """SAF: bağlanılan hesap kaydedici için uygun mu? Uygunsa None, değilse sebep."""
    if account is None:
        return "account_info() boş (terminal oturumu yok)"
    server = str(getattr(account, "server", "") or "")
    if server.upper().startswith(FOREIGN_SERVER_PREFIX):
        return f"yanlış terminal: sunucu {server} (DBG izleme terminali)"
    login = getattr(account, "login", None)
    if expected_login and login != expected_login:
        return f"yanlış hesap: {login} (beklenen {expected_login})"
    return None


def connect_mt5() -> bool:
    # LOGIN modu / ATTACH modu (MT5_ACCOUNT boş → açık terminale bağlan).
    # 2026-07-26: attach kurulumunda login=0 → '(-2, Invalid params)'.
    path = getattr(config, "MT5_TERMINAL_PATH", None)
    if not path:
        log.warning("config.MT5_TERMINAL_PATH boş — yolsuz initialize DBG terminaline bağlanabilir")
    kw = {}
    if config.MT5_ACCOUNT:
        kw = dict(login=config.MT5_ACCOUNT, password=config.MT5_PASSWORD, server=config.MT5_SERVER)
    ok = mt5.initialize(path, **kw) if path else mt5.initialize(**kw)
    if not ok:
        log.error("mt5.initialize başarısız: %s", mt5.last_error()); return False
    info = mt5.account_info()
    problem = account_problem(info, _expected_login())
    if problem:
        log.error("MT5 bağlantısı REDDEDİLDİ: %s | yol=%s", problem, path)
        mt5.shutdown()
        return False
    log.info("MT5 bağlı | hesap=%s sunucu=%s broker=%s yol=%s", getattr(info, "login", "?"),
             getattr(info, "server", "?"), getattr(info, "company", "?"), path)
    return True


def mt5_link_ok(probe_symbol: str | None) -> bool:
    """Terminal IPC'si canlı mı? terminal_info veya geçmiş bar okunamıyorsa kopuktur.

    Broker bağlantısının düşmesi (terminal_info().connected=False) burada sayılmaz:
    onun çaresi yeniden bağlanmak değil, kutuda hesap girişidir (sağlık denetimi bildirir).
    """
    try:
        if mt5.terminal_info() is None:
            return False
        if probe_symbol and mt5.copy_rates_from_pos(probe_symbol, mt5.TIMEFRAME_M1, 1, 1) is None:
            return False
        return True
    except Exception:
        return False


def ensure_link(state: dict, resolved: dict) -> bool:
    """Bağlantı kopuksa yeniden kur. Dönüş: bu döngüde kayıt yapılabilir mi."""
    probe = next((s for s in resolved.values() if s), None)
    if mt5_link_ok(probe):
        state["fails"] = 0
        return True
    state["fails"] = state.get("fails", 0) + 1
    log.warning("MT5 bağlantısı yanıt vermiyor (%d. döngü, %s okunamadı)", state["fails"], probe)
    if state["fails"] < RECONNECT_AFTER_FAILS:
        return False
    mt5.shutdown()
    if connect_mt5():
        resolved.update({fx: resolve(m) for fx, m in config.RECORDER_SYMBOLS.items()})
        log.warning("MT5 bağlantısı YENİDEN KURULDU — kayıt sürüyor")
        state["fails"] = 0
        return True
    if state["fails"] >= RECONNECT_AFTER_FAILS + RECONNECT_MAX_FAILS:
        log.error("MT5'e %d denemede yeniden bağlanılamadı — çıkılıyor (izleyici yeniden başlatır)",
                  RECONNECT_MAX_FAILS)
        sys.exit(3)
    return False


def supa():
    if not config.SUPABASE_URL or not config.SUPABASE_SERVICE_KEY:
        log.error("config.SUPABASE_URL / SUPABASE_SERVICE_KEY boş — doldur."); sys.exit(1)
    return create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)


# ── MT5 SUNUCU SAATİ → GERÇEK UTC (2026-07-28 düzeltmesi) ───────────────────
# MT5'in copy_rates/tick `time` alanı epoch GİBİ görünür ama BROKER SUNUCU
# saatindedir (IC Markets: kış UTC+2, ABD-yaz UTC+3). Bunu doğrudan
# `fromtimestamp(..., tz=utc)` ile yazmak barları 2-3 saat İLERİ etiketler.
#
# Bulunan hasar (research/ndx_buy_lab/RAPOR.md §1): candle_cache'e 3 saat kaymış
# damgalar yazılıyordu → (a) sinyal↔mum eşleşmesi bozuk, (b) bayatlık kontrolleri
# "gelecekten gelen bar" gördüğü için hep taze sanıyor, (c) backend'in Redis
# köprüsü DOĞRU UTC yazdığı için bu script periyodik toplu yazımda doğru
# satırların ÜZERİNE kaymış veri basıyordu.
#
# Çözüm: offset'i çalışma anında ÖLÇ (sunucu tick zamanı − gerçek UTC), 15 dk'ya
# yuvarla. Böylece DST geçişleri ve broker değişiklikleri kendiliğinden çözülür.
_SERVER_OFFSET_SEC = 0
_OFFSET_KNOWN = False        # ilk başarılı ölçüm yapıldı mı (0 = "bilinmiyor" ile karışmasın)

# ── OFFSET ÖLÇÜM SAĞLAMLIĞI (2026-07-31 düzeltmesi) ─────────────────────────
# Eski sürüm 15 dk'ya yuvarlıyor ve TEK sembolün tick'ine güveniyordu. İki kaza:
#   1. Bayat tick (piyasa kapalı/sembol donmuş) → delta saatlerce sapar, 900'e
#      yuvarlanınca "makul" görünür. 2026-07-30 17:45'te ölçüm +135 dk çıktı
#      (doğrusu +180) → 68 dakika boyunca barlar 45 dk kaymış damgayla yazıldı.
#   2. 15 dk'lık yuvarlama 30m/1h ızgarasını BOZAR: 45 dk kayma :15/:45
#      damgaları üretir, upsert anahtarı farklı olduğu için doğru satırı EZMEZ →
#      hayalet bar kalıcı olarak birikir (temizlik öncesi 1h'te 18.006 satır).
# Çözüm: (a) TAM SAATE yuvarla — gerçek broker offset'leri tam saattir
# (Pepperstone UTC+2/+3); (b) her sembolün ölçümü toleranstan geçsin;
# (c) semboller arası ÇOĞUNLUK uzlaşması ara; (d) ölçülemezse 0'a düşme,
# bilinen son offset'i KORU.
OFFSET_SNAP_SEC = 3600       # tam saate yuvarla (30m/1h ızgarası korunur)
OFFSET_TOLERANCE_SEC = 240   # ham ölçüm, yuvarlanmış değerden en fazla bu kadar sapabilir
OFFSET_MAX_ABS_SEC = 14 * 3600   # |offset| bu değeri aşarsa ölçüm saçmadır
STALE_TICK_SEC = 120             # son tik bundan eskiyse (kural saatine göre) ölçüme oy veremez
FUTURE_TOL_SEC = 120             # kapanışı now+bu kadarı aşan bar YAZILMAZ (gelecek bar reddi)
_TF_SEC = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}


def detect_server_offset() -> int | None:
    """MT5 sunucu saati − gerçek UTC farkı (saniye).

    Dönüş: uzlaşılan offset, ya da güvenilir ölçüm yoksa None (çağıran mevcut
    offset'i korur — asla sessizce 0'a düşmez).
    """
    import time as _time
    from collections import Counter

    votes: list[int] = []
    detail: list[str] = []
    now = _time.time()
    rule = rule_offset_for_utc(now)
    for sym in list(config.RECORDER_SYMBOLS.values()):
        try:
            if not mt5.symbol_select(sym, True):
                continue
            tick = mt5.symbol_info_tick(sym)
            if not tick or not tick.time:
                continue
            # 2026-11-30: BAYAT TİK REDDİ. Piyasa kapalıyken tüm sembollerin son tiki aynı an olduğundan
            # kapanıştan tam N saat sonra ölçülen fark ±4 dk'ya girip oybirliğiyle kabul ediliyordu:
            # 11-28 Cumartesi −2 s, 11-29 Pazar açılışı ≈ −9 s → barlar +11 saat ileri damgalandı.
            age = (now + rule) - tick.time
            if age > STALE_TICK_SEC:
                detail.append(f"{sym}=BAYAT({age/60:.0f}dk)")
                continue
            delta = tick.time - now
            snapped = int(round(delta / OFFSET_SNAP_SEC) * OFFSET_SNAP_SEC)
            if abs(delta - snapped) > OFFSET_TOLERANCE_SEC:
                # bayat tick / donmuş sembol: tam saate oturmuyor → OYU SAYMA
                detail.append(f"{sym}=RED({delta/60:+.1f}dk)")
                continue
            if abs(snapped) > OFFSET_MAX_ABS_SEC:
                detail.append(f"{sym}=RED(sınır dışı {snapped/3600:+.1f}s)")
                continue
            votes.append(snapped)
            detail.append(f"{sym}={snapped/60:+.0f}dk")
        except Exception:
            continue

    if not votes:
        log.warning("sunucu saat offset'i ölçülemedi (%s) — mevcut offset korunuyor: %+.0f dk",
                    ", ".join(detail) or "tick yok", _SERVER_OFFSET_SEC / 60.0)
        return None

    winner, n = Counter(votes).most_common(1)[0]
    if winner != rule:
        # Kural (broker_time: sunucu = NY+7) esas; taze ölçüm uymuyorsa broker değişmiş olabilir → DAMGA KAYDIRMA, bağır.
        log.error("offset ölçümü %+d dk ama broker_time kuralı %+d dk (%s) — mevcut offset korunuyor; "
                  "broker saat kuralı değiştiyse broker_time.py güncellenmeli", winner // 60, rule // 60, ", ".join(detail))
        return None
    if n * 2 <= len(votes) and len(votes) > 1:
        # net çoğunluk yok (ör. 2'ye 2) — belirsiz ölçümle damga kaydırma
        log.warning("offset uzlaşması yok (%s) — mevcut offset korunuyor: %+.0f dk",
                    ", ".join(detail), _SERVER_OFFSET_SEC / 60.0)
        return None

    log.info("MT5 sunucu saat offset'i: %+.1f dk (%d/%d sembol uzlaştı: %s)",
             winner / 60.0, n, len(votes), ", ".join(detail))
    return int(winner)


def _history_rule_trusted() -> bool:
    """Canlı ölçüm dönem kuralıyla uyuşuyor mu (broker_time.py)?"""
    return rule_matches_measured(_SERVER_OFFSET_SEC, time.time())


def _utc_epoch(epoch: int) -> int:
    """_iso ile aynı çeviri, epoch olarak."""
    offset = rule_offset_sec(epoch) if _history_rule_trusted() else _SERVER_OFFSET_SEC
    return int(epoch - offset)


def _iso(epoch: int) -> str:
    """Broker sunucu epoch'unu GERÇEK UTC ISO damgasına çevir.

    2026-11-04: tek offset yalnız yakın barlar için doğrudur. Açılış backfill'i
    11-02/11-03'te geçmişi +2 ile yazıp 11-01 öncesi ~106 bin satırı 60 dk geç
    damgaladı. Geçmiş bar kendi döneminin kuralıyla çevrilir; kural canlı ölçüme
    uymuyorsa ölçülen offset kullanılır ve derin backfill yapılmaz (record).
    """
    offset = rule_offset_sec(epoch) if _history_rule_trusted() else _SERVER_OFFSET_SEC
    return datetime.fromtimestamp(epoch - offset, tz=timezone.utc).isoformat()


_source_column_known: bool | None = None


def _source_column_available(client) -> bool:
    """candle_cache.source var mı? Migration 20261104 uygulanınca kendiliğinden kullanılır."""
    global _source_column_known
    if _source_column_known is None:
        try:
            client.table("candle_cache").select("source").limit(1).execute()
            _source_column_known = True
        except Exception:
            _source_column_known = False
            log.warning("candle_cache.source kolonu yok, etiketsiz yazılıyor")
    return _source_column_known


def record(client, fx_symbol: str, mt5_symbol: str, tf_name: str, tf_const,
           last_seen: dict) -> None:
    key = (fx_symbol, tf_name)
    deep = key not in last_seen and _history_rule_trusted()         # ilk koşu: derin backfill
    if key not in last_seen and not deep:
        log.error("%s %s: offset %+d dk dönem kuralına uymuyor, derin backfill ATLANDI "
                  "(broker_time.py gözden geçirilmeli)", fx_symbol, tf_name, _SERVER_OFFSET_SEC // 60)
    count = config.RECORDER_BACKFILL_BARS.get(tf_name, HIST_BARS) if deep else HIST_BARS
    rates = mt5.copy_rates_from_pos(mt5_symbol, tf_const, 1, count)  # 1 = forming'i atla
    if rates is None or len(rates) < 30:
        return
    o = [float(r["open"]) for r in rates]; h = [float(r["high"]) for r in rates]
    l = [float(r["low"]) for r in rates];  c = [float(r["close"]) for r in rates]
    v = [float(r["tick_volume"]) for r in rates]
    t = [int(r["time"]) for r in rates]
    prev = last_seen.get(key, 0)
    new_idx = [i for i in range(len(t)) if t[i] > prev]
    # 2026-11-30 GELECEK BAR REDDİ: UTC kapanışı şimdiyi aşan bar yanlış offset demektir → yazma, bağır
    now_s = time.time()
    tf_s = _TF_SEC.get(tf_name, 60)
    future = [i for i in new_idx if _utc_epoch(t[i]) + tf_s > now_s + FUTURE_TOL_SEC]
    if future:
        log.error("%s %s: %d bar GELECEKTE görünüyor (offset %+d dk) — yazılmadı", fx_symbol, tf_name,
                  len(future), _SERVER_OFFSET_SEC // 60)
        skip = set(future)
        new_idx = [i for i in new_idx if i not in skip]
    if not new_idx:
        return

    now = datetime.now(timezone.utc).isoformat()
    # 1) candle_cache — tüm yeni kapalı barlar (chunk'lı: backfill binlerce satır olabilir)
    cc_rows = [{"symbol": fx_symbol, "timeframe": tf_name, "candle_time": _iso(t[i]),
                "open": o[i], "high": h[i], "low": l[i], "close": c[i],
                "volume": v[i], "fetched_at": now} for i in new_idx]
    if _source_column_available(client):
        for row in cc_rows:
            row["source"] = CACHE_SOURCE
    for j in range(0, len(cc_rows), CC_CHUNK):
        try:
            client.table("candle_cache").upsert(
                cc_rows[j:j + CC_CHUNK], on_conflict="symbol,timeframe,candle_time").execute()
        except Exception as e:
            log.warning("%s %s candle_cache upsert hata: %s", fx_symbol, tf_name, e)

    # 2) indicator_snapshots — yeni barlar (poll başına tavan; gap OHLC olarak dolar,
    #    indicator istenirse candle_cache'ten sonradan yeniden hesaplanabilir)
    ind_rows = []
    for i in new_idx[-config.RECORDER_MAX_IND_PER_POLL:]:
        if i < 30:
            continue
        ind = compute_all(o[:i + 1], h[:i + 1], l[:i + 1], c[:i + 1], v[:i + 1])
        ind_rows.append({"symbol": fx_symbol, "timeframe": tf_name, "candle_time": _iso(t[i]),
                         "open": o[i], "high": h[i], "low": l[i], "close": c[i],
                         "volume": v[i], "ind": ind})
    # indicator satırları 29 anahtarlı JSONB taşır; 120'lik tek upsert Supabase
    # statement timeout'una (57014) düşüyordu ve hata YUTULUP tekrar denenmiyordu
    # → o barın göstergeleri kalıcı olarak kayboluyordu (denetimde XAUUSD 1h
    # kapsamı %54'e inmişti). Küçük parça + azalan boyutla yeniden deneme.
    _upsert_indicators(client, fx_symbol, tf_name, ind_rows)

    last_seen[key] = t[new_idx[-1]]          # yalnız YAZILAN son bar (atlanan gelecek barlar sonra yeniden denenir)
    log.info("  %-12s %-3s: +%d bar (son %s)", fx_symbol, tf_name, len(new_idx),
             _iso(t[new_idx[-1]])[11:16])


IND_CHUNK = 25            # JSONB ağır → küçük parça
IND_RETRY_CHUNKS = (25, 10, 1)


def _upsert_indicators(client, fx_symbol: str, tf_name: str, ind_rows: list) -> None:
    """indicator_snapshots upsert — parçalı ve zaman aşımına dayanıklı."""
    if not ind_rows:
        return
    failed = 0
    for j in range(0, len(ind_rows), IND_CHUNK):
        batch = ind_rows[j:j + IND_CHUNK]
        for size in IND_RETRY_CHUNKS:      # aynı batch'i giderek küçülterek dene
            ok = True
            for k in range(0, len(batch), size):
                try:
                    client.table("indicator_snapshots").upsert(
                        batch[k:k + size],
                        on_conflict="symbol,timeframe,candle_time").execute()
                except Exception as e:
                    ok = False
                    if size == IND_RETRY_CHUNKS[-1]:   # tek satır bile geçmedi
                        failed += 1
                        log.warning("%s %s indicator upsert BAŞARISIZ (%d satır): %s",
                                    fx_symbol, tf_name, len(batch[k:k + size]), e)
                    break
            if ok:
                break
    if failed:
        log.warning("%s %s: %d indicator parçası yazılamadı — kapsama boşluğu oluştu",
                    fx_symbol, tf_name, failed)


# ── R1 YUVARLANAN UZLAŞTIRMA (2026-11-30, docs/VERI_BEKCISI.md) ─────────────
# Eskiden bir bar yalnız bir kez yazılırdı: upsert zaman aşımı, kaydedici kesintisi ya da poll başına gösterge
# tavanı (RECORDER_MAX_IND_PER_POLL) yüzünden kaçan satır elle `scripts/backfill_indicators.py` koşulana dek
# kalıcı boşluk kalıyordu. Artık her RECONCILE_EVERY_S'de son pencere candle_cache'e yeniden yazılır ve
# indicator_snapshots'ta EKSİK olan barlar canlıyla aynı pencereyle (HIST_BARS) hesaplanıp eklenir. Var olan
# gösterge satırına dokunulmaz. Açılışta (derin backfill sonrası) pencere derin backfill boyudur.
RECONCILE_EVERY_S = int(getattr(config, "RECORDER_RECONCILE_EVERY_S", 1800))
GAP_FILL_MAX = int(getattr(config, "RECORDER_GAP_FILL_MAX", 3000))      # anahtar başına tek turda hesaplanacak eksik bar
IND_MIN_BARS = 30
EXISTING_PAGE = 1000


def _epoch_of(value) -> int:
    return int(datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp())


def _existing_times(client, fx_symbol: str, tf_name: str, start_iso: str, end_iso: str) -> set[int] | None:
    """indicator_snapshots'ta pencerede var olan barların UTC epoch kümesi; okuma hatasında None (yazma yok)."""
    out: set[int] = set()
    start = 0
    try:
        while True:
            res = (client.table("indicator_snapshots").select("candle_time").eq("symbol", fx_symbol)
                   .eq("timeframe", tf_name).gte("candle_time", start_iso).lte("candle_time", end_iso)
                   .order("candle_time").range(start, start + EXISTING_PAGE - 1).execute())
            rows = getattr(res, "data", None) or []
            out.update(_epoch_of(r["candle_time"]) for r in rows)
            if len(rows) < EXISTING_PAGE:
                return out
            start += EXISTING_PAGE
    except Exception as e:
        log.warning("%s %s uzlaştırma okuma hata: %s — bu tur atlandı", fx_symbol, tf_name, e)
        return None


def reconcile(client, fx_symbol: str, mt5_symbol: str, tf_name: str, tf_const, count: int = HIST_BARS) -> int:
    """Son `count` kapalı barı candle_cache'e yeniden yaz, indicator_snapshots boşluklarını doldur. Eklenen gösterge sayısı."""
    rates = mt5.copy_rates_from_pos(mt5_symbol, tf_const, 1, count)
    if rates is None or len(rates) < IND_MIN_BARS:
        return 0
    o = [float(r["open"]) for r in rates]; h = [float(r["high"]) for r in rates]
    l = [float(r["low"]) for r in rates];  c = [float(r["close"]) for r in rates]
    v = [float(r["tick_volume"]) for r in rates]
    t = [int(r["time"]) for r in rates]
    now_s = time.time()
    tf_s = _TF_SEC.get(tf_name, 60)
    keep = [i for i in range(len(t)) if _utc_epoch(t[i]) + tf_s <= now_s + FUTURE_TOL_SEC]
    if not keep:
        return 0
    stamp = datetime.now(timezone.utc).isoformat()
    cc_rows = [{"symbol": fx_symbol, "timeframe": tf_name, "candle_time": _iso(t[i]), "open": o[i], "high": h[i],
                "low": l[i], "close": c[i], "volume": v[i], "fetched_at": stamp} for i in keep]
    if _source_column_available(client):
        for row in cc_rows:
            row["source"] = CACHE_SOURCE
    for j in range(0, len(cc_rows), CC_CHUNK):
        try:
            client.table("candle_cache").upsert(cc_rows[j:j + CC_CHUNK], on_conflict="symbol,timeframe,candle_time").execute()
        except Exception as e:
            log.warning("%s %s uzlaştırma candle_cache hata: %s", fx_symbol, tf_name, e)
    have = _existing_times(client, fx_symbol, tf_name, _iso(t[keep[0]]), _iso(t[keep[-1]]))
    if have is None:
        return 0
    missing = [i for i in keep if i >= IND_MIN_BARS and _utc_epoch(t[i]) not in have][-GAP_FILL_MAX:]
    rows = []
    for i in missing:
        a = max(0, i - HIST_BARS + 1)
        ind = compute_all(o[a:i + 1], h[a:i + 1], l[a:i + 1], c[a:i + 1], v[a:i + 1])
        rows.append({"symbol": fx_symbol, "timeframe": tf_name, "candle_time": _iso(t[i]), "open": o[i], "high": h[i],
                     "low": l[i], "close": c[i], "volume": v[i], "ind": ind})
    if rows:
        _upsert_indicators(client, fx_symbol, tf_name, rows)
        log.warning("%s %s uzlaştırma: %d eksik gösterge barı dolduruldu (%s → %s)", fx_symbol, tf_name, len(rows),
                    rows[0]["candle_time"][:16], rows[-1]["candle_time"][:16])
    return len(rows)


def reconcile_all(client, resolved: dict, deep: bool) -> None:
    for fx, rs in resolved.items():
        if not rs:
            continue
        for tf_name in config.RECORDER_TIMEFRAMES:
            tf_const = TF_MAP.get(tf_name)
            if tf_const is None:
                continue
            count = config.RECORDER_BACKFILL_BARS.get(tf_name, HIST_BARS) if deep and _history_rule_trusted() else HIST_BARS
            try:
                reconcile(client, fx, rs, tf_name, tf_const, count)
            except Exception as e:
                log.exception("%s %s uzlaştırma hata: %s", fx, tf_name, e)


def record_chart_symbols(client, chart_resolved: dict, chart_last_seen: dict) -> int:
    """Lightweight OHLCV-only candle_cache feed for the 15 extra Aether Studio chart instruments
    (plus 4h/1d for core symbols). Never touches indicator_snapshots or delays the live bot.
    """
    if not CHART_EXTRA_ENABLED or not chart_resolved:
        return 0
    now_s = time.time()
    stamp = datetime.now(timezone.utc).isoformat()
    use_source = _source_column_available(client)
    batch_rows: list[dict] = []
    pending_last_seen: dict[tuple[str, str], int] = {}

    for fx_symbol, mt5_symbol in chart_resolved.items():
        if not mt5_symbol:
            continue
        tfs = ("4h", "1d") if fx_symbol in config.RECORDER_SYMBOLS else CHART_EXTRA_TIMEFRAMES
        for tf_name in tfs:
            tf_const = CHART_TF_MAP.get(tf_name)
            if tf_const is None:
                continue
            key = (fx_symbol, tf_name)
            is_init = key not in chart_last_seen
            count = CHART_EXTRA_INITIAL_BARS.get(tf_name, 260) if is_init else CHART_EXTRA_POLL_BARS.get(tf_name, 4)
            try:
                rates = mt5.copy_rates_from_pos(mt5_symbol, tf_const, 1, count)
            except Exception as exc:
                log.debug("%s %s chart copy_rates hata: %s", fx_symbol, tf_name, exc)
                continue
            if rates is None or len(rates) == 0:
                continue
            prev = chart_last_seen.get(key, 0)
            tf_s = _TF_SEC.get(tf_name, 60)
            latest_written = prev
            for r in rates:
                bar_t = int(r["time"])
                if bar_t <= prev:
                    continue
                if _utc_epoch(bar_t) + tf_s > now_s + FUTURE_TOL_SEC:
                    continue
                row = {
                    "symbol": fx_symbol,
                    "timeframe": tf_name,
                    "candle_time": _iso(bar_t),
                    "open": float(r["open"]),
                    "high": float(r["high"]),
                    "low": float(r["low"]),
                    "close": float(r["close"]),
                    "volume": float(r["tick_volume"]),
                    "fetched_at": stamp,
                }
                if use_source:
                    row["source"] = CACHE_SOURCE
                batch_rows.append(row)
                if bar_t > latest_written:
                    latest_written = bar_t
            if latest_written > prev:
                pending_last_seen[key] = latest_written

    if not batch_rows:
        return 0

    written = 0
    for j in range(0, len(batch_rows), CC_CHUNK):
        chunk = batch_rows[j : j + CC_CHUNK]
        try:
            client.table("candle_cache").upsert(
                chunk, on_conflict="symbol,timeframe,candle_time"
            ).execute()
            written += len(chunk)
        except Exception as exc:
            log.warning("chart_extra candle_cache upsert hata (%d satır): %s", len(chunk), exc)

    if written > 0:
        chart_last_seen.update(pending_last_seen)
        log.info("  [chart-15] +%d bar candle_cache'e yazıldı (%d akış güncellendi)",
                 written, len(pending_last_seen))
    return written


# ── Pepperstone VIX → Supabase vix_live (2026-12-12, VA-07) ──
# Pepperstone `VIX` vadeli tabanlı CFD'dir, spot VIX DEĞİL (defter E190: spot'tan −3…+1,6 puan farklı).
# Ham değeri ayrı etiketle yazar; backend bunu yalnız Yahoo spot'unu ileri taşımak için kullanır
# (spot(t−15) + β·ΔPep). Eski `symbol='VIX'` satırı backend'de artık okunmaz.
VIX_PEP_SYMBOL = "VIX"
VIX_PEP_ROW = "VIX_PEP_FUT"
VIX_PEP_SOURCE = "pepperstone:VIX:futures_cfd"
VIX_PEP_MAX_TICK_AGE_S = 300      # daha eski tik (piyasa kapalı) yazılmaz


def _vix_pep_value(tick) -> float | None:
    bid, ask, last = (float(getattr(tick, k, 0.0) or 0.0) for k in ("bid", "ask", "last"))
    if bid > 0 and ask >= bid:
        return round((bid + ask) / 2.0, 4)
    for v in (last, bid, ask):
        if v > 0:
            return v
    return None


def record_vix_live(client, vix_symbol: str | None) -> bool:
    """Pepperstone VIX tikini `vix_live` VIX_PEP_FUT satırına yazar (ts_utc = tikin gerçek UTC zamanı)."""
    if not vix_symbol or not getattr(config, "RECORDER_VIX_LIVE", True):
        return False
    tick = mt5.symbol_info_tick(vix_symbol)
    if tick is None or not getattr(tick, "time", 0):
        return False
    t_utc = _utc_epoch(int(tick.time))
    if time.time() - t_utc > VIX_PEP_MAX_TICK_AGE_S:
        return False
    v = _vix_pep_value(tick)
    if v is None:
        return False
    client.table("vix_live").upsert({"symbol": VIX_PEP_ROW, "value": v, "ts_utc": _iso(int(tick.time)),
                                     "source": VIX_PEP_SOURCE}).execute()
    return True


def resolve(mt5_symbol: str) -> str | None:
    if mt5.symbol_info(mt5_symbol) is not None:
        mt5.symbol_select(mt5_symbol, True)
        return mt5_symbol
    log.warning("%s MT5'te bulunamadı — atlandı", mt5_symbol)
    return None


def main():
    log.info("=" * 60)
    log.info("data_recorder başlıyor — semboller=%s TF=%s",
             list(config.RECORDER_SYMBOLS), config.RECORDER_TIMEFRAMES)
    log.info("=" * 60)
    if not connect_mt5():
        sys.exit(1)
    client = supa()
    last_seen: dict = {}
    chart_last_seen: dict = {}
    resolved = {fx: resolve(m) for fx, m in config.RECORDER_SYMBOLS.items()}
    chart_map = {**config.RECORDER_SYMBOLS, **CHART_EXTRA_SYMBOLS}
    chart_resolved = {fx: resolve(m) for fx, m in chart_map.items()} if CHART_EXTRA_ENABLED else {}
    if CHART_EXTRA_ENABLED:
        ok_extra = [fx for fx, rs in chart_resolved.items() if rs and fx not in config.RECORDER_SYMBOLS]
        log.info("chart_extra aktif: %d/%d sembol çözüldü (%s)",
                 len(ok_extra), len(CHART_EXTRA_SYMBOLS), ", ".join(ok_extra))

    # Açılışta güvenilir offset ŞART — bilinen önceki değer yok, yanlış damga
    # tüm backfill'i zehirler. Ölçülemezse yaz(ma)dan çık (fail-closed).
    global _SERVER_OFFSET_SEC, _OFFSET_KNOWN
    for attempt in range(1, 6):
        off = detect_server_offset()
        if off is not None:
            _SERVER_OFFSET_SEC, _OFFSET_KNOWN = off, True
            break
        log.warning("açılış offset ölçümü %d/5 başarısız — 10 sn sonra tekrar", attempt)
        time.sleep(10)
    if not _OFFSET_KNOWN:
        # 2026-11-30: taze tik yoksa (hafta sonu/açılış) broker_time kuralı güvenilir varsayılan
        _SERVER_OFFSET_SEC, _OFFSET_KNOWN = rule_offset_for_utc(time.time()), True
        log.warning("açılış ölçümü yok — broker_time kuralı kullanılıyor: %+d dk", _SERVER_OFFSET_SEC // 60)
    if not _OFFSET_KNOWN:
        log.error("sunucu saat offset'i açılışta ölçülemedi — YAZMADAN ÇIKILIYOR "
                  "(yanlış damgalı bar yazmaktansa hiç yazma). MT5 bağlantısını/"
                  "Market Watch sembollerini kontrol et.")
        mt5.shutdown()
        sys.exit(2)

    vix_pep = resolve(VIX_PEP_SYMBOL) if getattr(config, "RECORDER_VIX_LIVE", True) else None
    log.info("ayar RECORDER_VIX_LIVE = %s (%s) — VIX sembolü %s",
             getattr(config, "RECORDER_VIX_LIVE", True),
             "config" if hasattr(config, "RECORDER_VIX_LIVE") else "varsayılan", vix_pep or "yok")
    link_state: dict = {"fails": 0}
    last_reconcile = 0.0          # 0 → ilk turda derin pencereyle uzlaştır (açılış backfill'inin gösterge boşlukları)
    try:
        loops = 0
        while True:
            log.info("─── kayıt @ %s ───", datetime.now(timezone.utc).strftime("%H:%M:%S"))
            if not ensure_link(link_state, resolved):
                time.sleep(config.RECORDER_POLL)
                continue
            # DST geçişi / broker değişikliği: offset'i saatte bir tazele
            loops += 1
            # 2026-11-30 inceleme: kural (broker_time) HER döngüde uygulanır. Eskiden yalnız saatlik ve taze tikli
            # ölçüm güncelliyordu; DST geçişi piyasa kapalıyken (Pazar) olduğundan açılıştan sonraki ilk ölçüme dek
            # _history_rule_trusted() False dönüyor ve barlar eski offset'le 1 saat GEÇMİŞE damgalanıyordu
            # (gelecek bar reddi bunu yakalamaz). Ölçüm artık yalnız saatlik denetim.
            rule_now = rule_offset_for_utc(time.time())
            new_off = rule_now if rule_now != _SERVER_OFFSET_SEC else None
            if new_off is None and loops % max(1, int(3600 / max(config.RECORDER_POLL, 1))) == 0:
                detect_server_offset()              # denetim: kurala uymayan taze ölçüm ERROR yazar, damga kaydırmaz
            if new_off is not None:
                # None = güvenilir ölçüm yok → mevcut offset'i KORU (eski sürüm
                # burada 0'a düşüp tüm barları broker saatinde yazıyordu)
                if new_off is not None and new_off != _SERVER_OFFSET_SEC:
                    log.warning("sunucu offset'i değişti: %+d dk → %+d dk (DST/broker)",
                                _SERVER_OFFSET_SEC // 60, new_off // 60)
                    _SERVER_OFFSET_SEC = new_off
                    # SADECE SON PENCEREYİ yeniden yaz — last_seen.clear() DEĞİL.
                    # clear() `key not in last_seen` yaptığı için DERİN BACKFILL
                    # tetikliyordu ve aylarca geçmişi YENİ offset'le yeniden
                    # damgalıyordu. Oysa MT5 tarihsel barları kendi döneminin
                    # sunucu saatinde tutar: DST geçişinde tüm geçmişi 1 saat
                    # kaydırıp piyasanın KAPALI olduğu saate hayalet bar basıyordu
                    # (NDX 21:00 UTC'de 946 satır, MT5'te o saatte 0 bar).
                    # 0'a çekmek pencereyi HIST_BARS ile sınırlar: yakın geçmiş
                    # düzeltilir, eski geçmişe dokunulmaz.
                    for k in last_seen:
                        last_seen[k] = 0
            for fx, mt5_symbol in config.RECORDER_SYMBOLS.items():
                rs = resolved.get(fx)
                if not rs:
                    continue
                for tf_name in config.RECORDER_TIMEFRAMES:
                    tf_const = TF_MAP.get(tf_name)
                    if tf_const is None:
                        continue
                    try:
                        record(client, fx, rs, tf_name, tf_const, last_seen)
                    except Exception as e:
                        log.exception("%s %s kayıt hata: %s", fx, tf_name, e)
            try:
                record_chart_symbols(client, chart_resolved, chart_last_seen)
            except Exception as e:
                log.exception("chart_extra kayıt hata: %s", e)
            try:
                record_vix_live(client, vix_pep)
            except Exception as e:
                log.warning("vix_live yazılamadı: %s", e)
            if time.time() - last_reconcile >= RECONCILE_EVERY_S:
                reconcile_all(client, resolved, deep=(last_reconcile == 0.0))
                last_reconcile = time.time()
            time.sleep(config.RECORDER_POLL)
    except KeyboardInterrupt:
        log.info("Durduruldu (Ctrl+C).")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()

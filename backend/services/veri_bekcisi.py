"""Veri Bekçisi — veri ve canlı-sistem hatalarını sürekli arayan, güvenli olanları kendisi onaran döngü (2026-11-30).

Tasarım ve kurallar: docs/VERI_BEKCISI.md. Kısaca: ölç → (yedekle) onar → doğrula → bildir.
G1 gelecek bar · G2 kapalı piyasa barı · G3 donmuş besleme · G4 donmuş fiyatlı sinyal · G5 açılış dakikası saat testi ·
G6 çekirdek seans boşluğu · G7 kutu sağlığı · G8 takvim kapsamı.
Saf karar fonksiyonları (``closed_windows``, ``expected_core_minutes``, ``open_shift_verdict``, ``median_dev_bp``)
DB'siz test edilir. Fail-open: hiçbir hata sinyal/emir akışını durdurmaz.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import statistics
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

from utils.safe_supabase import safe_get_data, safe_get_error

logger = logging.getLogger(__name__)

SYMBOLS = ("NDX.INDX", "GDAXI.INDX", "XAUUSD", "USOIL.FOREX")
US_CLOSE_FRIDAY_SYMBOLS = ("NDX.INDX", "XAUUSD", "USOIL.FOREX")     # Cuma 22:00 UTC sonrası kesin kapalı
BAR_TABLES = (("indicator_snapshots", "created_at"), ("candle_cache", "fetched_at"))
SKIP_TF = ("1d", "1w")
TFS = ("1m", "5m", "15m", "30m", "1h", "4h")         # indeks (symbol, timeframe, candle_time) → her sorgu ikisiyle süzülür
G2_EVERY_S = 3600
INTERVAL_S = 300
STARTUP_DELAY_S = 240
FUTURE_TOL = timedelta(minutes=2)
CLOSED_LOOKBACK_DAYS = 8
FEED_STALE_S = 600
FEED_FRESH_SNAP_S = 300
FEED_DEV_BP = 30.0
SIGNAL_WINDOW_MIN = 45
SIGNAL_MIN_N = 3
SIGNAL_DEV_BP = {"NDX.INDX": 40.0, "GDAXI.INDX": 40.0, "XAUUSD": 40.0, "USOIL.FOREX": 80.0}
GAP_WINDOW_H = 6
GAP_SETTLE_MIN = 5
GAP_MAX_MISSING = 5
RESTART_COOLDOWN_S = 7200
ALERT_COOLDOWN_S = 3600
HEARTBEAT_STALE_S = 600
CALENDAR_WARN_DAYS = 120
OPEN_PROBE = {"NDX.INDX": ("America/New_York", 9, 30), "GDAXI.INDX": ("Europe/Berlin", 9, 0)}
OPEN_RATIO_MIN = 1.5
OPEN_KAYIK_STREAK = 2          # tek gün kayık = 08:30 ET veri saati olabilir; eylem art arda 2 işlem günü ister
BOX_HOST = "mt5_box"
BACKUP_BUCKET = "research-xfer"
NY = ZoneInfo("America/New_York")
BERLIN = ZoneInfo("Europe/Berlin")

_state: Dict[str, Any] = {"running": False, "checked_at": None, "last_error": None, "events": [],
                          "box_issues": [], "last_restart": 0.0, "alerts": {}}


def _on(name: str, default: str = "1") -> bool:
    return os.getenv(name, default).strip().lower() not in {"0", "false", "no", "off"}


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


# ═══════════════════════════════ saf karar fonksiyonları ═══════════════════════════════

def closed_windows(now: datetime, days: int = CLOSED_LOOKBACK_DAYS) -> List[Tuple[datetime, datetime, Tuple[str, ...]]]:
    """Son `days` günde bu dört sembolün KESİN kapalı olduğu UTC pencereleri: (başlangıç, bitiş, semboller)."""
    out = []
    d0 = (now - timedelta(days=days)).date()
    for k in range(days + 1):
        d = d0 + timedelta(days=k)
        day = datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
        if d.weekday() == 4:
            out.append((day + timedelta(hours=22), day + timedelta(days=1), US_CLOSE_FRIDAY_SYMBOLS))
        elif d.weekday() == 5:
            out.append((day, day + timedelta(days=1), SYMBOLS))
        elif d.weekday() == 6:
            out.append((day, day + timedelta(hours=21), SYMBOLS))
    return [(a, min(b, now), s) for a, b, s in out if a < now]


def expected_core_minutes(symbol: str, start: datetime, end: datetime,
                          is_holiday: Callable[[str], bool], is_half_day: Callable[[str], bool]) -> List[datetime]:
    """Çekirdek seansın (bar KESİN olmalı) [start, end) içindeki UTC dakika başlangıçları."""
    out: List[datetime] = []
    t = start.replace(second=0, microsecond=0)
    while t < end:
        if _in_core(symbol, t, is_holiday, is_half_day):
            out.append(t)
        t += timedelta(minutes=1)
    return out


def _in_core(symbol: str, t: datetime, is_holiday, is_half_day) -> bool:
    if symbol == "NDX.INDX":
        ny = t.astimezone(NY)
        iso = ny.date().isoformat()
        if ny.weekday() >= 5 or is_holiday(iso):
            return False
        m = ny.hour * 60 + ny.minute
        close = 13 * 60 if is_half_day(iso) else 16 * 60
        return 9 * 60 + 30 <= m < close
    if symbol == "GDAXI.INDX":
        b = t.astimezone(BERLIN)
        m = b.hour * 60 + b.minute
        return b.weekday() < 5 and not (b.month == 12 and b.day in (24, 25, 26, 31)) and not (b.month == 1 and b.day == 1) \
            and 9 * 60 <= m < 17 * 60 + 30
    u = t.astimezone(timezone.utc)
    m = u.hour * 60 + u.minute
    return u.weekday() < 5 and not is_holiday(t.astimezone(NY).date().isoformat()) and 13 * 60 + 30 <= m < 20 * 60


def open_shift_verdict(vol_by_minute: Dict[datetime, float], expected_open: datetime) -> str:
    """Açılış dakikası testi: oynaklık sıçraması beklenen UTC dakikasında mı? 'ok' | 'kayik' | 'belirsiz'.

    Girdi dakika başına mum aralığı (high − low). Hacim değil: MT5 tik hacmi NDX'te ≈ 300/dk tavanında açılışta düzleşiyor
    (2026-11 ölçümü: hacim oranı 1,1–1,3, aralık oranı 2,2–4,9; 16 günün 15'i ok).
    Oran = açılış sonrası 10 dk ort. / öncesi 10 dk. Beklenen dakikada oran ≥ OPEN_RATIO_MIN ve ±60 dk'dakinden
    büyükse ok; ±60 dk'daki oran belirgin büyükse kayik (saat farkı hatası); diğer durumlar belirsiz (eylem yok)."""
    def ratio(t0: datetime) -> Optional[float]:
        after = [vol_by_minute.get(t0 + timedelta(minutes=k)) for k in range(10)]
        before = [vol_by_minute.get(t0 - timedelta(minutes=k + 1)) for k in range(10)]
        a, b = [x for x in after if x], [x for x in before if x]
        if len(a) < 6 or len(b) < 6:
            return None
        return (sum(a) / len(a)) / max(sum(b) / len(b), 1e-9)
    r0 = ratio(expected_open)
    shifted = [r for r in (ratio(expected_open - timedelta(hours=1)), ratio(expected_open + timedelta(hours=1))) if r]
    if r0 is not None and r0 >= OPEN_RATIO_MIN and all(r0 >= s for s in shifted):
        return "ok"
    if shifted and max(shifted) >= OPEN_RATIO_MIN and (r0 is None or max(shifted) > 1.5 * r0):
        return "kayik"
    return "belirsiz"


def median_dev_bp(pairs: Iterable[Tuple[float, float]]) -> Optional[float]:
    devs = [abs(a - b) / b * 10_000 for a, b in pairs if a and b]
    return statistics.median(devs) if devs else None


# ═══════════════════════════════ yardımcılar (DB / bildirim) ═══════════════════════════════

def _rows(res) -> List[dict]:
    if safe_get_error(res):
        raise RuntimeError(str(safe_get_error(res))[:200])
    return safe_get_data(res) or []


def _backup(db, kural: str, rows: List[dict]) -> Optional[str]:
    """Silinecek/değişecek satırların tam yedeği → Storage research-xfer/veri_bekcisi/…json. Başarısızsa None."""
    if not rows:
        return None
    import httpx
    path = f"veri_bekcisi/{datetime.now(timezone.utc):%Y%m%d/%H%M%S}_{kural}.json"
    try:
        headers = {k: v for k, v in db.headers.items() if k.lower() != "prefer"}
        headers.update({"Content-Type": "application/json", "x-upsert": "true"})
        r = httpx.post(f"{db.url}/storage/v1/object/{BACKUP_BUCKET}/{path}", headers=headers,
                       content=json.dumps(rows, default=str).encode(), timeout=60)
        return path if r.status_code < 300 else None
    except Exception as exc:  # noqa: BLE001
        logger.warning("[veri-bekcisi] yedek yazılamadı: %s", exc)
        return None


def _event(kural: str, mesaj: str, eylem: str, **detay: Any) -> Dict[str, Any]:
    ev = {"ts": _iso(datetime.now(timezone.utc)), "kural": kural, "mesaj": mesaj, "eylem": eylem, **detay}
    _state["events"] = ([ev] + _state["events"])[:200]
    logger.error("[veri-bekcisi] %s: %s → %s", kural, mesaj, eylem)
    return ev


async def _alert(key: str, title: str, message: str) -> None:
    now = time.time()
    if now - _state["alerts"].get(key, 0) < ALERT_COOLDOWN_S:
        return
    _state["alerts"][key] = now
    try:
        from services.telegram_service import telegram_notifier
        await telegram_notifier.send_market_alert(f"Veri bekçisi · {title}", message[:3500])
    except Exception as exc:  # noqa: BLE001
        logger.warning("[veri-bekcisi] bildirim gönderilemedi: %s", exc)


def _request_recorder_restart(db, neden: str) -> bool:
    """Kutuya 'kaydediciyi yeniden başlat' komutu (2 saatte en fazla bir). Yeniden başlatma kural offset'i ve
    derin backfill'i uygular → gelecek/kayık/eksik barlar MT5 geçmişinden yeniden yazılır."""
    now = time.time()
    if now - _state["last_restart"] < RESTART_COOLDOWN_S or not _on("VERI_BEKCISI_REPAIR"):
        return False
    row = {"host": BOX_HOST, "kind": "restart_process", "payload": {"target": "recorder"}, "status": "pending",
           "requested_by": "veri_bekcisi", "analysis_id": "restart_process", "analysis_name": f"bekçi: {neden}"[:120],
           "created_at": _iso(datetime.now(timezone.utc))}
    try:
        db.table("evolution_commands").insert(row)
        _state["last_restart"] = now
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("[veri-bekcisi] komut kuyruğa yazılamadı: %s", exc)
        return False


def _delete_with_backup(db, table: str, kural: str, rows: List[dict]) -> Tuple[int, Optional[str]]:
    """Önce yedek; yedek yoksa SİLMEZ (geri alınamaz işlem yedeksiz yapılmaz)."""
    if not rows or not _on("VERI_BEKCISI_REPAIR"):
        return 0, None
    path = _backup(db, f"{kural}_{table}", rows)
    if not path:
        return 0, None
    ids = [r["id"] for r in rows]
    for i in range(0, len(ids), 300):
        db.table(table).in_("id", ids[i:i + 300]).delete()
    return len(ids), path


# ═══════════════════════════════ kurallar ═══════════════════════════════

async def g1_future_bars(db, now: datetime) -> None:
    lim = _iso(now + FUTURE_TOL)
    total = 0
    for table, _ in BAR_TABLES:
        rows: List[dict] = []
        for sym in SYMBOLS:
            for tf in TFS:
                rows += _rows(db.table(table).select("*").eq("symbol", sym).eq("timeframe", tf)
                              .gt("candle_time", lim).limit(2000).execute())
        n, path = _delete_with_backup(db, table, "G1", rows)
        if rows:
            _event("G1", f"{table}: {len(rows)} gelecek tarihli bar", f"silindi {n} (yedek {path})")
            total += len(rows)
    if total:
        restarted = _request_recorder_restart(db, "gelecek bar")
        await _alert("G1", "gelecek tarihli bar", f"{total} satır gelecekte etiketliydi; yedeklenip silindi. "
                     f"Kaydedici yeniden başlatma: {'istendi' if restarted else 'bekleme süresinde'}.")


async def g2_closed_market_bars(db, now: datetime) -> None:
    if time.time() - _state.get("g2_last", 0) < G2_EVERY_S:
        return
    _state["g2_last"] = time.time()
    total = 0
    for table, _ in BAR_TABLES:
        bad: List[dict] = []
        for a, b, syms in closed_windows(now):
            for sym in syms:
                for tf in TFS:
                    bad += _rows(db.table(table).select("*").eq("symbol", sym).eq("timeframe", tf)
                                 .gte("candle_time", _iso(a)).lt("candle_time", _iso(b)).limit(2000).execute())
        n, path = _delete_with_backup(db, table, "G2", bad)
        if bad:
            _event("G2", f"{table}: {len(bad)} bar piyasa kapalıyken", f"silindi {n} (yedek {path})")
            total += len(bad)
    if total:
        await _alert("G2", "kapalı piyasa barı", f"{total} hayalet bar yedeklenip silindi (hafta sonu / Cuma akşamı).")


def _latest_snapshot(db, symbol: str, now: datetime) -> Optional[dict]:
    rows = _rows(db.table("indicator_snapshots").select("candle_time,close").eq("symbol", symbol).eq("timeframe", "1m")
                 .lte("candle_time", _iso(now + FUTURE_TOL)).order("candle_time", desc=True).limit(1).execute())
    return rows[0] if rows else None


async def g3_frozen_feed(db, now: datetime) -> List[str]:
    """Besleme fiyatı broker barından bayat/sapmışsa tam yeniden tohumla. Dönüş: yeniden tohumlanan semboller."""
    from services import mt5_recorder_feed as feed
    fixed = []
    for symbol in SYMBOLS:
        st = (feed._state.get("symbols") or {}).get(symbol)
        snap = _latest_snapshot(db, symbol, now)
        if not st or not st.get("seeded") or not snap:
            continue
        snap_t = datetime.fromisoformat(str(snap["candle_time"]).replace("Z", "+00:00"))
        if (now - snap_t).total_seconds() > FEED_FRESH_SNAP_S:
            continue                               # piyasa kapalı / kaydedici durmuş → G6/G7'nin işi
        price, pts = st.get("price"), st.get("price_ts") or 0
        dev = abs(price - float(snap["close"])) / float(snap["close"]) * 10_000 if price else None
        if now.timestamp() - pts > FEED_STALE_S or (dev is not None and dev > FEED_DEV_BP):
            if _on("VERI_BEKCISI_REPAIR"):
                feed.force_reseed(symbol)
            fixed.append(symbol)
            _event("G3", f"{symbol}: besleme fiyatı bayat/sapmış (yaş {now.timestamp() - pts:.0f} sn, sapma {dev or 0:.0f} bp)",
                   "yeniden tohumlandı")
    if fixed:
        await _alert("G3", "donmuş besleme", f"{', '.join(fixed)} beslemesi broker barından koptu; yeniden tohumlandı.")
    return fixed


async def g4_signal_price(db, now: datetime) -> None:
    since = now - timedelta(minutes=SIGNAL_WINDOW_MIN)
    sigs = _rows(db.table("prediction_logs").select("id,symbol,created_at,ml_entry_price,status,factors,resolution_reason")
                 .gte("created_at", _iso(since)).limit(2000).execute())
    for symbol in SYMBOLS:
        mine = [s for s in sigs if (s.get("symbol") or "").upper().startswith(symbol.split(".")[0][:3])
                and s.get("ml_entry_price") and s.get("resolution_reason") != "market_closed_invalid"]
        if len(mine) < SIGNAL_MIN_N:
            continue
        snaps = _rows(db.table("indicator_snapshots").select("candle_time,close").eq("symbol", symbol).eq("timeframe", "1m")
                      .gte("candle_time", _iso(since - timedelta(minutes=5))).lte("candle_time", _iso(now))
                      .order("candle_time", desc=False).limit(2000).execute())
        closes = [(datetime.fromisoformat(str(r["candle_time"]).replace("Z", "+00:00")), float(r["close"])) for r in snaps]
        pairs = []
        for s in mine:
            t = datetime.fromisoformat(str(s["created_at"]).replace("Z", "+00:00"))
            ref = [c for ct, c in closes if t - timedelta(minutes=3) < ct <= t]
            if ref:
                pairs.append((s, float(s["ml_entry_price"]), ref[-1]))
        med = median_dev_bp((p, r) for _, p, r in pairs)
        thr = SIGNAL_DEV_BP[symbol]
        if med is None or med <= thr:
            continue
        bad = [s for s, p, r in pairs if abs(p - r) / r * 10_000 > thr]
        path = _backup(db, f"G4_{symbol}", bad) if _on("VERI_BEKCISI_REPAIR") else None
        if path:
            for s in bad:
                fac = s.get("factors") or {}
                fac["data_invalid"] = {"neden": f"veri bekçisi G4: giriş fiyatı broker'dan {med:.0f} bp sapık",
                                       "onceki_status": s.get("status"), "yedek": path}
                db.table("prediction_logs").eq("id", s["id"]).update(
                    {"status": "expired", "resolution_reason": "market_closed_invalid", "factors": fac})
        _event("G4", f"{symbol}: {len(bad)} sinyal giriş fiyatı medyan {med:.0f} bp sapık", f"geçersiz işaretlendi (yedek {path})")
        await _alert(f"G4_{symbol}", "donmuş fiyatlı sinyal", f"{symbol}: {len(bad)} sinyal broker fiyatından {med:.0f} bp sapık; "
                     "geçersiz işaretlendi, besleme yeniden tohumlanıyor.")
        await g3_frozen_feed(db, now)


async def g5_open_minute(db, now: datetime) -> None:
    """Günde bir kez açılıştan ≥ 40 dk sonra: hacim sıçraması beklenen UTC dakikasında mı (saat farkı denetimi)."""
    from services.session_context_service import is_us_holiday
    today = now.date().isoformat()
    if now.weekday() >= 5:
        return
    done = _state.setdefault("open_probe_days", {})
    verdicts = _state.setdefault("open_probe", {})
    streak = _state.setdefault("open_probe_kayik_streak", {})
    checked: List[str] = []
    for symbol, (tz, h, m) in OPEN_PROBE.items():
        local = now.astimezone(ZoneInfo(tz))
        op = datetime(local.year, local.month, local.day, h, m, tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)
        if done.get(symbol) == today or now < op + timedelta(minutes=40):
            continue
        done[symbol] = today
        if symbol == "NDX.INDX" and is_us_holiday(local.date().isoformat()):
            continue
        rows = _rows(db.table("indicator_snapshots").select("candle_time,high,low").eq("symbol", symbol).eq("timeframe", "1m")
                     .gte("candle_time", _iso(op - timedelta(minutes=75))).lte("candle_time", _iso(op + timedelta(minutes=75)))
                     .limit(1000).execute())
        rng = {datetime.fromisoformat(str(r["candle_time"]).replace("Z", "+00:00")): float(r["high"]) - float(r["low"])
               for r in rows if r.get("high") is not None and r.get("low") is not None}
        verdicts[symbol] = open_shift_verdict(rng, op)
        streak[symbol] = streak.get(symbol, 0) + 1 if verdicts[symbol] == "kayik" else 0
        checked.append(symbol)
    suspect = [s for s in checked if streak.get(s) == 1]
    if suspect:
        _event("G5", f"açılış sıçraması bugün beklenen dakikada değil: {suspect}", "yarın yeniden denenecek (veri saati olabilir)")
    bad = [s for s in checked if streak.get(s, 0) >= OPEN_KAYIK_STREAK]
    if bad:
        restarted = _request_recorder_restart(db, "açılış dakikası kayık")
        _event("G5", f"açılış hacim sıçraması beklenen dakikada değil: {bad}", f"kaydedici yeniden başlatma {'istendi' if restarted else 'beklemede'}")
        await _alert("G5", "saat kayması şüphesi", f"{bad}: açılış sıçraması ±60 dk kaymış görünüyor (yaz/kış saati ya da broker saati). "
                     "Kaydedici yeniden başlatılıyor; broker_time.py kuralı gözden geçirilmeli.")


async def g6_gaps(db, now: datetime) -> None:
    from services.session_context_service import is_us_half_day, is_us_holiday
    end = now - timedelta(minutes=GAP_SETTLE_MIN)
    start = end - timedelta(hours=GAP_WINDOW_H)
    gaps = {}
    for symbol in SYMBOLS:
        exp = expected_core_minutes(symbol, start, end, is_us_holiday, is_us_half_day)
        if not exp:
            continue
        rows = _rows(db.table("indicator_snapshots").select("candle_time").eq("symbol", symbol).eq("timeframe", "1m")
                     .gte("candle_time", _iso(exp[0])).lte("candle_time", _iso(exp[-1])).limit(5000).execute())
        have = {datetime.fromisoformat(str(r["candle_time"]).replace("Z", "+00:00")) for r in rows}
        missing = [t for t in exp if t not in have]
        if len(missing) > GAP_MAX_MISSING:
            gaps[symbol] = {"eksik": len(missing), "ilk": _iso(missing[0]), "son": _iso(missing[-1])}
    _state["gaps"] = gaps
    if gaps:
        restarted = _request_recorder_restart(db, f"boşluk {list(gaps)}")
        _event("G6", f"çekirdek seansta eksik 1m bar: {gaps}", f"kaydedici yeniden başlatma {'istendi' if restarted else 'beklemede'}")
        await _alert("G6", "eksik bar", f"{gaps} — kaydedici yeniden başlatılarak MT5 geçmişinden doldurulacak; sonraki turda doğrulanır.")


async def g7_box_health(db, now: datetime) -> None:
    rows = _rows(db.table("agent_heartbeat").select("host,last_seen,meta").eq("host", BOX_HOST).limit(1).execute())
    if not rows:
        return
    hb = rows[0]
    seen = datetime.fromisoformat(str(hb["last_seen"]).replace("Z", "+00:00"))
    age = (now - seen).total_seconds()
    issues = [i.get("code") for i in ((hb.get("meta") or {}).get("health_issues") or []) if isinstance(i, dict)]
    if age > HEARTBEAT_STALE_S:
        issues.append("kalp_atisi_bayat")
    new = sorted(set(issues) - set(_state["box_issues"]))
    _state["box_issues"] = issues
    if new:
        msgs = {i.get("code"): i.get("message") for i in ((hb.get("meta") or {}).get("health_issues") or []) if isinstance(i, dict)}
        text = "\n".join(f"• {c}: {msgs.get(c) or f'kalp atışı {age/60:.0f} dk eski'}" for c in new)
        _event("G7", f"kutu sağlığı yeni sorun: {new}", "bildirildi")
        await _alert("G7_" + ",".join(new), "kutu sağlığı", text)


async def g8_calendar(now: datetime) -> None:
    from services.session_context_service import NYSE_STATIC_LAST_YEAR, _pmc_calendar
    if _pmc_calendar() is not None:
        return
    if (date(NYSE_STATIC_LAST_YEAR, 12, 31) - now.date()).days < CALENDAR_WARN_DAYS:
        _event("G8", f"NYSE statik takvimi {NYSE_STATIC_LAST_YEAR} sonunda bitiyor", "bildirildi")
        await _alert("G8", "takvim kapsamı", f"backend session_context_service ve bot aysonu_live NYSE takvimleri "
                     f"{NYSE_STATIC_LAST_YEAR} sonrası tanımsız — yeni yılın tatillerini ekleyin.")


RULES = ("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8")


async def run_once(db, now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    errors = {}
    steps = (("G1", g1_future_bars), ("G2", g2_closed_market_bars), ("G3", g3_frozen_feed), ("G4", g4_signal_price),
             ("G5", g5_open_minute), ("G6", g6_gaps), ("G7", g7_box_health))
    for name, fn in steps:
        try:
            await fn(db, now)
        except Exception as exc:  # noqa: BLE001 — bir kuralın hatası diğerlerini durdurmaz
            errors[name] = str(exc)[:200]
            logger.warning("[veri-bekcisi] %s hata: %s", name, exc)
    try:
        await g8_calendar(now)
    except Exception as exc:  # noqa: BLE001
        errors["G8"] = str(exc)[:200]
    _state.update(checked_at=_iso(now), last_error=errors or None)
    return get_status()


async def run_once_threaded(db, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Supabase istemcisi senkron: tur ayrı iş parçacığında kendi olay döngüsüyle koşar ki FastAPI döngüsü bloklanmasın."""
    return await asyncio.to_thread(asyncio.run, run_once(db, now))


async def start_veri_bekcisi() -> None:
    if not _on("VERI_BEKCISI_ENABLED"):
        logger.info("[veri-bekcisi] kapalı")
        return
    from database.supabase_client import get_supabase_client
    _state["running"] = True
    await asyncio.sleep(STARTUP_DELAY_S)
    while True:
        db = get_supabase_client()
        if db is not None:
            try:
                await run_once_threaded(db)
            except Exception as exc:  # noqa: BLE001 — döngü ölmesin
                logger.warning("[veri-bekcisi] tur hata: %s", exc)
        await asyncio.sleep(INTERVAL_S)


def get_status() -> Dict[str, Any]:
    return {k: v for k, v in _state.items() if k != "alerts"} | {"onarim_acik": _on("VERI_BEKCISI_REPAIR"), "kurallar": RULES}

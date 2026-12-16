"""reentry_exec.py — kapanış sonrası yeniden giriş (re-entry).

KURAL: bot bir pozisyonu kapattığında (TP veya SL), AYNI YÖNDE bir kez daha
girilir — TP sonrası +5 dk, SL sonrası +1 dk. Zincirleme YOK (bir ana işlemden
en fazla bir re-entry doğar; re-entry'den re-entry doğmaz).

KANIT (bar-bar 1m replay, üç kapılı sınav — `1MDATA/mt5_islem_analizi/
08_reentry_testi.py` + `backend/research/box_reentry_oos.py`):

              bağımsızlık   eşit-risk alfa   plasebo
  iç-örneklem    %55 ✅        +12.462$ ✅     p=0.000 ✅
  DIŞ-örneklem   %53 ✅         +3.850$ ✅     p=0.187 ❌

Piramit önerisinden farkı: re-entry ana işlem KAPANDIKTAN sonra açılır, yani
aynı bahsin kopyası değildir (piramitte sonuç örtüşmesi %94'tü, burada %53) ve
eşit tepe riske ölçeklenmiş taban akışı İKİ dönemde de geçiyor. Ama plasebo
kapısı dış-örneklemde geçilemedi → **varsayılan GÖLGE**.

⚠️ VARSAYILAN `REENTRY_MODE="shadow"`: hiçbir emir gönderilmez, yalnız "ne
açardım + sonucu ne olurdu" kaydı tutulur. 2-4 hafta gölge verisi biriktikten
sonra `scripts/bot_flags.py reentry live` ile açılır.

ÇAKIŞMA ÇÖZÜMLERİ (canlı modda):
  * AYRI MAGIC (+6) → `MAX_OPEN_PER_SCOPE=1` slot kilidini tetiklemez.
  * `MAX_TOTAL_POSITIONS` global tavanına SAYILIR (risk tavanı korunur).
  * Faz-1 zaman pencerelerine TABİ (ASIA/Cuma yasağı re-entry'yi de kapatır).
  * MOD-E probasyonundan MUAF (re-entry'nin kendi zamanlaması var).
  * `trade_manager` BE/trail kapsamı DIŞINDA — kanıt düz TP/SL ile ölçüldü.
  * Günlük zarar limiti ve AutoTrading kontrolü normal akışta uygulanır.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

import config
import phase_rules as pr

try:                                    # 2026-12-16 karar kaydı (yalnız yazar; yoksa sessiz geçer)
    import karar_kaydi as _kk
except Exception:                       # pragma: no cover
    _kk = None


def _kd(olay: str, fx: str, direction: str, neden: Optional[str] = None,
        sinyal_id: Optional[str] = None, **k) -> None:
    """Karar kaydı — davranışı etkilemez, asla istisna fırlatmaz."""
    try:
        if _kk is not None:
            _kk.yaz("REENTRY", olay, f"{fx}:{direction}:REENTRY", neden, sinyal_id=sinyal_id,
                    yon=direction, **k)
    except Exception:
        pass

# ana işlem kapanışından sonra beklenecek dakika
GEC_TP, GEC_SL = 5, 1

_pending: list[dict] = []          # bekleyen re-entry niyetleri
_izlenen: dict[int, dict] = {}     # AÇIK pozisyon takibi: ticket → {sym,fx,dir,magic}
_uretilen: set[int] = set()        # re-entry doğurmuş ana ticket'lar (zincir engeli)


def mode() -> str:
    """'off' | 'shadow' | 'live'."""
    return str(pr.flag(config, "REENTRY_MODE")).lower()


def is_enabled(forexsai_sym: str) -> bool:
    if mode() == "off":
        return False
    return forexsai_sym in pr.flag(config, "REENTRY_SYMBOLS")


def magic() -> int:
    return int(getattr(config, "MAGIC_NUMBER", 52890969)) + 6


# ── saf karar çekirdeği (test edilebilir) ──────────────────────────────────

def gecikme_dk(ana_kazandi: bool, config_=None) -> int:
    """TP sonrası +5 dk, SL sonrası +1 dk (kanıt bu ikilide ölçüldü)."""
    if ana_kazandi:
        return int(pr.flag(config_, "REENTRY_DELAY_TP_MIN"))
    return int(pr.flag(config_, "REENTRY_DELAY_SL_MIN"))


def hazir_mi(elapsed_sec: float, ana_kazandi: bool, config_=None) -> tuple[str, str]:
    """('wait' | 'go' | 'cancel', sebep). Bayat niyet iptal edilir."""
    gec = gecikme_dk(ana_kazandi, config_)
    max_bekle = float(pr.flag(config_, "REENTRY_MAX_WAIT_MIN"))
    if elapsed_sec > max_bekle * 60:
        return "cancel", f"bayat ({elapsed_sec/60:.0f}dk > {max_bekle:.0f}dk)"
    if elapsed_sec < gec * 60:
        return "wait", f"{elapsed_sec/60:.1f}/{gec} dk"
    return "go", f"{gec} dk doldu ({'TP' if ana_kazandi else 'SL'} sonrası)"


# sunucu saati = New York + 7 (broker_time.py; iki taraf aynı gün DST değiştirir)
SERVER_MINUS_NY = timedelta(hours=7)


def ny_wall(server_epoch: Optional[float] = None, utc_now: Optional[datetime] = None) -> datetime:
    """Sunucu epoch'u (MT5 pozisyon zamanı) ya da gerçek UTC anı → New York duvar saati (naive)."""
    if server_epoch is not None:
        return datetime.fromtimestamp(float(server_epoch), tz=timezone.utc).replace(tzinfo=None) - SERVER_MINUS_NY
    from zoneinfo import ZoneInfo
    now = utc_now or datetime.now(timezone.utc)
    return now.astimezone(ZoneInfo("America/New_York")).replace(tzinfo=None)


def u2_gece_engeli(ana_acilis_server: Optional[float], utc_now: datetime,
                   config_=None) -> tuple[Optional[bool], str]:
    """U2: ana işlem önceki NY gününden kalmışsa VEYA şimdi NY 09:30 öncesiyse True.

    (None, sebep) → ana açılış zamanı bilinmiyor, karar yok."""
    if ana_acilis_server is None:
        return None, "ana açılış zamanı yok"
    ana = ny_wall(server_epoch=ana_acilis_server)
    simdi = ny_wall(utc_now=utc_now)
    esik = int(pr.flag(config_, "REENTRY_U2_OPEN_NY_MIN"))
    dk = simdi.hour * 60 + simdi.minute
    if ana.date() != simdi.date():
        return True, f"ana {ana:%m-%d %H:%M} NY önceki günden kalmış"
    if dk < esik:
        return True, f"NY {simdi:%H:%M} < {esik // 60:02d}:{esik % 60:02d}"
    return False, f"ana aynı gün {ana:%H:%M} NY, şimdi {simdi:%H:%M}"


def zincir_engeli(ana_magic: int, config_=None) -> bool:
    """Re-entry'den re-entry doğmaz — ana işlem zaten bir re-entry ise dur."""
    return ana_magic == int(getattr(config, "MAGIC_NUMBER", 52890969)) + 6


# ── kapanan pozisyonları yakala ────────────────────────────────────────────

def tara(mt5, log, resolve_symbol) -> None:
    """Bot magic'lerine ait YENİ kapanmış pozisyonları bul, kuyruğa al."""
    if mode() == "off":
        return
    try:
        import trade_manager
        magics = trade_manager._all_bot_magics()
    except Exception:
        magics = {getattr(config, "MAGIC_NUMBER", 52890969)}
    for fxs in pr.flag(config, "REENTRY_SYMBOLS"):
        sym = resolve_symbol(fxs)
        if not sym:
            continue
        # ── AÇIK pozisyonları izle; kaybolan = kapanmış ────────────────────
        # ⚠️ history_deals_get(from, to) BROKER saati bekler; datetime.now()
        # kutunun YEREL saatini verir (UTC−4 vs UTC+3 = 7 saat kayma) →
        # kapanan işlemler pencerenin dışında kalır ve re-entry HİÇ tetiklenmez.
        # Bu yüzden zaman penceresi hiç kullanılmıyor: pozisyon takibi +
        # history_deals_get(position=ticket) — bu form pencere istemez.
        # (Aynı desen trade_manager._chrev_update_cooldown'da da kullanılıyor.)
        try:
            live = {int(p.ticket): p for p in (mt5.positions_get(symbol=sym) or [])}
        except Exception:
            continue
        for tck, p in live.items():
            if tck not in _izlenen:
                _izlenen[tck] = {
                    "fx": fxs, "sym": sym, "magic": int(p.magic),
                    "dir": "BUY" if p.type == mt5.ORDER_TYPE_BUY else "SELL",
                    "t_open": float(getattr(p, "time", 0) or 0) or None,   # sunucu saati
                    "comment": str(getattr(p, "comment", "") or ""),
                }
        kapanan = [t for t, m in list(_izlenen.items())
                   if m["sym"] == sym and t not in live]
        for tck in kapanan:
            meta = _izlenen.pop(tck)
            if tck in _uretilen:
                continue
            if meta["magic"] not in magics:
                _kd("re_dogmadi", fxs, meta["dir"], "bot_disi_magic", sinyal_id=f"RE:{tck}",
                    ana_ticket=tck, ana_magic=meta["magic"], ana_comment=meta.get("comment"))
                continue
            if zincir_engeli(meta["magic"]):
                _kd("re_dogmadi", fxs, meta["dir"], "zincir", sinyal_id=f"RE:{tck}",
                    ana_ticket=tck, ana_magic=meta["magic"])
                continue                       # re-entry'den re-entry doğmaz
            try:
                deals = mt5.history_deals_get(position=tck) or []
            except Exception:
                _kd("re_dogmadi", fxs, meta["dir"], "deal_okunamadi", sinyal_id=f"RE:{tck}",
                    ana_ticket=tck, ana_magic=meta["magic"])
                continue
            cikis = [d for d in deals
                     if d.entry in (mt5.DEAL_ENTRY_OUT, mt5.DEAL_ENTRY_OUT_BY)]
            if not cikis:
                _kd("re_dogmadi", fxs, meta["dir"], "cikis_deal_yok", sinyal_id=f"RE:{tck}",
                    ana_ticket=tck, ana_magic=meta["magic"])
                continue
            kazandi = sum(float(d.profit) for d in cikis) > 0
            son_px = float(cikis[-1].price)
            _pending.append({
                "ana_ticket": tck, "fx": fxs, "sym": sym, "dir": meta["dir"],
                "kapanis_px": son_px, "kazandi": kazandi, "t0": time.time(),
                "ana_acilis": meta.get("t_open"), "ana_magic": meta["magic"],
                "ana_comment": meta.get("comment", ""), "sinyal_id": f"RE:{tck}",
            })
            _uretilen.add(tck)
            _kd("re_dogdu", fxs, meta["dir"], None, sinyal_id=f"RE:{tck}", ana_ticket=tck,
                ana_magic=meta["magic"], ana_comment=meta.get("comment", ""),
                ana_sonuc="TP" if kazandi else "SL", kapanis_px=son_px, mod=mode())
            log.info("[RE-ENTRY] ana #%s %s ile kapandı (%s @%.2f) → %d dk sonra "
                     "değerlendirilecek [%s]", tck, "TP" if kazandi else "SL",
                     meta["dir"], son_px, gecikme_dk(kazandi, config), mode().upper())


def _geometri(fx: str, direction: str) -> tuple[Optional[float], Optional[float]]:
    """Re-entry'nin düz TP/SL mesafesi (puan) — _reentry_ac ile aynı kaynak."""
    cfg = (getattr(config, "ROBUST_SCOPES", {}) or {}).get(f"{fx}:{direction}") \
        or {"tp": 80, "sl": 110, "is_pct": False}
    if cfg.get("is_pct"):
        return None, None
    return float(cfg.get("tp", 80)), float(cfg.get("sl", 110))


def _u2_engelliyor(p: dict, px: float, log, log_gate_skip, shadow_record) -> bool:
    """U2 gölge/blok. True yalnız REENTRY_U2_BLOCK açıkken ve kural tetiklenince. Fail-open."""
    try:
        if not pr.flag(config, "REENTRY_U2_ENABLED"):
            return False
        would, why = u2_gece_engeli(p.get("ana_acilis"), datetime.now(timezone.utc), config)
        if would is None:
            return False
        blok = bool(pr.flag(config, "REENTRY_U2_BLOCK"))
        scope = f"{p['fx']}:{p['dir']}:REENTRY"
        extra = {"ana_ticket": p["ana_ticket"], "ana_magic": p.get("ana_magic"),
                 "ana_comment": p.get("ana_comment"), "ana_sonuc": "TP" if p["kazandi"] else "SL",
                 "why": why, "reentry_mode": mode(), "shadow": not blok}
        if shadow_record:
            tp_d, sl_d = _geometri(p["fx"], p["dir"])
            shadow_record(scope, p["fx"], p["sym"], p["dir"], "reentry_u2",
                          "would_block" if would else "would_allow", px,
                          extra=extra, tp_dist=tp_d, sl_dist=sl_d)
        if not would:
            return False
        log.info("[RE-ENTRY] #%s U2 GECE/AÇILIŞ-ÖNCESİ%s: %s → %s", p["ana_ticket"],
                 "" if blok else " [GÖLGE]", why, "açılmadı" if blok else "yine de devam (ölçüm)")
        if log_gate_skip:
            log_gate_skip(scope, p["sym"], p["fx"], p["dir"], px, "reentry_u2", extra=extra)
        return blok
    except Exception as exc:
        log.debug("U2 gölge kaydı atlandı: %s", exc)
        return False


# ── kuyruğu işle ───────────────────────────────────────────────────────────

def isle(mt5, log, opener: Callable, log_gate_skip: Optional[Callable] = None,
         shadow_record: Optional[Callable] = None,
         guard: Optional[Callable] = None) -> None:
    """Her taramada çağrılır.

    opener(fx, sym, direction, magic) → canlı modda emri gönderir.
    guard(item) → (ok, sebep); tavan/pencere kontrolü.
    """
    if not _pending:
        return
    now = time.time()
    biten = []
    for p in list(_pending):
        try:
            verdict, why = hazir_mi(now - p["t0"], p["kazandi"], config)
            if verdict == "wait":
                continue
            biten.append(p)
            if verdict == "cancel":
                log.info("[RE-ENTRY] #%s iptal — %s", p["ana_ticket"], why)
                _kd("re_iptal", p["fx"], p["dir"], str(why), sinyal_id=p.get("sinyal_id"),
                    ana_ticket=p["ana_ticket"])
                continue

            # ── Faz-1 zaman penceresi + tavan kontrolleri ──
            if guard is not None:
                ok, sebep = guard(p)
                if not ok:
                    log.info("[RE-ENTRY] #%s açılmadı — %s", p["ana_ticket"], sebep)
                    _kd("re_engel", p["fx"], p["dir"], str(sebep), sinyal_id=p.get("sinyal_id"),
                        ana_ticket=p["ana_ticket"])
                    if log_gate_skip:
                        log_gate_skip(f"{p['fx']}:{p['dir']}:REENTRY", p["sym"],
                                      p["fx"], p["dir"], p["kapanis_px"],
                                      "reentry_guard", extra={"why": sebep})
                    continue

            tick = mt5.symbol_info_tick(p["sym"])
            px = (tick.ask if p["dir"] == "BUY" else tick.bid) if tick else p["kapanis_px"]

            if _u2_engelliyor(p, px, log, log_gate_skip, shadow_record):
                _kd("re_engel", p["fx"], p["dir"], "u2", sinyal_id=p.get("sinyal_id"),
                    ana_ticket=p["ana_ticket"], fiyat=px)
                continue

            if mode() == "shadow":
                log.info("[RE-ENTRY][GÖLGE] #%s → %s %s @%.2f açardım (%s)",
                         p["ana_ticket"], p["fx"], p["dir"], px, why)
                if shadow_record:
                    shadow_record(f"{p['fx']}:{p['dir']}:REENTRY", p["fx"], p["sym"],
                                  p["dir"], "reentry", "would_open", px,
                                  extra={"ana_ticket": p["ana_ticket"],
                                         "ana_sonuc": "TP" if p["kazandi"] else "SL",
                                         "gecikme_dk": gecikme_dk(p["kazandi"], config)})
                _kd("re_golge", p["fx"], p["dir"], "reentry_mode_shadow", sinyal_id=p.get("sinyal_id"),
                    ana_ticket=p["ana_ticket"], fiyat=px)
                continue

            log.info("[RE-ENTRY][CANLI] #%s → %s %s @%.2f (%s)",
                     p["ana_ticket"], p["fx"], p["dir"], px, why)
            _kd("re_aciliyor", p["fx"], p["dir"], None, sinyal_id=p.get("sinyal_id"),
                ana_ticket=p["ana_ticket"], fiyat=px)
            if _kk is not None:
                _kk.ile(p.get("sinyal_id"), opener, p["fx"], p["sym"], p["dir"], magic())
            else:
                opener(p["fx"], p["sym"], p["dir"], magic())
        except Exception as exc:
            log.warning("[RE-ENTRY] #%s değerlendirilemedi (%s) → iptal",
                        p.get("ana_ticket"), exc)
            _kd("re_iptal", p.get("fx"), p.get("dir"), f"hata: {exc}", sinyal_id=p.get("sinyal_id"),
                ana_ticket=p.get("ana_ticket"))
            if p not in biten:
                biten.append(p)
    for p in biten:
        if p in _pending:
            _pending.remove(p)
    if len(_uretilen) > 5000:
        _uretilen.clear()

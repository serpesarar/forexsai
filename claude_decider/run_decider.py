"""
run_decider.py — Faz-1 canlı döngü (SHADOW): kanıt-temelli özerk Opus kararı.
=============================================================================
AKIŞ (her cadence ya da --once):
  1. Her sembol için canlı 5m bar + VIX çek.                                [bedava]
  2. Her (yasak-olmayan) yön için canlı feature + GEÇMİŞ KANIT-paketi kur.  [bedava]
  3. Durum "ilginç" mi? (mean-rev aşırılığı/gate). Değilse Opus çağrılMAZ.  [bedava]
  4. İlginçse: Opus durumdan KENDİ görüşünü oluşturur (evidence.py kanıtıyla) → journal.
  5. SHADOW: kararı loglar, henüz MT5'e EMİR GÖNDERMEZ (execution sıradaki adım).

Sert yasaklar (XAU SELL, USOIL BUY) decide._enforce_guardrails'te kodla zorlanır.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decider_config as config  # noqa: E402
from gates import ALLOW, vix_regime  # noqa: E402
from decide import (decide_situation, decide_free, append_journal, append_free_journal,  # noqa: E402
                    JOURNAL_JSONL, DECIDE_MODEL, HARD_BANS, FREE_EVIDENCE, live_eligible)
import evidence as ev  # noqa: E402
import event_calendar as evcal  # noqa: E402  (yüksek-etkili olay penceresi)
import free_context as fx  # noqa: E402
import forensics  # noqa: E402
import entry_quality  # noqa: E402  (bıçak yakalama + hacim patlaması kapısı)
import regime_meter  # noqa: E402  (rejim ölçümü — kapı değil, enstrüman + zarf uyarısı)
import evidence_rules  # noqa: E402  (D4/D5 kanıt kuralları — karardan sonra mekanik)
from data_contract import validate_bars, validate_multi  # noqa: E402  (sıfır-güven)
import outcomes  # noqa: E402

CADENCE_SEC = 1200       # 20dk (maliyet: 15→20dk ~%25 az çağrı; mean-rev bu hızda yeterli)
BARS_N = 120
# Opus'a danışma eşiği. 1.6: rev<1.6 "zayıf" durumlar (kanıt: neredeyse hep WAIT, breakeven
# altı) MEKANİK elenir → maliyet düşer. gate_fired (rev>2.0) her zaman geçer. rev 1.6-2.0
# "sınırda fırsat" Opus'a gider; prompt gevşediği için orada daha CESUR açar (2026-07-02).
CONSULT_REV = 1.6
FREE_SYMBOL = "XAUUSD"   # serbest-zekâ modu (kanıt-tablosu yok; edge yok, çıplak muhakeme)
# Canlılık kalp atışı (2026-10-29): kutudaki evolution_agent bu dosyanın yaşına bakar;
# süreç yoksa ya da ~3 saattir tazelenmediyse decider'ı yeniden başlatır (bot 10-21→29
# kimse fark etmeden 8 gün ölü kaldı). Journal yaşı bunun yerine geçmez — olay-tetikli.
HEARTBEAT_FILE = HERE / "memory" / "decider_heartbeat.json"

# ── REJİM-FLİP NÖBETÇİSİ (2026-07-27 denetimi) ───────────────────────────────
# PLAYBOOK/REGIME.md ">15pp düşerse izle" kuralını YAZIYORDU ama hiçbir kod hesaplamıyordu —
# USOIL SELL bunun bedelini ölçtü (araştırma %88 → canlı %58, n=173; dönem-trendi çöküşü
# ancak elle calibration koşulunca görüldü). Bu nöbetçi her pass'ta journal'dan (sembol,yön)
# başına SON 30 grade'li sonucun (gerçek OPEN + karşı-olgu) rolling WR'ını çıkarır:
#  - drift ≥ WARN: situation'a live_drift uyarısı → Opus kanıta güveni düşürür
#  - drift ≥ SUSPEND: kapı ASKIDA — Opus'un OPEN'ı kodla WAIT'e çevrilir (gölge veri/cf
#    birikmeye DEVAM eder → toparlanma da aynı nöbetçiyle görülür; sert ALLOW değişikliği
#    insan kararı olarak kalır)
DRIFT_GUARD = os.getenv("DRIFT_GUARD", "1") == "1"
DRIFT_WIN = 30          # rolling pencere (grade'li sonuç)
DRIFT_MIN_N = 15        # altında sinyal üretme (gürültü — şüpheci şartı)
DRIFT_WARN_PP = 15      # REGIME.md eşiği: canlı, vaadin bu kadar altında → uyarı
DRIFT_SUSPEND_PP = 25   # bu kadar altında → kapı askısı (OPEN → WAIT)
# 2026-07-28 NDX BUY kök-neden analizi (n=225 canlı sonuç) iki metodolojik hata gösterdi:
#  (a) ÇITA: nöbetçi araştırma OOS'unu (NDX BUY %76) çıta alıyordu; oysa canlı tüm ay %59 —
#      OOS'la uyumsuz (p=7e-9) ama tazelenmiş tablo wr'ı (%63) ile UYUMLU (p=0.10). Yani
#      "39pp çöküş"ün büyük kısmı araştırma-canlı farkıydı, taze rejim kırılması değil.
#      → Çıta artık Opus'a FİİLEN enjekte edilen inanç: tablonun blend'li `wr`'ı.
#  (b) KÜMELENME: 30 karar yalnız 3 güne sıkışmıştı (aynı 5m trendin tekrarları, bağımsız
#      değil). Gün-düzeyinde 3/3 gün tabanın altında olması p≈0.125 = anlamsız; dahası
#      18 günün 9'u zaten tabanın altındaydı. → Askı için pencerenin ≥DRIFT_MIN_DAYS güne
#      yayılması şart; daha dar kümede yalnız UYARI verilir (Opus yargısı devrede kalır).
DRIFT_MIN_DAYS = 5      # askı için pencere en az bu kadar farklı güne yayılmalı
FREE_TFS = {"1m": None, "5m": None, "30m": None, "1h": None}  # MT5 TF sabitleri runtime'da doldurulur
try:
    import MetaTrader5 as mt5  # noqa: E402
    _HAS_MT5 = True
except Exception:
    mt5 = None
    _HAS_MT5 = False

_SYM_MAP: dict[str, str] = {}     # iç ad → Pepperstone gerçek sembol (startup'ta otomatik tespit)
_VIX_SYM = None
_TABLES = ev.load_tables()


# ── Pepperstone MT5 (tek terminal: NASDAQ/DAX/Altın/Petrol + VIX) ─────────────
def connect_mt5() -> bool:
    if not _HAS_MT5:
        print("⚠️  MetaTrader5 modülü yok (Windows'ta çalışır).")
        return False
    if not mt5.initialize(config.PEPPERSTONE_TERMINAL_PATH):
        print("❌ Pepperstone terminaline bağlanılamadı:", mt5.last_error())
        print("   Terminal AÇIK + demo'ya giriş yapılmış olmalı; PEPPERSTONE_TERMINAL_PATH doğru mu?")
        return False
    info = mt5.account_info()
    print(f"✓ Pepperstone bağlı | hesap={getattr(info,'login','?')} {getattr(info,'company','')}")
    return _resolve_symbols()


def _find_symbol(cands: list[str]):
    for s in cands:
        if mt5.symbol_info(s) is not None:
            mt5.symbol_select(s, True)
            return s
    return None


def _resolve_symbols() -> bool:
    """İç adları Pepperstone gerçek adlarına otomatik eşle + ekrana yaz (ilk koşuda doğrula)."""
    global _VIX_SYM
    print("Sembol tespiti (Pepperstone):")
    for fx_sym, cands in config.SYMBOL_CANDIDATES.items():
        found = _find_symbol(cands)
        if found:
            _SYM_MAP[fx_sym] = found
            print(f"  {fx_sym:14s} → {found}")
        else:
            print(f"  {fx_sym:14s} → ❌ BULUNAMADI (adaylar: {cands}) — decider_config'e doğru adı ekle")
    _VIX_SYM = _find_symbol(config.VIX_CANDIDATES)
    print(f"  {'VIX':14s} → {_VIX_SYM or '❌ yok (NDX VIX bağlamı olmadan çalışır)'}")
    if not _SYM_MAP:
        print("❌ Hiç sembol bulunamadı — Market Watch'a ekli mi, adlar doğru mu?"); return False
    return True


def fetch_bars_mt5(n: int = BARS_N) -> dict[str, list[dict]]:
    out = {}
    for fx_sym, mt5_sym in _SYM_MAP.items():
        rates = mt5.copy_rates_from_pos(mt5_sym, mt5.TIMEFRAME_M5, 0, n)
        if rates is None or len(rates) == 0:
            continue
        bars = [{"high": float(r["high"]), "low": float(r["low"]), "close": float(r["close"]),
                 "volume": float(r["tick_volume"]), "time": int(r["time"])} for r in rates]
        ok, why = validate_bars(bars, "5m")            # SIFIR-GÜVEN: sözleşmesiz bar kullanılmaz
        if ok:
            out[fx_sym] = bars
        else:
            print(f"  🛡 DataContract: {fx_sym} 5m REDDEDİLDİ — {why}")
    return out


def fetch_multi_tf(fx_sym: str, n: int = 150) -> dict:
    """Çok-TF bar (1m/5m/30m/1h/4h) — free mod + FORENSİK snapshot için (tüm semboller)."""
    mt5_sym = _SYM_MAP.get(fx_sym)
    if not mt5_sym:
        return {}
    tf_map = {"1m": mt5.TIMEFRAME_M1, "5m": mt5.TIMEFRAME_M5,
              "30m": mt5.TIMEFRAME_M30, "1h": mt5.TIMEFRAME_H1, "4h": mt5.TIMEFRAME_H4}
    out = {}
    for tf, const in tf_map.items():
        rates = mt5.copy_rates_from_pos(mt5_sym, const, 0, n)
        if rates is not None and len(rates):
            out[tf] = [{"high": float(r["high"]), "low": float(r["low"]), "close": float(r["close"]),
                        "volume": float(r["tick_volume"]), "time": int(r["time"])} for r in rates]
    return validate_multi(out)                        # SIFIR-GÜVEN: geçersiz TF'ler düşer


def fetch_dxy() -> float | None:
    """Canlı DXY (dolar endeksi — altına ters). Pepperstone'da varsa oradan; yoksa None."""
    for cand in ("USDX", "DXY", "USDOLLAR", "DX", "USDIDX"):
        info = mt5.symbol_info(cand) if _HAS_MT5 else None
        if info is not None:
            mt5.symbol_select(cand, True)
            tick = mt5.symbol_info_tick(cand)
            if tick:
                for v in (getattr(tick, "last", 0), getattr(tick, "bid", 0)):
                    if v and v > 0:
                        return round(float(v), 3)
    return None


def fetch_bars_after_mt5(symbol: str, since_ts: float) -> list[dict]:
    """Outcome resolve için: sembolün son ~800 5m barı (entry_bar_time ile filtrelenir)."""
    mt5_sym = _SYM_MAP.get(symbol, symbol)
    rates = mt5.copy_rates_from_pos(mt5_sym, mt5.TIMEFRAME_M5, 0, 800)
    if rates is None:
        return []
    bars = [{"high": float(r["high"]), "low": float(r["low"]),
             "close": float(r["close"]), "time": int(r["time"])} for r in rates]
    ok, why = validate_bars(bars, "5m", min_bars=10)   # grading de sözleşmeli (yanlış grade > grade yok)
    if not ok:
        print(f"  🛡 DataContract(grade): {symbol} REDDEDİLDİ — {why}")
        return []
    return bars


def open_positions_summary() -> dict:
    # Açık pozisyonları (bot + decider) bağlam için göster; decider --live'da yalnız kendi magic'iyle açar
    if not _HAS_MT5:
        return {"count": 0, "by": {}, "note": ""}
    poss = mt5.positions_get() or []
    rev = {v: k for k, v in _SYM_MAP.items()}
    by = {}
    for p in poss:
        by.setdefault(rev.get(p.symbol, p.symbol), []).append("BUY" if p.type == 0 else "SELL")
    longs = sum(1 for v in by.values() for d in v if d == "BUY")
    shorts = sum(1 for v in by.values() for d in v if d == "SELL")
    note = (f"{longs} long açık — korelasyonlu yığılma" if longs >= 2 else
            f"{shorts} short açık — korelasyonlu yığılma" if shorts >= 2 else "")
    return {"count": len(poss), "by": by, "note": note}


def fetch_spread(fx_sym: str) -> float | None:
    """Karar anında ÖLÇÜLEN bid/ask farkı (fiyat birimi). Sürtünme-net grade için journal'a
    girer (2026-07-27 denetimi: grading ham high/low değmesiyle sayıyordu — spread yok →
    gölge WR yapısal iyimser; ince-marjlı kapılarda işaret dönebilir). Fail-open: None."""
    if not _HAS_MT5:
        return None
    mt5_sym = _SYM_MAP.get(fx_sym)
    if not mt5_sym:
        return None
    t = mt5.symbol_info_tick(mt5_sym)
    if t is None:
        return None
    bid, ask = getattr(t, "bid", 0.0), getattr(t, "ask", 0.0)
    if bid and ask and ask >= bid > 0:
        return float(ask - bid)
    return None


# 2026-12-12 VA-07 / defter E190: Pepperstone `VIX` vadeli tabanlı CFD'dir, spot DEĞİL (spot'tan −3…+1,6 farklı).
# 18,4 eşiği (vix_regime, D4, regime_meter) spot ölçeğinde kalibre edildi; ham Pepperstone değeri eşik çevresinde
# rejimi %36 ters veriyordu. VIX artık backend'in spot tahmininden okunur (Yahoo spot + β·ΔPepperstone).
# Backend erişilemez/bayatsa VIX YOK sayılır (yön bağlamı verilmez) — ham vadeli değere geri düşülmez.
VIX_BACKEND_DEFAULT = "https://upbeat-flow-production.up.railway.app"
VIX_MAX_AGE_S = 1200
VIX_CACHE_S = 60
_vix_cache: dict = {"t": 0.0, "v": None, "src": "none"}


def _vix_from_backend() -> tuple[float | None, str]:
    import requests
    base = getattr(config, "FOREXSAI_API", VIX_BACKEND_DEFAULT).rstrip("/")
    r = requests.get(base + "/api/macro-gauges", timeout=10)
    if r.status_code != 200:
        return None, "none"
    g = next((x for x in r.json().get("gauges", []) if x.get("key") == "vix"), None)
    if not g or g.get("value") is None or not g.get("as_of"):
        return None, "none"
    age = time.time() - datetime.fromisoformat(str(g["as_of"]).replace("Z", "+00:00")).timestamp()
    if age > VIX_MAX_AGE_S:
        print(f"  ⚠️ backend VIX bayat ({age / 60:.0f} dk) — VIX bağlamı yok")
        return None, "none"
    return float(g["value"]), ("spot_nowcast" if g.get("source") == "nowcast_pep_yahoo" else "spot_yahoo")


def fetch_vix() -> tuple[float | None, str]:
    """Spot ölçekli VIX (backend /api/macro-gauges). Kaynak: spot_nowcast (gerçek zamanlıya yakın) |
    spot_yahoo (≈15 dk gecikmeli spot) | none."""
    now = time.time()
    if now - _vix_cache["t"] < VIX_CACHE_S:
        return _vix_cache["v"], _vix_cache["src"]
    try:
        v, src = _vix_from_backend()
    except Exception as e:
        print(f"  ⚠️ backend VIX alınamadı: {e}")
        v, src = None, "none"
    _vix_cache.update(t=now, v=v, src=src)
    return v, src


# ── Bağlam + durum ───────────────────────────────────────────────────────────
RECENT_WINDOW_DAYS = int(os.getenv("RECENT_WINDOW_DAYS", "30"))
RECENT_MIN_N = 10


def recent_journal_summary(symbol: str | None = None) -> str:
    """Karara giren geçmiş özeti — UZUN pencere, sembol-yön bazlı, kalibre taban.

    2026-10-08 değişikliği: eskiden "son 24s gerçekleşen R + VAZGEÇİLEN R — aşırı temkin de
    maliyettir" yazılıyordu. Bu, birkaç saatlik şans/şanssızlığı karar girdisi yapıyor ve
    bekleyişler kazandığında modeli daha çok açmaya itiyordu (kısa dönem gürültü takibi).
    research/decider_kural_20261008: SL mekanikleri açmadığı fırsatlarla aynı; tek tek sonuçlar
    gürültü. Şimdi: son RECENT_WINDOW_DAYS günde bu sembolde yön başına açtıklarının ve
    açmadıklarının (karşı-olgu) ortalama R'si + n — yalnız n≥RECENT_MIN_N ise.
    """
    from decide import load_journal
    from datetime import timedelta
    rows = load_journal(clean=True)
    if not rows:
        return "henüz geçmiş yok"
    cutoff = (datetime.now(timezone.utc) - timedelta(days=RECENT_WINDOW_DAYS)).isoformat()
    rows = [r for r in rows if r.get("ts", "") >= cutoff and (symbol is None or r.get("symbol") == symbol)]
    parts = []
    for d in ("BUY", "SELL"):
        opened = [r["pnl_r"] for r in rows if str((r.get("decision") or {}).get("action", "")).upper() == "OPEN"
                  and (r.get("decision") or {}).get("direction") == d and r.get("outcome") in ("WIN", "LOSS")
                  and isinstance(r.get("pnl_r"), (int, float))]
        waited = [r["cf_pnl_r"] for r in rows if str((r.get("decision") or {}).get("action", "")).upper() == "WAIT"
                  and (r.get("counterfactual") or {}).get("dir") == d and r.get("cf_outcome") in ("WIN", "LOSS")
                  and isinstance(r.get("cf_pnl_r"), (int, float))]
        if len(opened) >= RECENT_MIN_N or len(waited) >= RECENT_MIN_N:
            fo = f"{sum(opened) / len(opened):+.2f}R (n={len(opened)})" if opened else "—"
            fw = f"{sum(waited) / len(waited):+.2f}R (n={len(waited)})" if waited else "—"
            parts.append(f"{d}: açtıkların ort {fo}, açmadıkların ort {fw}")
    if not parts:
        return f"son {RECENT_WINDOW_DAYS} gün: yeterli örnek yok (yön başına <{RECENT_MIN_N})"
    return (f"son {RECENT_WINDOW_DAYS} gün, bu sembol — " + " · ".join(parts) +
            ". Not: tek tek kazanç/kayıp serileri kanıt değildir; bu ortalamalar da tekrar kayıtlı "
            "kararları içerir (ham, bağımsızlaştırılmamış).")


# ── HAFTA SONU GAP KORUMASI (2026-07-09 otopsisi) ────────────────────────────
# Cuma-geç açılan kararlar 48h duvar-saati horizonla hafta sonunu KÖPRÜLÜYOR; Pazartesi
# gap'i konservatif SL sayılıyor (gerçek dolum daha kötü olurdu → hem iyimser hem gürültülü).
# _feed_is_frozen yalnız donuk feed'de YENİ kararı keser; Cuma canlıyken açılanı kesmez.
# Haftalık kapanış retail CFD'de ~Cuma 17:00 ET (tüm semboller birlikte roll eder).
# Maliyeti ölçülebilir: bloklanan durumların karşı-olgusu yine grade edilir (VAZGEÇİLEN R).
WEEKEND_GUARD = os.getenv("WEEKEND_GUARD", "1") == "1"
WEEKEND_GUARD_HOURS = float(os.getenv("WEEKEND_GUARD_HOURS", "2"))   # kapanıştan önceki N saat
_WEEKLY_CLOSE_ET_H = 17.0        # Cuma 17:00 ET — haftalık roll


def _near_weekend_close(now: datetime) -> float | None:
    """Cuma haftalık kapanışına kalan saat (koruma penceresindeyse), değilse None."""
    if not WEEKEND_GUARD:
        return None
    try:
        from zoneinfo import ZoneInfo
        t = now.astimezone(ZoneInfo("America/New_York"))
    except Exception:
        return None
    if t.weekday() != 4:                       # yalnız Cuma
        return None
    hours_left = _WEEKLY_CLOSE_ET_H - (t.hour + t.minute / 60.0)
    if 0 <= hours_left <= WEEKEND_GUARD_HOURS:
        return round(hours_left, 2)
    return None


def _live_drift_map() -> dict:
    """(sembol, yön) → son DRIFT_WIN grade'li sonucun rolling WR'ı + OOS vaadine karşı drift.
    Kaynak: journal (gerçek OPEN outcome'ları + karşı-olgu outcome'ları; WAIT'ler cf ile
    sayılır — kapının kendisi ölçülür, Opus'un seçiciliği değil). Fail-open: hata → {}."""
    try:
        from decide import load_journal
        rows = load_journal(clean=True)
    except Exception as e:
        print("  drift-nöbetçi journal hatası (devam):", e)
        return {}
    seq: dict = defaultdict(list)               # (sym, dir) → [(0/1, gün) ...] kronolojik
    for e in rows:
        sym = e.get("symbol")
        dec = e.get("decision") or {}
        day = str(e.get("ts") or "")[:10]
        opened = str(dec.get("action", "")).upper() == "OPEN"
        if opened and e.get("outcome") in ("WIN", "LOSS"):
            seq[(sym, dec.get("direction"))].append((1 if e["outcome"] == "WIN" else 0, day))
        cf = e.get("counterfactual")
        if cf and e.get("cf_outcome") in ("WIN", "LOSS") and \
                not (opened and dec.get("direction") == cf.get("dir")):   # çifte sayma yok
            seq[(sym, cf.get("dir"))].append((1 if e["cf_outcome"] == "WIN" else 0, day))
    out = {}
    for (sym, d), ws in seq.items():
        last = ws[-DRIFT_WIN:]
        if len(last) < DRIFT_MIN_N:
            continue
        live_wr = round(100 * sum(w for w, _ in last) / len(last))
        days = len({day for _, day in last})
        cell = (_TABLES.get(f"{sym}|{d}") or {})
        gate, bs = cell.get("gate") or {}, cell.get("base") or {}
        # ÇITA = Opus'a fiilen enjekte edilen inanç (blend'li canlı wr); yoksa OOS'a düş
        base = gate.get("wr") or bs.get("wr") or gate.get("oos_wr") or bs.get("oos_wr")
        if base is None:
            continue
        drift = base - live_wr
        info = {"live_wr_30": live_wr, "n": len(last), "days": days,
                "baseline_wr": base, "drift_pp": drift}
        if drift >= DRIFT_SUSPEND_PP and days >= DRIFT_MIN_DAYS:
            info["note"] = (f"⛔ KAPI ASKIDA: canlı son {len(last)} sonuç ({days} güne yayılı) "
                            f"%{live_wr} — tablo vaadi %{base}'in {drift}pp altında (rejim-flip). "
                            f"OPEN önerme; kod OPEN'ı WAIT'e çevirir.")
        elif drift >= DRIFT_WARN_PP:
            clust = (f" (yalnız {days} güne sıkışık — kararlar bağımsız değil, askı YOK)"
                     if drift >= DRIFT_SUSPEND_PP else "")
            info["note"] = (f"⚠ canlı son {len(last)}: %{live_wr} — tablo vaadi %{base}'in "
                            f"{drift}pp altında{clust}; kanıt hücrelerine güveni düşür, boyut küçült.")
        out[(sym, d)] = info
    return out


def _weekend_guard(symbol: str, dec: dict, now: datetime) -> dict:
    """Cuma haftalık kapanışına <WEEKEND_GUARD_HOURS kala yeni OPEN üretme (gap koruması).
    Karşı-olgu grade edilmeye devam eder → bu kapının maliyeti VAZGEÇİLEN-R'de görünür."""
    if str(dec.get("action", "")).upper() != "OPEN":
        return dec
    left = _near_weekend_close(now)
    if left is None:
        return dec
    print(f"  📅 hafta-sonu kapısı: {symbol} OPEN → WAIT (kapanışa {left}s, gap riski)")
    dec = dict(dec)
    dec["action"] = "WAIT"
    dec["size_factor"] = 0.0
    dec["weekend_blocked"] = True
    dec["reason"] = (f"[HAFTA-SONU KAPISI: kapanışa {left}s] " + str(dec.get("reason") or ""))[:500]
    return dec


def _drift_guard(symbol: str, dec: dict, drift_map: dict) -> dict:
    """SUSPEND eşiğini aşan (sembol, yön) için OPEN → WAIT (gölge veri birikimi sürer)."""
    if not DRIFT_GUARD or str(dec.get("action", "")).upper() != "OPEN":
        return dec
    info = drift_map.get((symbol, dec.get("direction")))
    if info and info.get("drift_pp", 0) >= DRIFT_SUSPEND_PP \
            and info.get("days", 0) >= DRIFT_MIN_DAYS:      # gün-kümelenmesi şartı
        print(f"  🛑 drift-nöbetçi: {symbol} {dec.get('direction')} OPEN → WAIT "
              f"(canlı %{info['live_wr_30']} vs tablo %{info['baseline_wr']}, "
              f"n={info['n']}/{info['days']} gün)")
        dec = dict(dec)
        dec["action"] = "WAIT"
        dec["size_factor"] = 0.0
        dec["drift_suspended"] = True
        dec["reason"] = (f"[DRIFT-ASKI: canlı %{info['live_wr_30']} < tablo "
                         f"%{info['baseline_wr']} −{DRIFT_SUSPEND_PP}pp, {info['days']} gün] "
                         + str(dec.get("reason") or ""))[:500]
    return dec


def _context(positions: dict, now: datetime, symbol: str | None = None) -> dict:
    nev = evcal.near_event(symbol, now) if symbol else None
    wk = _near_weekend_close(now)
    ctx = {"now_utc": now.isoformat(timespec="minutes"),
           "session": ev._session(now.hour),
           "open_positions": positions.get("count", 0),
           "positions_by_symbol": positions.get("by", {}),
           "exposure_note": positions.get("note", ""),
           "near_event": bool(nev),
           "recent": recent_journal_summary(symbol)}
    if nev:
        ctx["event"] = nev            # {"event", "impact", "minutes_to", "window_min"}
    if wk is not None:
        ctx["weekend_close_in_h"] = wk
        ctx["weekend_note"] = (f"haftalık kapanışa {wk}s — hafta sonu gap riski; yeni pozisyon "
                               f"AÇILMAZ (kod kapısı)")
    return ctx


def build_situation(symbol: str, bars: list[dict], vix, positions: dict, now: datetime,
                    vix_source: str = "yfinance", drift_map: dict | None = None):
    """Sembol için yasak-olmayan yönlerin canlı feature + kanıtı. İlginç değilse None."""
    if not bars or len(bars) < ev.WIN_N:
        return None
    dirs = [d for d in ("BUY", "SELL") if (symbol, d) not in HARD_BANS]
    directions, interesting = {}, False
    primary_dir, best_ext = None, -1e9
    for d in dirs:
        lf = ev.live_features(bars, d, vix=vix)
        if lf.get("gate_fired") or (lf.get("rev_chan") or -9) > CONSULT_REV or (lf.get("rev_vwap") or -9) > CONSULT_REV:
            interesting = True
        # primary_dir = en güçlü mean-rev aşırılığı olan yön (WAIT'te bile karşı-olgu için)
        ext = max(lf.get("rev_chan") or -9, lf.get("rev_vwap") or -9)
        if lf.get("gate_fired"):
            ext += 100        # gate ateşleyen yön öncelikli
        if ext > best_ext:
            best_ext, primary_dir = ext, d
        directions[d] = {"live": lf, "evidence": ev.evidence_pack(symbol, d, lf, _TABLES)}
        ld = (drift_map or {}).get((symbol, d))
        if ld:
            directions[d]["live_drift"] = ld    # rejim-flip nöbetçisi (rolling canlı WR)
    if not interesting:
        return None
    live_24h = (vix_source == "spot_nowcast")    # spot tahmini Pepperstone ile her dakika ilerler → RTH-kapısı yok
    fav, label = vix_regime(vix, now, live_24h=live_24h)
    return {"symbol": symbol,
            "price": float(bars[-1]["close"]),       # entry referansı (outcome tracking)
            "bar_time": bars[-1].get("time"),        # MT5-frame: outcome resolve broker-saat tutarlılığı
            "primary_dir": primary_dir,              # WAIT'te bile karşı-olgu (recall analizi)
            "vix": {"value": vix, "regime": label, "favored_ndx": fav, "source": vix_source,
                    "fresh": label in ("stress", "calm"),   # off-hours/neutral → False, Opus güvenmesin
                    "note": ("US RTH kapalı, ^VIX donuk — yön bağlamına güvenme" if label == "stale_offhours"
                             else "eşik bıçak-sırtı — yön belirsiz" if label == "neutral_band"
                             else "spot tahmini (Yahoo spot + Pepperstone hareketi)" if vix_source == "spot_nowcast"
                             else "Yahoo spot ≈15 dk gecikmeli" if vix_source == "spot_yahoo" else "")},
            "context": _context(positions, now, symbol),
            "directions": directions}


# ── Çekirdek pass ────────────────────────────────────────────────────────────
_last_bar_seen: dict = {}    # sym → [son_bar_time, kaç_döngüdür_aynı]
_last_consult: dict = {}     # sym → son Opus danışmasının durum-imzası


def _state_changed(sym: str, sig: tuple) -> bool:
    """A — OLAY-TETİKLİ filtre: saat-tetikli sistem 'yeni bilgi yok'u ifade edemiyordu
    (124 kopya karar bunun kanıtı). Aynı bar + aynı durum imzasıyla (yön, gate, rev-bandı)
    Opus'a İKİNCİ kez sorulmaz — karar yalnız durum DEĞİŞTİĞİNDE üretilir. Yan etkiler:
    frozen-sınıfı hatalar imkânsızlaşır, LLM maliyeti düşer, journal kayıtları gerçekten
    bağımsız bilgi taşır (otokorelasyon şişmesi biter)."""
    if _last_consult.get(sym) == sig:
        print(f"  ⏭ {sym}: durum değişmedi (aynı bar+imza) → Opus'a tekrar sorulmadı")
        return False
    _last_consult[sym] = sig
    return True


def _sit_signature(sit: dict) -> tuple:
    p = sit.get("primary_dir")
    lv = ((sit.get("directions") or {}).get(p) or {}).get("live") or {}
    rev = lv.get("rev_chan")
    return (sit.get("bar_time"), p, bool(lv.get("gate_fired")),
            round(rev * 2) / 2 if isinstance(rev, (int, float)) else None)


def _feed_is_frozen(sym: str, bars: list | None) -> bool:
    """DONUK-FEED / KAPALI-PİYASA koruması (2026-07-09 otopsisi: hafta sonu frozen bar'larla
    263 sahte karar üretildi — 129 kopya GDAXI SELL Pazartesi gap'inde otomatik LOSS, tüm
    istatistikleri zehirledi). Bar zamanı ≥3 döngüdür (≈1 saat) İLERLEMİYORSA sembol donuk →
    karar üretme. Saat-dilimi bağımsız (broker-frame vs UTC kıyası yapmaz, ilerleme bakar)."""
    bt = bars[-1].get("time") if bars else None
    if bt is None:
        return False
    st = _last_bar_seen.get(sym)
    if st and st[0] == bt:
        st[1] += 1
    else:
        _last_bar_seen[sym] = st = [bt, 0]
    if st[1] >= 3:
        if st[1] == 3:
            print(f"  ❄ {sym}: bar zamanı ~1 saattir ilerlemiyor (kapalı/donuk feed) → karar üretilmiyor")
        return True
    return False


def run_pass(bars_by_symbol: dict, vix, positions: dict, shadow: bool = True,
             model: str = DECIDE_MODEL, vix_source: str = "yfinance", dxy=None):
    now = datetime.now(timezone.utc)
    drift_map = _live_drift_map() if DRIFT_GUARD else {}     # rejim-flip nöbetçisi (pass başına 1 kez)
    # Kanıt-temelli semboller (XAU HARİÇ — o serbest-zekâ moduna gider) + donuk-feed filtresi
    sits = [s for s in (build_situation(sym, bars_by_symbol.get(sym), vix, positions, now,
                                        vix_source, drift_map)
                        for sym in ALLOW
                        if sym != FREE_SYMBOL and not _feed_is_frozen(sym, bars_by_symbol.get(sym))) if s]
    sits = [s for s in sits if _state_changed(s["symbol"], _sit_signature(s))]   # olay-tetikli
    out = []
    tag = "SHADOW" if shadow else "CANLI"
    if sits:
        print(f"[{now:%H:%M}] {len(sits)} ilginç sembol → Opus (kanıt-temelli, {model})...")
        for sit in sits:
            sit["spread_price"] = fetch_spread(sit["symbol"])   # ölçülen spread → sürtünme-net grade
            # FORENSİK snapshot (hacim/VIX/DXY/kanal/multi-TF S/R+güç) — model GÖRÜR + journal'a yazılır
            if _HAS_MT5:
                try:
                    sit["forensics"] = forensics.build_forensics(
                        fetch_multi_tf(sit["symbol"]), vix=vix, dxy=dxy)
                except Exception as e:
                    print("  forensics hatası (devam):", e)
                # FAKEOUT radarı: taze seviye-kırılımı sahte mi? (NDX 5m tabanı: %66 sahte;
                # klimaks-imzalılar OOS %78-88 — "kırdı, kesin gidecek" varsayımını kırar)
                try:
                    from fakeout_bridge import fakeout_context
                    fk = fakeout_context(_SYM_MAP, sit["symbol"])
                    if fk:
                        sit["fakeout"] = fk
                        print(f"  ⚡ {sit['symbol']}: taze kırılım — sahte olasılığı "
                              f"%{fk.get('fake_probability')} ({fk.get('verdict')})")
                except Exception as e:
                    print("  fakeout hatası (devam):", e)
            # ZAMAN MAKİNESİ 60 dk fiyat bandı × kendi TP/SL'm (DTS-03 A; yön söylemez — kullanıcı kararı 2026-11-04)
            if _HAS_MT5:
                try:
                    from range_bridge import range_context
                    from decide import stop_mults
                    atr_by_dir = {d: ((v or {}).get("live") or {}).get("atr")
                                  for d, v in (sit.get("directions") or {}).items()}
                    rf = range_context(_SYM_MAP, sit["symbol"], sit.get("price"), atr_by_dir,
                                       stop_mults(sit["symbol"]))
                    if rf:
                        sit["range_forecast"] = rf
                except Exception as e:
                    print("  range_forecast hatası (devam):", e)
            # REJİM ölçümü KARARDAN ÖNCE: situation JSON'u prompt'a gömüldüğü için
            # model rejimi ve zarf uyarısını GÖRÜR (ölçer atıl kalmasın).
            sit["regime"] = regime_meter.measure(sit.get("forensics"), sit["symbol"])
            # Her aday yön için giriş kalitesi — model KENDİSİ de kaçınabilsin diye
            # (kapı zaten karardan sonra mekanik uygulanır; bu yalnız bilgi).
            sit["entry_quality_by_dir"] = {
                d: entry_quality.assess(sit.get("forensics"), d)
                for d in (sit.get("directions") or {})}
            dec = decide_situation(sit, model=model)
            dec = _drift_guard(sit["symbol"], dec, drift_map)   # rejim-flip askısı (journal'dan önce)
            dec = _weekend_guard(sit["symbol"], dec, now)       # hafta sonu gap koruması
            dec, sit["entry_quality"] = entry_quality.apply_gate(
                sit["symbol"], dec, sit.get("forensics"),
                cf_direction=sit.get("primary_dir"))            # bıçak yakalama + hacim patlaması
            dec, sit["regime_gate"] = regime_meter.vix_sell_gate(
                sit["symbol"], dec, sit.get("regime"))          # gergin VIX rejiminde NDX SELL
            dec, sit["evidence_rules"] = evidence_rules.apply(
                sit["symbol"], dec, sit)                       # D4/D5 kanıt kuralları (2026-10-08)
            append_journal(sit, dec)["shadow"] = shadow
            act, d, sf = dec.get("action"), dec.get("direction"), dec.get("size_factor")
            print(f"  [{tag}] {sit['symbol']}: {act} {d or ''} size={sf} | {str(dec.get('reason'))[:90]}")
            if not shadow and act == "OPEN" and (sf or 0) > 0:
                ok, why = live_eligible(sit["symbol"], d)
                if ok:
                    execute(sit, dec)
                else:
                    print(f"  🚫 {sit['symbol']} {d}: {why} → gerçek emir gönderilmedi "
                          f"(karar journal'da, ölçüm sürüyor).")
            out.append({"sit": sit, "dec": dec})

    # XAU SERBEST-ZEKÂ (kanıt-tablosu yok; çok-TF ham bağlam → Opus çıplak muhakeme)
    if _HAS_MT5 and FREE_SYMBOL in _SYM_MAP:
        mtf = fetch_multi_tf(FREE_SYMBOL)
        if _feed_is_frozen(FREE_SYMBOL, mtf.get("5m")):
            mtf = {}                      # donuk feed → free karar da üretme
        ctx = fx.build_free_context(mtf, vix=vix, dxy=dxy)
        if ctx:
            tf5 = (ctx.get("multi_tf") or {}).get("5m") or {}
            cz, vz = tf5.get("channel_z"), tf5.get("vwap_z")
            # 2026-08-17 denetimi: eskiden burada yalnız "bar+bucket değişti mi" bakılıyordu
            # (aşırılık şartı YOK) → fiilen her cadence turunda tetikleniyordu (tüm decider
            # Opus çağrılarının %44.5'i, 48 günde 1.678 çağrı/$369.62). Diğer sembollerle
            # (build_situation/CONSULT_REV) TUTARLI hâle getirildi: kanal/VWAP'tan aşırılık
            # CONSULT_REV'i geçmeden Opus'a sorulmaz.
            extremity = max(abs(cz) if isinstance(cz, (int, float)) else 0.0,
                            abs(vz) if isinstance(vz, (int, float)) else 0.0)
            if extremity < CONSULT_REV:
                ctx = None
        if ctx:
            free_sig = (ctx.get("bar_time_5m"),
                        round(cz * 2) / 2 if isinstance(cz, (int, float)) else None)
            if not _state_changed(FREE_SYMBOL, free_sig):     # olay-tetikli (free)
                ctx = None
        if ctx:
            ctx["spread_price"] = fetch_spread(FREE_SYMBOL)     # sürtünme-net grade (free)
            fev = evcal.near_event(FREE_SYMBOL, now)
            if fev:
                ctx["event"] = fev                              # olay penceresi (küçült/bekle)
            fwk = _near_weekend_close(now)
            if fwk is not None:
                ctx["weekend_close_in_h"] = fwk
            try:
                ctx["forensics"] = forensics.build_forensics(mtf, vix=vix, dxy=dxy)
            except Exception as e:
                print("  forensics hatası (devam):", e)
            # HİBRİT KANIT (2026-07-27): XAU'nun doğrulanmış 5m mean-rev BUY kapısı free
            # akışta karara kördü (FREE_SYMBOL, build_situation'dan dışlanır) — en yüksek
            # OOS'lu hücre seti kullanılmıyordu. FREE_EVIDENCE=1 iken kanıt paketi ctx'e
            # eklenir; build_free_prompt onu PLAYBOOK/LESSONS/REGIME ile birlikte sunar.
            if FREE_EVIDENCE:
                try:
                    b5 = mtf.get("5m")
                    if b5 and len(b5) >= ev.WIN_N:
                        lf = ev.live_features(b5, "BUY", vix=vix)
                        ctx["evidence_buy"] = {"live": lf,
                                               "evidence": ev.evidence_pack("XAUUSD", "BUY", lf, _TABLES)}
                        ld = drift_map.get((FREE_SYMBOL, "BUY"))
                        if ld:
                            ctx["evidence_buy"]["live_drift"] = ld   # rejim-flip nöbetçisi
                except Exception as e:
                    print("  free-evidence hatası (devam):", e)
            mode_tag = "HİBRİT" if ctx.get("evidence_buy") else "SERBEST-ZEKÂ"
            print(f"[{now:%H:%M}] {FREE_SYMBOL} → Opus ({mode_tag}, çok-TF)...")
            try:                                                # ZM 60 dk bandı (DTS-03; yön söylemez)
                from range_bridge import range_context
                from decide import stop_mults
                _px = (ctx.get("price") or (((ctx.get("multi_tf") or {}).get("5m") or {}).get("close")))
                _atr = ((ctx.get("evidence_buy") or {}).get("live") or {}).get("atr")
                rf = range_context(_SYM_MAP, FREE_SYMBOL, _px, {"BUY": _atr, "SELL": _atr} if _atr else None,
                                   stop_mults(FREE_SYMBOL))
                if rf:
                    ctx["range_forecast"] = rf
            except Exception as e:
                print("  range_forecast hatası (devam):", e)
            ctx["regime"] = regime_meter.measure(ctx.get("forensics"), FREE_SYMBOL)
            ctx["entry_quality_by_dir"] = {
                d: entry_quality.assess(ctx.get("forensics"), d) for d in ("BUY", "SELL")}
            dec = decide_free(ctx, model=model)
            dec = _drift_guard(FREE_SYMBOL, dec, drift_map)     # rejim-flip askısı (free de dahil)
            dec = _weekend_guard(FREE_SYMBOL, dec, now)         # hafta sonu gap koruması
            dec, ctx["entry_quality"] = entry_quality.apply_gate(
                FREE_SYMBOL, dec, ctx.get("forensics"),
                cf_direction="BUY")                             # bıçak yakalama + hacim patlaması
            append_free_journal(ctx, dec)["shadow"] = shadow
            act, d, sf = dec.get("action"), dec.get("direction"), dec.get("size_factor")
            print(f"  [{tag}·free] {FREE_SYMBOL}: {act} {d or ''} size={sf} | {str(dec.get('reason'))[:90]}")
            if not shadow and act == "OPEN" and (sf or 0) > 0:
                # İCRA UYGUNLUK kilidi (2026-07-27): FREE_EXPLORER gölge akışta XAU SELL'i
                # öğrenme verisi için serbest bırakır (decide.py allow_banned) — o serbesti
                # İCRA yoluna ASLA inmemeli. execute() bugün stub; wire edildiği gün bu satır
                # kanıtla-yasak emri (XAU SELL: base OOS %15) keser.
                ok, why = live_eligible(FREE_SYMBOL, d)
                if ok:
                    execute({"symbol": FREE_SYMBOL, "price": ctx.get("price")}, dec)
                else:
                    print(f"  ⛔ {FREE_SYMBOL} {d}: {why} — free karar icra edilmez (yalnız journal).")
            out.append({"sit": ctx, "dec": dec})

    if not out:
        print(f"[{now:%H:%M}] ilginç durum yok — Opus çağrılmadı.")
    return out


def execute(sit: dict, dec: dict) -> None:
    """Onaylı kararı MT5'e GERÇEK emir olarak gönder (2026-10-05, demo + küçük boyut).
    Tüm güvenlikler execute_mt5.send_order içinde (demo kilidi, boyut/adet tavanı, kill-switch).
    Buraya yalnız `--live` + live_eligible() geçen OPEN kararlar gelir."""
    from decide import stop_mults
    import execute_mt5
    sym = sit["symbol"]
    mt5_sym = _SYM_MAP.get(sym)
    if not _HAS_MT5 or not mt5_sym:
        print(f"  ⚠️  execute: {sym} MT5 sembolü çözülemedi — emir yok.")
        return
    d = str(dec.get("direction") or "").upper()
    live = ((sit.get("directions") or {}).get(d) or {}).get("live") or {}
    tp_atr, sl_atr = stop_mults(sym)
    execute_mt5.send_order(mt5, sym, mt5_sym, dec, live.get("atr"), tp_atr, sl_atr)


def preflight() -> list[str]:
    """Başlangıç hazırlık kontrolü — eksikleri net raporla (deployment doğrulaması)."""
    import shutil
    problems = []
    from decide import _claude_bin
    _cb = _claude_bin()
    if _cb == "claude" and shutil.which("claude") is None:
        problems.append("claude CLI bulunamadı — PATH'te yok ve CLAUDE_BIN tanımlı değil "
                        "(Claude Code kurulu + Pro-login olmalı; CLAUDE_BIN=C:\\...\\claude.cmd)")
    if not Path(config.PEPPERSTONE_TERMINAL_PATH).exists():
        problems.append(f"Pepperstone terminali yok: {config.PEPPERSTONE_TERMINAL_PATH} — decider_config'te yolu düzelt")
    if not _TABLES:
        problems.append("evidence_tables.json boş/yok — Mac'te `python3 evidence.py` çalıştırıp kopyala")
    for f in ("PLAYBOOK.md", "LESSONS.md", "REGIME.md"):
        if not (HERE / "memory" / f).exists():
            problems.append(f"memory/{f} yok — kopyalanmadı")
    return problems


def _beat(shadow: bool) -> None:
    """Döngü başı kalp atışı — yazılamazsa sessiz geç (karar döngüsü bunun için durmaz)."""
    try:
        HEARTBEAT_FILE.write_text(json.dumps({
            "ts": datetime.now(timezone.utc).isoformat(), "pid": os.getpid(),
            "mode": "shadow" if shadow else "live"}), encoding="utf-8")
    except Exception as e:
        print("  kalp atışı yazılamadı (devam):", e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--live", action="store_true", help="shadow KAPALI (execute → MT5 demo emri; küçük boyut, execute_mt5.py)")
    ap.add_argument("--model", default=DECIDE_MODEL)
    args = ap.parse_args()
    shadow = not args.live

    problems = preflight()
    if problems:
        print("⚠️  HAZIRLIK SORUNLARI:")
        for p in problems:
            print("   -", p)
        print()
    if not connect_mt5():
        print("MT5 yok — canlı bar alınamadı."); return
    print(f"Decider başladı | model={args.model} | {'SHADOW' if shadow else 'CANLI'} | "
          f"cadence={CADENCE_SEC}s | semboller={list(ALLOW)} | tablo={len(_TABLES)} hücre")
    try:
        while True:
            _beat(shadow)
            # 1) açık kararları grade et (MT5 5m ile TP/SL tarama)
            try:
                ch, rows = outcomes.resolve_journal(fetch_bars_after_mt5)
                if ch:
                    print(f"  [outcome] {ch} güncellendi | {outcomes.summary(rows)}")
            except Exception as e:
                print("  outcome çözüm hatası:", e)
            # 2) yeni durumları tara → Opus (geçici hata döngüyü ÖLDÜRMESİN)
            try:
                vix_val, vix_src = fetch_vix()
                run_pass(fetch_bars_mt5(), vix_val, open_positions_summary(),
                         shadow=shadow, model=args.model, vix_source=vix_src, dxy=fetch_dxy())
            except Exception as e:
                print("  run_pass hatası (döngü devam):", e)
            if args.once:
                break
            time.sleep(CADENCE_SEC)
    except KeyboardInterrupt:
        print("\nDecider durduruldu.")
    finally:
        if _HAS_MT5:
            mt5.shutdown()


if __name__ == "__main__":
    main()

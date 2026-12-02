"""hk50_korku_shadow.py — HK50 "Asya korku gecesi × VIX" İLERİ GÖLGE kaydı.

⚠️ BU MODÜL HİÇBİR EMİR GÖNDERMEZ. Yalnız sanal giriş/çıkışı `hk50_korku_shadow.jsonl`'e yazar. Hatalar bot akışını etkilemez.

KANIT: research/nq_grafik400_20261201 PROTOCOL EK-43/45, defter OD-10/OD-12 (C+).
  2009 sonrası N225/HSI/KS11/TWII/AXJO 10/10 hücre artı; broker MT5 HK50 2017–25 n 172, tabana göre +36,9 bp (P 0,998), yarılar +32,5/+39,7,
  3,2 bp spread dahil; düşük VIX'te +8 (anlamsız); yüksek VIX'li korkusuz günler ≈ 0 (VIXREG taşıması değil). 1997–2008'de KOSPI/Tayvan eksi → C+.
  NQ KORKU ile örtüşme %22 (örtüşmeyen 135 işlem +40 bp). KULLANICI KARARI 2026-12-02: "evet, bağla" (gölge).

KURAL (dondurulmuş). Saatler Hong Kong (UTC+8, yaz saati yok), M1 barları, nakit seansı 09:30–16:00:
  O = seansın ilk açılışı, H/L = seans uçları, C = 16:00'dan önceki son kapanış.
  C < O  ∧  C ≤ (H+L)/2 × 0,995  ∧  dünkü VIX kapanışı (ABD, bu tarihten önceki son) ≥ 18,4  →  C'de sanal AL.
  Çıkış: sonraki geçerli seansın C'si (ertesi yerel kapanış). Günde en çok bir işlem, tek pozisyon.
  bp_model = (çıkış/giriş − 1)·1e4 − spread_bp (giriş anındaki broker ask−bid; yoksa 3,2 bp).
  Geçerli seans: 09:30–16:00 arasında ≥ MIN_BARS M1 barı (tatil/yarım gün veriden anlaşılır).

Karne:   python hk50_korku_shadow.py --karne
Kapatma: config.HK50_KORKU_SHADOW_ENABLED = False
Durdurma ölçütü (önceden yazılı): n ≥ 40'ta ort bp_model < 0 → gölgeyi kapat; n ≥ 100 ∧ ort > 0 ∧ yarılar artı → kart.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVENTS_JSONL = HERE / "hk50_korku_shadow.jsonl"
STATE_FILE = HERE / "hk50_korku_shadow_state.json"
MARKET = "HK50"
HK_OFFSET_MIN = 8 * 60
SESSION_A, SESSION_Z = 570, 960          # 09:30, 16:00 HKT
MIN_BARS = 200
MID_TH = 0.995
VIX_TH = 18.4
DEFAULT_SPREAD_BP = 3.2
POLL_EVERY_S = 60
FETCH_M1 = 6000
_last_poll = 0.0
_sym_fail_day: date | None = None     # sembol bulunamadıysa o gün yeniden deneme (log seli olmasın)


# ═════════════════════════ saf mantık (mt5 olmadan test edilir) ═════════════════════════

def to_hk(t_utc: float) -> tuple[date, int, int]:
    loc = datetime.fromtimestamp(t_utc, timezone.utc) + timedelta(minutes=HK_OFFSET_MIN)
    return loc.date(), loc.hour * 60 + loc.minute, loc.weekday()


def day_stats(bars: list[dict]) -> dict[date, dict]:
    """bars: [{t (UTC epoch, bar açılışı), open, high, low, close}] M1 → seans başına {o, h, l, c, n}."""
    acc: dict[date, dict] = {}
    for b in sorted(bars, key=lambda x: x["t"]):
        d, m, wd = to_hk(b["t"])
        if wd >= 5 or not (SESSION_A <= m < SESSION_Z):
            continue
        r = acc.get(d)
        if r is None:
            acc[d] = {"o": b["open"], "h": b["high"], "l": b["low"], "c": b["close"], "n": 1}
        else:
            r["h"] = max(r["h"], b["high"]); r["l"] = min(r["l"], b["low"]); r["c"] = b["close"]; r["n"] += 1
    return acc


def signal(r: dict | None, vix_prev: float | None) -> dict | None:
    if r is None or r["n"] < MIN_BARS or vix_prev is None:
        return None
    mid = (r["h"] + r["l"]) / 2.0
    if not (r["c"] < r["o"] and r["c"] <= mid * MID_TH and vix_prev >= VIX_TH):
        return None
    return {"E": r["c"], "O": r["o"], "H": r["h"], "L": r["l"], "orta_bp": round((r["c"] / mid - 1.0) * 1e4, 1), "vix_prev": vix_prev}


def summarize(recs: list[dict]) -> dict:
    res = [r for r in recs if r.get("kind") == "result"]
    if not res:
        return {"n": 0, "sinyal": sum(r.get("kind") == "entry" for r in recs), "kanit": "OD-12: HK50 2017–25 +36,9 bp n 172"}
    v = [r["bp_model"] for r in res]
    h = len(v) // 2
    return {"n": len(v), "isabet": round(100 * sum(x > 0 for x in v) / len(v), 1), "ort_bp": round(sum(v) / len(v), 2), "en_kotu": min(v),
            "yari1": round(sum(v[:h]) / h, 2) if h else None, "yari2": round(sum(v[h:]) / (len(v) - h), 2),
            "kanit": "OD-12 C+; n ≥ 40'ta ort < 0 → kapat; n ≥ 100 ∧ ort > 0 ∧ yarılar artı → kart"}


# ═════════════════════════ durum + adım ═════════════════════════

def _load_state() -> dict:
    try:
        st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    st.setdefault("pos", None)
    st.setdefault("last_d", None)
    return st


def _save_state(st: dict) -> None:
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_FILE)


def _append(rec: dict) -> None:
    with EVENTS_JSONL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def step(st: dict, stats: dict, today: date, now_min: int, vix_prev: float | None, spread_bp: float | None, log) -> bool:
    """Bir tur: önce açık sanal pozisyonun çıkışı, sonra bugünün sinyali. Değişiklik varsa True."""
    changed = False
    p = st["pos"]
    if p is not None:
        ed = date.fromisoformat(p["d"])
        nxt = sorted(d for d, r in stats.items() if d > ed and r["n"] >= MIN_BARS and (d < today or now_min >= SESSION_Z + 1))
        if nxt:
            x = stats[nxt[0]]["c"]
            bp = round((x / p["E"] - 1.0) * 1e4 - p["spread_bp"], 2)
            _append({"kind": "result", "d": p["d"], "cikis_d": nxt[0].isoformat(), "E": p["E"], "X": x, "bp_model": bp})
            log.info("HK50-KORKU-GÖLGE çıkış %s → %.2f bp (EMİR YOK)", nxt[0], bp)
            st["pos"] = None; changed = True
        elif (today - ed).days > 7:
            _append({"kind": "kayip_cikis", "d": p["d"]}); st["pos"] = None; changed = True
    if now_min >= SESSION_Z + 1 and st["last_d"] != today.isoformat() and today.weekday() < 5:
        r = stats.get(today)
        if r is not None and r["n"] >= MIN_BARS:
            st["last_d"] = today.isoformat(); changed = True
            sig = signal(r, vix_prev)
            if sig is not None:
                if st["pos"] is not None:
                    _append({"kind": "skip", "d": today.isoformat(), "reason": "açık sanal pozisyon", **sig})
                else:
                    sp = spread_bp if spread_bp is not None and 0 < spread_bp < 50 else DEFAULT_SPREAD_BP
                    st["pos"] = {"d": today.isoformat(), "E": sig["E"], "spread_bp": round(sp, 2)}
                    _append({"kind": "entry", "d": today.isoformat(), "spread_bp": round(sp, 2), **sig})
                    log.info("HK50-KORKU-GÖLGE AL 16:00 HKT E=%.1f orta %+.1f bp VIX(d−1)=%.2f — EMİR YOK", sig["E"], sig["orta_bp"], vix_prev)
    return changed


def _vix_prev(today: date) -> float | None:
    """ORB gölgesinin günlük VIX geçmişinden bu tarihten önceki son ABD kapanışı (salt okunur; hata → None)."""
    try:
        import caprev_shadow as cs
        import orb_vix_shadow as ovs
        return cs.vix_features(ovs._load_state().get("vix_hist", {}), today, None)["vix_prev"]
    except Exception:
        return None


def poll(mt5, log, resolve_symbol, offset_fn, cfg=None, now: float | None = None, force: bool = False) -> None:
    """Bot ana döngüsünden çağrılır. M1 çekimi yalnız 16:00 HKT sonrasında. EMİR YOK."""
    global _last_poll
    now = time.time() if now is None else now
    if not force and now - _last_poll < POLL_EVERY_S:
        return
    _last_poll = now
    today, now_min, wd = to_hk(now)
    st = _load_state()
    need_entry = wd < 5 and now_min >= SESSION_Z + 1 and st["last_d"] != today.isoformat()
    need_exit = st["pos"] is not None and (now_min >= SESSION_Z + 1 or date.fromisoformat(st["pos"]["d"]) < today - timedelta(days=1))
    if not (need_entry or need_exit):
        return
    global _sym_fail_day
    if _sym_fail_day == today:
        return
    sym = resolve_symbol(MARKET)
    if not sym:
        _sym_fail_day = today
        return
    mt5.symbol_select(sym, True)
    off = offset_fn(sym)
    r = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M1, 0, FETCH_M1)
    if r is None or not len(r):
        return
    bars = [{"t": int(x["time"]) - off, "open": float(x["open"]), "high": float(x["high"]), "low": float(x["low"]), "close": float(x["close"])} for x in r]
    spread_bp = None
    try:
        tk = mt5.symbol_info_tick(sym)
        if tk and tk.ask > 0 and tk.bid > 0:
            spread_bp = (tk.ask - tk.bid) / tk.bid * 1e4
    except Exception:
        pass
    if step(st, day_stats(bars), today, now_min, _vix_prev(today), spread_bp, log):
        _save_state(st)


def _karne() -> None:
    recs = []
    if EVENTS_JSONL.exists():
        recs = [json.loads(x) for x in EVENTS_JSONL.read_text(encoding="utf-8").splitlines() if x.strip()]
    print(json.dumps(summarize(recs), ensure_ascii=False, indent=1))


if __name__ == "__main__" and "--karne" in sys.argv:
    _karne()

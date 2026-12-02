"""d5_shadow.py — D5 "sabah agresif alış → öğleden sonra AL" İLERİ GÖLGE kaydı, NAS100 (MT5 vekil delta).

⚠️ BU MODÜL HİÇBİR EMİR GÖNDERMEZ. Yalnız sanal giriş/çıkışı `d5_shadow.jsonl`'e yazar. Hatalar bot akışını etkilemez.

KANIT: research/nq_grafik400_20261201/PROTOCOL.md EK-29…31, defter GH-04/GH-05 (C+). Gerçek agresör D5: NQ 2020–26 kart 6/6 n 351 +9,2 puan %62.
  Canlı vekil V2 (bu modül): MT5 NAS100 1 dk mum yönü × tik hacmi; 2020–25 +0,032 ATR (P 0,96), 2025–26 +0,041, 2026-06+ +0,058.
  KULLANICI KARARI 2026-12-02: "evet, gölgeye bağla".

KURAL (dondurulmuş). Saatler New York (ET):
  V2 = Σ sign(kapanış − açılış) · tik_hacmi / Σ tik_hacmi, 09:30–11:59 M1 barları.
  Eşik = önceki 60 işlem gününün V2 değerlerinin %80 yüzdeliği (en az 40 gün).
  V2 ≥ eşik → 12:00 M1 barının açılışında sanal AL; 15:55 M1 barının açılışında sanal SAT. Günde en çok bir işlem.
  bp_model = (çıkış/giriş − 1)·1e4 − MODEL_COST_BP.

Karne:   python d5_shadow.py --karne
Kapatma: config.D5_SHADOW_ENABLED = False
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVENTS_JSONL = HERE / "d5_shadow.jsonl"
STATE_FILE = HERE / "d5_shadow_state.json"
Q, LOOKBACK, MIN_HIST = 0.80, 60, 40
MORNING_A, MORNING_Z, ENTRY_MIN, EXIT_MIN = 570, 720, 720, 955
MODEL_COST_BP = 0.6
POLL_EVERY_S = 60
FETCH_M1 = 100000
_last_poll = 0.0


# ═════════════════════════ saf mantık (mt5 olmadan test edilir) ═════════════════════════

def day_stats(bars: list[dict], to_local) -> dict[date, dict]:
    """bars: [{t (UTC epoch, bar açılışı), open, close, vol}] M1 → gün başına {v2, n, e (12:00 açılış), x (15:55 açılış)}."""
    acc: dict[date, dict] = {}
    for b in bars:
        d, m, wd = to_local(b["t"])
        if wd >= 5:
            continue
        r = acc.setdefault(d, {"sv": 0.0, "v": 0.0, "n": 0, "e": None, "x": None})
        if MORNING_A <= m < MORNING_Z:
            s = 1.0 if b["close"] > b["open"] else (-1.0 if b["close"] < b["open"] else 0.0)
            r["sv"] += s * b["vol"]; r["v"] += b["vol"]; r["n"] += 1
        if m == ENTRY_MIN:
            r["e"] = b["open"]
        elif m == EXIT_MIN:
            r["x"] = b["open"]
    return {d: {"v2": (r["sv"] / r["v"]) if r["v"] > 0 else None, "n": r["n"], "e": r["e"], "x": r["x"]} for d, r in acc.items()}


def quantile(vals: list[float], q: float) -> float:
    v = sorted(vals)
    pos = (len(v) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def signal(stats: dict[date, dict], today: date) -> dict | None:
    r = stats.get(today)
    if r is None or r["v2"] is None or r["n"] < 140 or r["e"] is None:
        return None
    hist = [x["v2"] for d, x in sorted(stats.items()) if d < today and x["v2"] is not None and x["n"] >= 140][-LOOKBACK:]
    if len(hist) < MIN_HIST:
        return None
    thr = quantile(hist, Q)
    if r["v2"] < thr:
        return None
    return {"v2": round(r["v2"], 4), "esik": round(thr, 4), "E": r["e"], "gecmis_gun": len(hist)}


def summarize(recs: list[dict]) -> dict:
    res = [r for r in recs if r.get("kind") == "result"]
    if not res:
        return {"n": 0, "sinyal": sum(r.get("kind") == "entry" for r in recs), "kanit": "GH-05: 2020–25 +0,032 ATR, 2026 +0,058"}
    v = [r["bp_model"] for r in res]
    return {"n": len(v), "isabet": round(100 * sum(x > 0 for x in v) / len(v), 1), "ort_bp": round(sum(v) / len(v), 2), "en_kotu": min(v),
            "kanit": "GH-04/05 C+; durdurma: n ≥ 40'ta ort < 0 → kapat"}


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


def step(st: dict, stats: dict, today: date, now_min: int, is_trading_day, log) -> bool:
    changed = False
    p = st["pos"]
    if p is not None:
        x = stats.get(date.fromisoformat(p["d"]), {}).get("x")
        if x is not None:
            bp = round((x / p["E"] - 1.0) * 1e4 - MODEL_COST_BP, 2)
            _append({"kind": "result", "d": p["d"], "E": p["E"], "X": x, "bp_model": bp})
            log.info("D5-GÖLGE çıkış 15:55 → %.2f bp (EMİR YOK)", bp)
            st["pos"] = None; changed = True
        elif date.fromisoformat(p["d"]) < today:     # 15:55 barı kaçırıldı (bot kapalı) → kayıt düş
            _append({"kind": "kayip_cikis", "d": p["d"]}); st["pos"] = None; changed = True
    if now_min >= ENTRY_MIN and st["last_d"] != today.isoformat() and is_trading_day(today):
        st["last_d"] = today.isoformat(); changed = True
        sig = signal(stats, today)
        if sig is not None and st["pos"] is None:
            st["pos"] = {"d": today.isoformat(), "E": sig["E"]}
            _append({"kind": "entry", "d": today.isoformat(), **sig})
            log.info("D5-GÖLGE AL NAS100 12:00 E=%.2f V2=%.3f ≥ eşik %.3f — EMİR YOK", sig["E"], sig["v2"], sig["esik"])
    return changed


def poll(mt5, log, resolve_symbol, offset_fn, cfg=None, now: float | None = None, force: bool = False) -> None:
    """Bot ana döngüsünden çağrılır. Ağır M1 çekimi yalnız 12:00 ve 15:55 sonrasında (günde birkaç kez). EMİR YOK."""
    global _last_poll
    now = time.time() if now is None else now
    if not force and now - _last_poll < POLL_EVERY_S:
        return
    _last_poll = now
    import c3b_shadow as sh
    import caprev_shadow as cs
    import korku_live as kl
    to_local = lambda t: cs.to_local(t, sh.TZ)  # noqa: E731
    today, now_min, _ = to_local(now)
    st = _load_state()
    need_entry = now_min >= ENTRY_MIN and st["last_d"] != today.isoformat()
    need_exit = st["pos"] is not None and (now_min >= EXIT_MIN + 1 or date.fromisoformat(st["pos"]["d"]) < today)
    if not (need_entry or need_exit):
        return
    sym = resolve_symbol(sh.MARKET)
    if not sym:
        return
    mt5.symbol_select(sym, True)
    off = offset_fn(sym)
    r = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M1, 0, FETCH_M1)
    if r is None or not len(r):
        return
    bars = [{"t": int(x["time"]) - off, "open": float(x["open"]), "close": float(x["close"]), "vol": float(x["tick_volume"])} for x in r]
    if step(st, day_stats(bars, to_local), today, now_min, kl.is_trading_day, log):
        _save_state(st)


def _karne() -> None:
    recs = []
    if EVENTS_JSONL.exists():
        recs = [json.loads(x) for x in EVENTS_JSONL.read_text(encoding="utf-8").splitlines() if x.strip()]
    print(json.dumps(summarize(recs), ensure_ascii=False, indent=1))


if __name__ == "__main__" and "--karne" in sys.argv:
    _karne()

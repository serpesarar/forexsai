"""vb_shadow.py — VB EK TETİĞİ (VWAP σ-bant korku gecesi, KORKU'nun açmadığı geceler) İLERİ GÖLGE kaydı, NAS100.

⚠️ BU MODÜL HİÇBİR EMİR GÖNDERMEZ. Yalnız sanal giriş/çıkışı `vb_shadow.jsonl`'e yazar. Hatalar bot akışını etkilemez.

KANIT: research/nq_grafik400_20261201/ (PROTOCOL.md EK-18, EK-23, EK-24), kartlar go_live_cards/ndx_vb_vwap_sigma_gece.json + ndx_vb_plus.json,
  defter §2.152 VB-01/02/03. Canlı KORKU'nun açmadığı gecelerdeki ek parça (VB-03, sınıf C+): CME NQ 2015–25 ayda 1,3 işlem, isabet %74,
  ort +14,9 bp (2022–24 eksi); NQ 60 dk 2008–14 +33,1 bp, %81. KULLANICI KARARI 2026-12-02: "VB ek tetiğini botta gölge olarak bağla".

KURAL (dondurulmuş). Saatler New York (ET):
  bz = (15:55 M5 barının kapanışı − seans VWAP'ı) / hacim ağırlıklı σ; VWAP ve σ 09:30–15:55 M5 barlarının tipik fiyatı × TİK HACMİ ile
  (araştırma gerçek CME hacmiyle; MT5 NAS100 tik hacmiyle aynı kural 2018–26 +0,107 ATR P 0,98 — EK-18 beslemesi).
  Eşik = geçmiş işlem günlerinin bz'sinin %20 yüzdeliği (bugün hariç, en az MIN_HIST gün).
  TETİK: bz ≤ eşik ∧ canlı KORKU bu gece AÇMIYOR (korku_live.find_signal yok ya da OPEX vetosu) → 16:00 barının açılışında sanal AL.
  ÇIKIŞ: korku_live.xp_exit ile aynı XP (sonraki ilk yükselen 16:00, en çok 5 işlem günü). Bağımsız sanal birimler, en çok 3 eşzamanlı.
  bp_model = (çıkış P16 / giriş P16 − 1)·1e4 − MODEL_COST_BP. bp_fill = tespit anındaki ask → çıkış anındaki bid (yaklaşık).

Karne:   python vb_shadow.py --karne
Kapatma: config.VB_SHADOW_ENABLED = False
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVENTS_JSONL = HERE / "vb_shadow.jsonl"
STATE_FILE = HERE / "vb_shadow_state.json"
Q = 0.20
MIN_HIST = 120
MAX_UNITS = 3
MODEL_COST_BP = 0.6            # NAS100 makası ≈ 1,5 puan / ~25.000
RTH_OPEN, LAST_BAR, ENTRY_MIN = 570, 955, 960
POLL_EVERY_S = 60
FETCH_M5 = 30000
_last_poll = 0.0


# ═════════════════════════ saf mantık (mt5 olmadan test edilir) ═════════════════════════

def day_bands(bars: list[dict], to_local) -> dict[date, dict]:
    """bars: [{t (UTC epoch, bar açılışı), open, high, low, close, vol}] M5. → gün başına {bz, p16, n}."""
    acc: dict[date, dict] = {}
    for b in bars:
        d, m, wd = to_local(b["t"])
        if wd >= 5:
            continue
        r = acc.setdefault(d, {"pv": 0.0, "v": 0.0, "tp": [], "vv": [], "c_last": None, "p16": None, "n": 0})
        if RTH_OPEN <= m <= LAST_BAR:
            tp = (b["high"] + b["low"] + b["close"]) / 3.0
            r["tp"].append(tp); r["vv"].append(max(b["vol"], 0.0)); r["n"] += 1
            if m == LAST_BAR:
                r["c_last"] = b["close"]
        elif m == ENTRY_MIN:
            r["p16"] = b["open"]
    out = {}
    for d, r in acc.items():
        w = sum(r["vv"])
        if r["n"] < 70 or w <= 0 or r["c_last"] is None:
            continue
        vw = sum(t * v for t, v in zip(r["tp"], r["vv"])) / w
        sd = (sum(v * (t - vw) ** 2 for t, v in zip(r["tp"], r["vv"])) / w) ** 0.5
        if sd <= 0:
            continue
        out[d] = {"bz": (r["c_last"] - vw) / sd, "p16": r["p16"], "vwap": vw, "sd": sd, "c": r["c_last"], "n": r["n"]}
    return out


def quantile(vals: list[float], q: float) -> float:
    v = sorted(vals)
    if not v:
        return float("nan")
    pos = (len(v) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def signal(bands: dict[date, dict], today: date) -> dict | None:
    r = bands.get(today)
    if r is None or r["p16"] is None:
        return None
    hist = [x["bz"] for d, x in bands.items() if d < today]
    if len(hist) < MIN_HIST:
        return None
    thr = quantile(hist[-400:], Q)
    if r["bz"] > thr:
        return None
    return {"bz": round(r["bz"], 3), "esik": round(thr, 3), "p16": r["p16"], "vwap": round(r["vwap"], 2), "sd": round(r["sd"], 2), "gecmis_gun": len(hist)}


def summarize(recs: list[dict]) -> dict:
    res = [r for r in recs if r.get("kind") == "result"]
    ent = [r for r in recs if r.get("kind") == "entry"]
    if not res:
        return {"n": 0, "sinyal": len(ent), "kanit": "VB-03: NQ 2015–25 ayda 1,3, %74, +14,9 bp; 2008–14 +33,1 bp"}
    v = [r["bp_model"] for r in res]
    f = [r["bp_fill"] for r in res if r.get("bp_fill") is not None]
    return {"n": len(v), "isabet": round(100 * sum(x > 0 for x in v) / len(v), 1), "ort_bp": round(sum(v) / len(v), 2), "en_kotu": min(v),
            "ort_bp_fill": round(sum(f) / len(f), 2) if f else None, "acik_sinyal": len(ent) - len(res),
            "kanit": "VB-03: NQ 2015–25 %74 +14,9 bp; durdurma: n ≥ 40'ta ort < 0 → kapat"}


# ═════════════════════════ durum ═════════════════════════

def _load_state() -> dict:
    try:
        st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    st.setdefault("units", [])          # [{d, E, fill}]
    st.setdefault("last_d", None)       # son değerlendirilen gün
    return st


def _save_state(st: dict) -> None:
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_FILE)


def _append(rec: dict) -> None:
    with EVENTS_JSONL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ═════════════════════════ adım ═════════════════════════

def step(st: dict, bands: dict, korku_tab: dict, today: date, now_min: int, tick: tuple[float, float] | None, kl, log) -> bool:
    """kl: korku_live modülü (find_signal, opex_veto, is_trading_day, xp_exit). Değişiklik olduysa True."""
    changed = False
    # çıkışlar
    keep = []
    for u in st["units"]:
        ex = kl.xp_exit(korku_tab, date.fromisoformat(u["d"]), today, now_min)
        if ex is None:
            keep.append(u); continue
        why, dx = ex
        p_out = korku_tab.get(dx, {}).get("p16")
        if p_out is None:
            keep.append(u); continue
        bp = round((p_out / u["E"] - 1.0) * 1e4 - MODEL_COST_BP, 2)
        bpf = round((tick[1] / u["fill"] - 1.0) * 1e4, 2) if (tick and u.get("fill") and dx == today) else None
        _append({"kind": "result", "d_in": u["d"], "d_out": dx.isoformat(), "neden": why, "E": u["E"], "X": p_out, "bp_model": bp, "bp_fill": bpf})
        log.info("VB-GÖLGE çıkış %s %s → %.2f bp (EMİR YOK)", why, dx, bp)
        changed = True
    st["units"] = keep
    # giriş (16:00 barı görüldükten sonra, gün başına bir kez)
    if now_min >= ENTRY_MIN and st["last_d"] != today.isoformat() and kl.is_trading_day(today):
        sig = signal(bands, today)
        st["last_d"] = today.isoformat(); changed = True
        if sig is not None:
            ks = kl.find_signal(korku_tab, today)
            korku_acar = ks is not None and not kl.opex_veto(today)
            rec = {"kind": "entry" if not korku_acar else "korku_gecesi", "d": today.isoformat(), **sig, "fill": tick[0] if tick else None}
            if korku_acar:
                _append(rec)            # KORKU zaten açıyor → ek tetik değil (yalnız sayım)
            elif len(st["units"]) >= MAX_UNITS:
                _append({**rec, "kind": "atlandi_tavan"})
            else:
                st["units"].append({"d": today.isoformat(), "E": sig["p16"], "fill": rec["fill"]})
                _append(rec)
                log.info("VB-GÖLGE AL NAS100 P16=%.2f bz=%.2f ≤ eşik %.2f — EMİR YOK", sig["p16"], sig["bz"], sig["esik"])
    return changed


# ═════════════════════════ MT5 adaptörü ═════════════════════════

def poll(mt5, log, resolve_symbol, offset_fn, cfg=None, now: float | None = None, force: bool = False) -> None:
    """Bot ana döngüsünden çağrılır; dakikada bir iş yapar. EMİR YOK. Hata → çağıran yakalar."""
    global _last_poll
    now = time.time() if now is None else now
    if not force and now - _last_poll < POLL_EVERY_S:
        return
    _last_poll = now
    import c3b_shadow as sh
    import caprev_shadow as cs
    import korku_live as kl
    sym = resolve_symbol(sh.MARKET)
    if not sym:
        return
    mt5.symbol_select(sym, True)
    off = offset_fn(sym)
    r5 = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M5, 0, FETCH_M5)
    if r5 is None or not len(r5):
        return
    bars = [{"t": int(x["time"]) - off, "open": float(x["open"]), "high": float(x["high"]), "low": float(x["low"]),
             "close": float(x["close"]), "vol": float(x["tick_volume"])} for x in r5]
    to_local = lambda t: cs.to_local(t, sh.TZ)  # noqa: E731
    bands = day_bands(bars, to_local)
    korku_tab = kl.day_table(kl._bars(mt5, sym, offset_fn))
    today, now_min, _ = to_local(now)
    t = mt5.symbol_info_tick(sym)
    tick = (float(t.ask), float(t.bid)) if t is not None and t.ask and t.bid else None
    st = _load_state()
    if step(st, bands, korku_tab, today, now_min, tick, kl, log):
        _save_state(st)


def _karne() -> None:
    recs = []
    if EVENTS_JSONL.exists():
        recs = [json.loads(x) for x in EVENTS_JSONL.read_text(encoding="utf-8").splitlines() if x.strip()]
    print(json.dumps(summarize(recs), ensure_ascii=False, indent=1))


if __name__ == "__main__" and "--karne" in sys.argv:
    _karne()

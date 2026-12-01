"""kkb_shadow.py — KKB-1h (Yükselen Regresyon Kanalı Kırılımı BUY, 1s) GÖLGE modülü (2026-11-30).

⚠️ BU MODÜL HİÇBİR EMİR GÖNDERMEZ. Yalnız kanonik `research/trend_kanal_20261108/kkb_signal.py`
sinyallerini gerçek zamanlı yakalar, gerçek spread/ask dolumunu ve M1 çözümünü `kkb_shadow.jsonl`'e yazar.

KANONİK KURAL (`kkb_signal.py`, tek virgül değiştirilmeden):
  1. Kanal: Son 100 kapanmış 1s mumda `LR100` (doğrusal regresyon ± 2σ artık, ddof=2) ve `RAFF100`
     (aynı regresyon hattına paralel max high / min low zarfı). Bar `t` kapanışında kurulur, `t+1`'e projekte edilir.
  2. Kırılım: `alt_t < close[t] < üst_t − 0,10·ATR14[t]` iken `close[t+1] > üst_{t+1} + 0,10·ATR14[t]`.
  3. Kilit: Kırılımdan sonra dedektör başına `5` saatlik bar kilitlenir (eğim filtresinden ÖNCE uygulanır).
     Aynı barda iki dedektör tetiklerse `LR100` tercih edilir.
  4. Filtre: Yükselen kanal `eğim · 20 / ATR14[t] > 0,5`.
  5. Çıkış geometrisi: `SL = giriş − 1,0·ATR14`, `TP = üst_{t+1} + 1 kanal genişliği` (`< 0,25R` ise atla),
     zaman stopu = `24` adet 1s işlem barı. Tek bağımsız pozisyon slotu (`K8_Indep`).

KANIT (`research/trend_kanal_20261108/RAPOR.md` & Tur 5 `SLD-18`, Sınıf C+):
  NDX 10 yılın 9'unda pozitif (2025 +4,03R, 2026 +3,44R; Canlı 71 Ex-Oct19 +3,79R), US500 (+9,37R) ve DAX (+32,24R)
  kör pozitif; ancak düşük isabetli (%10–16) sağ-kuyruk stratejisi ve US30/US2000 negatif → YALNIZ GÖLGE.

Karne:   python "yeni deneme/kkb_shadow.py" --karne
Kapatma: config.KKB_SHADOW_ENABLED = False
"""
from __future__ import annotations

import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import broker_time
import caprev_shadow as cs

HERE = Path(__file__).resolve().parent
EVENTS_JSONL = HERE / "kkb_shadow.jsonl"
STATE_FILE = HERE / "kkb_state.json"

N_REG = 100
R_TOL = 0.10
SLOPE_MIN = 0.5
SLOPE_BARS = 20
LOCK_BARS = 5
SL_ATR = 1.0
TIME_STOP_BARS = 24
MIN_TP_R = 0.25
DETS = ("LR100", "RAFF100")

DEFAULT_MARKETS = ("NDX.INDX",)
FETCH_M15 = 2000                    # ≈ 28 işlem günü → ~550 adet 1s bar (N_REG=100 + ATR14 ısınması için bol)
MAX_LATE_S = 900                    # saat kapanışından >15 dk geçtiyse bayat sinyal açma
POLL_EVERY_S = 60
GIVE_UP_SEC = 7 * 86400

_last_poll = 0.0


@dataclass
class KKBSignal:
    bar: int
    t0: int
    t1: int
    det: str
    upper_line: float
    lower_line: float
    atr: float
    sl_dist: float
    tp_price: float
    slope_z: float


# ═════════════════════════ bar inşası & kanonik sinyal matematiği ═════════════════════════

def _is_closed_market_us(t_utc: int) -> bool:
    """`trend_kanal_20261108/data.py:closed_mask` ile birebir: NY 17:00–18:00 ve hafta sonu hariç."""
    _, m_ny, wd = cs.to_local(t_utc, "US")
    h_ny = m_ny // 60
    return (h_ny == 17) or (wd == 5) or (wd == 6 and h_ny < 18) or (wd == 4 and h_ny >= 17)


def m15_rates_to_utc(rates: Sequence) -> list[dict]:
    by_t: dict[int, dict] = {}
    for r in rates:
        t_srv = int(r["time"])
        t_utc = t_srv - broker_time.rule_offset_sec(t_srv)
        by_t[t_utc] = {
            "t": t_utc,
            "open": float(r["open"]),
            "high": float(r["high"]),
            "low": float(r["low"]),
            "close": float(r["close"]),
        }
    return [by_t[k] for k in sorted(by_t)]


def build_1h_bars_from_m15(m15_utc: Sequence[dict], now_utc: float, us_session_filter: bool = True) -> list[dict]:
    """Kapanmış M15 barlarından UTC saat-başı hizalı, ≥30 dk kapsama sahip KAPANMIŞ 1s barları üretir."""
    buckets: dict[int, list[dict]] = {}
    for b in m15_utc:
        t = int(b["t"])
        if t + 900 > now_utc:
            continue
        if us_session_filter and _is_closed_market_us(t):
            continue
        elif not us_session_filter:
            _, _, wd = cs.to_local(t, "EU")
            if wd >= 5:
                continue
        hk = (t // 3600) * 3600
        if hk + 3600 > now_utc:
            continue
        buckets.setdefault(hk, []).append(b)

    out: list[dict] = []
    for hk in sorted(buckets):
        sub = sorted(buckets[hk], key=lambda x: x["t"])
        if len(sub) < 2:                # ≥ 2 × 15 dk = 30 dk (`data.py` cover >= 30 dk kuralı)
            continue
        out.append({
            "t0": hk,
            "t1": hk + 3600,
            "open": sub[0]["open"],
            "high": max(x["high"] for x in sub),
            "low": min(x["low"] for x in sub),
            "close": sub[-1]["close"],
        })
    return out


def wilder_atr_1h(highs: Sequence[float], lows: Sequence[float], closes: Sequence[float],
                  n: int = 14) -> list[float]:
    """`kkb_signal.py:wilder_atr` ile birebir (ilk n TR ortalaması indeks n-1'de, sonra Wilder)."""
    m = len(closes)
    out = [float("nan")] * m
    if m < n:
        return out
    trs = [0.0] * m
    for i in range(m):
        pc = closes[0] if i == 0 else closes[i - 1]
        trs[i] = max(highs[i] - lows[i], abs(highs[i] - pc), abs(lows[i] - pc))
    out[n - 1] = sum(trs[:n]) / n
    for i in range(n, m):
        out[i] = (out[i - 1] * (n - 1) + trs[i]) / n
    return out


def channel_at(closes: Sequence[float], highs: Sequence[float], lows: Sequence[float],
               t: int, det: str) -> tuple[float, float, float] | None:
    """`kkb_signal.py:channel_at` ile birebir: bar t kapanışında (alt, üst, eğim/bar)."""
    if t < N_REG - 1:
        return None
    s0 = t - N_REG + 1
    y = closes[s0:t + 1]
    xm = (N_REG - 1) / 2.0
    ym = sum(y) / N_REG
    sxx = N_REG * (N_REG * N_REG - 1) / 12.0   # sum((xs - xm)^2) for xs=0..N_REG-1
    sxy = sum((i - xm) * (y[i] - ym) for i in range(N_REG))
    b = sxy / sxx
    a = ym - b * xm
    hat_last = a + b * (N_REG - 1)
    if det == "LR100":
        sse = sum((y[i] - (a + b * i)) ** 2 for i in range(N_REG))
        sd = math.sqrt(sse / (N_REG - 2))
        return hat_last - 2.0 * sd, hat_last + 2.0 * sd, b
    up = max(highs[s0 + i] - (a + b * i) for i in range(N_REG))
    lo = min(lows[s0 + i] - (a + b * i) for i in range(N_REG))
    return hat_last + lo, hat_last + up, b


def scan_bars(bars_1h: Sequence[dict]) -> list[KKBSignal]:
    """`kkb_signal.py:scan` ile birebir kilit ve dedektör önceliği (`LR100` > `RAFF100`)."""
    n = len(bars_1h)
    if n < N_REG + 1:
        return []
    highs = [float(b["high"]) for b in bars_1h]
    lows = [float(b["low"]) for b in bars_1h]
    closes = [float(b["close"]) for b in bars_1h]
    atr = wilder_atr_1h(highs, lows, closes)

    per_det: dict[str, list[KKBSignal]] = {}
    for det in DETS:
        out: list[KKBSignal] = []
        lock = -1
        for t in range(n - 1):
            j = t + 1
            if j <= lock or j > n - 1:
                continue
            ch = channel_at(closes, highs, lows, t, det)
            a = atr[t]
            if ch is None or not math.isfinite(a) or a <= 0:
                continue
            lo_t, up_t, s = ch
            tol = R_TOL * a
            if not (lo_t < closes[t] < up_t - tol):
                continue
            uj, lj = up_t + s, lo_t + s
            if uj <= lj:
                continue
            if not (closes[j] > uj + tol):
                continue
            lock = j + LOCK_BARS
            z = s * SLOPE_BARS / a
            if z > SLOPE_MIN:
                b_j = bars_1h[j]
                out.append(KKBSignal(
                    bar=j,
                    t0=int(b_j.get("t0", j * 3600)),
                    t1=int(b_j.get("t1", (j + 1) * 3600)),
                    det=det,
                    upper_line=uj,
                    lower_line=lj,
                    atr=a,
                    sl_dist=SL_ATR * a,
                    tp_price=uj + (uj - lj),
                    slope_z=z,
                ))
        per_det[det] = out

    merged: dict[int, KKBSignal] = {}
    for det in reversed(DETS):          # LR100 son yazılır → aynı barda LR100 tercih edilir
        for sgn in per_det[det]:
            merged[sgn.bar] = sgn
    return [merged[k] for k in sorted(merged)]


def latest_signal(bars_1h: Sequence[dict]) -> KKBSignal | None:
    sigs = scan_bars(bars_1h)
    return sigs[-1] if sigs and sigs[-1].bar == len(bars_1h) - 1 else None


def build_order(sig: KKBSignal, entry_price: float) -> dict:
    """`kkb_signal.py:orders` ile birebir."""
    sl = entry_price - sig.sl_dist
    tp = sig.tp_price
    if tp - entry_price < MIN_TP_R * sig.sl_dist:
        return {"skip": True, "reason": "tp_too_close"}
    return {
        "skip": False,
        "side": "BUY",
        "sl": round(sl, 3),
        "tp": round(tp, 3),
        "sl_dist": round(sig.sl_dist, 3),
        "rr": round((tp - entry_price) / sig.sl_dist, 4),
        "time_stop_bars": TIME_STOP_BARS,
        "det": sig.det,
    }


def walk_kkb(m1_bars: Sequence[dict], entry: float, sl: float, tp: float,
             sl_dist: float, time_stop_t: int | None) -> tuple[float | None, str | None, int | None]:
    """BUY pozisyonu BID mumları üzerinde yürütür (önce SL, sonra TP, sonra 24 bar zaman stopu)."""
    for b in m1_bars:
        if time_stop_t is not None and b["t"] >= time_stop_t:
            return (b["open"] - entry) / sl_dist, "time", b["t"]
        if b["low"] <= sl:
            return -1.0, "sl", b["t"]
        if b["high"] >= tp:
            return (tp - entry) / sl_dist, "tp", b["t"]
    return None, None, None


def resolve_event(ev: dict, bars_1h: Sequence[dict], m1_utc: Sequence[dict], now_utc: float) -> dict:
    """Açık KKB-1h gölge sinyalini `R_model` ve `R_fill` olarak M1 barlarıyla çözer."""
    out = dict(ev)
    sig_t1 = int(ev["sig_t1"])
    post_1h = [b for b in bars_1h if int(b["t0"]) >= sig_t1]
    time_stop_t = int(post_1h[TIME_STOP_BARS - 1]["t1"]) if len(post_1h) >= TIME_STOP_BARS else None

    rest_m1 = [b for b in m1_utc if b["t"] >= sig_t1 and b["t"] + 60 <= now_utc]
    if out.get("entry_model") is None and rest_m1:
        e_mod = rest_m1[0]["open"] + float(ev.get("spread", 0.0))
        out["entry_model"] = round(e_mod, 3)
        out["sl_model"] = round(e_mod - float(ev["sl_dist"]), 3)

    if out.get("R_model") is None and out.get("entry_model") is not None:
        e_m = float(out["entry_model"])
        tp_m = float(ev["tp_price"])
        sl_d = float(ev["sl_dist"])
        if tp_m - e_m < MIN_TP_R * sl_d:
            out["R_model"], out["how_model"] = 0.0, "tp_too_close"
        else:
            r, how, xt = walk_kkb(rest_m1, e_m, float(out["sl_model"]), tp_m, sl_d, time_stop_t)
            if r is None and time_stop_t is not None and rest_m1 and now_utc >= time_stop_t:
                r, how, xt = (rest_m1[-1]["close"] - e_m) / sl_d, "time", rest_m1[-1]["t"]
            if r is not None:
                out["R_model"], out["how_model"], out["exit_t"] = round(r, 4), how, xt

    if out.get("R_fill") is None and ev.get("fill") is not None:
        e_f = float(ev["fill"])
        sl_f = float(ev["sl_fill"])
        tp_f = float(ev["tp_price"])
        sl_d = float(ev["sl_dist"])
        fill_m1 = [b for b in m1_utc if b["t"] >= int(ev["detect_t"]) - (int(ev["detect_t"]) % 60)
                   and b["t"] + 60 <= now_utc]
        r, how, _ = walk_kkb(fill_m1, e_f, sl_f, tp_f, sl_d, time_stop_t)
        if r is None and time_stop_t is not None and fill_m1 and now_utc >= time_stop_t:
            r, how = (fill_m1[-1]["close"] - e_f) / sl_d, "time"
        if r is not None:
            out["R_fill"], out["how_fill"] = round(r, 4), how

    fill_done = ev.get("fill") is None or out.get("how_fill") is not None
    if out.get("how_model") is not None and fill_done:
        out["status"] = "done"
    elif now_utc - float(ev["detect_t"]) > GIVE_UP_SEC:
        out["status"] = "expired"
    else:
        out["status"] = "open"
    return out


# ═════════════════════════ durum & MT5 sarmalayıcı (EMİR YOK) ═════════════════════════

def _load_state() -> dict:
    try:
        st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    st.setdefault("fired", {})
    st.setdefault("open", [])
    return st


def _save_state(st: dict) -> None:
    if len(st.get("fired", {})) > 500:
        keys = sorted(st["fired"])[-300:]
        st["fired"] = {k: st["fired"][k] for k in keys}
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_FILE)


def _append(rec: dict) -> None:
    with EVENTS_JSONL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def poll(mt5, log, resolve_symbol, cfg=None, now: float | None = None, force: bool = False) -> None:
    """Bot ana döngüsünden çağrılır. HİÇBİR EMİR GÖNDERMEZ."""
    global _last_poll
    now = time.time() if now is None else float(now)
    if not force and now - _last_poll < POLL_EVERY_S:
        return
    _last_poll = now

    st = _load_state()
    changed = False
    markets = tuple(getattr(cfg, "KKB_SHADOW_MARKETS", DEFAULT_MARKETS))

    # 1) Açık gölge pozisyonları çöz
    still = []
    bars1h_cache: dict[str, list[dict]] = {}
    for ev in st["open"]:
        try:
            mkt = ev["market"]
            sym = resolve_symbol(mkt)
            if not sym:
                still.append(ev)
                continue
            if mkt not in bars1h_cache:
                r15 = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M15, 1, FETCH_M15)
                m15 = m15_rates_to_utc(r15) if r15 is not None and len(r15) else []
                bars1h_cache[mkt] = build_1h_bars_from_m15(m15, now, us_session_filter=(mkt != "GDAXI.INDX"))
            n1 = min(max(int((now - float(ev["sig_t1"])) / 60) + 30, 120), 6000)
            r1 = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M1, 1, n1)
            m1 = m15_rates_to_utc(r1) if r1 is not None and len(r1) else []
            if not bars1h_cache[mkt] or not m1:
                still.append(ev)
                continue
            upd = resolve_event(ev, bars1h_cache[mkt], m1, now)
        except Exception as exc:
            if log is not None:
                log.debug("kkb_shadow çözüm hatası: %s", exc)
            still.append(ev)
            continue

        if upd["status"] == "open":
            changed = changed or (upd != ev)
            still.append(upd)
        else:
            _append({"kind": "result", **upd})
            if log is not None:
                log.info("KKB-1h-GÖLGE sonuç %s (%s): R_model=%s (%s) R_fill=%s (%s)",
                         upd["id"], upd["det"], upd.get("R_model"), upd.get("how_model"),
                         upd.get("R_fill"), upd.get("how_fill"))
            changed = True
    st["open"] = still

    # 2) Yeni kapanmış 1s barlarda KKB sinyali ara (her markette tek bağımsız slot: K8_Indep)
    open_markets = {e["market"] for e in st["open"]}
    for mkt in markets:
        sym = resolve_symbol(mkt)
        if not sym:
            continue
        if mkt not in bars1h_cache:
            r15 = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M15, 1, FETCH_M15)
            m15 = m15_rates_to_utc(r15) if r15 is not None and len(r15) else []
            bars1h_cache[mkt] = build_1h_bars_from_m15(m15, now, us_session_filter=(mkt != "GDAXI.INDX"))
        b1h = bars1h_cache[mkt]
        if len(b1h) < N_REG + 2:
            continue
        last_t1 = int(b1h[-1]["t1"])
        key = f"{mkt}|{last_t1}"
        if key in st["fired"] or (now - last_t1) > MAX_LATE_S:
            continue
        st["fired"][key] = True
        changed = True

        sig = latest_signal(b1h)
        if sig is None:
            continue
        if mkt in open_markets:
            _append({"kind": "skipped_busy", "market": mkt, "sig_t1": sig.t1, "det": sig.det,
                     "slope_z": round(sig.slope_z, 3)})
            continue

        tick = mt5.symbol_info_tick(sym)
        if tick is None:
            continue
        fill = float(tick.ask)
        spread = max(float(tick.ask) - float(tick.bid), 0.0)
        ord_info = build_order(sig, fill)
        if ord_info["skip"]:
            _append({"kind": "skipped_tp_close", "market": mkt, "sig_t1": sig.t1, "det": sig.det,
                     "fill": round(fill, 3), "tp_price": round(sig.tp_price, 3)})
            continue

        ev = {
            "id": f"{mkt}|{sig.t1}|{sig.det}",
            "market": mkt,
            "symbol": sym,
            "sig_t0": sig.t0,
            "sig_t1": sig.t1,
            "detect_t": round(now, 1),
            "latency_s": round(now - sig.t1, 1),
            "det": sig.det,
            "slope_z": round(sig.slope_z, 3),
            "upper_line": round(sig.upper_line, 3),
            "lower_line": round(sig.lower_line, 3),
            "atr_1h": round(sig.atr, 3),
            "sl_dist": ord_info["sl_dist"],
            "tp_price": ord_info["tp"],
            "rr_fill": ord_info["rr"],
            "fill": round(fill, 3),
            "sl_fill": ord_info["sl"],
            "spread": round(spread, 3),
            "entry_model": None,
            "R_model": None,
            "how_model": None,
            "R_fill": None,
            "how_fill": None,
            "status": "open",
        }
        st["open"].append(ev)
        open_markets.add(mkt)
        _append({"kind": "event", **ev})
        if log is not None:
            log.info("KKB-1h-GÖLGE sinyal %s: %s BUY @%.2f SL=%.2f TP=%.2f (RR=%.2f, eğim_z=%.2f) [EMİR YOK]",
                     ev["id"], sig.det, fill, ord_info["sl"], ord_info["tp"], ord_info["rr"], sig.slope_z)

    if changed:
        _save_state(st)


def summarize(records: Sequence[dict]) -> dict:
    done = [r for r in records if r.get("kind") == "result" and r.get("status") == "done"
            and r.get("how_model") != "tp_too_close"]
    rm = [float(r["R_model"]) for r in done if r.get("R_model") is not None]
    rf = [float(r["R_fill"]) for r in done if r.get("R_fill") is not None]
    by_det: dict[str, dict] = {}
    for det in DETS:
        sub = [r for r in done if r.get("det") == det and r.get("R_model") is not None]
        if sub:
            vals = [float(x["R_model"]) for x in sub]
            by_det[det] = {
                "n": len(vals),
                "ort_R_model": round(sum(vals) / len(vals), 3),
                "toplam_R_model": round(sum(vals), 2),
                "isabet": round(sum(x > 0 for x in vals) / len(vals), 3),
            }
    return {
        "olay": sum(1 for r in records if r.get("kind") == "event"),
        "cozulen": len(done),
        "mesgul_atlanan": sum(1 for r in records if r.get("kind") == "skipped_busy"),
        "ort_R_model": round(sum(rm) / len(rm), 3) if rm else None,
        "toplam_R_model": round(sum(rm), 2) if rm else 0.0,
        "isabet_model": round(sum(x > 0 for x in rm) / len(rm), 3) if rm else None,
        "ort_R_fill": round(sum(rf) / len(rf), 3) if rf else None,
        "toplam_R_fill": round(sum(rf), 2) if rf else 0.0,
        "dedektorler": by_det,
    }


def _karne() -> None:
    try:
        lines = EVENTS_JSONL.read_text(encoding="utf-8").splitlines()
    except OSError:
        print("henüz kkb_shadow kaydı yok")
        return
    recs = [json.loads(x) for x in lines if x.strip()]
    print(json.dumps(summarize(recs), ensure_ascii=False, indent=1))
    print("Not (SLD-18, C+): KKB-1h düşük isabetli (%10–16) sağ-kuyruk stratejisidir; "
          "erken seri zararları normaldir. Canlıya alma: ≥ 60 epizod + 2. KURAL kartı.")


if __name__ == "__main__" and "--karne" in sys.argv:
    _karne()

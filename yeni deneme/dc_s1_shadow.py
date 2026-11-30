"""dc_s1_shadow.py — DC_S1 "derin 210 dk düşüşte DAYCOMBO BUY yerine SELL" GÖLGE kaydı (2026-11-29).

⚠️ BU MODÜL HİÇBİR EMİR GÖNDERMEZ ve DAYCOMBO BUY'ı değiştirmez. DAYCOMBO açılırken koşul tutuyorsa
`shadow_log.record_shadow` ile "SELL açardım" (would_flip) kaydı yazar; sanal SELL aynı SL-08 braketiyle
(tp_dist / sl_dist) shadow_log'un TP/SL yarışında çözülür. Koşul tutmayan girişler de would_keep olarak
yazılır, böylece kuralın iki tarafı da ölçülür.

KURAL (Gemini Tur 3 DC_S1, eşik dondurulmuş):
    son KAPALI 210 dk mumda  (close − EMA50(close)) / ATR14_Wilder ≤ −2,624615  → would_flip
    210 dk kovaları UTC epoch'una hizalı (t // 12600) — araştırma küpüyle (data_cube.py) aynı;
    M30 barlardan kurulur (210 = 7 × 30, kova sınırları M30 sınırına denk).

KANIT: research/ndx_sl_derin_20261128/denetim_claude/DENETIM_RAPORU.md §4.1–4.2, defter SLD-D3 (C+):
    NDX plato −1,5…−3,0 TRAIN/VAL/OOS üçünde Δ>0; DAX ön kayıtlı 4/4 eşik, P 0,951; ama DAX 2024–26 eksi
    ve OOS seçimi kör değildi (SLD-D1). Canlıya alma: ≥ 60 would_flip + 2. KURAL kartı.

Karne:   python dc_s1_shadow.py --karne
Kapatma: config.DC_S1_SHADOW_ENABLED = False
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Sequence

import broker_time

RULE = "dc_s1_210m"
THRESHOLD = -2.624615
BUCKET_SEC = 210 * 60
EMA_SPAN = 50
ATR_N = 14
M30_BARS = 1800                      # ≈ 257 kova: EMA50 ve ATR14 yakınsar (ilk ağırlık < %0,1)
MIN_BUCKETS = 120
SCOPES = ("DAYCOMBO",)


def bars_to_utc(rates: Sequence[dict]) -> list[dict]:
    """MT5 barları (sunucu saati) → UTC epoch'lu sözlükler (her bar kendi döneminin offset'iyle)."""
    out = []
    for r in rates:
        t_srv = int(r["time"])
        out.append({"t": t_srv - broker_time.rule_offset_sec(t_srv), "open": float(r["open"]),
                    "high": float(r["high"]), "low": float(r["low"]), "close": float(r["close"])})
    return out


def build_buckets(bars_utc: Sequence[dict], now_utc: float) -> list[dict]:
    """UTC bar listesinden 210 dk kovaları; yalnız bitişi ≤ now olan (kapanmış) kovalar."""
    buckets: dict[int, dict] = {}
    for b in sorted(bars_utc, key=lambda x: x["t"]):
        k = (int(b["t"]) // BUCKET_SEC) * BUCKET_SEC
        cur = buckets.get(k)
        if cur is None:
            buckets[k] = {"t": k, "open": b["open"], "high": b["high"], "low": b["low"], "close": b["close"]}
        else:
            cur["high"] = max(cur["high"], b["high"])
            cur["low"] = min(cur["low"], b["low"])
            cur["close"] = b["close"]
    return [buckets[k] for k in sorted(buckets) if k + BUCKET_SEC <= now_utc]


def dist_e50_atr(buckets: Sequence[dict]) -> float | None:
    """Son kapanmış kovada (close − EMA50) / ATR14 — data_cube.build_tf_bars_and_indicators ile aynı formül."""
    if len(buckets) < MIN_BUCKETS:
        return None
    a = 2.0 / (EMA_SPAN + 1.0)
    ema = buckets[0]["close"]
    atr = None
    prev_c = buckets[0]["open"]
    for b in buckets:
        tr = max(b["high"] - b["low"], abs(b["high"] - prev_c), abs(b["low"] - prev_c))
        atr = tr if atr is None else atr + (tr - atr) / ATR_N
        ema = a * b["close"] + (1.0 - a) * ema
        prev_c = b["close"]
    if not atr or atr <= 1e-9:
        return None
    return (buckets[-1]["close"] - ema) / atr


def decide(dist: float | None) -> str | None:
    if dist is None:
        return None
    return "would_flip" if dist <= THRESHOLD else "would_keep"


def record(mt5, config, log, shadow_log, scope_key: str, forexsai_sym: str, mt5_symbol: str,
           direction: str, price: float, tp_dist: float, sl_dist: float, now_utc: float) -> None:
    """DAYCOMBO BUY açılırken çağrılır. Hata bot akışını etkilemez."""
    try:
        if not getattr(config, "DC_S1_SHADOW_ENABLED", True):
            return
        if direction != "BUY" or scope_key.split(":")[-1] not in SCOPES:
            return
        rates = mt5.copy_rates_from_pos(mt5_symbol, mt5.TIMEFRAME_M30, 1, M30_BARS)
        if rates is None or len(rates) == 0:
            return
        buckets = build_buckets(bars_to_utc(rates), now_utc)
        dist = dist_e50_atr(buckets)
        decision = decide(dist)
        if decision is None:
            return
        flip = decision == "would_flip"
        extra = {"dist_e50_210m": round(dist, 4), "esik": THRESHOLD, "buy_sl": round(sl_dist, 2),
                 "buy_tp": round(tp_dist, 2), "kova_sayisi": len(buckets)}
        # would_flip → sanal SELL (aynı braket) çözülür; would_keep → sanal BUY (karşılaştırma tabanı)
        shadow_log.record_shadow(scope_key, forexsai_sym, mt5_symbol, "SELL" if flip else "BUY", RULE,
                                 decision, price, extra=extra, tp_dist=tp_dist, sl_dist=sl_dist)
        log.info("%s — [GÖLGE] DC_S1: 210m EMA50 uzaklığı %.2f ATR → %s", scope_key, dist,
                 "SELL açardım" if flip else "BUY kalırdı")
    except Exception as exc:
        log.debug("DC_S1 gölge kaydı atlandı: %s", exc)


def karne(path: Path) -> dict:
    """shadow_followup.jsonl'den DC_S1 kayıtlarının özeti."""
    out: dict[str, dict] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("rule") != RULE:
            continue
        d = r.get("decision", "?")
        o = out.setdefault(d, {"n": 0, "tp": 0, "sl": 0, "acik": 0})
        o["n"] += 1
        res = str(r.get("outcome") or "").upper()          # shadow_log: WIN | LOSS | None
        o["tp" if res == "WIN" else "sl" if res == "LOSS" else "acik"] += 1
    return out


if __name__ == "__main__" and "--karne" in sys.argv:
    here = Path(__file__).resolve().parent
    print(json.dumps(karne(here / "shadow_followup.jsonl"), ensure_ascii=False, indent=1))
    print("Canlıya alma: would_flip n ≥ 60 + 2. KURAL kartı (defter SLD-D3).")

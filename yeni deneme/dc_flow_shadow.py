"""dc_flow_shadow.py — DAYCOMBO / REENTRY BUY için M1 (H6) Nedensel Akış Ölçekleme + U4 (-2,50) Gölge Takibi (2026-11-30).

KURAL (Tur 4–6 & bağımsız denetim SLD-14 / SLD-17 / SLD-D3 / SLD-D5):
  1. M1 / H6 (Sınıf B−, 0 serbest eşik parametresi):
     - Son kapanmış 10 adet M30 mumunda yukarı-hacim payı (`v30_upshare`) ve
     - 00:00 UTC seans başlangıcından son kapanmış M1 mumuna kadarki hacim-ağırlıklı seans VWAP z-skoru (`vwap_z`)
     yalnızca giriş anından ÖNCE kapanmış geçmiş DAYCOMBO/REENTRY BUY işlemleri içinde yüzdelik sıraya sokulur.
     - Birleşik sıra alt üçte birdeyse `0,50x`, orta üçte birdeyse `1,00x`, üst üçte birdeyse `1,50x` çarpan üretir
       (beklenen ortalama çarpan matematiksel olarak `1,00x`).
     - NDX'te 9/9 tam yılda pozitif (2025 +5,56R, 2026 +7,09R; Canlı 71 Ex-Oct19 +6,04R) ve 4/4 ABD endeksinde
       (NDX, US500 P=0,989, US30 P=0,912, US2000 P=0,998) kör doğrulandı.
  2. U4 / H1 (`210m dist_e50 <= -2,50` karşı-olgusal SELL/BLOK gölge etiketi, Sınıf C+):
     - `dc_s1_shadow.py` (-2,624615) ile birlikte çalışır; yuvarlak `-2,50` eşiğindeki karşı-olgusal SELL ve BLOK
       sonucunu aynı M1 yolu üzerinde takip eder (hiçbir emri engellemez / çevirmez).

MODLAR (`config.DC_FLOW_SIZING_MODE`, varsayılan `"live"` — kullanıcı kararı 2026-12-01):
  - `"live"` (VARSAYILAN): `DAYCOMBO` / `REENTRY` BUY lotunu `0,50 / 1,00 / 1,50` ile ölçekler (`volume_step` uyumlu).
  - `"shadow"`: Canlı lot ve emirlere HİÇ DOKUNMAZ (`base_lot` aynen döner). Yalnız çarpanı ve M1 sonucunu
    `dc_flow_shadow.jsonl`'e kaydeder.
  - `"off"`: Tamamen devre dışı.

Karne: python "yeni deneme/dc_flow_shadow.py" --karne
Hatalar fail-open: veri/hesap hatasında her zaman taban lot korunur ve bot akışı etkilenmez.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Sequence

import broker_time
import dc_s1_shadow

HERE = Path(__file__).resolve().parent
SEED_FILE = HERE / "dc_flow_seed.json"
STATE_FILE = HERE / "dc_flow_state.json"
EVENTS_JSONL = HERE / "dc_flow_shadow.jsonl"

DEFAULT_SCOPES = ("NDX.INDX:BUY:DAYCOMBO", "NDX.INDX:BUY:REENTRY")
MIN_HIST = 50
MAX_HIST_PAIRS = 5000
M30_FETCH = 1800
M1_FETCH = 1600
MAX_HOLD_SEC = 3 * 86400          # dc_re_engine MAX_HOLD_MIN = 4320 dk (72 saat)
POLL_EVERY_S = 60
U4_D210_THR = -2.50

_last_poll = 0.0


# ═════════════════════════ saf matematik & özellik yardımcıları ═════════════════════════

def _extract_vol(r) -> float:
    """MT5 structured row veya dict içinden tick_volume / vol çek."""
    for key in ("tick_volume", "vol", "volume", "real_volume"):
        try:
            val = r[key] if isinstance(r, dict) else getattr(r, key, r[key])
            fv = float(val)
            if math.isfinite(fv) and fv >= 0:
                if fv > 0 or key == "real_volume":
                    return fv
        except Exception:
            continue
    return 0.0


def bars_to_utc_vol(rates: Sequence) -> list[dict]:
    """MT5 barları (sunucu saati) → UTC epoch'lu OHLCV sözlükleri (döneminin DST kuralıyla)."""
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
            "vol": _extract_vol(r),
        }
    return [by_t[k] for k in sorted(by_t)]


def calc_v30_upshare(m30_utc: Sequence[dict], now_utc: float) -> float | None:
    """Son 10 KAPANMIŞ M30 mumunda yukarı hacim payı (`data_cube.py:up_vol_share10` ile birebir)."""
    closed = [b for b in m30_utc if b["t"] + 1800 <= now_utc]
    if len(closed) < 10:
        return None
    win = closed[-10:]
    pos_bars = sum(1 for b in win if b["vol"] > 0)
    if pos_bars < 4:
        return None
    up_v = sum(b["vol"] for b in win if b["vol"] > 0 and b["close"] >= b["open"])
    dn_v = sum(b["vol"] for b in win if b["vol"] > 0 and b["close"] < b["open"])
    tot = up_v + dn_v
    if tot <= 0:
        return None
    return up_v / tot


def calc_session_vwap_z(m1_utc: Sequence[dict], now_utc: float) -> float | None:
    """00:00 UTC seans başlangıcından son KAPANMIŞ M1 mumuna kadar nedensel tick-VWAP z-skoru."""
    closed = [b for b in m1_utc if b["t"] + 60 <= now_utc]
    if not closed:
        return None
    last = closed[-1]
    if now_utc - last["t"] > 900:
        return None
    day_id = last["t"] // 86400
    day_bars = [b for b in closed if b["t"] // 86400 == day_id]
    if len(day_bars) < 5:
        return None
    cum_v = 0.0
    cum_pv = 0.0
    cum_p2v = 0.0
    for b in day_bars:
        v = max(float(b["vol"]), 1e-9)
        hlc3 = (b["high"] + b["low"] + b["close"]) / 3.0
        cum_v += v
        cum_pv += hlc3 * v
        cum_p2v += (hlc3 * hlc3) * v
    vwap = cum_pv / max(cum_v, 1e-9)
    var = max(cum_p2v / max(cum_v, 1e-9) - vwap * vwap, 1e-6)
    vwap_std = math.sqrt(var)
    return (last["close"] - vwap) / max(vwap_std, 1.0)


def _argsort_argsort_norm(vals: Sequence[float]) -> list[float]:
    """`np.argsort(np.argsort(vals)) / max(n - 1, 1)` ile birebir aynı sıra kesri."""
    n = len(vals)
    if n <= 1:
        return [0.0] * n
    order = sorted(range(n), key=lambda idx: (vals[idx], idx))
    ranks = [0.0] * n
    denom = float(n - 1)
    for rank, idx in enumerate(order):
        ranks[idx] = rank / denom
    return ranks


def _quantile_linear(sorted_vals: Sequence[float], q: float) -> float:
    """`np.quantile(..., q, method='linear')` ile birebir doğrusal interpolasyon."""
    n = len(sorted_vals)
    if n == 1:
        return float(sorted_vals[0])
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def tertile_decision(pairs: Sequence[Sequence[float]], v30: float | None, vwz: float | None,
                     min_hist: int = MIN_HIST) -> dict:
    """Geçmiş kapanmış `(v30, vwz)` çiftlerine göre nedensel `(mult, tier, f_cur, q33, q67)`."""
    if (v30 is None or vwz is None or not (math.isfinite(v30) and math.isfinite(vwz))
            or len(pairs) < min_hist):
        return {"mult": 1.0, "tier": "mid_fallback", "f_cur": None, "q33": None, "q67": None,
                "n_hist": len(pairs)}
    hv = [float(p[0]) for p in pairs]
    hz = [float(p[1]) for p in pairs]
    n = len(hv)
    r_v = sum(1 for x in hv if x <= v30) / n
    r_z = sum(1 for x in hz if x <= vwz) / n
    f_cur = 0.5 * (r_v + r_z)

    rv_all = _argsort_argsort_norm(hv)
    rz_all = _argsort_argsort_norm(hz)
    comp_sorted = sorted(0.5 * (a + b) for a, b in zip(rv_all, rz_all))
    q33 = _quantile_linear(comp_sorted, 1.0 / 3.0)
    q67 = _quantile_linear(comp_sorted, 2.0 / 3.0)

    if f_cur <= q33:
        mult, tier = 0.50, "low_0.5x"
    elif f_cur >= q67:
        mult, tier = 1.50, "high_1.5x"
    else:
        mult, tier = 1.00, "mid_1.0x"
    return {
        "mult": mult,
        "tier": tier,
        "f_cur": round(f_cur, 4),
        "q33": round(q33, 4),
        "q67": round(q67, 4),
        "n_hist": n,
    }


def scale_lot_by_mult(base_lot: float, mult: float, step: float = 0.01,
                      vmin: float = 0.01, vmax: float = 100.0) -> float:
    """Lotu `mult` ile çarpar, broker `volume_step`'e yuvarlar ve `[vmin, vmax]` aralığında tutar."""
    if base_lot <= 0 or abs(mult - 1.0) < 1e-9:
        return base_lot
    raw = base_lot * mult
    if step and step > 0:
        raw = round(raw / step) * step
    clamped = max(vmin, min(vmax, raw))
    return round(clamped, 2)


def walk_bracket(bars: Sequence[dict], entry: float, tp_dist: float, sl_dist: float,
                 direction: str = "BUY") -> tuple[float | None, str | None, int | None]:
    """Aynı M1 barında önce SL kontrol edilir (tutucu kural)."""
    if sl_dist <= 0 or tp_dist <= 0:
        return None, None, None
    rr = tp_dist / sl_dist
    if direction == "BUY":
        sl_px, tp_px = entry - sl_dist, entry + tp_dist
        for b in bars:
            if b["low"] <= sl_px:
                return -1.0, "sl", b["t"]
            if b["high"] >= tp_px:
                return rr, "tp", b["t"]
    else:
        sl_px, tp_px = entry + sl_dist, entry - tp_dist
        for b in bars:
            if b["high"] >= sl_px:
                return -1.0, "sl", b["t"]
            if b["low"] <= tp_px:
                return rr, "tp", b["t"]
    return None, None, None


def resolve_episode(ep: dict, m1_utc: Sequence[dict], now_utc: float) -> dict:
    """Açık M1 / U4 gölge kaydını kapanmış M1 barlarıyla çözer."""
    out = dict(ep)
    t0 = int(ep["entry_t"])
    rest = [b for b in m1_utc if b["t"] >= t0 - (t0 % 60) and b["t"] + 60 <= now_utc]
    r_buy, how_buy, exit_t = walk_bracket(rest, float(ep["price"]), float(ep["tp_dist"]),
                                          float(ep["sl_dist"]), "BUY")
    expired = (now_utc - t0) >= MAX_HOLD_SEC
    if r_buy is None and expired and rest:
        r_buy = (rest[-1]["close"] - float(ep["price"])) / float(ep["sl_dist"])
        how_buy = "time"
        exit_t = rest[-1]["t"] + 60

    if r_buy is None:
        if now_utc - t0 >= MAX_HOLD_SEC + 86400:
            out["status"] = "expired"
        else:
            out["status"] = "open"
        return out

    mult = float(ep.get("mult", 1.0))
    out["R_esit"] = round(r_buy, 4)
    out["R_wf"] = round(r_buy * mult, 4)
    out["how"] = how_buy
    out["exit_t"] = int(exit_t or now_utc)
    if ep.get("u4_would_sell"):
        r_sell, how_sell, _ = walk_bracket(rest, float(ep["price"]), float(ep["tp_dist"]),
                                           float(ep["sl_dist"]), "SELL")
        if r_sell is None and rest:
            r_sell = (float(ep["price"]) - rest[-1]["close"]) / float(ep["sl_dist"])
            how_sell = "time"
        if r_sell is not None:
            out["R_u4_sell"] = round(r_sell, 4)
            out["how_u4_sell"] = how_sell
    out["status"] = "done"
    return out


# ═════════════════════════ durum yönetimi ═════════════════════════

def _load_seed_pairs() -> list[list[float]]:
    try:
        data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
        pairs = data.get("pairs", [])
        return [[float(p[0]), float(p[1])] for p in pairs if len(p) == 2]
    except (OSError, ValueError, TypeError):
        return []


def _load_state() -> dict:
    try:
        st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if not st.get("pairs"):
        st["pairs"] = _load_seed_pairs()
    st.setdefault("open", [])
    return st


def _save_state(st: dict) -> None:
    if len(st.get("pairs", [])) > MAX_HIST_PAIRS:
        st["pairs"] = st["pairs"][-MAX_HIST_PAIRS:]
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_FILE)


def _append(rec: dict) -> None:
    with EVENTS_JSONL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ═════════════════════════ bot kancaları (fail-open) ═════════════════════════

def mode(cfg) -> str:
    return str(getattr(cfg, "DC_FLOW_SIZING_MODE", "live") or "live").strip().lower()


def applies(scope_key: str, direction: str, cfg) -> bool:
    m = mode(cfg)
    if m == "off" or str(direction).upper() != "BUY":
        return False
    scopes = tuple(getattr(cfg, "DC_FLOW_SIZING_SCOPES", DEFAULT_SCOPES))
    return scope_key in scopes


def evaluate_and_scale(mt5, cfg, log, scope_key: str, forexsai_sym: str, mt5_symbol: str,
                       direction: str, price: float, tp_dist: float, sl_dist: float,
                       base_lot: float, now_utc: float | None = None) -> tuple[float, str]:
    """`open_trade` içinde `vol_bracket` sonrasında çağrılır.
    Varsayılan `live` modda `0,50 / 1,00 / 1,50` çarpanı uygulanır; `shadow` modda `base_lot` değişmez."""
    if not applies(scope_key, direction, cfg):
        return base_lot, ""
    try:
        now = time.time() if now_utc is None else float(now_utc)
        cur_mode = mode(cfg)
        r30 = mt5.copy_rates_from_pos(mt5_symbol, mt5.TIMEFRAME_M30, 1, M30_FETCH)
        r1 = mt5.copy_rates_from_pos(mt5_symbol, mt5.TIMEFRAME_M1, 1, M1_FETCH)
        m30_utc = bars_to_utc_vol(r30) if r30 is not None and len(r30) else []
        m1_utc = bars_to_utc_vol(r1) if r1 is not None and len(r1) else []

        v30 = calc_v30_upshare(m30_utc, now)
        vwz = calc_session_vwap_z(m1_utc, now)
        d210 = dc_s1_shadow.dist_e50_atr(dc_s1_shadow.build_buckets(m30_utc, now)) if m30_utc else None
        is_dc = scope_key.endswith(":DAYCOMBO")
        u4_sell = bool(is_dc and d210 is not None and d210 <= U4_D210_THR)

        st = _load_state()
        dec = tertile_decision(st["pairs"], v30, vwz)
        mult = float(dec["mult"])

        eff_lot = base_lot
        note = ""
        if cur_mode == "live":
            info = mt5.symbol_info(mt5_symbol)
            step = float(getattr(info, "volume_step", 0.01) or 0.01)
            vmin = float(getattr(info, "volume_min", 0.01) or 0.01)
            vmax = float(getattr(info, "volume_max", 100.0) or 100.0)
            eff_lot = scale_lot_by_mult(base_lot, mult, step, vmin, vmax)
            note = (f"dc_flow(CANLI): v30={v30 if v30 is not None else float('nan'):.2f} "
                    f"vwz={vwz if vwz is not None else float('nan'):.2f} → {mult:.2f}x "
                    f"lot {base_lot}→{eff_lot}")
        else:
            if log is not None:
                log.info("%s — [GÖLGE] DC-AKIŞ(M1): v30=%s vwz=%s f=%s → %.2fx (lot=%s değişmedi)%s",
                         scope_key,
                         "None" if v30 is None else f"{v30:.3f}",
                         "None" if vwz is None else f"{vwz:.2f}",
                         dec["f_cur"], mult, base_lot,
                         f" | U4(210m={d210:.2f}≤-2.50: SELL açardım)" if u4_sell and d210 is not None else "")

        ev = {
            "id": f"{scope_key}|{int(now)}",
            "scope_key": scope_key,
            "market": forexsai_sym,
            "symbol": mt5_symbol,
            "mode": cur_mode,
            "entry_t": int(now),
            "price": round(float(price), 3),
            "tp_dist": round(float(tp_dist), 2),
            "sl_dist": round(float(sl_dist), 2),
            "base_lot": base_lot,
            "eff_lot": eff_lot,
            "v30": None if v30 is None else round(v30, 4),
            "vwz": None if vwz is None else round(vwz, 4),
            "d210": None if d210 is None else round(d210, 4),
            "u4_would_sell": u4_sell,
            **dec,
            "status": "open",
        }
        st["open"].append(ev)
        _save_state(st)
        _append({"kind": "event", **ev})
        return eff_lot, note
    except Exception as exc:
        if log is not None:
            log.debug("dc_flow_shadow fail-open (taban lot korundu): %s", exc)
        return base_lot, ""


def poll(mt5, log, resolve_symbol, now: float | None = None, force: bool = False) -> None:
    """Açık M1 / U4 gölge işlemlerini M1 barlarıyla sonuçlandırır ve kapanan (v30, vwz) çiftini geçmişe ekler."""
    global _last_poll
    now = time.time() if now is None else float(now)
    if not force and now - _last_poll < POLL_EVERY_S:
        return
    _last_poll = now
    st = _load_state()
    if not st["open"]:
        return
    changed = False
    still = []
    bars_cache: dict[str, list[dict]] = {}
    for ep in st["open"]:
        try:
            sym = ep.get("symbol") or resolve_symbol(ep.get("market", "NDX.INDX"))
            if not sym:
                still.append(ep)
                continue
            if sym not in bars_cache:
                n1 = min(max(int((now - ep["entry_t"]) / 60) + 30, 120), 6000)
                r1 = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M1, 1, n1)
                bars_cache[sym] = bars_to_utc_vol(r1) if r1 is not None and len(r1) else []
            m1_utc = bars_cache[sym]
            if not m1_utc:
                still.append(ep)
                continue
            res = resolve_episode(ep, m1_utc, now)
        except Exception as exc:
            if log is not None:
                log.debug("dc_flow çözüm hatası: %s", exc)
            still.append(ep)
            continue

        if res["status"] == "open":
            still.append(res)
        else:
            if res["status"] == "done" and res.get("v30") is not None and res.get("vwz") is not None:
                st["pairs"].append([float(res["v30"]), float(res["vwz"])])
            _append({"kind": "result", **res})
            if log is not None and res["status"] == "done":
                log.info("DC-AKIŞ(M1) sonuç %s: R_esit=%.2f R_wf=%.2f (%.2fx, %s)",
                         res["id"], res["R_esit"], res["R_wf"], res["mult"], res["how"])
            changed = True
    if changed or len(still) != len(st["open"]):
        st["open"] = still
        _save_state(st)


def summarize(records: Sequence[dict]) -> dict:
    """`dc_flow_shadow.jsonl` satırlarından M1 (H6) ve U4 (-2,50) karnesi."""
    done = [r for r in records if r.get("kind") == "result" and r.get("status") == "done"]
    r_eq = [float(r["R_esit"]) for r in done if r.get("R_esit") is not None]
    r_wf = [float(r["R_wf"]) for r in done if r.get("R_wf") is not None]
    tiers: dict[str, dict] = {}
    for tier_name in ("low_0.5x", "mid_1.0x", "high_1.5x", "mid_fallback"):
        sub = [r for r in done if r.get("tier") == tier_name and r.get("R_esit") is not None]
        if sub:
            tiers[tier_name] = {
                "n": len(sub),
                "ort_R_esit": round(sum(float(x["R_esit"]) for x in sub) / len(sub), 3),
                "toplam_R_esit": round(sum(float(x["R_esit"]) for x in sub), 2),
                "toplam_R_wf": round(sum(float(x["R_wf"]) for x in sub), 2),
            }
    u4 = [r for r in done if r.get("u4_would_sell")]
    return {
        "olay": sum(1 for r in records if r.get("kind") == "event"),
        "cozulen": len(done),
        "toplam_R_esit": round(sum(r_eq), 2),
        "toplam_R_wf": round(sum(r_wf), 2),
        "fark_wf_eksi_esit_R": round(sum(r_wf) - sum(r_eq), 2),
        "katmanlar": tiers,
        "u4_210m_le_neg25": {
            "n": len(u4),
            "gercek_buy_toplam_R": round(sum(float(x["R_esit"]) for x in u4), 2) if u4 else 0.0,
            "sanal_sell_toplam_R": round(sum(float(x.get("R_u4_sell", 0.0)) for x in u4), 2) if u4 else 0.0,
        },
    }


def _karne() -> None:
    try:
        lines = EVENTS_JSONL.read_text(encoding="utf-8").splitlines()
    except OSError:
        print("henüz dc_flow_shadow kaydı yok")
        return
    recs = [json.loads(x) for x in lines if x.strip()]
    print(json.dumps(summarize(recs), ensure_ascii=False, indent=1))
    print("Beklenti (SLD-14/SLD-17): high_1.5x katmanında ort_R_esit > low_0.5x katmanı ve "
          "fark_wf_eksi_esit_R > 0. U4 canlıya alma: ≥ 60 epizod + 2. KURAL kartı.")


if __name__ == "__main__" and "--karne" in sys.argv:
    _karne()

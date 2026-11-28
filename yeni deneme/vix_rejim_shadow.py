"""vix_rejim_shadow.py — VIX rejim tutuşu (V2 oynaklık hedefli + V1 + V2F çağ frenli) GÖLGE kaydı, NAS100.

⚠️ BU MODÜL HİÇBİR EMİR GÖNDERMEZ. Yalnız günlük sanal pozisyonu ve P&L'i `vix_rejim_shadow.jsonl`'e yazar.
Hatalar bot akışını etkilemez (çağıran try/except içinde kullanır).

KANIT: research/triple_rsi_20261128/RAPOR.md EK-5, ön kayıt PROTOCOL.md EK-5/EK-6, defter §2.145 TR3-14/15.
VIX ≥ 18,4 iken uzun: 2010–26 maruz gün başı al-tutun 2–3 katı, broker 2018-26 4/4 artı; 1990–2009 al-tuttan farksız
(maxDD −%70…−%85) → ÇAĞ BAHSİ (hüküm X). Kullanıcı 2026-11-28: "Gölgede kur". Canlıya geçiş ancak 2. KURAL kartı + kullanıcı.

KURAL (dondurulmuş; araştırma kodu research/triple_rsi_20261128/src/s14_fren.py ile birebir):
  Her işlem günü S = 15:30 ET barından önceki M30 kapanışı, E = 15:30 barının açılışı (C3b gölgesiyle aynı seri).
  RV20_t = S serisinin son 20 günlük getirisinin std'si × √252.
  V1_t = 1 if VIX_{t−1} ≥ 18,4 else 0                     (VIX_{t−1} = önceki günün son görülen VIX'i)
  V2_t = V1_t × min(1,5; 0,15 / RV20_t)
  V2F_t = V2_t if (V2'nin t−1'e kadar son 504 işlem günü P&L toplamı ≥ 0) else 0   (çağ freni; V2'nin frensiz P&L'iyle)
  P&L (E_t → E_{t+1}, gün t'ye yazılır) = boyut × (E_{t+1}/E_t − 1) − |Δboyut| × spread/2 − boyut × 2 bp.
  Başlangıç geçmişi `vix_rejim_seed.json` (araştırma, broker NAS100 + Yahoo VIX; son 504 gün).

Karne:   python vix_rejim_shadow.py --karne
Kapatma: config.VIX_REJIM_SHADOW_ENABLED = False
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import date
from pathlib import Path

import caprev_shadow as cs   # saat dilimi yardımcıları + VIX geçmişi; emir göndermez
import c3b_shadow as c3      # 15:30 günlük seri (daily_series); emir göndermez

HERE = Path(__file__).resolve().parent
EVENTS_JSONL = HERE / "vix_rejim_shadow.jsonl"
STATE_FILE = HERE / "vix_rejim_state.json"
SEED_FILE = HERE / "vix_rejim_seed.json"

MARKET = "NDX.INDX"
TZ = "US"
ENTRY_MIN = 930                 # 15:30 ET
VIX_TH = 18.4
VOL_TARGET = 0.15
SIZE_CAP = 1.5
RV_WIN = 20
BRAKE_WIN = 504                 # ≈ 2 işlem yılı
SPREAD_MODEL = 1.3              # NAS100 puan (C3b kartıyla aynı)
FIN_BP = 2.0
FETCH_M30 = 6000
POLL_EVERY_S = 60
VIX_KEEP_DAYS = 40
ARMS = ("V1", "V2", "V2F")

_last_poll = 0.0


# ═════════════════════════ saf yardımcılar (test edilebilir) ═════════════════════════

def rv20(s_values: list[float]) -> float | None:
    """Son RV_WIN günlük getirinin örneklem std'si × √252 (pandas rolling std ile aynı, ddof=1)."""
    if len(s_values) < RV_WIN + 1:
        return None
    r = [s_values[k] / s_values[k - 1] - 1.0 for k in range(len(s_values) - RV_WIN, len(s_values))]
    m = sum(r) / len(r)
    var = sum((x - m) ** 2 for x in r) / (len(r) - 1)
    return math.sqrt(var) * math.sqrt(252) if var > 0 else None


def sizes(vix_prev: float | None, rv: float | None, brake_on: bool) -> dict:
    """Günün üç kol boyutu. VIX ya da RV yoksa 0 (pozisyon açmaz)."""
    v1 = 1.0 if (vix_prev is not None and vix_prev >= VIX_TH) else 0.0
    v2 = v1 * min(SIZE_CAP, VOL_TARGET / rv) if (v1 and rv) else 0.0
    return {"V1": v1, "V2": round(v2, 4), "V2F": round(v2, 4) if brake_on else 0.0}


def day_pnl_bp(size: float, prev_size: float, e0: float, e1: float, spread: float = SPREAD_MODEL) -> float:
    """Boyut t'de alınır, E_t → E_{t+1} getirisi; geçiş maliyeti |Δ|·spread/2, finansman boyut × 2 bp."""
    ret = e1 / e0 - 1.0
    return (size * ret - abs(size - prev_size) * (spread / e0) / 2.0) * 1e4 - size * FIN_BP


def brake_open(v2_hist: dict) -> bool:
    """Son BRAKE_WIN gün V2 P&L toplamı ≥ 0 → fren açık (işlem serbest). Geçmiş yetersizse açık."""
    vals = [v2_hist[k] for k in sorted(v2_hist)][-BRAKE_WIN:]
    return len(vals) < BRAKE_WIN or sum(vals) >= 0


def summarize(records: list[dict]) -> dict:
    res = [r for r in records if r.get("kind") == "pnl"]
    out = {"gun": len(res)}
    for a in ARMS:
        p = [r["bp"][a] for r in res if r.get("bp", {}).get(a) is not None]
        maruz = [r for r in res if r.get("size", {}).get(a, 0) > 0]
        if p:
            out[a] = {"toplam_bp": round(sum(p), 1), "maruz_gun": len(maruz),
                      "gun_bp_maruz": round(sum(r["bp"][a] for r in maruz) / len(maruz), 2) if maruz else None}
    bh = [r["altut_bp"] for r in res if r.get("altut_bp") is not None]
    if bh:
        out["al_tut"] = {"toplam_bp": round(sum(bh), 1), "gun_bp": round(sum(bh) / len(bh), 2)}
    out["fren_kapali_gun"] = sum(1 for r in records if r.get("kind") == "day" and not r.get("fren_acik", True))
    return out


# ═════════════════════════ durum ═════════════════════════

def _load_state() -> dict:
    try:
        st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    st.setdefault("last_d", None)
    st.setdefault("prev", None)           # {"d", "E", "size": {...}}
    if not st.get("vix_hist"):     # ilk açılış: CAPREV gölgesinin VIX geçmişini salt okunur devral (dünkü VIX hemen bilinsin)
        try:
            st["vix_hist"] = dict(json.loads((HERE / "caprev_state.json").read_text(encoding="utf-8")).get("vix_hist", {}))
        except (OSError, ValueError):
            st["vix_hist"] = {}
    if not st.get("v2_hist"):
        try:
            st["v2_hist"] = dict(json.loads(SEED_FILE.read_text(encoding="utf-8")).get("pnl", {}))
        except (OSError, ValueError):
            st["v2_hist"] = {}
    return st


def _save_state(st: dict) -> None:
    keys = sorted(st["v2_hist"])
    st["v2_hist"] = {k: st["v2_hist"][k] for k in keys[-BRAKE_WIN:]}
    vk = sorted(st["vix_hist"])
    st["vix_hist"] = {k: st["vix_hist"][k] for k in vk[-VIX_KEEP_DAYS:]}
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_FILE)


def _append(rec: dict) -> None:
    with EVENTS_JSONL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ═════════════════════════ gün işleme ═════════════════════════

def process_day(st: dict, series: list[dict], i: int, vix_prev: float | None, log) -> None:
    """Gün i (15:30): önce dünkü boyutun P&L'i (E_{i−1}→E_i), sonra bugünün boyutu."""
    day = series[i]
    prev = st["prev"]
    if prev is not None and i > 0 and prev["d"] == str(series[i - 1]["d"]):
        pp = st.get("prev_prev_size") or {a: 0.0 for a in ARMS}
        bp = {a: round(day_pnl_bp(prev["size"][a], pp.get(a, 0.0), prev["E"], day["E"]), 3) for a in ARMS}
        altut = round(((day["E"] / prev["E"]) - 1.0) * 1e4 - FIN_BP, 3)
        _append({"kind": "pnl", "d": prev["d"], "d_cikis": str(day["d"]), "size": prev["size"], "bp": bp, "altut_bp": altut})
        st["v2_hist"][prev["d"]] = bp["V2"]
        if prev["size"]["V1"] > 0:
            log.info("VIXREJIM-GÖLGE %s→%s V2 %.1f bp (boyut %.2f), fren %s (EMİR YOK)", prev["d"], day["d"], bp["V2"],
                     prev["size"]["V2"], "açık" if prev.get("fren_acik", True) else "KAPALI")
        st["prev_prev_size"] = prev["size"]
    elif prev is not None:
        st["prev_prev_size"] = None        # boşluk: zincir koptu, geçiş maliyeti sıfırdan
    rv = rv20([s["S"] for s in series[: i + 1]])
    fren = brake_open(st["v2_hist"])
    sz = sizes(vix_prev, rv, fren)
    rec = {"kind": "day", "d": str(day["d"]), "S": day["S"], "E": day["E"], "vix_prev": vix_prev,
           "rv20": None if rv is None else round(rv, 4), "fren_acik": fren, "size": sz}
    _append(rec)
    st["prev"] = {"d": str(day["d"]), "E": day["E"], "size": sz, "fren_acik": fren}


def poll(mt5, log, resolve_symbol, get_vix, offset_fn, now: float | None = None, force: bool = False) -> None:
    """Bot ana döngüsünden her tarama çağrılır. EMİR YOK. Hata → çağıran yakalar."""
    global _last_poll
    now = time.time() if now is None else now
    if not force and now - _last_poll < POLL_EVERY_S:
        return
    _last_poll = now
    st = _load_state()
    today, mloc, wd = cs.to_local(now, TZ)
    vix = get_vix()
    changed = False
    if vix is not None:
        st["vix_hist"][str(today)] = float(vix)
        changed = True
    done_today = st["last_d"] is not None and st["last_d"] >= str(today)
    if wd < 5 and mloc >= ENTRY_MIN and not done_today:
        sym = resolve_symbol(MARKET)
        rates = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M30, 0, FETCH_M30) if sym else None
        if rates is not None and len(rates) > 0:
            series = c3.daily_series(cs._m15_utc(rates, offset_fn(sym)))
            if series and st["last_d"] is None:
                prior = [s for s in series if s["d"] < today]
                st["last_d"] = str(prior[-1]["d"]) if prior else None    # ilk açılışta geçmiş yeniden oynanmaz
            for i, day in enumerate(series):
                if st["last_d"] is not None and str(day["d"]) <= st["last_d"]:
                    continue
                vf = cs.vix_features(st["vix_hist"], day["d"], None)
                process_day(st, series, i, vf["vix_prev"], log)
                st["last_d"] = str(day["d"])
                changed = True
    if changed:
        _save_state(st)


def _karne() -> None:
    try:
        lines = EVENTS_JSONL.read_text(encoding="utf-8").splitlines()
    except OSError:
        print("henüz kayıt yok")
        return
    print(json.dumps(summarize([json.loads(x) for x in lines if x.strip()]), ensure_ascii=False, indent=1))
    print("Araştırma beklentisi (2010-26 çağı sürerse): V2 maruz gün başı ≈ +11 bp vs al-tut ≈ +5 bp. "
          "≥ 250 işlem günü olmadan hüküm verme; çağ kırılırsa (1990–2009 gibi) al-tuttan farksız.")


if __name__ == "__main__":
    if "--karne" in sys.argv:
        _karne()

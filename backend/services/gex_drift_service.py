"""GEX duvarları + net drift — canlı GÖLGE toplayıcı ve çözümleyici (GX-02).

Kaynak strateji: bpt.nq "you're reading GEX with half the data" (research/gex_drift_20261128/PROTOCOL.md §3).
  * GEX = nerede: strike başına dealer gamma → call wall (tavan), put wall (taban), gamma flip.
  * Net drift = eğer: seans boyunca işaretli opsiyon primi; call çizgisi / put çizgisi.
  * Duvarda: karşı taraf primi tırmanıyorsa A_HOLD, aynı taraf patlıyorsa BREAK, düzse WAIT.

Bu modül YALNIZ ölçer: emir açmaz, prediction_logs'a ve sinyal kapılarına dokunmaz.
Geçmiş vekil sınaması (GX-01) X çıktı; hüküm ≥150 canlı olay + 6 ölçüt kartından sonra verilir.

Veri: Yahoo QQQ zinciri (~15 dk gecikmeli; kotasyon kuralıyla işaretleme — gerçek agresör verisinden zayıf).
Tablolar: gex_drift_snapshots, gex_drift_events (supabase/migrations/20261128_gex_drift.sql).
Bayrak: GEX_DRIFT_ENABLED (varsayılan 1). Yazar etiketi: GEX_DRIFT_WRITER (Railway'de "railway").
"""
from __future__ import annotations

import asyncio
import logging
import math
import os
from dataclasses import dataclass, field
from datetime import datetime, time as dtime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

NY = ZoneInfo("America/New_York")
SYMBOL = "QQQ"
SNAP_TABLE = "gex_drift_snapshots"
EVENT_TABLE = "gex_drift_events"
LOOP_SECONDS = int(os.getenv("GEX_DRIFT_INTERVAL_SECONDS", "300"))
MAX_DTE_DAYS = 35
MAX_EXPIRIES = 15
GEX_STRIKE_BAND = 0.15        # GEX için spot ±%15
WALL_BAND = 0.08              # duvar araması spot ±%8
FLIP_BAND, FLIP_STEP = 0.08, 0.0025
PROFILE_BAND = 0.06           # tabloya yazılan strike profili ±%6
IV_MIN, IV_MAX = 0.03, 3.0
MIN_T_HOURS = 1.0             # 0DTE gamma patlamasına taban
SLOPE_WINDOW_MIN = 30
FLAT_FRAC = 0.02              # |eğim| < seans mutlak priminin %2'si → düz
SESSION_OPEN, SESSION_CLOSE = dtime(9, 30), dtime(16, 0)
EVENT_START, EVENT_END = dtime(9, 45), dtime(15, 30)
RACE_M = 0.0025               # ±%0,25 yarış (GX-01 ile aynı)
RACE_HORIZON_MIN = 120
QQQ_SPREAD = 0.01
RESOLVE_AFTER = dtime(16, 20)


def _writer() -> str:
    explicit = os.getenv("GEX_DRIFT_WRITER")
    if explicit:
        return explicit[:32]
    return "railway" if os.getenv("RAILWAY_ENVIRONMENT") else "local"


# ─── Saf hesap çekirdeği ──────────────────────────────────────────────────────

def bs_gamma(spot: np.ndarray | float, strike: np.ndarray, t_years: np.ndarray, iv: np.ndarray) -> np.ndarray:
    """Black-Scholes gamma (faiz/temettü sıfır varsayımı — GEX profili için standart)."""
    s = np.asarray(spot, dtype=float)
    sq = iv * np.sqrt(t_years)
    d1 = (np.log(s / strike) + 0.5 * iv * iv * t_years) / sq
    return np.exp(-0.5 * d1 * d1) / (math.sqrt(2 * math.pi) * s * sq)


def gex_by_contract(df: pd.DataFrame, spot: float) -> np.ndarray:
    """$ GEX / %1 hareket: Γ × OI × 100 × S² × 0,01; call +, put − (dealer uzun call, kısa put varsayımı)."""
    g = bs_gamma(spot, df.strike.values, df.t_years.values, df.iv.values)
    sign = np.where(df.typ.values == "C", 1.0, -1.0)
    return sign * g * df.oi.values * 100.0 * spot * spot * 0.01


def gamma_flip(df: pd.DataFrame, spot: float) -> Optional[float]:
    """Toplam GEX'in spot ±%8 ızgarasında sıfırı kestiği, spota en yakın fiyat (yoksa None)."""
    grid = spot * (1 + np.arange(-FLIP_BAND, FLIP_BAND + 1e-9, FLIP_STEP))
    tot = np.array([gex_by_contract(df, s).sum() for s in grid])
    sgn = np.sign(tot)
    idx = np.flatnonzero(sgn[:-1] * sgn[1:] < 0)
    if idx.size == 0:
        return None
    roots = [grid[i] - tot[i] * (grid[i + 1] - grid[i]) / (tot[i + 1] - tot[i]) for i in idx]
    return float(min(roots, key=lambda r: abs(r - spot)))


def compute_profile(df: pd.DataFrame, spot: float) -> Dict[str, Any]:
    """Strike profili + call/put wall + flip + toplam GEX."""
    d = df[(df.strike > spot * (1 - GEX_STRIKE_BAND)) & (df.strike < spot * (1 + GEX_STRIKE_BAND))].copy()
    d = d[(d.oi > 0) & d.iv.between(IV_MIN, IV_MAX)]
    if d.empty:
        return {"ok": False}
    d["gex"] = gex_by_contract(d, spot)
    by = d.pivot_table(index="strike", columns="typ", values="gex", aggfunc="sum", fill_value=0.0)
    for col in ("C", "P"):
        if col not in by:
            by[col] = 0.0
    above = by[(by.index > spot) & (by.index <= spot * (1 + WALL_BAND))]
    below = by[(by.index < spot) & (by.index >= spot * (1 - WALL_BAND))]
    oi = d.pivot_table(index="strike", columns="typ", values="oi", aggfunc="sum", fill_value=0)
    band = by[(by.index >= spot * (1 - PROFILE_BAND)) & (by.index <= spot * (1 + PROFILE_BAND))]
    profile = [{"k": float(k), "cg": round(float(r.C) / 1e6, 3), "pg": round(float(r.P) / 1e6, 3),
                "co": int(oi.at[k, "C"]) if "C" in oi and k in oi.index else 0,
                "po": int(oi.at[k, "P"]) if "P" in oi and k in oi.index else 0} for k, r in band.iterrows()]
    return {
        "ok": True,
        "call_wall": float(above.C.idxmax()) if not above.empty and above.C.max() > 0 else None,
        "put_wall": float(below.P.idxmin()) if not below.empty and below.P.min() < 0 else None,
        "gamma_flip": gamma_flip(d, spot),
        "total_gex": float(d.gex.sum()),
        "profile": profile,
        "n_contracts": int(len(d)),
    }


def signed_flow(df: pd.DataFrame, prev_vol: Dict[str, float]) -> Tuple[float, float, float, Dict[str, float]]:
    """Önceki görüntüden bu yana işaretli prim: (call, put, mutlak toplam, yeni hacim haritası).

    Δhacim × son fiyat × 100; son fiyat ≥ orta → alıcı başlatmalı (+), altı → (−); kotasyon yoksa sayılmaz.
    İlk kez görülen kontrat taban olur (akış sayılmaz).
    """
    call = put = gross = 0.0
    new_vol: Dict[str, float] = {}
    for sym, typ, vol, last, bid, ask in zip(df.contract.values, df.typ.values, df.volume.values,
                                             df["last"].values, df["bid"].values, df["ask"].values):
        v = float(vol) if vol == vol else 0.0
        new_vol[sym] = v
        if sym not in prev_vol:
            continue
        dv = v - prev_vol[sym]
        if dv <= 0 or not (last > 0) or not (bid > 0 and ask > 0):
            continue
        prem = dv * float(last) * 100.0
        signed = prem if last >= (bid + ask) / 2 else -prem
        gross += prem
        if typ == "C":
            call += signed
        else:
            put += signed
    return call, put, gross, new_vol


def drift_state(call_slope: float, put_slope: float, flat: float, wall: str) -> str:
    """Duvardaki karar etiketi (PROTOCOL §3). wall: 'put' (taban) | 'call' (tavan)."""
    mine, other = (put_slope, call_slope) if wall == "put" else (call_slope, put_slope)
    if other > mine and other > flat:
        return "A_HOLD"
    if mine > other and mine > flat:
        return "BREAK"
    return "WAIT"


# ─── Gün içi durum ───────────────────────────────────────────────────────────

@dataclass
class _DayState:
    ny_date: str = ""
    prev_vol: Dict[str, float] = field(default_factory=dict)
    call_cum: float = 0.0
    put_cum: float = 0.0
    gross_cum: float = 0.0
    hist: List[Tuple[datetime, float, float]] = field(default_factory=list)
    gap: bool = False


_state = _DayState()
_last: Dict[str, Any] = {}
_status: Dict[str, Any] = {"writer": _writer(), "last_run": None, "last_error": None, "snapshots_today": 0}


def _slopes(now: datetime) -> Tuple[float, float]:
    cutoff = now - timedelta(minutes=SLOPE_WINDOW_MIN)
    base = next((h for h in _state.hist if h[0] >= cutoff), None)
    if base is None:
        return 0.0, 0.0
    return _state.call_cum - base[1], _state.put_cum - base[2]


# ─── Yahoo zinciri ────────────────────────────────────────────────────────────

def _expiry_t_years(exp: str, now: datetime) -> float:
    close = datetime.combine(datetime.strptime(exp, "%Y-%m-%d").date(), SESSION_CLOSE, NY)
    hours = max((close - now).total_seconds() / 3600.0, MIN_T_HOURS)
    return hours / (365.0 * 24.0)


def fetch_chain(now: Optional[datetime] = None) -> Tuple[pd.DataFrame, float]:
    """Senkron: ≤35 gün vadeli (en çok 15) QQQ zinciri + spot. Kolonlar: contract,typ,strike,oi,volume,iv,last,bid,ask,t_years."""
    import yfinance as yf

    now = now or datetime.now(NY)
    tk = yf.Ticker(SYMBOL)
    spot = float(tk.fast_info["last_price"])
    limit = (now + timedelta(days=MAX_DTE_DAYS)).date()
    exps = [e for e in tk.options if datetime.strptime(e, "%Y-%m-%d").date() <= limit][:MAX_EXPIRIES]
    parts = []
    for exp in exps:
        ch = tk.option_chain(exp)
        t_years = _expiry_t_years(exp, now)
        for raw, typ in ((ch.calls, "C"), (ch.puts, "P")):
            if raw is None or raw.empty:
                continue
            parts.append(pd.DataFrame({
                "contract": raw.contractSymbol.values, "typ": typ, "strike": raw.strike.astype(float).values,
                "oi": raw.openInterest.fillna(0).astype(float).values, "volume": raw.volume.fillna(0).astype(float).values,
                "iv": raw.impliedVolatility.astype(float).values, "last": raw.lastPrice.astype(float).values,
                "bid": raw.bid.fillna(0).astype(float).values, "ask": raw.ask.fillna(0).astype(float).values,
                "t_years": t_years, "exp": exp,
            }))
    if not parts:
        raise RuntimeError("Yahoo zinciri boş")
    return pd.concat(parts, ignore_index=True), spot


def _is_session(now: datetime) -> bool:
    if now.weekday() >= 5:
        return False
    try:
        from services.session_context_service import is_us_holiday
        if is_us_holiday(now.date().isoformat()):
            return False
    except Exception:
        pass
    return SESSION_OPEN <= now.time() <= dtime(16, 5)


def build_snapshot(chain: pd.DataFrame, spot: float, now: datetime) -> Dict[str, Any]:
    """Zincir → tablo satırı; gün içi drift durumunu günceller."""
    global _state
    day = now.date().isoformat()
    if _state.ny_date != day:
        _state = _DayState(ny_date=day, gap=now.time() > dtime(9, 45))
    prof = compute_profile(chain, spot)
    call, put, gross, _state.prev_vol = signed_flow(chain, _state.prev_vol)
    _state.call_cum += call
    _state.put_cum += put
    _state.gross_cum += gross
    _state.hist.append((now, _state.call_cum, _state.put_cum))
    cs, ps = _slopes(now)
    flat = FLAT_FRAC * _state.gross_cum
    flip = prof.get("gamma_flip")
    return {
        "symbol": SYMBOL, "writer": _writer(), "ny_date": day,
        "snap_ts": now.astimezone(timezone.utc).isoformat(),
        "snap_bucket": now.astimezone(timezone.utc).replace(second=0, microsecond=0).isoformat(),
        "spot": round(spot, 4), "call_wall": prof.get("call_wall"), "put_wall": prof.get("put_wall"),
        "gamma_flip": round(flip, 3) if flip else None, "total_gex": prof.get("total_gex"),
        "regime": None if flip is None else ("above_flip" if spot >= flip else "below_flip"),
        "call_drift": round(_state.call_cum, 2), "put_drift": round(_state.put_cum, 2),
        "call_slope30": round(cs, 2), "put_slope30": round(ps, 2), "gross_premium": round(_state.gross_cum, 2),
        "state_put_wall": drift_state(cs, ps, flat, "put"), "state_call_wall": drift_state(cs, ps, flat, "call"),
        "drift_gap": _state.gap, "n_contracts": prof.get("n_contracts"), "profile": prof.get("profile"),
    }


# ─── DB ───────────────────────────────────────────────────────────────────────

def _db():
    try:
        from database.supabase_client import get_supabase_client, is_db_available
        return get_supabase_client() if is_db_available() else None
    except Exception as exc:
        logger.warning("[gex-drift] DB erişilemedi: %s", exc)
        return None


def _rows(res: Any) -> List[Dict[str, Any]]:
    data = res.get("data") if isinstance(res, dict) else getattr(res, "data", None)
    if isinstance(res, dict) and res.get("error"):
        raise RuntimeError(str(res["error"])[:300])
    return data if isinstance(data, list) else ([data] if isinstance(data, dict) else [])


def _persist(table: str, row: Dict[str, Any], on_conflict: str) -> None:
    client = _db()
    if client is None:
        return
    res = client.table(table).insert_ignore(row, on_conflict=on_conflict)
    if isinstance(res, dict) and res.get("error") and not res.get("duplicate"):
        logger.warning("[gex-drift] %s yazılamadı: %s", table, str(res["error"])[:200])


def load_snapshots(ny_date: str, writer: Optional[str] = None) -> List[Dict[str, Any]]:
    client = _db()
    if client is None:
        return []
    q = client.table(SNAP_TABLE).select("*").eq("symbol", SYMBOL).eq("ny_date", ny_date)
    if writer:
        q = q.eq("writer", writer)
    return _rows(q.order("snap_ts").limit(400).execute())


# ─── Gün sonu çözümleyici: dokunuş → ±%0,25 yarışı ──────────────────────────────

def fetch_qqq_1m(ny_date: str) -> pd.DataFrame:
    """Yahoo QQQ 1m (yalnız son ~30 gün). İndeks NY saatli; kolonlar o,h,l,c."""
    import yfinance as yf

    d0 = datetime.strptime(ny_date, "%Y-%m-%d")
    raw = yf.Ticker(SYMBOL).history(start=d0.strftime("%Y-%m-%d"), end=(d0 + timedelta(days=1)).strftime("%Y-%m-%d"),
                                    interval="1m", prepost=False, auto_adjust=False)
    if raw.empty:
        return raw
    raw.index = raw.index.tz_convert(NY)
    return pd.DataFrame({"o": raw.Open, "h": raw.High, "l": raw.Low, "c": raw.Close}).dropna()


def _race(bars: pd.DataFrame, j: int, level: float, side: int) -> Tuple[int, float]:
    """(tuttu, R): seviyeden ±m yarışı (j+1'den), işlem = j+1 açılışı ± spread, TP/SL ±m."""
    o, h, l, c = bars.o.values, bars.h.values, bars.l.values, bars.c.values
    jend = min(len(bars) - 1, j + RACE_HORIZON_MIN)
    up, dn = level * (1 + RACE_M), level * (1 - RACE_M)
    hold = None
    for i in range(j + 1, jend + 1):
        if h[i] >= up and l[i] <= dn:
            hold = 0
            break
        if h[i] >= up or l[i] <= dn:
            hold = int(h[i] >= up) if side > 0 else int(l[i] <= dn)
            break
    if hold is None:
        hold = int(c[jend] > level) if side > 0 else int(c[jend] < level)
    e = o[j + 1] + QQQ_SPREAD * side
    tp, sl = e * (1 + side * RACE_M), e * (1 - side * RACE_M)
    px = c[jend] - QQQ_SPREAD * side
    for i in range(j + 1, jend + 1):
        if (side > 0 and l[i] <= sl) or (side < 0 and h[i] >= sl):
            px = sl
            break
        if (side > 0 and h[i] >= tp) or (side < 0 and l[i] <= tp):
            px = tp
            break
    return int(hold), float(round(side * (px - e) / (e * RACE_M), 4))


def detect_events(snaps: List[Dict[str, Any]], bars: pd.DataFrame) -> List[Dict[str, Any]]:
    """Her 1m bar için o andan ÖNCE alınmış son görüntünün duvarları; gün × duvar × strike başına ilk dokunuş."""
    if not snaps or len(bars) < 3:
        return []
    snap_t = [pd.Timestamp(s["snap_ts"]).tz_convert(NY) for s in snaps]
    out, seen = [], set()
    for j in range(1, len(bars) - 1):
        t = bars.index[j]
        if not (EVENT_START <= t.time() <= EVENT_END):
            continue
        k = max((i for i, st in enumerate(snap_t) if st <= t), default=None)
        if k is None:
            continue
        s, pc = snaps[k], float(bars.c.values[j - 1])
        for wall, side, key in (("put", 1, "put_wall"), ("call", -1, "call_wall")):
            lvl = s.get(key)
            if lvl is None or (wall, lvl) in seen:
                continue
            touched = (pc > lvl >= bars.l.values[j]) if side > 0 else (pc < lvl <= bars.h.values[j])
            if not touched:
                continue
            seen.add((wall, lvl))
            hold, r = _race(bars, j, float(lvl), side)
            out.append({"symbol": SYMBOL, "writer": s["writer"], "ny_date": s["ny_date"], "wall": wall,
                        "strike": float(lvl), "touch_ts": t.astimezone(timezone.utc).isoformat(),
                        "snap_ts": s["snap_ts"], "spot_at_snap": s["spot"], "gamma_flip": s.get("gamma_flip"),
                        "regime": s.get("regime"), "state": s[f"state_{wall}_wall"],
                        "call_slope30": s.get("call_slope30"), "put_slope30": s.get("put_slope30"),
                        "gross_premium": s.get("gross_premium"), "drift_gap": s.get("drift_gap"),
                        "hold": hold, "r": r, "race_m": RACE_M})
    return out


def _best_writer(snaps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by: Dict[str, List[Dict[str, Any]]] = {}
    for s in snaps:
        by.setdefault(s["writer"], []).append(s)
    return max(by.values(), key=len) if by else []


def resolve_day(ny_date: str) -> Dict[str, Any]:
    """Günün olaylarını çöz ve yaz (idempotent: unique ny_date,wall,strike,writer)."""
    snaps = _best_writer(load_snapshots(ny_date))
    bars = fetch_qqq_1m(ny_date)
    events = detect_events(snaps, bars)
    for ev in events:
        _persist(EVENT_TABLE, ev, "symbol,ny_date,wall,strike,writer")
    return {"ny_date": ny_date, "snapshots": len(snaps), "bars": int(len(bars)), "events": len(events)}


# ─── Döngü ────────────────────────────────────────────────────────────────────

async def run_once(force: bool = False) -> Dict[str, Any]:
    now = datetime.now(NY)
    if not force and not _is_session(now):
        return {"skipped": "seans dışı"}
    chain, spot = await asyncio.to_thread(fetch_chain, now)
    row = build_snapshot(chain, spot, now)
    await asyncio.to_thread(_persist, SNAP_TABLE, row, "symbol,snap_bucket,writer")
    _last.clear()
    _last.update(row)
    _status.update(last_run=now.isoformat(), last_error=None, snapshots_today=len(_state.hist))
    return {k: v for k, v in row.items() if k != "profile"}


async def _maybe_resolve(now: datetime, done: set) -> None:
    day = now.date().isoformat()
    if now.weekday() >= 5 or now.time() < RESOLVE_AFTER or day in done:
        return
    done.add(day)
    res = await asyncio.to_thread(resolve_day, day)
    _status["last_resolve"] = res
    logger.info("[gex-drift] gün çözüldü: %s", res)


async def gex_drift_loop() -> None:
    """main.py lifespan döngüsü: seans içinde 5 dk'da bir görüntü, 16:20 NY sonrası gün çözümü."""
    resolved: set = set()
    while True:
        now = datetime.now(NY)
        try:
            if _is_session(now):
                await run_once()
            await _maybe_resolve(now, resolved)
        except Exception as exc:
            _status.update(last_run=now.isoformat(), last_error=str(exc)[:200])
            logger.warning("[gex-drift] tur hatası: %s", exc)
        await asyncio.sleep(LOOP_SECONDS)


def latest() -> Dict[str, Any]:
    return dict(_last)


def status() -> Dict[str, Any]:
    return {**_status, "enabled": os.getenv("GEX_DRIFT_ENABLED", "1") == "1", "interval_s": LOOP_SECONDS,
            "ny_date": _state.ny_date, "drift_gap": _state.gap}


def report(days: int = 120) -> Dict[str, Any]:
    """Gölge karnesi: durum × duvar × rejim tutma oranı ve ort. R; ≥150 olay hedefi."""
    client = _db()
    if client is None:
        return {"error": "db yok"}
    since = (datetime.now(NY) - timedelta(days=days)).date().isoformat()
    rows = _rows(client.table(EVENT_TABLE).select("*").gte("ny_date", since).limit(5000).execute())
    if not rows:
        return {"n": 0, "target": 150, "groups": []}
    df = pd.DataFrame(rows)
    g = df.groupby(["state", "wall"]).agg(n=("hold", "size"), hold=("hold", "mean"), avg_r=("r", "mean")).reset_index()
    rg = df.groupby(["regime", "wall"], dropna=False).agg(n=("hold", "size"), hold=("hold", "mean")).reset_index()
    return {"n": int(len(df)), "target": 150, "groups": g.round(4).to_dict("records"),
            "by_regime": rg.round(4).fillna("bilinmiyor").to_dict("records")}

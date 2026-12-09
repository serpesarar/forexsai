"""Phase D — Executive Meta-CIO Allocator & Guardrailed Shadow Executor (CORTEX v2).

Combines:
  1. Verified strategy nodes from the Temporal Knowledge Graph (6/6 LIVE & SHADOW cards)
  2. Live/latest Market Regime + Macro stress (VIX / GVZ / D1 vs EMA200 / OPEX window)
  3. Real-time News Absorption Phase (T50/T80 from news_reaction_lab)
  4. Outcome-Weighted Memory recall (recent wins/losses & autopsy breakdown)
  5. Non-negotiable Hard-Coded Risk Guardrails (SHADOW-only default until 6/6 graduation)
"""
from __future__ import annotations

import calendar
import logging
import os
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from .memory_store import SecondBrainStore, get_brain_store
from .news_reaction_lab import CBOE_GVZ_PATH, VIX_STRESS_THRESHOLD, evaluate_live_news_phase, load_causal_vix_map
from .schema import (
    CANONICAL_SYMBOLS,
    EVIDENCE_RANK,
    ShadowDecision,
    utc_now_iso,
)

logger = logging.getLogger(__name__)

MAX_LOT_MULTIPLIER = 1.25
MIN_LOT_MULTIPLIER = 0.0
_MAX_SNAPSHOT_STALE_DAYS = 45
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_YAHOO_DAILY_FALLBACK: dict[str, Path] = {
    "NDX.INDX": _PROJECT_ROOT / "veri_merkezi" / "data" / "gunluk" / "yahoo_1d" / "endeks" / "NDX.csv",
    "GDAXI.INDX": _PROJECT_ROOT / "veri_merkezi" / "data" / "gunluk" / "yahoo_1d" / "endeks" / "GDAXI.csv",
    "XAUUSD": _PROJECT_ROOT / "veri_merkezi" / "data" / "gunluk" / "yahoo_1d" / "vadeli" / "GC_F.csv",
    "USOIL.FOREX": _PROJECT_ROOT / "veri_merkezi" / "data" / "gunluk" / "yahoo_1d" / "vadeli" / "CL_F.csv",
}


def _load_yahoo_daily_snapshot(symbol: str) -> Optional[dict[str, Any]]:
    """Compute latest D1 close, EMA200 relation, and 60d drawdown from verified local Yahoo 1D CSV."""
    path = _YAHOO_DAILY_FALLBACK.get(symbol)
    if not path or not path.exists():
        return None
    try:
        df = pd.read_csv(path)
        if df.empty or "Close" not in df.columns:
            return None
        closes = pd.to_numeric(df["Close"], errors="coerce").dropna().to_numpy(dtype=np.float64)
        if len(closes) < 200:
            return None
        alpha = 2.0 / 201.0
        ema = float(closes[0])
        for x in closes[1:]:
            ema = alpha * float(x) + (1.0 - alpha) * ema
        last_c = float(closes[-1])
        hi60 = float(np.max(closes[-60:]))
        dd60 = round((last_c / hi60 - 1.0) * 100.0, 2) if hi60 > 0 else 0.0
        dt_col = "Date" if "Date" in df.columns else df.columns[0]
        dt_str = str(df[dt_col].dropna().iloc[-1])[:10]
        return {
            "date": dt_str,
            "close": round(last_c, 4),
            "ema200": round(ema, 4),
            "d1_above_ema200": bool(last_c >= ema),
            "dd60_pct": dd60,
            "source": "yahoo_1d_local",
        }
    except Exception:
        return None


_MAX_VOL_CSV_STALE_DAYS = 4


def _fresh_csv_value(series: dict[str, float], ref_date: date) -> Optional[float]:
    """Latest value of a date-keyed CSV series, or None if older than _MAX_VOL_CSV_STALE_DAYS."""
    if not series:
        return None
    latest_dt = max(series.keys())
    try:
        age = (ref_date - date.fromisoformat(str(latest_dt)[:10])).days
    except ValueError:
        return None
    return round(float(series[latest_dt]), 2) if 0 <= age <= _MAX_VOL_CSV_STALE_DAYS else None


async def _price_at_horizon(symbol: str, target: datetime) -> Optional[float]:
    """Open of the first 5m bar at/after *target* (within 30 min), else None.

    The old resolver used whatever the price was when the 5-minute loop next ran — after a
    restart or over a weekend that could be days past the 4h horizon (2026-12-09 audit).
    """
    try:
        from services.data_fetcher import fetch_ohlc_data
        bars = await fetch_ohlc_data(symbol, "5m", limit=600)
    except Exception:
        return None
    target_ms = int(target.timestamp() * 1000)
    for b in bars or []:
        ts = b.get("timestamp") or b.get("time")
        try:
            ts_ms = int(float(ts)) if not isinstance(ts, str) else int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() * 1000)
        except Exception:
            continue
        if ts_ms < 1e12:
            ts_ms *= 1000
        if ts_ms >= target_ms:
            if ts_ms - target_ms > 30 * 60 * 1000:
                return None
            px = float(b.get("open") or b.get("o") or 0)
            return px if px > 0 else None
    return None


def _third_friday(year: int, month: int) -> date:
    """Return the monthly US equity options expiration (3rd Friday)."""
    cal = calendar.monthcalendar(year, month)
    fridays = [week[calendar.FRIDAY] for week in cal if week[calendar.FRIDAY] != 0]
    return date(year, month, fridays[2])


def _is_opex_fear_veto_window(now_utc: datetime) -> bool:
    """Return True if *now_utc* is within 0-2 days before monthly 3rd-Friday OPEX (GX-06)."""
    d = now_utc.date()
    opex = _third_friday(d.year, d.month)
    delta = (opex - d).days
    return 0 <= delta <= 2


async def _gather_live_symbol_context(
    symbol: str,
    store: Optional[SecondBrainStore] = None,
    now_utc: Optional[datetime] = None,
) -> dict[str, Any]:
    """Best-effort fail-open live context from DataHub, Macro, and Regime services,
    with staleness-checked daily snapshot fallback so D1<EMA200 & DD60 are NEVER blind offline.
    """
    ref_date = (now_utc or datetime.now(timezone.utc)).date()
    ctx: dict[str, Any] = {
        "price": None,
        "regime": "UNKNOWN",
        "d1_above_ema200": None,
        "dd60_pct": None,
        "vix": None,
        "gvz": None,
        "source": "fallback",
        "snapshot_date": None,
        "snapshot_stale": False,
    }
    # 1. Live price & daily EMA200 from DataHub
    try:
        from services.data_fetcher import fetch_latest_price, fetch_ohlc_data
        price = await fetch_latest_price(symbol)
        if price is not None:
            ctx["price"] = float(price)
            ctx["source"] = "datahub"
        daily = await fetch_ohlc_data(symbol, "1d", limit=220)
        if daily and len(daily) >= 60:
            closes = np.array([float(b.get("close") or b.get("c") or 0) for b in daily], dtype=np.float64)
            closes = closes[closes > 0]
            if len(closes) >= 60:
                last_c = float(closes[-1])
                hi60 = float(np.max(closes[-60:]))
                ctx["dd60_pct"] = round((last_c / hi60 - 1.0) * 100.0, 2)
            if len(closes) >= 200:
                # Standard EMA200 over completed closes
                alpha = 2.0 / 201.0
                ema = float(closes[0])
                for x in closes[1:]:
                    ema = alpha * float(x) + (1.0 - alpha) * ema
                ctx["d1_above_ema200"] = bool(closes[-1] >= ema)
    except Exception:
        pass

    # 2. Live market regime (only trust when DataHub has live prices/candles)
    if ctx["source"] == "datahub":
        try:
            from services.market_regime_service import get_regime_info
            info = await get_regime_info(symbol)
            if isinstance(info, dict) and info.get("regime"):
                ctx["regime"] = str(info["regime"])
        except Exception:
            pass

    # 3. Macro VIX (live macro_data_service -> local CBOE CSV fallback)
    try:
        from services.macro_data_service import get_macro_dict
        macro = get_macro_dict() or {}
        vix_val = (macro.get("vix") or {}).get("price")
        if vix_val is not None:
            ctx["vix"] = round(float(vix_val), 2)
    except Exception:
        pass

    # Local CBOE CSVs are only refreshed by hand (GVZ was 12 days old on 2026-12-09) and do not
    # exist on Railway: use them only when recent, otherwise leave the value unknown.
    if ctx["vix"] is None:
        ctx["vix"] = _fresh_csv_value(load_causal_vix_map(), ref_date)
    ctx["gvz"] = _fresh_csv_value(load_causal_vix_map(CBOE_GVZ_PATH), ref_date)

    # 3b. Fallback to fresher of (persisted 1m daily snapshot, local Yahoo 1D CSV) with staleness guard
    if ctx["d1_above_ema200"] is None or ctx["dd60_pct"] is None:
        st = store or get_brain_store()
        snaps = st.get_meta("latest_daily_snapshots") or {}
        candidates: list[dict[str, Any]] = []
        if isinstance(snaps.get(symbol), dict) and snaps[symbol].get("date"):
            candidates.append(snaps[symbol])
        # Consult local Yahoo CSV if persisted snapshot is missing or older than 7d (keeps fresh unit-test fixtures isolated)
        use_yahoo = True
        if candidates:
            try:
                age_p = (ref_date - date.fromisoformat(str(candidates[0]["date"])[:10])).days
                if 0 <= age_p <= 7:
                    use_yahoo = False
            except Exception:
                pass
        if use_yahoo:
            y_snap = _load_yahoo_daily_snapshot(symbol)
            if y_snap:
                candidates.append(y_snap)
        if candidates:
            best = max(candidates, key=lambda s: str(s.get("date") or ""))
            snap_dt_str = str(best.get("date") or "")[:10]
            ctx["snapshot_date"] = snap_dt_str
            try:
                age_days = abs((ref_date - date.fromisoformat(snap_dt_str)).days)
            except Exception:
                age_days = 9999
            if age_days <= _MAX_SNAPSHOT_STALE_DAYS:
                if ctx["d1_above_ema200"] is None:
                    ctx["d1_above_ema200"] = best.get("d1_above_ema200")
                if ctx["dd60_pct"] is None:
                    ctx["dd60_pct"] = best.get("dd60_pct")
                if ctx["price"] is None and best.get("close"):
                    ctx["price"] = float(best["close"])
            else:
                ctx["snapshot_stale"] = True

    # Derive canonical brain regime if market_regime_service was unavailable
    if ctx["regime"] == "UNKNOWN":
        if ctx["d1_above_ema200"] is False:
            ctx["regime"] = "BEAR_TREND"
        elif (ctx["vix"] or 0.0) >= VIX_STRESS_THRESHOLD:
            ctx["regime"] = "HIGH_VIX_STRESS"
        elif symbol == "XAUUSD" and (ctx["gvz"] or 99.0) < 14.0:
            ctx["regime"] = "LOW_VOL_CHOP"
        else:
            ctx["regime"] = "BULL_TREND"

    return ctx


async def evaluate_symbol_cio(
    symbol: str,
    store: Optional[SecondBrainStore] = None,
    now_utc: Optional[datetime] = None,
    persist: bool = True,
) -> ShadowDecision:
    """Produce a guardrailed Meta-CIO directive for *symbol*."""
    st = store or get_brain_store()
    now = now_utc or datetime.now(timezone.utc)
    ctx = await _gather_live_symbol_context(symbol, store=st, now_utc=now)
    news_state = evaluate_live_news_phase(symbol, store=st, now_utc=now)
    graph = st.get_graph(symbol=symbol, node_types=["strategy"], include_graveyard=False, limit_nodes=100)
    # Only use actual trade/signal execution episodes (not raw daily market benchmarks) for strategy drift!
    owm = st.recall_outcome_weighted_episodes(
        symbol=symbol,
        regime=ctx["regime"],
        sources=["bot_trade", "prediction_log", "decider", "shadow_pattern"],
        limit=20,
    )
    scoreboard = st.get_shadow_scoreboard()

    # Rank symbol's verified LIVE & SHADOW strategies
    sym_strats = [n for n in graph["nodes"] if n.get("symbol") == symbol]
    sym_strats.sort(
        key=lambda n: (
            1 if n["status"] == "LIVE" else 0,
            EVIDENCE_RANK.get(n["evidence_class"], 0),
            float((n.get("metrics") or {}).get("avg_r") or 0.0),
        ),
        reverse=True,
    )
    top_strats = [
        {
            "id": n["id"],
            "label": n["label"],
            "status": n["status"],
            "evidence_class": n["evidence_class"],
            "wr": (n.get("metrics") or {}).get("wr"),
            "avg_r": (n.get("metrics") or {}).get("avg_r"),
            "sharpe": (n.get("metrics") or {}).get("sharpe"),
        }
        for n in sym_strats[:6]
    ]

    # ── Hard-Coded Guardrails Evaluation ──────────────────────────────────────
    execution_mode = "LIVE_GUARDRAILED" if scoreboard["eligible_for_live"] else "SHADOW"
    opex_veto = (symbol == "NDX.INDX" and _is_opex_fear_veto_window(now))
    xau_bear_guard = (symbol == "XAUUSD" and ctx["d1_above_ema200"] is False)
    xau_gvz_danger = (
        symbol == "XAUUSD"
        and (ctx["gvz"] or 0.0) >= 25.0
        and (ctx["dd60_pct"] or 0.0) < -5.0
    )
    usoil_trend_blocked = (symbol == "USOIL.FOREX")
    news_wait = news_state["phase"] in ("PRE_EVENT_CAUTION", "SHOCK_ABSORBING")

    guardrails = {
        "execution_mode": execution_mode,
        "live_locked_reason": None if scoreboard["eligible_for_live"] else "SHADOW_GRADUATION_PENDING_6_OF_6",
        "opex_fear_veto": opex_veto,
        "xau_bear_guard_d1_ema200": xau_bear_guard,
        "xau_gvz25_dd5_danger": xau_gvz_danger,
        "usoil_trend_class_x_blocked": usoil_trend_blocked,
        "news_absorption_wait": news_wait,
        "max_lot_cap": MAX_LOT_MULTIPLIER,
        "vix_live": ctx["vix"],
        "gvz_live": ctx["gvz"],
        "d1_above_ema200": ctx["d1_above_ema200"],
        "dd60_pct": ctx["dd60_pct"],
        "data_source": ctx["source"],
        "snapshot_date": ctx["snapshot_date"],
        "snapshot_stale": ctx["snapshot_stale"],
    }

    # ── CIO Directive Synthesis ───────────────────────────────────────────────
    reasons: list[str] = []
    lot_mult = 1.0
    action = "ALLOCATE"
    confidence = 0.68

    if news_wait:
        action = "WAIT_NEWS_ABSORPTION"
        lot_mult = 0.0
        confidence = 0.90
        reasons.append(news_state["advice"])
    elif xau_bear_guard:
        action = "PAUSE_DANGER_ZONE"
        lot_mult = 0.0
        confidence = 0.92
        reasons.append(
            "XAUUSD D1 < EMA200 ayı rejiminde: boğa XU-20 stratejileri duraklatıldı; yalnız XU-09 ayı sıkışma gölgesi izlenir."
        )
    elif usoil_trend_blocked:
        action = "HOLD"
        lot_mult = 0.0
        confidence = 0.88
        reasons.append(
            "USOIL trend-takip ve kırılım aileleri Sınıf X (−EV) kanıtlı; sert korkuluk yeni trend girişini kapalı tutar."
        )
    else:
        if xau_gvz_danger:
            action = "REDUCE_HALF"
            lot_mult = 0.5
            confidence = 0.82
            reasons.append(
                f"XU-06 Tehlike Bölgesi aktif (GVZ={ctx['gvz']}, DD60={ctx['dd60_pct']}%): risk yarıya (%50) çekildi."
            )
        elif opex_veto:
            action = "REDUCE_HALF"
            lot_mult = 0.5
            confidence = 0.84
            reasons.append(
                "NDX aylık OPEX vade penceresi (k0..2): korku gecesi (K1/KSG) vetolu, diğer kanıtlı aileler yarım doz."
            )
        else:
            live_count = sum(1 for s in sym_strats if s["status"] == "LIVE")
            if symbol == "NDX.INDX" and (ctx["vix"] or 0.0) >= VIX_STRESS_THRESHOLD:
                lot_mult = 1.15
                confidence = 0.78
                reasons.append(
                    f"VIX stres bölgesi ({ctx['vix']} ≥ {VIX_STRESS_THRESHOLD}): NDX korku-dönüş ailesi (C3b/KSG/ORB×VIX) tam/artırımlı dozda."
                )
            elif symbol == "XAUUSD" and live_count >= 10:
                lot_mult = 1.0
                confidence = 0.80
                reasons.append(
                    f"XAUUSD boğa yapısı korunuyor ({live_count} canlı 6/6 kart aktif, GVZ={ctx['gvz']})."
                )
            elif symbol == "GDAXI.INDX":
                lot_mult = 0.75
                confidence = 0.72
                reasons.append(
                    f"DAX-40 DX-15 gölge cephaneliği izleniyor ({len(sym_strats)} strateji kartı; tam canlı terfi kullanıcı onayında)."
                )
            else:
                lot_mult = 0.75
                confidence = 0.65
                reasons.append(f"{symbol} standart rejim ({ctx['regime']}); kanıtlı kartlar normal dozda.")

        # Adjust slightly by Outcome-Weighted Memory drift if sample >= 20
        if owm["matched_n"] >= 20 and owm["weighted_avg_r"] is not None:
            if owm["weighted_avg_r"] < -0.15:
                lot_mult = round(max(MIN_LOT_MULTIPLIER, lot_mult * 0.65), 2)
                action = "REDUCE_HALF" if lot_mult > 0 else "PAUSE_DANGER_ZONE"
                reasons.append(
                    f"OWM hafıza uyarısı: benzer rejimde son {owm['matched_n']} epizod ort. {owm['weighted_avg_r']:+.2f}R → doz daraltıldı."
                )
            elif owm["weighted_avg_r"] > 0.12:
                reasons.append(
                    f"OWM teyidi: benzer rejimde son {owm['matched_n']} epizod ort. {owm['weighted_avg_r']:+.2f}R."
                )

    lot_mult = round(max(MIN_LOT_MULTIPLIER, min(MAX_LOT_MULTIPLIER, lot_mult)), 2)

    decision = ShadowDecision(
        id=f"cio:{symbol}:{now.strftime('%Y%m%dT%H%M')}:{uuid.uuid4().hex[:6]}",
        decided_at=now.isoformat(),
        symbol=symbol,
        mode=execution_mode,
        action=action,
        lot_multiplier=lot_mult,
        confidence=round(confidence, 3),
        regime=ctx["regime"],
        news_phase=news_state["phase"],
        active_strategies=top_strats,
        guardrails=guardrails,
        reasoning=" ".join(reasons),
        entry_price=ctx["price"],
    )

    if persist:
        # Gate #6 independence guard: avoid overlapping 15-minute duplicate shadow records on the same 4h move.
        # Persist only when >= 4h elapsed since last symbol decision OR action/lot-tier actually changed.
        should_record = True
        recent = st.list_shadow_decisions(symbol=symbol, limit=1)
        if recent:
            prev = recent[0]
            try:
                prev_dt = datetime.fromisoformat(str(prev["decided_at"]).replace("Z", "+00:00"))
                age_s = (now - prev_dt).total_seconds()
                same_action = prev.get("action") == action and abs(float(prev.get("lot_multiplier") or 0.0) - lot_mult) < 0.05
                if 0 <= age_s < 4.0 * 3600.0 and same_action:
                    should_record = False
            except Exception:
                pass
        if should_record:
            st.record_shadow_decision(decision)
            sev = "warning" if action in ("PAUSE_DANGER_ZONE", "WAIT_NEWS_ABSORPTION", "REDUCE_HALF") else "info"
            st.log_activity(
                kind="CIO_DECISION",
                severity=sev,
                symbol=symbol,
                title=f"Meta-CIO [{symbol}] → {action} ({lot_mult:.2f}×) [{execution_mode}]",
                detail=decision.reasoning[:260],
                audit_hash=decision.decision_hash[:16],
            )

    return decision


async def evaluate_all_symbols(
    store: Optional[SecondBrainStore] = None,
    persist: bool = True,
) -> list[dict[str, Any]]:
    """Run Meta-CIO evaluation across all 4 canonical ForexSAI symbols."""
    st = store or get_brain_store()
    out = []
    for sym in CANONICAL_SYMBOLS:
        dec = await evaluate_symbol_cio(sym, store=st, persist=persist)
        out.append(dec.to_dict())
    st.set_meta("latest_cio_directives", out)
    return out


def get_active_alarms(store: Optional[SecondBrainStore] = None) -> list[dict[str, Any]]:
    """Collect active danger zones and CIO warnings for executive overview."""
    st = store or get_brain_store()
    alarms: list[dict[str, Any]] = []
    directives = st.get_meta("latest_cio_directives") or []
    for d in directives:
        act = d.get("action")
        if act in ("PAUSE_DANGER_ZONE", "WAIT_NEWS_ABSORPTION", "REDUCE_HALF"):
            alarms.append({
                "symbol": d.get("symbol"),
                "severity": "critical" if act == "PAUSE_DANGER_ZONE" else "warning",
                "code": act,
                "message": d.get("reasoning"),
                "decided_at": d.get("decided_at"),
            })
    # Also surface static ALERT danger_zone nodes
    graph = st.get_graph(node_types=["danger_zone"], include_graveyard=True, limit_nodes=20)
    for n in graph["nodes"]:
        if n["status"] == "ALERT":
            alarms.append({
                "symbol": n.get("symbol"),
                "severity": "info",
                "code": n["id"],
                "message": f"{n['label']}: {n['summary'][:180]}",
                "decided_at": n.get("updated_at"),
            })
    return alarms[:12]


async def resolve_pending_shadow_decisions(
    store: Optional[SecondBrainStore] = None,
    horizon_hours: float = 4.0,
) -> int:
    """Resolve elapsed shadow decisions against realized DataHub prices so the 6/6
    graduation scoreboard advances honestly (shadow lot-scaled R vs 1.0x bot baseline R).
    """
    st = store or get_brain_store()
    now = datetime.now(timezone.utc)
    decisions = st.list_shadow_decisions(limit=100)
    pending = [
        d for d in decisions
        if d.get("resolved_r") is None
        and d.get("resolved_outcome") is None
        and d.get("entry_price") is not None
        and float(d["entry_price"]) > 0
    ]
    if not pending:
        return 0

    try:
        from services.data_fetcher import fetch_latest_price
    except Exception:
        return 0

    resolved_n = 0
    # Typical 4h 1R unit in bp per symbol for standardized R accounting
    unit_r_bp = {"NDX.INDX": 55.0, "GDAXI.INDX": 45.0, "XAUUSD": 40.0, "USOIL.FOREX": 90.0}

    for d in pending:
        try:
            dec_dt = datetime.fromisoformat(str(d["decided_at"]).replace("Z", "+00:00"))
        except Exception:
            continue
        if (now - dec_dt).total_seconds() < horizon_hours * 3600.0:
            continue
        sym = d["symbol"]
        target = dec_dt + timedelta(hours=horizon_hours)
        exit_p = await _price_at_horizon(sym, target)
        if exit_p is None:
            # Within 15 min of the horizon the live price is an acceptable stand-in.
            if (now - target).total_seconds() <= 15 * 60:
                try:
                    exit_p = await fetch_latest_price(sym)
                except Exception:
                    exit_p = None
            elif (now - target).total_seconds() > 6 * 3600:
                # No bar near the horizon (market closed / feed gap): never grade with a later price.
                with st._lock:
                    with st._connect() as conn:
                        conn.execute(
                            "UPDATE shadow_decisions SET resolved_outcome = 'NO_PRICE_AT_HORIZON', resolved_r = NULL, bot_baseline_r = NULL WHERE id = ?",
                            (d["id"],),
                        )
                st.mirror_shadow_decision(d["id"])
                continue
        if exit_p is None or float(exit_p) <= 0:
            continue

        entry_p = float(d["entry_price"])
        # Frozen-feed protection: exact 0.0000 price change after 4h indicates stale/disconnected feed — NEVER count as valid trade!
        if abs(float(exit_p) - entry_p) < 1e-9:
            with st._lock:
                with st._connect() as conn:
                    conn.execute(
                        "UPDATE shadow_decisions SET resolved_outcome = 'FROZEN_FEED_SKIP', resolved_r = NULL, bot_baseline_r = NULL WHERE id = ?",
                        (d["id"],),
                    )
            st.mirror_shadow_decision(d["id"])
            continue

        move_bp = (float(exit_p) - entry_p) / entry_p * 10000.0
        # Evaluate directional exposure relative to 1R unit (clamped to [-1.5, +1.5])
        base_r = max(-1.5, min(1.5, move_bp / unit_r_bp.get(sym, 50.0)))
        lot_mult = float(d.get("lot_multiplier") or 0.0)
        shadow_r = round(base_r * lot_mult, 4)
        bot_r = round(base_r, 4)
        outcome = "WIN" if shadow_r > 0 else ("LOSS" if shadow_r < 0 else "NEUTRAL")

        with st._lock:
            with st._connect() as conn:
                conn.execute(
                    """
                    UPDATE shadow_decisions
                    SET resolved_outcome = ?, resolved_r = ?, bot_baseline_r = ?
                    WHERE id = ?
                    """,
                    (outcome, shadow_r, bot_r, d["id"]),
                )
        st.mirror_shadow_decision(d["id"])
        resolved_n += 1

    if resolved_n:
        st.log_activity(
            kind="REFLECT",
            severity="info",
            title=f"{resolved_n} gölge CIO kararı 4sa ufukta notlandı",
            detail="Gölge mezuniyet skorbordu gerçek fiyatla güncellendi.",
        )
    return resolved_n


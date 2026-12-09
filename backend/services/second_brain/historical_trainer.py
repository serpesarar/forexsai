"""Phase C (Part 1) — Walk-Forward Historical Trainer for CORTEX v2.

Chronologically replays our 4 volume-verified 1m historical datasets (2017-2026)
paired with strictly causal T-1 VIX/GVZ and the macro calendar (CPI/NFP/FOMC)
to populate the Temporal Knowledge Graph and Episodic Memory with zero look-ahead.
"""
from __future__ import annotations

import bisect
import logging
import time
from datetime import datetime, timezone
from typing import Any, Optional

import numpy as np
import pandas as pd

from .ingestor import run_full_ingest
from .memory_store import SecondBrainStore, get_brain_store
from .news_reaction_lab import (
    CBOE_GVZ_PATH,
    VERIFIED_M1_PATHS,
    VIX_STRESS_THRESHOLD,
    audit_volume_quality,
    compute_news_reaction_profiles,
    load_causal_vix_map,
    load_macro_calendar,
)
from .schema import (
    BrainEdge,
    BrainNode,
    CANONICAL_SYMBOLS,
    TradeEpisode,
    utc_now_iso,
)

logger = logging.getLogger(__name__)

# Live progress state polled by /api/brain/overview
_TRAINING_STATE: dict[str, Any] = {
    "status": "idle",
    "progress_pct": 0.0,
    "current_stage": "ready",
    "bars_processed": 0,
    "days_replayed": 0,
    "episodes_written": 0,
    "started_at": None,
    "finished_at": None,
    "elapsed_s": 0.0,
    "error": None,
}


def get_training_state(store: Optional[SecondBrainStore] = None) -> dict[str, Any]:
    """Return live or last persisted training progress."""
    if _TRAINING_STATE["status"] == "running":
        return dict(_TRAINING_STATE)
    st = store or get_brain_store()
    saved = st.get_meta("last_historical_training")
    if saved:
        return saved
    return dict(_TRAINING_STATE)


def _prior_lookup(sorted_dates: list[str], sorted_vals: list[float], dt_str: str) -> Optional[float]:
    if not sorted_dates:
        return None
    idx = bisect.bisect_left(sorted_dates, dt_str) - 1
    return sorted_vals[idx] if idx >= 0 else None


def _build_causal_daily_frame(df_1m: pd.DataFrame) -> pd.DataFrame:
    """Aggregate 1m UTC bars into daily OHLCV with strictly T-1 causal indicators."""
    ts = pd.to_datetime(df_1m["t"], unit="s", utc=True)
    tmp = pd.DataFrame({
        "date": ts.dt.strftime("%Y-%m-%d"),
        "t": df_1m["t"].to_numpy(dtype=np.int64),
        "open": df_1m["open"].to_numpy(dtype=np.float64),
        "high": df_1m["high"].to_numpy(dtype=np.float64),
        "low": df_1m["low"].to_numpy(dtype=np.float64),
        "close": df_1m["close"].to_numpy(dtype=np.float64),
        "vol": df_1m["vol"].to_numpy(dtype=np.float64),
    })
    daily = tmp.groupby("date", sort=True).agg(
        t_open=("t", "first"),
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        vol=("vol", "sum"),
        bars=("t", "count"),
    ).reset_index()
    # Filter partial weekend slivers (< 120 1m bars)
    daily = daily[daily["bars"] >= 120].reset_index(drop=True)
    if len(daily) < 220:
        return daily

    # Strictly causal indicators: shift(1) so day D only sees completed closes <= D-1
    prev_close = daily["close"].shift(1)
    daily["ema200_prev"] = prev_close.ewm(span=200, adjust=False).mean()
    daily["ema50_prev"] = prev_close.ewm(span=50, adjust=False).mean()
    tr = np.maximum(
        daily["high"] - daily["low"],
        np.maximum(
            (daily["high"] - prev_close).abs(),
            (daily["low"] - prev_close).abs(),
        ),
    )
    daily["atr14_prev"] = tr.shift(1).rolling(14, min_periods=14).mean()
    daily["hi60_prev"] = prev_close.rolling(60, min_periods=20).max()
    daily["dd60_prev_pct"] = (prev_close / daily["hi60_prev"] - 1.0) * 100.0
    daily["day_ret_bp"] = (daily["close"] - daily["open"]) / daily["open"] * 10000.0
    daily["day_range_atr"] = (daily["high"] - daily["low"]) / daily["atr14_prev"].replace(0, np.nan)
    return daily


def _classify_causal_regime(
    prev_close: float,
    ema200_prev: float,
    vix_prev: Optional[float],
    gvz_prev: Optional[float],
    is_event_day: bool,
    symbol: str,
) -> str:
    if is_event_day:
        return "NEWS_SHOCK"
    if symbol == "XAUUSD" and gvz_prev is not None and gvz_prev < 14.0:
        return "LOW_VOL_CHOP"
    if vix_prev is not None and vix_prev >= VIX_STRESS_THRESHOLD:
        return "HIGH_VIX_STRESS"
    if not np.isnan(ema200_prev) and prev_close < ema200_prev:
        return "BEAR_TREND"
    return "BULL_TREND"


def run_walk_forward_replay(
    store: Optional[SecondBrainStore] = None,
    symbols: Optional[list[str]] = None,
    include_news_lab: bool = True,
    include_rd_lab: bool = True,
) -> dict[str, Any]:
    """Run full chronological walk-forward historical pre-training across all verified datasets."""
    st = store or get_brain_store()
    target_syms = symbols or list(CANONICAL_SYMBOLS)
    t_start = time.monotonic()

    _TRAINING_STATE.update({
        "status": "running",
        "progress_pct": 5.0,
        "current_stage": "ingesting_existing_knowledge",
        "bars_processed": 0,
        "days_replayed": 0,
        "episodes_written": 0,
        "started_at": utc_now_iso(),
        "finished_at": None,
        "elapsed_s": 0.0,
        "error": None,
    })

    try:
        # Step 1: Ensure cards + registry + foundational nodes are loaded
        ingest_summary = run_full_ingest(st)
        _TRAINING_STATE.update({"progress_pct": 15.0, "current_stage": "walk_forward_m1_replay"})

        cal_df = load_macro_calendar()
        event_by_date: dict[str, str] = {}
        if not cal_df.empty:
            for r in cal_df.itertuples(index=False):
                event_by_date[str(r.date)] = str(r.event)

        vix_map = load_causal_vix_map()
        vix_dates = sorted(vix_map.keys())
        vix_vals = [vix_map[d] for d in vix_dates]

        gvz_map = load_causal_vix_map(CBOE_GVZ_PATH)
        gvz_dates = sorted(gvz_map.keys())
        gvz_vals = [gvz_map[d] for d in gvz_dates]

        total_bars = 0
        total_days = 0
        episodes_to_store: list[TradeEpisode] = []
        regime_edges: list[BrainEdge] = []
        regime_summary: dict[str, Any] = {}
        latest_daily_snapshots: dict[str, Any] = {}

        for s_idx, sym in enumerate(target_syms):
            _TRAINING_STATE["current_stage"] = f"replaying_{sym}"
            path = VERIFIED_M1_PATHS.get(sym)
            if not path or not path.exists():
                continue

            df_1m = pd.read_parquet(path, columns=["t", "open", "high", "low", "close", "vol"])
            vol_audit = audit_volume_quality(df_1m)
            if not vol_audit["passed"]:
                continue
            total_bars += len(df_1m)

            daily = _build_causal_daily_frame(df_1m)
            if len(daily) < 220:
                continue

            # Capture exact latest completed daily structural snapshot (D1 close vs EMA200, DD60, ATR14)
            last_row = daily.iloc[-1]
            last_c = float(last_row["close"])
            ema200_series = daily["close"].ewm(span=200, adjust=False).mean()
            last_ema200 = float(ema200_series.iloc[-1])
            hi60_last = float(daily["close"].iloc[-60:].max())
            dd60_last = round((last_c / hi60_last - 1.0) * 100.0, 2) if hi60_last > 0 else 0.0
            latest_daily_snapshots[sym] = {
                "date": str(last_row["date"]),
                "close": round(last_c, 3),
                "ema200": round(last_ema200, 3),
                "d1_above_ema200": bool(last_c >= last_ema200),
                "dd60_pct": dd60_last,
                "atr14": round(float(last_row["atr14_prev"]), 3) if not np.isnan(last_row["atr14_prev"]) else None,
            }

            sym_regimes: dict[str, list[dict[str, Any]]] = {}
            # Walk chronologically from day 200 onward (EMA200 warmed up, strictly causal)
            for i in range(200, len(daily)):
                row = daily.iloc[i]
                dt_str = str(row["date"])
                prev_c = float(daily.iloc[i - 1]["close"])
                ema200_p = float(row["ema200_prev"])
                atr14_p = float(row["atr14_prev"])
                if np.isnan(atr14_p) or atr14_p <= 0:
                    continue
                vix_p = _prior_lookup(vix_dates, vix_vals, dt_str)
                gvz_p = _prior_lookup(gvz_dates, gvz_vals, dt_str)
                evt_name = event_by_date.get(dt_str)
                regime = _classify_causal_regime(prev_c, ema200_p, vix_p, gvz_p, evt_name is not None, sym)

                day_ret_bp = float(row["day_ret_bp"])
                pnl_r = round((float(row["close"]) - float(row["open"])) / atr14_p, 3)
                rec = {
                    "date": dt_str,
                    "ret_bp": day_ret_bp,
                    "pnl_r": pnl_r,
                    "vix": vix_p,
                    "event": evt_name,
                    "split": "OOS" if dt_str >= "2022-01-01" else "IS",
                }
                sym_regimes.setdefault(regime, []).append(rec)
                total_days += 1

                # Persist representative stratified historical episodes (recent 120 days + all event days)
                if i >= len(daily) - 120 or evt_name is not None:
                    episodes_to_store.append(
                        TradeEpisode(
                            id=f"hist:{sym}:{dt_str}",
                            episode_ts_utc=f"{dt_str}T14:30:00+00:00",
                            symbol=sym,
                            source="historical_replay",
                            strategy_id=f"REGIME_BENCH_{regime}",
                            direction="BUY" if pnl_r >= 0 else "SELL",
                            regime=regime,
                            vix_level=vix_p,
                            news_context=evt_name or "UNSCHEDULED",
                            outcome="WIN" if pnl_r > 0 else "LOSS",
                            pnl_r=pnl_r,
                            pnl_bp=round(day_ret_bp, 2),
                            autopsy_tag=f"REGIME_{regime}",
                            payload={
                                "split": rec["split"],
                                "dd60_prev_pct": round(float(row["dd60_prev_pct"]), 2)
                                if not np.isnan(row["dd60_prev_pct"]) else None,
                            },
                        )
                    )

            # Build temporal Regime -> Symbol edges with IS vs OOS drift visibility
            sym_stats = {}
            for reg_name, recs in sym_regimes.items():
                if len(recs) < 10:
                    continue
                is_r = [r["pnl_r"] for r in recs if r["split"] == "IS"]
                oos_r = [r["pnl_r"] for r in recs if r["split"] == "OOS"]
                all_r = [r["pnl_r"] for r in recs]
                avg_all = float(np.mean(all_r))
                wr_up = float(np.mean([1.0 if x > 0 else 0.0 for x in all_r]))
                oos_avg = float(np.mean(oos_r)) if oos_r else avg_all
                is_avg = float(np.mean(is_r)) if is_r else avg_all
                sym_stats[reg_name] = {
                    "n": len(recs),
                    "is_n": len(is_r),
                    "oos_n": len(oos_r),
                    "is_avg_r": round(is_avg, 4),
                    "oos_avg_r": round(oos_avg, 4),
                    "up_day_rate": round(wr_up, 4),
                    "from": recs[0]["date"],
                    "to": recs[-1]["date"],
                }
                regime_edges.append(
                    BrainEdge(
                        id=f"edge:regime:{reg_name}->sym:{sym}",
                        source_id=f"regime:{reg_name}",
                        target_id=f"sym:{sym}",
                        relation="PERFORMS_IN" if oos_avg >= 0 else "FAILS_IN",
                        weight=round(max(-1.0, min(1.0, oos_avg * 4.0)), 3),
                        evidence_class="B+" if (len(oos_r) >= 40 and is_avg * oos_avg > 0) else "C+",
                        sample_n=len(recs),
                        avg_r=round(oos_avg, 4),
                        win_rate=round(wr_up, 4),
                        valid_from=recs[0]["date"],
                        valid_until=recs[-1]["date"],
                        metadata=sym_stats[reg_name],
                    )
                )
            regime_summary[sym] = sym_stats
            pct = 15.0 + 40.0 * ((s_idx + 1) / max(1, len(target_syms)))
            _TRAINING_STATE.update({
                "progress_pct": round(pct, 1),
                "bars_processed": total_bars,
                "days_replayed": total_days,
            })

        ep_written = st.upsert_episodes(episodes_to_store)
        st.upsert_edges(regime_edges)
        if latest_daily_snapshots:
            st.set_meta("latest_daily_snapshots", latest_daily_snapshots)

        # Step 2: Phase B — News & Macro Reaction Speed Lab
        news_res: dict[str, Any] = {}
        if include_news_lab:
            _TRAINING_STATE.update({"progress_pct": 62.0, "current_stage": "news_reaction_speed_lab"})
            news_res = compute_news_reaction_profiles(st, symbols=target_syms)

        # Step 3: Phase C2 — Autonomous R&D Hypothesis Gate
        rd_res: dict[str, Any] = {}
        if include_rd_lab:
            _TRAINING_STATE.update({"progress_pct": 80.0, "current_stage": "autonomous_rd_hypothesis_gate"})
            from .rd_hypothesis_engine import run_autonomous_rd_cycle
            rd_res = run_autonomous_rd_cycle(st)

        # Step 4: Rebuild Karpathy LLM Wiki with fresh training & hypothesis results
        _TRAINING_STATE.update({"progress_pct": 95.0, "current_stage": "compiling_llm_wiki"})
        wiki_res = st.rebuild_wiki()

        elapsed = round(time.monotonic() - t_start, 2)
        final_state = {
            "status": "completed",
            "progress_pct": 100.0,
            "current_stage": "completed",
            "bars_processed": total_bars,
            "days_replayed": total_days,
            "episodes_written": ep_written,
            "regime_edges": len(regime_edges),
            "regime_summary": regime_summary,
            "ingest_summary": ingest_summary,
            "news_lab": news_res,
            "rd_lab": rd_res,
            "wiki": wiki_res,
            "started_at": _TRAINING_STATE["started_at"],
            "finished_at": utc_now_iso(),
            "elapsed_s": elapsed,
            "error": None,
        }
        _TRAINING_STATE.update(final_state)
        st.set_meta("last_historical_training", final_state)
        st.log_activity(
            kind="TRAIN",
            severity="positive",
            title=f"Tarihsel Walk-Forward Eğitim tamamlandı ({total_bars:,} 1m bar, {total_days:,} gün)",
            detail=(
                f"{ep_written} epizod · {news_res.get('profiles_computed', 0)} haber profili · "
                f"{rd_res.get('candidates_passed', 0)}/{rd_res.get('total_tested', 0)} R&D hipotez geçti ({elapsed}s)"
            ),
        )
        return final_state

    except Exception as exc:
        logger.exception("[historical_trainer] walk-forward training failed")
        elapsed = round(time.monotonic() - t_start, 2)
        _TRAINING_STATE.update({
            "status": "failed",
            "current_stage": "error",
            "finished_at": utc_now_iso(),
            "elapsed_s": elapsed,
            "error": str(exc),
        })
        st.log_activity(kind="TRAIN", severity="critical", title="Tarihsel eğitim hatası", detail=str(exc))
        raise

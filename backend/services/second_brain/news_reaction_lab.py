"""Phase B — News & Macro Reaction Speed Lab (CORTEX v2).

Inspired by `zayedu/market-event-impact` (T50/T80 reaction latency, volatility
half-life, matched placebo validation) and grounded in ForexSAI's proven ZA-01..05
principle ("news-driven moves persist, unscheduled spikes revert").

Strict scientific invariants:
  - Volume-verified 1m datasets only (VERİ KURALI; Spearman rho(vol, range) audited)
  - Causal T-1 VIX close (zero look-ahead)
  - Post-impulse continuation measured strictly AFTER t0+5m (no overlap with trigger)
  - Matched same-time-of-day non-event placebo + bootstrap P-value
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from .memory_store import SecondBrainStore, get_brain_store
from .schema import (
    BrainEdge,
    BrainNode,
    CANONICAL_SYMBOLS,
    NewsReactionProfile,
    TradeEpisode,
    utc_now_iso,
)

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Approved widest volume-verified 1m parquet paths (all UTC shift=0h CPI-verified & VERİ KURALI audited)
VERIFIED_M1_CANDIDATES: dict[str, list[Path]] = {
    "NDX.INDX": [
        _PROJECT_ROOT / "research" / "ndx_sl_derin_20261128" / "data" / "mt5_nas100_m1_2017_2026.parquet",
    ],
    "GDAXI.INDX": [
        _PROJECT_ROOT / "research" / "fibo_altin_bolge_20261116" / "cache" / "DAX_1m_raw.parquet",
        _PROJECT_ROOT / "veri_merkezi" / "data" / "mt5_m1" / "GER40.parquet",
    ],
    "USOIL.FOREX": [
        _PROJECT_ROOT / "research" / "diger_hesap_20261124" / "data" / "LIGHTCMDUSD_1m_5570.parquet",
        _PROJECT_ROOT / "veri_merkezi" / "data" / "mt5_m1" / "SpotCrude.parquet",
    ],
    "XAUUSD": [
        _PROJECT_ROOT / "research" / "soma_cozum_20261122" / "data" / "xau_1m.parquet",
        _PROJECT_ROOT / "research" / "fibo_altin_bolge_20261116" / "cache" / "XAU_1m_raw.parquet",
    ],
}

# Backwards-compatible primary path mapping
VERIFIED_M1_PATHS: dict[str, Path] = {
    sym: next((p for p in cands if p.exists()), cands[0])
    for sym, cands in VERIFIED_M1_CANDIDATES.items()
}

# Live broker 1m tail caches (stitched strictly after primary max_t ONLY if volume passes & overlap basis <= 50bp)
_LIVE_TAIL_CACHE: dict[str, Path] = {
    "NDX.INDX": _PROJECT_ROOT / "output" / "islem_otopsi" / "_cache" / "NDX_INDX_1m_raw.parquet",
    "GDAXI.INDX": _PROJECT_ROOT / "output" / "islem_otopsi" / "_cache" / "GDAXI_INDX_1m_raw.parquet",
    "XAUUSD": _PROJECT_ROOT / "output" / "islem_otopsi" / "_cache" / "XAUUSD_1m_raw.parquet",
    "USOIL.FOREX": _PROJECT_ROOT / "output" / "islem_otopsi" / "_cache" / "USOIL_FOREX_1m_raw.parquet",
}
_MAX_TAIL_OVERLAP_DIFF_BP = 50.0


def _normalize_m1_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize heterogeneous verified 1m parquet schemas into canonical [t, open, high, low, close, vol]."""
    cols = set(df.columns)
    rename_map: dict[str, str] = {}
    if "open" not in cols and "o" in cols:
        rename_map["o"] = "open"
    if "high" not in cols and "h" in cols:
        rename_map["h"] = "high"
    if "low" not in cols and "l" in cols:
        rename_map["l"] = "low"
    if "close" not in cols and "c" in cols:
        rename_map["c"] = "close"
    if "vol" not in cols:
        for vc in ("v", "volume", "tick_volume"):
            if vc in cols:
                rename_map[vc] = "vol"
                break
    out = df.rename(columns=rename_map)
    if "t" not in out.columns and "candle_time" in out.columns:
        out["t"] = (pd.to_datetime(out["candle_time"], utc=True).astype("int64") // 10**9).astype(np.int64)
    out = out[["t", "open", "high", "low", "close", "vol"]].copy()
    t_arr = out["t"].to_numpy(dtype=np.int64)
    if len(t_arr) > 0 and t_arr[0] > 1_000_000_000_000:
        out["t"] = (t_arr // 1000).astype(np.int64)
    return out


def load_verified_m1_df(symbol: str, stitch_live_tail: bool = True) -> tuple[Optional[pd.DataFrame], dict[str, Any]]:
    """Load the widest VERİ KURALI-verified 1m DataFrame for *symbol* (UTC epoch seconds)."""
    cands = VERIFIED_M1_CANDIDATES.get(symbol, [])
    path = next((p for p in cands if p.exists()), None)
    if path is None:
        return None, {"available": False, "passed": False, "reason": "parquet_missing"}
    try:
        raw = pd.read_parquet(path)
        df = _normalize_m1_frame(raw)
    except Exception as exc:
        return None, {"available": False, "passed": False, "reason": str(exc)}

    vol_audit = audit_volume_quality(df)
    vol_audit["source_file"] = str(path.relative_to(_PROJECT_ROOT))
    vol_audit["stitched_tail_bars"] = 0
    if not vol_audit["passed"]:
        return None, vol_audit

    # Optionally stitch live Pepperstone 1m tail strictly after primary max_t if clean & basis <= 50bp
    if stitch_live_tail:
        tail_path = _LIVE_TAIL_CACHE.get(symbol)
        if tail_path and tail_path.exists():
            try:
                tail_df = _normalize_m1_frame(pd.read_parquet(tail_path))
                tail_aud = audit_volume_quality(tail_df)
                if tail_aud["passed"] and len(tail_df) > 100:
                    max_t = int(df["t"].iloc[-1])
                    last_c = float(df["close"].iloc[-1])
                    t2 = tail_df["t"].to_numpy(dtype=np.int64)
                    ov_idx = int(np.searchsorted(t2, max_t))
                    ov_c = float(tail_df["close"].iloc[min(ov_idx, len(tail_df) - 1)])
                    diff_bp = abs(ov_c - last_c) / max(1e-9, last_c) * 10000.0
                    extra = tail_df[tail_df["t"] > max_t]
                    if diff_bp <= _MAX_TAIL_OVERLAP_DIFF_BP and len(extra) > 0:
                        df = pd.concat([df, extra], ignore_index=True)
                        vol_audit["stitched_tail_bars"] = int(len(extra))
                        vol_audit["tail_overlap_bp"] = round(diff_bp, 2)
                        vol_audit["n"] = int(len(df))
            except Exception:
                pass

    vol_audit["from_utc"] = datetime.fromtimestamp(int(df["t"].iloc[0]), timezone.utc).strftime("%Y-%m-%d")
    vol_audit["to_utc"] = datetime.fromtimestamp(int(df["t"].iloc[-1]), timezone.utc).strftime("%Y-%m-%d")
    return df, vol_audit

# backend-owned copy so the calendar also exists on Railway (deploy root = backend/); 2026-12-09 audit
MACRO_CALENDAR_PATH: Path = Path(__file__).resolve().parents[2] / "data" / "macro_calendar.csv"
CBOE_VIX_PATH: Path = _PROJECT_ROOT / "veri_merkezi" / "data" / "gunluk" / "cboe" / "VIX.csv"
CBOE_GVZ_PATH: Path = _PROJECT_ROOT / "veri_merkezi" / "data" / "gunluk" / "cboe" / "GVZ.csv"

VIX_STRESS_THRESHOLD: float = 18.4
MIN_VOL_SPEARMAN_RHO: float = 0.40


def audit_volume_quality(df: pd.DataFrame) -> dict[str, Any]:
    """Quick VERİ KURALI volume audit: zero share and Spearman rho(vol, high-low)."""
    if df is None or len(df) < 100 or "vol" not in df.columns:
        return {"passed": False, "zero_pct": 100.0, "rho": 0.0, "n": 0}
    vol = df["vol"].to_numpy(dtype=np.float64)
    rng = (df["high"].to_numpy(dtype=np.float64) - df["low"].to_numpy(dtype=np.float64))
    zero_pct = float(np.mean((vol <= 0) | np.isnan(vol)) * 100.0)
    # Sample up to 200k rows evenly for fast Spearman correlation
    step = max(1, len(vol) // 200_000)
    v_s = pd.Series(vol[::step])
    r_s = pd.Series(rng[::step])
    rho = float(v_s.corr(r_s, method="spearman"))
    if np.isnan(rho):
        rho = 0.0
    passed = (zero_pct <= 5.0) and (rho >= MIN_VOL_SPEARMAN_RHO)
    return {"passed": passed, "zero_pct": round(zero_pct, 3), "rho": round(rho, 4), "n": len(df)}


def load_causal_vix_map(vix_path: Optional[Path] = None) -> dict[str, float]:
    """Load daily VIX closes mapped to NEXT calendar date (strictly T-1 causal!)."""
    path = vix_path or CBOE_VIX_PATH
    if not path.exists():
        return {}
    df = pd.read_csv(path)
    date_col = "DATE" if "DATE" in df.columns else df.columns[0]
    close_col = "CLOSE" if "CLOSE" in df.columns else df.columns[-1]
    df["dt"] = pd.to_datetime(df[date_col], errors="coerce")
    df["val"] = pd.to_numeric(df[close_col], errors="coerce")
    df = df.dropna(subset=["dt", "val"]).sort_values("dt")
    # Map each day's close to lookup for subsequent trading dates via sorted arrays
    dates = df["dt"].dt.strftime("%Y-%m-%d").tolist()
    vals = df["val"].tolist()
    return dict(zip(dates, vals))


def _causal_prior_vix(vix_sorted_dates: list[str], vix_sorted_vals: list[float], event_date: str) -> Optional[float]:
    """Return the most recent VIX close STRICTLY BEFORE *event_date* (zero look-ahead)."""
    if not vix_sorted_dates:
        return None
    import bisect
    idx = bisect.bisect_left(vix_sorted_dates, event_date) - 1
    if idx < 0:
        return None
    return vix_sorted_vals[idx]


def load_macro_calendar(calendar_path: Optional[Path] = None) -> pd.DataFrame:
    path = calendar_path or MACRO_CALENDAR_PATH
    if not path.exists():
        return pd.DataFrame(columns=["event", "date", "ts_epoch"])
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["ts_utc"], utc=True, errors="coerce")
    df = df.dropna(subset=["ts"]).copy()
    df["ts_epoch"] = (df["ts"].astype("int64") // 10**9).astype(np.int64)
    df["event"] = df["event"].astype(str).str.upper().str.strip()
    df["date"] = df["ts"].dt.strftime("%Y-%m-%d")
    return df[["event", "date", "ts_epoch"]].sort_values("ts_epoch").reset_index(drop=True)


def _measure_single_event_path(
    ts_arr: np.ndarray,
    open_arr: np.ndarray,
    high_arr: np.ndarray,
    low_arr: np.ndarray,
    close_arr: np.ndarray,
    t0_epoch: int,
) -> Optional[dict[str, float]]:
    """Measure T50, T80, vol half-life, and post-5m continuation strictly causally."""
    idx0 = int(np.searchsorted(ts_arr, t0_epoch, side="left"))
    if idx0 < 65 or idx0 + 250 >= len(ts_arr):
        return None
    # Verify data freshness around t0 (reject weekend/holiday gaps > 10 min)
    if abs(int(ts_arr[idx0]) - t0_epoch) > 600:
        return None
    if int(ts_arr[idx0 + 5]) - int(ts_arr[idx0]) > 900:
        return None

    p0 = float(close_arr[idx0 - 1])
    if p0 <= 0 or np.isnan(p0):
        return None

    # Pre-event 60m baseline 1m range
    pre_rng = high_arr[idx0 - 60: idx0] - low_arr[idx0 - 60: idx0]
    base_rng = float(np.nanmedian(pre_rng))
    if base_rng <= 0:
        base_rng = float(np.nanmean(pre_rng))
    if base_rng <= 0:
        return None

    # 5m initial impulse (closed bar at idx0+4 -> t0+5m)
    p5 = float(close_arr[idx0 + 4])
    imp_bp = (p5 - p0) / p0 * 10000.0
    if abs(imp_bp) < 1.0:
        return None
    sgn = 1.0 if imp_bp > 0 else -1.0

    # Post-event 60m path for T50 / T80 reaction speed
    post_60 = close_arr[idx0: idx0 + 61]
    abs_moves = np.abs(post_60 - p0)
    peak_move = float(np.max(abs_moves))
    if peak_move <= 0:
        return None
    t50_hits = np.where(abs_moves >= 0.50 * peak_move)[0]
    t80_hits = np.where(abs_moves >= 0.80 * peak_move)[0]
    t50_min = float(t50_hits[0] + 1) if len(t50_hits) else 60.0
    t80_min = float(t80_hits[0] + 1) if len(t80_hits) else 60.0

    # Volatility half-life: first minute k>=5 where 5m rolling mean range <= 1.25 * base_rng
    post_rng = high_arr[idx0: idx0 + 125] - low_arr[idx0: idx0 + 125]
    vol_hl = 120.0
    for k in range(5, min(121, len(post_rng) - 4)):
        win_rng = float(np.nanmean(post_rng[k: k + 5]))
        if win_rng <= 1.25 * base_rng:
            vol_hl = float(k)
            break

    # Strictly causal post-absorption entry = NEXT M1 open after 5m impulse (idx0 + 5)
    entry_p = float(open_arr[idx0 + 5])
    if entry_p <= 0 or np.isnan(entry_p):
        return None

    p15 = float(close_arr[idx0 + 19])
    p60 = float(close_arr[idx0 + 64])
    p240 = float(close_arr[idx0 + 244])

    # Guard against overnight/weekend discontinuities inside 60m window
    if int(ts_arr[idx0 + 64]) - int(ts_arr[idx0 + 5]) > 7200:
        return None

    drift_15_bp = sgn * (p15 - entry_p) / entry_p * 10000.0
    drift_60_bp = sgn * (p60 - entry_p) / entry_p * 10000.0
    drift_240_bp = sgn * (p240 - entry_p) / entry_p * 10000.0

    return {
        "t50_min": t50_min,
        "t80_min": t80_min,
        "vol_hl_min": vol_hl,
        "impulse_abs_bp": abs(imp_bp),
        "impulse_signed_bp": imp_bp,
        "drift_15_bp": drift_15_bp,
        "drift_60_bp": drift_60_bp,
        "drift_240_bp": drift_240_bp,
        "cont_15": 1.0 if drift_15_bp > 0 else 0.0,
        "cont_60": 1.0 if drift_60_bp > 0 else 0.0,
        "cont_240": 1.0 if drift_240_bp > 0 else 0.0,
    }


def _bootstrap_diff_p(a: np.ndarray, b: np.ndarray, n_iter: int = 400, seed: int = 42) -> float:
    """Two-sided bootstrap P-value for difference in means between *a* and *b*."""
    if len(a) < 8 or len(b) < 8:
        return 1.0
    rng = np.random.default_rng(seed)
    obs = abs(float(np.mean(a) - np.mean(b)))
    pooled = np.concatenate([a, b])
    na = len(a)
    hits = 0
    for _ in range(n_iter):
        perm = rng.permutation(pooled)
        diff = abs(float(np.mean(perm[:na]) - np.mean(perm[na:])))
        if diff >= obs:
            hits += 1
    return round((hits + 1) / (n_iter + 1), 4)


def _classify_reaction_signature(
    event_type: str,
    sample_n: int,
    cont_60: float,
    drift_60: float,
    placebo_cont_60: Optional[float],
    p_val: float,
) -> tuple[str, str]:
    """Assign honest reaction signature and evidence class (A/B/C/X)."""
    if sample_n < 15:
        return "LOW_SAMPLE", "C"
    if event_type == "UNSCHEDULED_SHOCK":
        if cont_60 <= 0.45 and drift_60 < -2.0:
            ev_cls = "B+" if (sample_n >= 100 and p_val <= 0.05) else "B"
            return "UNSCHEDULED_REVERT", ev_cls
        if cont_60 >= 0.55 and drift_60 > 2.0:
            return "UNSCHEDULED_DRIFT", "C+"
        return "NEUTRAL", "X"

    # Scheduled macro news (CPI / NFP / FOMC)
    if cont_60 >= 0.55 and drift_60 > 2.0:
        ev_cls = "B+" if (p_val <= 0.10 and sample_n >= 40) else "B"
        return "SCHEDULED_DRIFT", ev_cls
    if cont_60 <= 0.44 and drift_60 < -2.0:
        ev_cls = "B" if p_val <= 0.10 else "C+"
        return "SCHEDULED_WHIPSAW", ev_cls
    return "NEUTRAL", "C"


def _find_unscheduled_shocks(
    ts_arr: np.ndarray,
    close_arr: np.ndarray,
    high_arr: np.ndarray,
    low_arr: np.ndarray,
    event_dates_set: set[str],
    max_events: int = 350,
) -> list[tuple[int, str]]:
    """Detect unscheduled 5m price shocks (|ret_5m| >= 3.0 * median 5m range) on NON-macro days."""
    step = 15  # scan every 15m to ensure independent events
    n = len(ts_arr)
    candidates: list[tuple[int, str]] = []
    last_epoch = 0
    for i in range(120, n - 260, step):
        t0 = int(ts_arr[i])
        if t0 - last_epoch < 6 * 3600:  # >= 6h spacing for independence
            continue
        p0 = float(close_arr[i - 1])
        p5 = float(close_arr[i + 4])
        if p0 <= 0:
            continue
        move = abs(p5 - p0)
        base_rng = float(np.nanmedian(high_arr[i - 60: i] - low_arr[i - 60: i]))
        if base_rng <= 0:
            continue
        # 5m move >= 5.5x typical 1m range = genuine shock
        if move >= 5.5 * base_rng:
            dt_str = datetime.fromtimestamp(t0, timezone.utc).strftime("%Y-%m-%d")
            if dt_str in event_dates_set:
                continue
            candidates.append((t0, dt_str))
            last_epoch = t0
    if len(candidates) > max_events:
        stride = max(1, len(candidates) // max_events)
        candidates = candidates[::stride][:max_events]
    return candidates


def compute_news_reaction_profiles(
    store: Optional[SecondBrainStore] = None,
    symbols: Optional[list[str]] = None,
    max_unscheduled_per_symbol: int = 300,
) -> dict[str, Any]:
    """Run zero-leak historical News & Macro Reaction Speed Lab across verified 1m datasets."""
    st = store or get_brain_store()
    target_syms = symbols or list(CANONICAL_SYMBOLS)
    cal_df = load_macro_calendar()
    vix_map = load_causal_vix_map()
    vix_dates = sorted(vix_map.keys())
    vix_vals = [vix_map[d] for d in vix_dates]
    event_dates_set = set(cal_df["date"].tolist()) if not cal_df.empty else set()

    all_profiles: list[NewsReactionProfile] = []
    all_nodes: list[BrainNode] = []
    all_edges: list[BrainEdge] = []
    sample_episodes: list[TradeEpisode] = []
    audits: dict[str, Any] = {}

    for sym in target_syms:
        df, vol_audit = load_verified_m1_df(sym, stitch_live_tail=True)
        audits[sym] = vol_audit
        if df is None or not vol_audit.get("passed"):
            logger.warning("[news_reaction_lab] %s skipped: %s", sym, vol_audit)
            continue

        ts_arr = df["t"].to_numpy(dtype=np.int64)
        open_arr = df["open"].to_numpy(dtype=np.float64)
        high_arr = df["high"].to_numpy(dtype=np.float64)
        low_arr = df["low"].to_numpy(dtype=np.float64)
        close_arr = df["close"].to_numpy(dtype=np.float64)
        min_t, max_t = int(ts_arr[0]), int(ts_arr[-1])

        # 1. Scheduled macro events (CPI, NFP, FOMC)
        sym_cal = cal_df[(cal_df["ts_epoch"] >= min_t + 7200) & (cal_df["ts_epoch"] <= max_t - 18000)]

        # Pre-compute matched non-event placebo epochs (+7d / -7d same UTC minute-of-day)
        for evt_type in ("CPI", "NFP", "FOMC"):
            sub = sym_cal[sym_cal["event"] == evt_type]
            if sub.empty:
                continue
            measured: list[tuple[dict[str, float], Optional[float], str, int]] = []
            placebo_measured: list[dict[str, float]] = []

            for row in sub.itertuples(index=False):
                t0 = int(row.ts_epoch)
                dt_str = str(row.date)
                m = _measure_single_event_path(ts_arr, open_arr, high_arr, low_arr, close_arr, t0)
                if m is not None:
                    vix_prior = _causal_prior_vix(vix_dates, vix_vals, dt_str)
                    measured.append((m, vix_prior, dt_str, t0))
                # Matched placebo: exact same UTC time-of-day 7 days later (if non-event day)
                for shift_days in (7, -7):
                    pt0 = t0 + shift_days * 86400
                    pdt = datetime.fromtimestamp(pt0, timezone.utc).strftime("%Y-%m-%d")
                    if pdt in event_dates_set:
                        continue
                    pm = _measure_single_event_path(ts_arr, open_arr, high_arr, low_arr, close_arr, pt0)
                    if pm is not None:
                        placebo_measured.append(pm)
                        break

            if not measured:
                continue

            # Record recent event episodes into episodic memory for recall
            for m, vix_p, dt_str, t0 in measured[-25:]:
                ts_iso = datetime.fromtimestamp(t0, timezone.utc).isoformat()
                outcome = "WIN" if m["drift_60_bp"] > 0 else "LOSS"
                sample_episodes.append(
                    TradeEpisode(
                        id=f"news:{sym}:{evt_type}:{dt_str}",
                        episode_ts_utc=ts_iso,
                        symbol=sym,
                        source="news_event",
                        strategy_id=f"NEWS_{evt_type}",
                        direction="BUY" if m["impulse_signed_bp"] > 0 else "SELL",
                        regime="HIGH_VIX_STRESS" if (vix_p or 0) >= VIX_STRESS_THRESHOLD else "NORMAL_VIX",
                        vix_level=vix_p,
                        news_context=evt_type,
                        outcome=outcome,
                        pnl_r=round(m["drift_60_bp"] / max(10.0, m["impulse_abs_bp"]), 3),
                        pnl_bp=round(m["drift_60_bp"], 2),
                        autopsy_tag="NEWS_CONTINUATION" if outcome == "WIN" else "NEWS_WHIPSAW",
                        payload={"t50_min": m["t50_min"], "t80_min": m["t80_min"], "vol_hl_min": m["vol_hl_min"]},
                    )
                )

            p_drifts = np.array([p["drift_60_bp"] for p in placebo_measured], dtype=np.float64)
            p_cont60 = float(np.mean([p["cont_60"] for p in placebo_measured])) if placebo_measured else None
            p_drift60 = float(np.mean(p_drifts)) if len(p_drifts) else None

            buckets = {
                "ALL": [x[0] for x in measured],
                "LOW_VIX": [x[0] for x in measured if x[1] is not None and x[1] < VIX_STRESS_THRESHOLD],
                "HIGH_VIX": [x[0] for x in measured if x[1] is not None and x[1] >= VIX_STRESS_THRESHOLD],
            }
            for b_name, items in buckets.items():
                if len(items) < 8:
                    continue
                drifts60 = np.array([x["drift_60_bp"] for x in items], dtype=np.float64)
                cont60 = float(np.mean([x["cont_60"] for x in items]))
                drift60 = float(np.mean(drifts60))
                p_val = _bootstrap_diff_p(drifts60, p_drifts) if len(p_drifts) >= 8 else 1.0
                sig, ev_cls = _classify_reaction_signature(evt_type, len(items), cont60, drift60, p_cont60, p_val)

                prof = NewsReactionProfile(
                    id=f"rx:{sym}:{evt_type}:{b_name}",
                    symbol=sym,
                    event_type=evt_type,
                    vix_bucket=b_name,
                    sample_n=len(items),
                    t50_median_min=round(float(np.median([x["t50_min"] for x in items])), 1),
                    t80_median_min=round(float(np.median([x["t80_min"] for x in items])), 1),
                    vol_halflife_min=round(float(np.median([x["vol_hl_min"] for x in items])), 1),
                    impulse_5m_abs_bp=round(float(np.median([x["impulse_abs_bp"] for x in items])), 2),
                    continuation_15m_rate=round(float(np.mean([x["cont_15"] for x in items])), 4),
                    continuation_60m_rate=round(cont60, 4),
                    continuation_240m_rate=round(float(np.mean([x["cont_240"] for x in items])), 4),
                    drift_60m_bp=round(drift60, 2),
                    drift_240m_bp=round(float(np.mean([x["drift_240_bp"] for x in items])), 2),
                    placebo_cont_60m_rate=round(p_cont60, 4) if p_cont60 is not None else None,
                    placebo_drift_60m_bp=round(p_drift60, 2) if p_drift60 is not None else None,
                    bootstrap_p_val=p_val,
                    signature=sig,
                    evidence_class=ev_cls,
                    details={
                        "vol_audit_rho": vol_audit["rho"],
                        "t50_p25": round(float(np.percentile([x["t50_min"] for x in items], 25)), 1),
                        "t50_p75": round(float(np.percentile([x["t50_min"] for x in items], 75)), 1),
                    },
                )
                all_profiles.append(prof)

                if b_name == "ALL":
                    nid = f"news:{sym}:{evt_type}"
                    all_nodes.append(
                        BrainNode(
                            id=nid,
                            node_type="news_event",
                            label=f"{sym.split('.')[0]} {evt_type} Tepki ({prof.t50_median_min}dk T50)",
                            symbol=sym,
                            evidence_class=ev_cls,
                            status="ACTIVE",
                            summary=(
                                f"n={prof.sample_n}: T50={prof.t50_median_min}dk, T80={prof.t80_median_min}dk, "
                                f"vol yarı-ömrü={prof.vol_halflife_min}dk, 60dk devam=%{round(cont60*100,1)} "
                                f"(drift {prof.drift_60m_bp:+.1f}bp, imza={sig})"
                            ),
                            metrics=prof.to_dict(),
                        )
                    )
                    all_edges.append(
                        BrainEdge(
                            id=f"edge:{nid}->sym:{sym}",
                            source_id=nid,
                            target_id=f"sym:{sym}",
                            relation="TRIGGERED_BY",
                            weight=round((cont60 - 0.5) * 2.0, 3),
                            evidence_class=ev_cls,
                            sample_n=prof.sample_n,
                            win_rate=round(cont60, 4),
                            metadata={"t50_min": prof.t50_median_min, "t80_min": prof.t80_median_min},
                        )
                    )

        # 2. Unscheduled shocks (non-macro days) — direct test of ZA News-vs-Flow law
        shocks = _find_unscheduled_shocks(
            ts_arr, close_arr, high_arr, low_arr, event_dates_set, max_events=max_unscheduled_per_symbol
        )
        u_items: list[dict[str, float]] = []
        for t0, _ in shocks:
            m = _measure_single_event_path(ts_arr, open_arr, high_arr, low_arr, close_arr, t0)
            if m is not None:
                u_items.append(m)

        if len(u_items) >= 15:
            u_drifts = np.array([x["drift_60_bp"] for x in u_items], dtype=np.float64)
            u_cont60 = float(np.mean([x["cont_60"] for x in u_items]))
            u_drift60 = float(np.mean(u_drifts))
            # Compare against 0-drift random baseline via sign-flip bootstrap
            rng = np.random.default_rng(77)
            obs = abs(u_drift60)
            flips = rng.choice([-1.0, 1.0], size=(400, len(u_drifts)))
            p_val = round(float((np.sum(np.abs(np.mean(flips * u_drifts, axis=1)) >= obs) + 1) / 401.0), 4)
            sig, ev_cls = _classify_reaction_signature(
                "UNSCHEDULED_SHOCK", len(u_items), u_cont60, u_drift60, 0.50, p_val
            )
            prof = NewsReactionProfile(
                id=f"rx:{sym}:UNSCHEDULED_SHOCK:ALL",
                symbol=sym,
                event_type="UNSCHEDULED_SHOCK",
                vix_bucket="ALL",
                sample_n=len(u_items),
                t50_median_min=round(float(np.median([x["t50_min"] for x in u_items])), 1),
                t80_median_min=round(float(np.median([x["t80_min"] for x in u_items])), 1),
                vol_halflife_min=round(float(np.median([x["vol_hl_min"] for x in u_items])), 1),
                impulse_5m_abs_bp=round(float(np.median([x["impulse_abs_bp"] for x in u_items])), 2),
                continuation_15m_rate=round(float(np.mean([x["cont_15"] for x in u_items])), 4),
                continuation_60m_rate=round(u_cont60, 4),
                continuation_240m_rate=round(float(np.mean([x["cont_240"] for x in u_items])), 4),
                drift_60m_bp=round(u_drift60, 2),
                drift_240m_bp=round(float(np.mean([x["drift_240_bp"] for x in u_items])), 2),
                placebo_cont_60m_rate=0.50,
                placebo_drift_60m_bp=0.0,
                bootstrap_p_val=p_val,
                signature=sig,
                evidence_class=ev_cls,
                details={"vol_audit_rho": vol_audit["rho"], "shock_rule": "5m_move >= 5.5x_pre60m_1m_range"},
            )
            all_profiles.append(prof)

    st.upsert_news_reactions(all_profiles)
    st.upsert_nodes(all_nodes)
    st.upsert_edges(all_edges)
    st.upsert_episodes(sample_episodes)
    st.set_meta("news_reaction_audit", {"audits": audits, "profiles": len(all_profiles), "computed_at": utc_now_iso()})
    st.log_activity(
        kind="REFLECT",
        severity="positive",
        title=f"Haber Tepki Hızı Lab tamamlandı ({len(all_profiles)} profil, {len(sample_episodes)} olay)",
        detail="CPI/NFP/FOMC vs Habersiz Şok (T50/T80, vol yarı-ömrü, eşli plasebo) hacim-denetimli 1m veride hesaplandı.",
    )
    return {
        "profiles_computed": len(all_profiles),
        "episodes_recorded": len(sample_episodes),
        "volume_audits": audits,
    }


def evaluate_live_news_phase(
    symbol: str,
    store: Optional[SecondBrainStore] = None,
    now_utc: Optional[datetime] = None,
) -> dict[str, Any]:
    """Evaluate real-time news absorption phase for *symbol* using live newsfeed + calendar + T50/T80."""
    st = store or get_brain_store()
    now = now_utc or datetime.now(timezone.utc)
    profiles = st.list_news_reactions(symbol)
    by_type = {p["event_type"]: p for p in profiles if p.get("vix_bucket") == "ALL"}

    # 1. Check scheduled calendar proximity (from local calendar.csv + live economic_calendar_service)
    upcoming_or_recent: list[dict[str, Any]] = []
    cal_df = load_macro_calendar()
    if not cal_df.empty:
        now_ep = int(now.timestamp())
        win = cal_df[(cal_df["ts_epoch"] >= now_ep - 4 * 3600) & (cal_df["ts_epoch"] <= now_ep + 3 * 3600)]
        for row in win.itertuples(index=False):
            mins_since = round((now_ep - int(row.ts_epoch)) / 60.0, 1)
            upcoming_or_recent.append({"event": str(row.event), "minutes_since": mins_since})

    # 2. Check live newsfeed stories (exact `get_engine()` API + Supabase `news_stories` fallback)
    recent_stories: list[dict[str, Any]] = []
    try:
        from services.newsfeed.engine import get_engine
        eng = get_engine()
        if eng is not None and eng.buffer:
            raw_stories = eng.latest(symbol=symbol, min_relevance=60, limit=8)
            for s in raw_stories or []:
                ts_raw = s.get("first_seen_at") or s.get("display_at") or s.get("published_at")
                age_min = None
                if ts_raw:
                    try:
                        dt = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
                        age_min = round((now - dt).total_seconds() / 60.0, 1)
                    except Exception:
                        pass
                if age_min is None or age_min <= 180:
                    recent_stories.append({
                        "id": s.get("id"),
                        "title": str(s.get("headline") or "")[:160],
                        "event_type": s.get("event_type"),
                        "urgency": s.get("urgency"),
                        "relevance": s.get("relevance"),
                        "age_min": age_min,
                        "source": s.get("first_source") or s.get("first_source_name"),
                    })
    except Exception:
        pass

    # Fallback: on Mac (where NEWSFEED_ENABLED=0), read recent Railway-ingested `news_stories` from Supabase
    if not recent_stories:
        try:
            from database.supabase_client import get_supabase_client, is_db_available
            if is_db_available():
                client = get_supabase_client()
                if client is not None:
                    since_iso = (now - timedelta(hours=3)).isoformat()
                    res = (
                        client.table("news_stories")
                        .select("id,headline,first_seen_at,first_source,event_type,urgency,relevance,symbols")
                        .gte("first_seen_at", since_iso)
                        .gte("relevance", 60)
                        .order("first_seen_at", desc=True)
                        .limit(20)
                        .execute()
                    )
                    rows = (res.get("data") if isinstance(res, dict) else getattr(res, "data", None)) or []
                    for s in rows:
                        syms = s.get("symbols") or []
                        if syms and symbol not in syms:
                            continue
                        ts_raw = s.get("first_seen_at")
                        age_min = None
                        if ts_raw:
                            try:
                                dt = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
                                age_min = round((now - dt).total_seconds() / 60.0, 1)
                            except Exception:
                                pass
                        recent_stories.append({
                            "id": s.get("id"),
                            "title": str(s.get("headline") or "")[:160],
                            "event_type": s.get("event_type"),
                            "urgency": s.get("urgency"),
                            "relevance": s.get("relevance"),
                            "age_min": age_min,
                            "source": s.get("first_source"),
                        })
                        if len(recent_stories) >= 5:
                            break
        except Exception:
            pass

    phase = "CLEAR"
    active_event = None
    expected_t50 = None
    expected_t80 = None
    advice = "Aktif makro şok yok — standart kanıtlı strateji kuralları geçerli."

    for ev in upcoming_or_recent:
        ms = ev["minutes_since"]
        etype = ev["event"]
        prof = by_type.get(etype) or {}
        t50 = prof.get("t50_median_min") or 12.0
        t80 = prof.get("t80_median_min") or 32.0
        if -30.0 <= ms < 0.0:
            phase = "PRE_EVENT_CAUTION"
            active_event = etype
            expected_t50, expected_t80 = t50, t80
            advice = f"{etype} yayınına {abs(ms):.0f} dk kaldı — yeni girişleri beklet, spread açılabilir."
            break
        if 0.0 <= ms <= t80:
            phase = "SHOCK_ABSORBING"
            active_event = etype
            expected_t50, expected_t80 = t50, t80
            advice = (
                f"{etype} emilim penceresinde ({ms:.0f}. dk / beklenen T80={t80:.0f} dk). "
                "Ters yöne acele etme; emilim bitmeden giriş yapma."
            )
            break
        if t80 < ms <= 240.0:
            phase = "POST_ABSORPTION_DRIFT"
            active_event = etype
            expected_t50, expected_t80 = t50, t80
            sig = prof.get("signature") or "NEUTRAL"
            advice = f"{etype} ana emilimi tamamlandı ({ms:.0f}. dk, tarihsel imza: {sig})."
            break

    if phase == "CLEAR" and recent_stories:
        newest = recent_stories[0]
        if newest.get("age_min") is not None and newest["age_min"] <= 20:
            phase = "BREAKING_STORY_WATCH"
            active_event = "LIVE_STORY"
            expected_t50, expected_t80 = 8.0, 25.0
            advice = f"Taze haber ({newest['age_min']:.0f} dk): {newest['title'][:90]}"

    return {
        "symbol": symbol,
        "phase": phase,
        "active_event": active_event,
        "expected_t50_min": expected_t50,
        "expected_t80_min": expected_t80,
        "advice": advice,
        "recent_stories": recent_stories,
        "profiles_available": len(profiles),
        "checked_at": now.isoformat(),
    }

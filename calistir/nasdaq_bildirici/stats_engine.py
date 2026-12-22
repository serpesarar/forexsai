"""stats_engine.py — Historical Nasdaq win-rate, recent form, and post-SL recovery engine.

Combines Supabase `bot_trades` (multi-month ground truth) + recent MT5 deals +
MT5 M5 bars to compute:
  1. Per-(strategy, direction) live win rate, TP/SL counts, net PnL, and last-10 form/streak.
  2. Per-(strategy, direction) and overall Nasdaq post-SL recovery probabilities:
       - 4h window:  Entry, 50% TP, 100% TP
       - 24h window: Entry, 50% TP, 100% TP
       - 24h CLEAN recovery (before price moves another -1R past SL): 50% TP, 100% TP
       - Median recovery minutes to 50% TP and 100% TP.
  3. Merges verified research catalog metadata (`kural_katalogu.py`) when available.

Strictly read-only; zero order execution code.
"""
from __future__ import annotations

import bisect
import json
import logging
import statistics
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from context_provider import (
    DEFAULT_EXCLUDED_STRATEGIES,
    DEFAULT_MAGIC_BASE,
    is_excluded_strategy,
    is_nasdaq_symbol,
    parse_excluded_strategies,
    resolve_strategy,
)

logger = logging.getLogger("nasdaq_bildirici.stats")

WINDOW_4H_SEC = 4 * 3600
WINDOW_24H_SEC = 24 * 3600
RECENT_FORM_LEN = 10
MIN_OWN_SL_SAMPLE = 5
MIN_OWN_TP_SAMPLE = 5
POST_TP_CONT_PTS = 50.0


def _parse_iso_epoch(ts: Any) -> Optional[int]:
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        return int(ts)
    try:
        return int(datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def _is_sl_trade(trade: dict[str, Any]) -> bool:
    c = str(trade.get("comment") or "").lower()
    reason = trade.get("reason")
    return ("sl" in c) or (reason == 4)


def _is_tp_trade(trade: dict[str, Any]) -> bool:
    c = str(trade.get("comment") or "").lower()
    reason = trade.get("reason")
    return ("tp" in c) or (reason == 5)


def evaluate_post_sl_path(
    direction: str,
    entry_price: float,
    sl_close_price: float,
    tp_price: float,
    sl_epoch: int,
    bar_times: list[int],
    bars: Any,
) -> Optional[dict[str, Any]]:
    """Causally evaluate forward M5 price path strictly AFTER `sl_epoch`.

    Returns recovery flags (4h, 24h, 24h clean before another -1R adverse move)
    and minutes-to-target when reached. Returns None if geometry is invalid or
    no forward bars exist.
    """
    ds = (direction or "").upper()
    if ds not in ("BUY", "SELL"):
        return None
    if entry_price <= 0 or sl_close_price <= 0 or tp_price <= 0:
        return None
    d_sign = 1 if ds == "BUY" else -1
    if (d_sign > 0 and tp_price <= entry_price) or (d_sign < 0 and tp_price >= entry_price):
        return None
    risk = abs(entry_price - sl_close_price)
    if risk <= 0:
        return None

    idx = bisect.bisect_right(bar_times, int(sl_epoch))
    if idx >= len(bar_times):
        return None

    tp50 = entry_price + 0.5 * (tp_price - entry_price)
    stop2 = sl_close_price - d_sign * risk  # another 1R beyond SL
    t4 = int(sl_epoch) + WINDOW_4H_SEC
    t24 = int(sl_epoch) + WINDOW_24H_SEC

    entry_4h = tp50_4h = tp100_4h = False
    entry_24h = tp50_24h = tp100_24h = False
    clean_tp50_24h = clean_tp100_24h = False
    broke_2r = False
    min_to_tp50: Optional[float] = None
    min_to_tp100: Optional[float] = None

    for j in range(idx, len(bar_times)):
        bt = bar_times[j]
        if bt > t24:
            break
        b = bars[j]
        hi = float(b["high"])
        lo = float(b["low"])

        if not broke_2r:
            if (d_sign > 0 and lo <= stop2) or (d_sign < 0 and hi >= stop2):
                broke_2r = True

        hit_entry = (d_sign > 0 and hi >= entry_price) or (d_sign < 0 and lo <= entry_price)
        hit_50 = (d_sign > 0 and hi >= tp50) or (d_sign < 0 and lo <= tp50)
        hit_100 = (d_sign > 0 and hi >= tp_price) or (d_sign < 0 and lo <= tp_price)

        if bt <= t4:
            entry_4h = entry_4h or hit_entry
            tp50_4h = tp50_4h or hit_50
            tp100_4h = tp100_4h or hit_100

        entry_24h = entry_24h or hit_entry
        if hit_50:
            if not tp50_24h:
                min_to_tp50 = max(0.0, (bt - int(sl_epoch)) / 60.0)
            tp50_24h = True
            if not broke_2r:
                clean_tp50_24h = True
        if hit_100:
            if not tp100_24h:
                min_to_tp100 = max(0.0, (bt - int(sl_epoch)) / 60.0)
            tp100_24h = True
            if not broke_2r:
                clean_tp100_24h = True

    return {
        "entry_4h": entry_4h,
        "tp50_4h": tp50_4h,
        "tp100_4h": tp100_4h,
        "entry_24h": entry_24h,
        "tp50_24h": tp50_24h,
        "tp100_24h": tp100_24h,
        "clean_tp50_24h": clean_tp50_24h,
        "clean_tp100_24h": clean_tp100_24h,
        "min_to_tp50": min_to_tp50,
        "min_to_tp100": min_to_tp100,
    }


def evaluate_post_tp_path(
    direction: str,
    tp_close_price: float,
    tp_epoch: int,
    bar_times: list[int],
    bars: Any,
    cont_pts: float = POST_TP_CONT_PTS,
) -> Optional[dict[str, Any]]:
    """Causally evaluate forward M5 price path strictly AFTER a TP hit (`tp_epoch`).

    Measures whether price continues another `cont_pts` (default +50 NAS100 points/pips)
    in the trade's winning direction (UP for BUY, DOWN for SELL):
      - `cont50_4h`        : reached TP + d_sign * 50p within 4 hours
      - `cont50_24h`       : reached TP + d_sign * 50p within 24 hours
      - `clean_cont50_24h` : reached +50p BEFORE pulling back -50p against TP
      - `min_to_cont50`    : minutes elapsed from TP hit to +50p continuation
    """
    ds = (direction or "").upper()
    if ds not in ("BUY", "SELL") or tp_close_price <= 0 or cont_pts <= 0:
        return None
    d_sign = 1 if ds == "BUY" else -1
    idx = bisect.bisect_right(bar_times, int(tp_epoch))
    if idx >= len(bar_times):
        return None

    target_cont = tp_close_price + d_sign * cont_pts
    pullback_guard = tp_close_price - d_sign * cont_pts
    t4 = int(tp_epoch) + WINDOW_4H_SEC
    t24 = int(tp_epoch) + WINDOW_24H_SEC

    cont_4h = cont_24h = clean_24h = False
    pulled_back = False
    min_to_cont: Optional[float] = None

    for j in range(idx, len(bar_times)):
        bt = bar_times[j]
        if bt > t24:
            break
        b = bars[j]
        hi = float(b["high"])
        lo = float(b["low"])

        if not pulled_back:
            if (d_sign > 0 and lo <= pullback_guard) or (d_sign < 0 and hi >= pullback_guard):
                pulled_back = True

        hit_cont = (d_sign > 0 and hi >= target_cont) or (d_sign < 0 and lo <= target_cont)
        if hit_cont:
            if not cont_24h:
                min_to_cont = max(0.0, (bt - int(tp_epoch)) / 60.0)
            if bt <= t4:
                cont_4h = True
            cont_24h = True
            if not pulled_back:
                clean_24h = True

    return {
        "cont50_4h": cont_4h,
        "cont50_24h": cont_24h,
        "clean_cont50_24h": clean_24h,
        "min_to_cont50": min_to_cont,
    }


def _pct(num: int, den: int) -> Optional[float]:
    if den <= 0:
        return None
    return round(num / den * 100.0, 1)


def _compute_recent_form(outcomes: list[str], limit: int = RECENT_FORM_LEN) -> dict[str, Any]:
    """Compute recent W/L/F form and current streak from chronological outcomes ('W'/'L'/'F')."""
    tail = outcomes[-limit:]
    wins = sum(1 for x in tail if x == "W")
    losses = sum(1 for x in tail if x == "L")
    decided = wins + losses
    streak_type = ""
    streak_len = 0
    for x in reversed(outcomes):
        if x not in ("W", "L"):
            continue
        if not streak_type:
            streak_type = x
            streak_len = 1
        elif x == streak_type:
            streak_len += 1
        else:
            break
    return {
        "n": len(tail),
        "wins": wins,
        "losses": losses,
        "wr_pct": _pct(wins, decided),
        "streak": f"{streak_len}{streak_type}" if streak_len else "",
        "seq": "".join(tail),
    }


def compute_stats(
    trades: Iterable[dict[str, Any]],
    bars: Any = None,
    magic_base: int = DEFAULT_MAGIC_BASE,
    catalog_rules: Optional[dict[str, dict[str, Any]]] = None,
    generated_at_iso: Optional[str] = None,
    excluded_strategies: Any = DEFAULT_EXCLUDED_STRATEGIES,
    cont_pts: float = POST_TP_CONT_PTS,
) -> dict[str, Any]:
    """Pure computation of strategy win-rates, recent form, post-SL recovery, and post-TP +50p continuation.

    Excluded strategies (default: DECIDER, MANUEL) are omitted from both
    per-strategy stats and the overall live-bot Nasdaq baseline.
    """
    sorted_trades = sorted(trades, key=lambda t: (int(t.get("close_epoch") or 0), int(t.get("ticket") or 0)))

    bar_times: list[int] = [int(b["time"]) for b in bars] if bars is not None and len(bars) else []
    catalog = catalog_rules or {}
    excluded = parse_excluded_strategies(excluded_strategies)

    def _empty_bucket() -> dict[str, Any]:
        return {
            "n": 0, "wins": 0, "losses": 0, "flat": 0,
            "tp_n": 0, "sl_n": 0, "pnl_usd": 0.0,
            "outcomes": [],
            "sl_eval": 0,
            "entry_4h": 0, "tp50_4h": 0, "tp100_4h": 0,
            "entry_24h": 0, "tp50_24h": 0, "tp100_24h": 0,
            "clean_tp50_24h": 0, "clean_tp100_24h": 0,
            "min_tp50_list": [], "min_tp100_list": [],
            "tp_eval": 0,
            "cont50_4h": 0, "cont50_24h": 0, "clean_cont50_24h": 0,
            "min_cont50_list": [],
        }

    buckets: dict[str, dict[str, Any]] = defaultdict(_empty_bucket)
    overall = _empty_bucket()
    meta_by_key: dict[str, dict[str, str]] = {}
    included_dates: list[int] = []

    for t in sorted_trades:
        ds = str(t.get("direction") or "").upper()
        if ds not in ("BUY", "SELL"):
            continue
        prof = resolve_strategy(t.get("magic"), str(t.get("comment") or ""), magic_base=magic_base)
        if is_excluded_strategy(prof["code"], excluded):
            continue
        key = f"{prof['code']}:{ds}"
        meta_by_key[key] = prof
        if t.get("close_epoch"):
            included_dates.append(int(t["close_epoch"]))

        net = float(t.get("profit") or 0.0) + float(t.get("commission") or 0.0) + float(t.get("swap") or 0.0)
        is_tp = _is_tp_trade(t)
        is_sl = _is_sl_trade(t)
        outcome = "W" if net > 0 else ("L" if net < 0 else "F")

        sl_res = None
        if is_sl and bar_times and t.get("close_epoch"):
            sl_res = evaluate_post_sl_path(
                direction=ds,
                entry_price=float(t.get("open_price") or 0.0),
                sl_close_price=float(t.get("close_price") or 0.0),
                tp_price=float(t.get("tp") or 0.0),
                sl_epoch=int(t["close_epoch"]),
                bar_times=bar_times,
                bars=bars,
            )

        tp_res = None
        if is_tp and bar_times and t.get("close_epoch"):
            tp_res = evaluate_post_tp_path(
                direction=ds,
                tp_close_price=float(t.get("close_price") or 0.0),
                tp_epoch=int(t["close_epoch"]),
                bar_times=bar_times,
                bars=bars,
                cont_pts=cont_pts,
            )

        for b in (buckets[key], overall):
            b["n"] += 1
            b["pnl_usd"] += net
            b["outcomes"].append(outcome)
            if outcome == "W":
                b["wins"] += 1
            elif outcome == "L":
                b["losses"] += 1
            else:
                b["flat"] += 1
            if is_tp:
                b["tp_n"] += 1
            if is_sl:
                b["sl_n"] += 1
            if sl_res is not None:
                b["sl_eval"] += 1
                for fld in ("entry_4h", "tp50_4h", "tp100_4h", "entry_24h",
                            "tp50_24h", "tp100_24h", "clean_tp50_24h", "clean_tp100_24h"):
                    if sl_res[fld]:
                        b[fld] += 1
                if sl_res["min_to_tp50"] is not None:
                    b["min_tp50_list"].append(sl_res["min_to_tp50"])
                if sl_res["min_to_tp100"] is not None:
                    b["min_tp100_list"].append(sl_res["min_to_tp100"])
            if tp_res is not None:
                b["tp_eval"] += 1
                for fld in ("cont50_4h", "cont50_24h", "clean_cont50_24h"):
                    if tp_res[fld]:
                        b[fld] += 1
                if tp_res["min_to_cont50"] is not None:
                    b["min_cont50_list"].append(tp_res["min_to_cont50"])

    def _finalize(b: dict[str, Any], prof: Optional[dict[str, str]] = None) -> dict[str, Any]:
        ev = b["sl_eval"]
        tev = b["tp_eval"]
        out: dict[str, Any] = {
            "n": b["n"],
            "wins": b["wins"],
            "losses": b["losses"],
            "wr_pct": _pct(b["wins"], b["wins"] + b["losses"]),
            "tp_n": b["tp_n"],
            "sl_n": b["sl_n"],
            "pnl_usd": round(b["pnl_usd"], 2),
            "recent_form": _compute_recent_form(b["outcomes"]),
            "post_sl": {
                "sl_eval": ev,
                "entry_4h_pct": _pct(b["entry_4h"], ev),
                "tp50_4h_pct": _pct(b["tp50_4h"], ev),
                "tp100_4h_pct": _pct(b["tp100_4h"], ev),
                "entry_24h_pct": _pct(b["entry_24h"], ev),
                "tp50_24h_pct": _pct(b["tp50_24h"], ev),
                "tp100_24h_pct": _pct(b["tp100_24h"], ev),
                "clean_tp50_24h_pct": _pct(b["clean_tp50_24h"], ev),
                "clean_tp100_24h_pct": _pct(b["clean_tp100_24h"], ev),
                "median_min_tp50": round(statistics.median(b["min_tp50_list"])) if b["min_tp50_list"] else None,
                "median_min_tp100": round(statistics.median(b["min_tp100_list"])) if b["min_tp100_list"] else None,
            },
            "post_tp": {
                "tp_eval": tev,
                "cont_pts": cont_pts,
                "cont50_4h_pct": _pct(b["cont50_4h"], tev),
                "cont50_24h_pct": _pct(b["cont50_24h"], tev),
                "clean_cont50_24h_pct": _pct(b["clean_cont50_24h"], tev),
                "median_min_cont50": round(statistics.median(b["min_cont50_list"])) if b["min_cont50_list"] else None,
            },
        }
        if prof:
            out["code"] = prof["code"]
            out["label"] = prof["label"]
            rid = prof.get("rule_id") or ""
            if rid and rid in catalog:
                r = catalog[rid]
                out["catalog"] = {
                    "rule_id": rid,
                    "isabet": r.get("isabet"),
                    "n": r.get("n"),
                    "ort": r.get("ort"),
                    "sinif": r.get("sinif"),
                    "sl": r.get("sl"),
                    "tp": r.get("tp"),
                    "tutus": r.get("tutus"),
                    "dusus": r.get("dusus"),
                }
        return out

    strategies_out: dict[str, dict[str, Any]] = {}
    for k, b in buckets.items():
        strategies_out[k] = _finalize(b, meta_by_key.get(k))

    # Also ensure every Nasdaq catalog rule has an entry even before its first live trade.
    for rid, r in catalog.items():
        txt = (rid + " " + str(r.get("ad") or "") + " " + str(r.get("kanit") or "")).upper()
        if any(h in txt for h in ("NDX", "NAS100", "C3B", "CAPREV", "ORB", "CEKIC", "KSG", "AYSONU", "KORKU", "SOMA_E2_NDX")):
            for ds in ("BUY", "SELL"):
                key = f"{rid}:{ds}"
                if key not in strategies_out and (ds == "BUY" or rid == "AYSONU_SON"):
                    strategies_out[key] = _finalize(
                        _empty_bucket(),
                        {"code": rid, "label": str(r.get("ad") or rid), "rule_id": rid},
                    )

    return {
        "version": 2,
        "generated_at": generated_at_iso or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "excluded_strategies": sorted(excluded),
        "total_trades": overall["n"],
        "date_from": datetime.fromtimestamp(min(included_dates), tz=timezone.utc).strftime("%Y-%m-%d") if included_dates else None,
        "date_to": datetime.fromtimestamp(max(included_dates), tz=timezone.utc).strftime("%Y-%m-%d") if included_dates else None,
        "overall": _finalize(overall),
        "strategies": strategies_out,
    }


def lookup_strategy_stats(stats_cache: dict[str, Any], code: str, direction: str) -> dict[str, Any]:
    """Return strategy stats dict plus `overall` fallback baseline for both post-SL and post-TP."""
    key = f"{code}:{(direction or '').upper()}"
    strat = (stats_cache.get("strategies") or {}).get(key)
    overall = stats_cache.get("overall") or {}
    return {
        "key": key,
        "strategy": strat,
        "overall": overall,
        "use_own_post_sl": bool(strat and (strat.get("post_sl") or {}).get("sl_eval", 0) >= MIN_OWN_SL_SAMPLE),
        "use_own_post_tp": bool(strat and (strat.get("post_tp") or {}).get("tp_eval", 0) >= MIN_OWN_TP_SAMPLE),
        "generated_at": stats_cache.get("generated_at"),
    }


def fetch_supabase_nasdaq_trades(supabase_url: str, supabase_key: str) -> list[dict[str, Any]]:
    """Load all closed NDX.INDX trades from Supabase `bot_trades` (paginated)."""
    if not supabase_url or not supabase_key:
        return []
    try:
        from supabase import create_client  # type: ignore
    except ImportError:
        logger.warning("supabase package not installed — falling back to MT5 history only")
        return []
    try:
        sb = create_client(supabase_url, supabase_key)
        out: list[dict[str, Any]] = []
        offset = 0
        while True:
            res = (
                sb.table("bot_trades")
                .select("ticket,magic,direction,volume,open_price,close_price,sl,tp,profit,commission,swap,comment,open_time,close_time,raw")
                .eq("normalized_symbol", "NDX.INDX")
                .range(offset, offset + 999)
                .execute()
            )
            batch = res.data or []
            for r in batch:
                out.append({
                    "ticket": int(r.get("ticket") or 0),
                    "position_id": (r.get("raw") or {}).get("position_id"),
                    "magic": int(r["magic"]) if r.get("magic") is not None else 0,
                    "direction": str(r.get("direction") or "").upper(),
                    "volume": float(r.get("volume") or 0.0),
                    "open_price": float(r.get("open_price") or 0.0),
                    "close_price": float(r.get("close_price") or 0.0),
                    "sl": float(r.get("sl") or 0.0),
                    "tp": float(r.get("tp") or 0.0),
                    "profit": float(r.get("profit") or 0.0),
                    "commission": float(r.get("commission") or 0.0),
                    "swap": float(r.get("swap") or 0.0),
                    "comment": str(r.get("comment") or ""),
                    "close_epoch": _parse_iso_epoch(r.get("close_time")),
                    "reason": (r.get("raw") or {}).get("reason"),
                })
            if len(batch) < 1000:
                break
            offset += 1000
        return out
    except Exception as exc:
        logger.warning("Supabase bot_trades fetch failed: %s", exc)
        return []


def fetch_mt5_nasdaq_trades(mt5: Any, days: int = 180) -> list[dict[str, Any]]:
    """Load recent closed Nasdaq deals from MT5 history (catches trades not yet synced to DB)."""
    try:
        now = datetime.now(timezone.utc) + timedelta(hours=6)
        frm = now - timedelta(days=days)
        deals = mt5.history_deals_get(frm, now) or []
        orders = mt5.history_orders_get(frm, now) or []
    except Exception as exc:
        logger.warning("MT5 history fetch failed: %s", exc)
        return []

    in_by_pos: dict[int, Any] = {}
    out_deals: list[Any] = []
    for d in deals:
        if not is_nasdaq_symbol(getattr(d, "symbol", "")):
            continue
        if getattr(d, "entry", None) == getattr(mt5, "DEAL_ENTRY_IN", 0):
            pid = int(getattr(d, "position_id", 0))
            if pid not in in_by_pos or d.time < in_by_pos[pid].time:
                in_by_pos[pid] = d
        elif getattr(d, "entry", None) == getattr(mt5, "DEAL_ENTRY_OUT", 1):
            out_deals.append(d)

    sltp_by_pos: dict[int, tuple[float, float]] = {}
    for o in orders:
        pid = int(getattr(o, "position_id", 0))
        if pid and pid not in sltp_by_pos and (getattr(o, "sl", 0) or getattr(o, "tp", 0)):
            sltp_by_pos[pid] = (float(getattr(o, "sl", 0) or 0.0), float(getattr(o, "tp", 0) or 0.0))

    rows: list[dict[str, Any]] = []
    for d in out_deals:
        pid = int(getattr(d, "position_id", 0))
        ind = in_by_pos.get(pid)
        sl_p, tp_p = sltp_by_pos.get(pid, (0.0, 0.0))
        rows.append({
            "ticket": int(d.ticket),
            "position_id": pid,
            "magic": int(getattr(d, "magic", 0) or 0),
            "direction": "SELL" if int(getattr(d, "type", 0)) == 0 else "BUY",
            "volume": float(getattr(d, "volume", 0.0) or 0.0),
            "open_price": float(getattr(ind, "price", 0.0) or 0.0) if ind else 0.0,
            "close_price": float(getattr(d, "price", 0.0) or 0.0),
            "sl": sl_p,
            "tp": tp_p,
            "profit": float(getattr(d, "profit", 0.0) or 0.0),
            "commission": float(getattr(d, "commission", 0.0) or 0.0),
            "swap": float(getattr(d, "swap", 0.0) or 0.0),
            "comment": str(getattr(d, "comment", "") or ""),
            "close_epoch": int(getattr(d, "time", 0) or 0),
            "reason": getattr(d, "reason", None),
        })
    return rows


def merge_trades(sb_trades: list[dict[str, Any]], mt5_trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate Supabase and MT5 deals by ticket (MT5 supplements missing recent deals)."""
    by_ticket: dict[int, dict[str, Any]] = {}
    for r in sb_trades:
        tck = int(r.get("ticket") or 0)
        if tck:
            by_ticket[tck] = r
    for r in mt5_trades:
        tck = int(r.get("ticket") or 0)
        if not tck:
            continue
        if tck not in by_ticket:
            by_ticket[tck] = r
        else:
            # Fill missing open_price/sl/tp if Supabase row lacked them
            cur = by_ticket[tck]
            for fld in ("open_price", "sl", "tp"):
                if not cur.get(fld) and r.get(fld):
                    cur[fld] = r[fld]
    return list(by_ticket.values())


def save_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, ensure_ascii=False, indent=2)
    tmp = path.with_suffix(path.suffix + ".tmp")
    for _ in range(3):
        try:
            tmp.write_text(data, encoding="utf-8")
            tmp.replace(path)
            return
        except OSError:
            time.sleep(0.15)
    path.write_text(data, encoding="utf-8")


def refresh_stats_cache(
    mt5: Any,
    symbol: str,
    cache_path: Path,
    supabase_url: str = "",
    supabase_key: str = "",
    magic_base: int = DEFAULT_MAGIC_BASE,
    catalog_rules: Optional[dict[str, dict[str, Any]]] = None,
    excluded_strategies: Any = DEFAULT_EXCLUDED_STRATEGIES,
) -> dict[str, Any]:
    """Pull Supabase + MT5 history + M5 bars, compute stats, and persist atomically."""
    sb_rows = fetch_supabase_nasdaq_trades(supabase_url, supabase_key)
    mt5_rows = fetch_mt5_nasdaq_trades(mt5, days=180) if mt5 is not None else []
    merged = merge_trades(sb_rows, mt5_rows)

    bars = None
    if mt5 is not None:
        try:
            bars = mt5.copy_rates_from_pos(symbol, getattr(mt5, "TIMEFRAME_M5", 5), 0, 95000)
        except Exception as exc:
            logger.warning("MT5 M5 bar pull failed for %s: %s", symbol, exc)

    stats = compute_stats(
        trades=merged,
        bars=bars,
        magic_base=magic_base,
        catalog_rules=catalog_rules,
        excluded_strategies=excluded_strategies,
    )
    save_json_atomic(cache_path, stats)
    logger.info(
        "Stats cache refreshed (bot-only, excluded=%s): %d trades (sb=%d, mt5=%d), %d SL / %d TP evaluated",
        stats.get("excluded_strategies"),
        stats["total_trades"], len(sb_rows), len(mt5_rows),
        (stats.get("overall") or {}).get("post_sl", {}).get("sl_eval", 0),
        (stats.get("overall") or {}).get("post_tp", {}).get("tp_eval", 0),
    )
    return stats


def load_stats_cache(cache_path: Path) -> dict[str, Any]:
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return {"version": 1, "total_trades": 0, "overall": {}, "strategies": {}}

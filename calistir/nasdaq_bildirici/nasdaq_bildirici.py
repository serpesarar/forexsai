"""nasdaq_bildirici.py — Read-only instant MT5 Nasdaq (NAS100) trade & post-SL notifier.

Strictly READ-ONLY: zero order_send / order_check / trade modification calls.
Connects to the bot's Pepperstone MT5 terminal using `yeni deneme/config.py`'s
`MT5_TERMINAL_PATH`, watches all NAS100 positions every 2 seconds, and dispatches
rich Turkish notifications to ntfy + Telegram:
  - A: Instant Trade Open alert (entry, SL, TP, 50% TP, live WR, catalog proof,
       post-SL 4h/24h/clean recovery probabilities)
  - B: Instant Trade Close alert (TP / SL / other + post-SL target watchlist) +
       automatic stats refresh every 6 hours from Supabase `bot_trades` + MT5 M5
  - C: Live 24h Post-SL Recovery tracker (instant alerts when an SL'd trade's
       price bounces to 50% TP and Full TP, noting whether -1R was breached first) +
       daily NY-close (16:15 ET) summary + multi-channel dispatcher (ntfy + Telegram)
  - D: Market context enrichment (spot-nowcast VIX regime, NY session / TQ quality,
       per-strategy last-10 hot/cold form & streak)

Runtime files live under `%LOCALAPPDATA%\\nasdaq_bildirici\\` (outside OneDrive).
Graceful stop: create `calistir/nasdaq_bildirici/NASDAQ_BILDIRICI_DURDUR`.

CLI:
    python nasdaq_bildirici.py                 # run live daemon
    python nasdaq_bildirici.py --test          # refresh stats + send live test alert
    python nasdaq_bildirici.py --refresh-stats # refresh stats cache & print summary
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from channels import MultiChannelDispatcher, build_dispatcher_from_settings  # noqa: E402
from context_provider import (  # noqa: E402
    DEFAULT_EXCLUDED_STRATEGIES,
    DEFAULT_MAGIC_BASE,
    NY_TZ,
    VixContextCache,
    is_excluded_strategy,
    is_nasdaq_symbol,
    load_catalog_rules,
    parse_excluded_strategies,
    resolve_strategy,
    session_time_quality,
)
from formatter import (  # noqa: E402
    format_close_alert,
    format_daily_summary,
    format_open_alert,
    format_sl_recovery_alert,
    format_test_alert,
)
from stats_engine import (  # noqa: E402
    load_stats_cache,
    lookup_strategy_stats,
    refresh_stats_cache,
    save_json_atomic,
)

DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or HERE) / "nasdaq_bildirici"
LOG_FILE = DATA_DIR / "nasdaq_bildirici_log.jsonl"
STATE_FILE = DATA_DIR / "state.json"
STATS_CACHE_FILE = DATA_DIR / "stats_cache.json"
LOCK_FILE = DATA_DIR / "nasdaq_bildirici.lock"
OFF_FILE = HERE / "NASDAQ_BILDIRICI_DURDUR"

POLL_SECONDS = 2.0
HEARTBEAT_SECONDS = 60.0
STATS_REFRESH_SECONDS = 6 * 3600.0
RECONNECT_SECONDS = 30.0
SL_WATCH_TTL_SECONDS = 24 * 3600.0
DAILY_SUMMARY_NY_HOUR = 16
DAILY_SUMMARY_NY_MINUTE = 15
DEFAULT_PANEL_URL = ""


def _as_bool(val: Any, default: bool = False) -> bool:
    if val is None or val == "":
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("1", "true", "yes", "on", "evet")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("nasdaq_bildirici")


# ── Single-instance OS lock ─────────────────────────────────────────────────

_LOCK_HANDLE = None


def acquire_single_instance_lock(lock_path: Path = LOCK_FILE) -> bool:
    """Acquire non-blocking exclusive OS lock so duplicate instances cannot double-notify."""
    global _LOCK_HANDLE
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    f = lock_path.open("a+b")
    try:
        if sys.platform == "win32":
            import msvcrt  # type: ignore
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl  # type: ignore
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        f.seek(0)
        f.truncate()
        f.write(f"{os.getpid()}\n".encode("ascii"))
        f.flush()
        _LOCK_HANDLE = f
        return True
    except OSError:
        try:
            f.close()
        except OSError:
            pass
        return False


# ── Config & secret loading (never prints values) ───────────────────────────

def _load_py_module(path: Path, name: str) -> Any:
    if not path.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location(name, str(path))
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception as exc:
        log.warning("Modül yüklenemedi (%s): %s", path.name, exc)
        return None


def load_settings(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Merge settings cleanly: env vars > agent_config.py > yeni deneme/config.py > defaults."""
    bot_cfg = _load_py_module(repo_root / "yeni deneme" / "config.py", "_nb_bot_cfg")
    agent_cfg = _load_py_module(repo_root / "remote_agent" / "agent_config.py", "_nb_agent_cfg")

    def _pick(*names: str, default: Any = "") -> Any:
        for n in names:
            ev = os.environ.get(n)
            if ev is not None and str(ev).strip() != "":
                return ev.strip()
        for src in (agent_cfg, bot_cfg):
            if src is None:
                continue
            for n in names:
                if hasattr(src, n):
                    val = getattr(src, n)
                    if val is not None and str(val).strip() != "":
                        return val
        return default

    sym_map = getattr(bot_cfg, "SYMBOL_MAP", None) or {}
    nas_sym = str(_pick("NASDAQ_MT5_SYMBOL", default=sym_map.get("NDX.INDX", "NAS100")))
    return {
        "NASDAQ_SYMBOL": nas_sym,
        "MAGIC_NUMBER": int(_pick("MAGIC_NUMBER", default=DEFAULT_MAGIC_BASE)),
        "MT5_TERMINAL_PATH": str(_pick("MT5_TERMINAL_PATH", default="")),
        "MT5_ACCOUNT": int(_pick("MT5_ACCOUNT", default=0) or 0),
        "SUPABASE_URL": str(_pick("SUPABASE_URL", default="")),
        "SUPABASE_KEY": str(_pick("SUPABASE_SERVICE_KEY", "SUPABASE_KEY", default="")),
        "FOREXSAI_API": str(_pick("FOREXSAI_API", default="")),
        "PANEL_URL": str(_pick("NASDAQ_PANEL_URL", default=DEFAULT_PANEL_URL)),
        "NTFY_TOPIC": str(_pick("NASDAQ_NTFY_TOPIC", "NTFY_TOPIC", default="")),
        "NTFY_URL": str(_pick("NASDAQ_NTFY_URL", "NTFY_URL", default="https://ntfy.sh")),
        "NTFY_TOKEN": str(_pick("NASDAQ_NTFY_TOKEN", "NTFY_TOKEN", default="")),
        "TELEGRAM_BOT_TOKEN": str(_pick("NASDAQ_TELEGRAM_BOT_TOKEN", "TELEGRAM_BOT_TOKEN", default="")),
        "TELEGRAM_CHAT_ID": _pick("NASDAQ_TELEGRAM_CHAT_ID", "TELEGRAM_CHAT_ID", default=""),
        "MIN_LOT": float(_pick("NASDAQ_NOTIFY_MIN_LOT", default=0.0) or 0.0),
        "EXCLUDED_STRATEGIES": parse_excluded_strategies(_pick("NASDAQ_EXCLUDED_STRATEGIES", default=None)),
        "NOTIFY_CLOSE": _as_bool(_pick("NASDAQ_NOTIFY_CLOSE", default=False), default=False),
        "NOTIFY_SL_RECOVERY": _as_bool(_pick("NASDAQ_NOTIFY_SL_RECOVERY", default=False), default=False),
        "NOTIFY_DAILY_SUMMARY": _as_bool(_pick("NASDAQ_NOTIFY_DAILY_SUMMARY", default=False), default=False),
    }


def jlog(event: str, log_path: Path = LOG_FILE, **kw: Any) -> None:
    """Append structured JSONL event for watchdog freshness and auditability."""
    rec = {"ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event, **kw}
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    except OSError as exc:
        log.error("JSONL yazılamadı: %s", exc)


# ── Pure-logic Watcher Engine (fully unit-testable with fake MT5) ───────────

def _default_state() -> dict[str, Any]:
    return {
        "initialized": False,
        "known_positions": {},
        "sl_watches": {},
        "daily_ledgers": {},
        "last_summary_ny_date": "",
    }


def load_state(path: Path = STATE_FILE) -> dict[str, Any]:
    st = _default_state()
    if not path.exists():
        return st
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            st.update(raw)
    except Exception as exc:
        log.warning("state okunamadı, sıfırdan başlıyor: %s", exc)
    return st


def _pos_to_dict(p: Any, magic_base: int) -> dict[str, Any]:
    pos_type = int(getattr(p, "type", 0))
    direction = "BUY" if pos_type == 0 else "SELL"
    magic = int(getattr(p, "magic", 0) or 0)
    comment = str(getattr(p, "comment", "") or "")
    strat = resolve_strategy(magic, comment, magic_base=magic_base)
    return {
        "ticket": int(p.ticket),
        "symbol": str(getattr(p, "symbol", "NAS100")),
        "direction": direction,
        "lot": float(getattr(p, "volume", 0.0) or 0.0),
        "entry": float(getattr(p, "price_open", 0.0) or 0.0),
        "sl": float(getattr(p, "sl", 0.0) or 0.0),
        "tp": float(getattr(p, "tp", 0.0) or 0.0),
        "magic": magic,
        "comment": comment,
        "strategy_code": strat["code"],
        "strategy_label": strat["label"],
        "opened_seen_ts": time.time(),
    }


def _classify_close_reason(comment: str, mt5_reason: Any, close_price: float,
                           sl: float, tp: float, direction: str) -> str:
    c = (comment or "").lower()
    if mt5_reason == 5 or "[tp" in c or " tp" in c or c.startswith("tp"):
        return "tp"
    if mt5_reason == 4 or "[sl" in c or " sl" in c or c.startswith("sl"):
        return "sl"
    # Fallback by proximity when broker comment is blank
    if tp > 0 and close_price > 0 and abs(close_price - tp) <= max(2.0, abs(tp - sl) * 0.03 if sl > 0 else 2.0):
        return "tp"
    if sl > 0 and close_price > 0 and abs(close_price - sl) <= max(2.0, abs(tp - sl) * 0.03 if tp > 0 else 2.0):
        return "sl"
    return "other"


class NasdaqWatcher:
    """Stateful read-only watcher coordinating open/close alerts, 24h SL watches & daily summary."""

    def __init__(
        self,
        mt5: Any,
        dispatcher: MultiChannelDispatcher,
        vix_cache: VixContextCache,
        stats_cache: dict[str, Any],
        settings: dict[str, Any],
        state_path: Path = STATE_FILE,
        log_path: Path = LOG_FILE,
        now_utc_fn: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.mt5 = mt5
        self.dispatcher = dispatcher
        self.vix_cache = vix_cache
        self.stats_cache = stats_cache
        self.settings = settings
        self.state_path = state_path
        self.log_path = log_path
        self.now_utc_fn = now_utc_fn
        self.magic_base = int(settings.get("MAGIC_NUMBER", DEFAULT_MAGIC_BASE))
        self.min_lot = float(settings.get("MIN_LOT", 0.0) or 0.0)
        self.excluded_strategies = parse_excluded_strategies(settings.get("EXCLUDED_STRATEGIES"))
        self.notify_close = _as_bool(settings.get("NOTIFY_CLOSE"), default=False)
        self.notify_sl_recovery = _as_bool(settings.get("NOTIFY_SL_RECOVERY"), default=False)
        self.notify_daily_summary = _as_bool(settings.get("NOTIFY_DAILY_SUMMARY"), default=False)
        self.panel_url = str(settings.get("PANEL_URL") or DEFAULT_PANEL_URL)
        self.nas_symbol = str(settings.get("NASDAQ_SYMBOL") or "NAS100")
        self.state = load_state(state_path)
        watches = self.state.get("sl_watches") or {}
        if not self.notify_sl_recovery and watches:
            self.state["sl_watches"] = {}
            self._save()
        else:
            pruned = [k for k, w in watches.items() if is_excluded_strategy(w.get("strategy_code", ""), self.excluded_strategies)]
            for k in pruned:
                watches.pop(k, None)
            if pruned:
                self._save()

    def _save(self) -> None:
        save_json_atomic(self.state_path, self.state)

    def _today_ledger(self, ny_date: str) -> dict[str, Any]:
        ledgers = self.state.setdefault("daily_ledgers", {})
        if ny_date not in ledgers:
            ledgers[ny_date] = {
                "opened": 0,
                "closed": [],
                "sl_rec_tp50": 0,
                "sl_rec_tp100": 0,
                "sl_rec_clean": 0,
            }
        # Prune ledgers older than 14 days
        if len(ledgers) > 14:
            for old_k in sorted(ledgers.keys())[:-14]:
                ledgers.pop(old_k, None)
        return ledgers[ny_date]

    def _lookup_close_deal(self, ticket: int) -> Optional[dict[str, Any]]:
        try:
            deals = self.mt5.history_deals_get(position=int(ticket)) or []
        except Exception as exc:
            log.warning("history_deals_get(position=%s) hata: %s", ticket, exc)
            return None
        outs = [d for d in deals if getattr(d, "entry", None) == getattr(self.mt5, "DEAL_ENTRY_OUT", 1)]
        if not outs:
            return None
        last = max(outs, key=lambda d: int(getattr(d, "time", 0) or 0))
        net = sum(
            float(getattr(d, "profit", 0.0) or 0.0)
            + float(getattr(d, "commission", 0.0) or 0.0)
            + float(getattr(d, "swap", 0.0) or 0.0)
            for d in outs
        )
        return {
            "close_price": float(getattr(last, "price", 0.0) or 0.0),
            "net_usd": round(net, 2),
            "comment": str(getattr(last, "comment", "") or ""),
            "mt5_reason": getattr(last, "reason", None),
            "close_epoch": int(getattr(last, "time", 0) or 0),
        }

    def _create_sl_watch(self, pos: dict[str, Any], close_price: float, now_ts: float) -> Optional[dict[str, Any]]:
        entry = float(pos.get("entry") or 0.0)
        tp = float(pos.get("tp") or 0.0)
        direction = str(pos.get("direction") or "BUY").upper()
        d_sign = 1 if direction == "BUY" else -1
        if entry <= 0 or tp <= 0 or close_price <= 0:
            return None
        if (d_sign > 0 and tp <= entry) or (d_sign < 0 and tp >= entry):
            return None
        risk = abs(entry - close_price)
        if risk <= 0:
            return None
        tp50 = entry + 0.5 * (tp - entry)
        stop2 = close_price - d_sign * risk
        return {
            "ticket": pos["ticket"],
            "symbol": pos["symbol"],
            "direction": direction,
            "strategy_code": pos["strategy_code"],
            "strategy_label": pos["strategy_label"],
            "entry": entry,
            "sl_close_price": close_price,
            "tp50": round(tp50, 2),
            "tp100": round(tp, 2),
            "risk": round(risk, 2),
            "stop2": round(stop2, 2),
            "sl_ts_utc": now_ts,
            "expires_ts_utc": now_ts + SL_WATCH_TTL_SECONDS,
            "broke_2r": False,
            "hit_entry": False,
            "hit_tp50": False,
            "hit_tp100": False,
            "max_adverse_pts": 0.0,
            "max_favorable_pts": 0.0,
        }

    def step(self) -> dict[str, int]:
        """Execute one 2-second monitoring cycle. Returns event counts."""
        counts = {"opened": 0, "closed": 0, "sl_rec": 0, "summary": 0}
        now_dt = self.now_utc_fn()
        now_ts = now_dt.timestamp()
        sess = session_time_quality(now_dt)
        ny_date = sess["ny_date"]

        raw_positions = self.mt5.positions_get()
        if raw_positions is None:
            raise ConnectionError(f"mt5.positions_get None: {getattr(self.mt5, 'last_error', lambda: '?')()}")

        live_nas: dict[str, dict[str, Any]] = {}
        for p in raw_positions:
            if not is_nasdaq_symbol(getattr(p, "symbol", "")):
                continue
            pd = _pos_to_dict(p, self.magic_base)
            live_nas[str(pd["ticket"])] = pd

        known: dict[str, dict[str, Any]] = self.state.setdefault("known_positions", {})
        dirty = False

        # First-ever launch: hydrate silently so existing open positions don't spam.
        if not self.state.get("initialized"):
            for tk, pd in live_nas.items():
                known[tk] = pd
            self.state["initialized"] = True
            self._save()
            jlog("hydrated", self.log_path, open_nas=len(live_nas))
            return counts

        # 1. Detect newly opened positions (Feature A + D — live bot NAS100 only)
        for tk, pd in live_nas.items():
            if tk in known:
                # Preserve original planned SL/TP even if trade_manager later modifies them!
                continue
            known[tk] = pd
            dirty = True
            if is_excluded_strategy(pd["strategy_code"], self.excluded_strategies):
                jlog("open_filtered_strategy", self.log_path, ticket=pd["ticket"],
                     code=pd["strategy_code"], lot=pd["lot"])
                continue
            if pd["lot"] < self.min_lot:
                jlog("open_filtered_lot", self.log_path, ticket=pd["ticket"], lot=pd["lot"], min_lot=self.min_lot)
                continue
            strat = resolve_strategy(pd["magic"], pd["comment"], self.magic_base)
            stats_lu = lookup_strategy_stats(self.stats_cache, strat["code"], pd["direction"])
            vix_ctx = self.vix_cache.get()
            payload = format_open_alert(pd, strat, stats_lu, vix_ctx, sess, panel_url=self.panel_url)
            res = self.dispatcher.send_all(payload)
            counts["opened"] += 1
            self._today_ledger(ny_date)["opened"] += 1
            jlog("trade_open", self.log_path, ticket=pd["ticket"], code=strat["code"],
                 direction=pd["direction"], entry=pd["entry"], sl=pd["sl"], tp=pd["tp"],
                 lot=pd["lot"], delivery=res)

        # 2. Detect closed positions (Feature B — live bot NAS100 only)
        for tk in list(known.keys()):
            if tk in live_nas:
                continue
            pos = known.pop(tk)
            dirty = True
            if is_excluded_strategy(pos.get("strategy_code", ""), self.excluded_strategies):
                jlog("close_filtered_strategy", self.log_path, ticket=pos["ticket"], code=pos.get("strategy_code"))
                continue
            deal = self._lookup_close_deal(int(pos["ticket"]))
            if deal is None:
                jlog("trade_close_no_deal", self.log_path, ticket=pos["ticket"], code=pos.get("strategy_code"))
                continue
            reason = _classify_close_reason(
                deal["comment"], deal["mt5_reason"], deal["close_price"],
                float(pos.get("sl") or 0.0), float(pos.get("tp") or 0.0), str(pos.get("direction") or "BUY"),
            )
            hold_min = max(0.0, (now_ts - float(pos.get("opened_seen_ts") or now_ts)) / 60.0)
            strat = {"code": pos["strategy_code"], "label": pos["strategy_label"]}
            stats_lu = lookup_strategy_stats(self.stats_cache, strat["code"], pos["direction"])

            sl_watch = None
            if reason == "sl" and self.notify_sl_recovery:
                sl_watch = self._create_sl_watch(pos, deal["close_price"], now_ts)
                if sl_watch is not None:
                    self.state.setdefault("sl_watches", {})[tk] = sl_watch

            d_sign = 1 if pos["direction"] == "BUY" else -1
            pts = (deal["close_price"] - float(pos["entry"])) * d_sign if pos.get("entry") else 0.0
            trade_rec = {
                **pos,
                "close_price": deal["close_price"],
                "net_usd": deal["net_usd"],
                "close_reason": reason,
                "hold_min": hold_min,
            }
            counts["closed"] += 1
            if self.notify_close and pos["lot"] >= self.min_lot:
                payload = format_close_alert(trade_rec, strat, stats_lu, sl_watch=sl_watch, panel_url=self.panel_url)
                res = self.dispatcher.send_all(payload)
                jlog("trade_close", self.log_path, ticket=pos["ticket"], code=strat["code"],
                     direction=pos["direction"], reason=reason, pts=round(pts, 1),
                     net_usd=deal["net_usd"], sl_watch=bool(sl_watch), delivery=res)
            else:
                jlog("trade_close_silent", self.log_path, ticket=pos["ticket"], code=strat["code"],
                     direction=pos["direction"], reason=reason, pts=round(pts, 1), net_usd=deal["net_usd"])

            self._today_ledger(ny_date)["closed"].append({
                "ticket": pos["ticket"],
                "code": strat["code"],
                "direction": pos["direction"],
                "reason": reason,
                "pts": round(pts, 1),
                "net_usd": deal["net_usd"],
            })

        # 3. Monitor active 24h Post-SL Recovery watches (opt-in only; disabled by default)
        watches: dict[str, dict[str, Any]] = self.state.setdefault("sl_watches", {})
        if self.notify_sl_recovery and watches:
            ticks_by_sym: dict[str, Any] = {}
            for wtk in list(watches.keys()):
                w = watches[wtk]
                if now_ts >= float(w.get("expires_ts_utc") or 0.0):
                    watches.pop(wtk, None)
                    dirty = True
                    jlog("sl_watch_expired", self.log_path, ticket=w.get("ticket"),
                         hit_tp50=w.get("hit_tp50"), hit_tp100=w.get("hit_tp100"))
                    continue
                wsym = str(w.get("symbol") or self.nas_symbol)
                if wsym not in ticks_by_sym:
                    ticks_by_sym[wsym] = self.mt5.symbol_info_tick(wsym)
                tk_info = ticks_by_sym[wsym]
                if tk_info is None:
                    continue
                direction = str(w.get("direction") or "BUY").upper()
                d_sign = 1 if direction == "BUY" else -1
                px = float(tk_info.bid) if d_sign > 0 else float(tk_info.ask)
                if px <= 0:
                    continue

                sl_p = float(w["sl_close_price"])
                fav = (px - sl_p) * d_sign
                adv = (sl_p - px) * d_sign
                if adv > float(w.get("max_adverse_pts") or 0.0):
                    w["max_adverse_pts"] = round(adv, 1)
                    dirty = True
                if fav > float(w.get("max_favorable_pts") or 0.0):
                    w["max_favorable_pts"] = round(fav, 1)
                    dirty = True

                stop2 = float(w["stop2"])
                if not w.get("broke_2r") and ((d_sign > 0 and px <= stop2) or (d_sign < 0 and px >= stop2)):
                    w["broke_2r"] = True
                    dirty = True

                entry_p = float(w["entry"])
                if not w.get("hit_entry") and ((d_sign > 0 and px >= entry_p) or (d_sign < 0 and px <= entry_p)):
                    w["hit_entry"] = True
                    dirty = True

                elapsed_min = max(0.0, (now_ts - float(w["sl_ts_utc"])) / 60.0)
                tp50 = float(w["tp50"])
                tp100 = float(w["tp100"])

                if not w.get("hit_tp50") and ((d_sign > 0 and px >= tp50) or (d_sign < 0 and px <= tp50)):
                    w["hit_tp50"] = True
                    dirty = True
                    counts["sl_rec"] += 1
                    self._today_ledger(ny_date)["sl_rec_tp50"] += 1
                    payload = format_sl_recovery_alert(w, "tp50", px, elapsed_min, panel_url=self.panel_url)
                    res = self.dispatcher.send_all(payload)
                    jlog("sl_recovery_tp50", self.log_path, ticket=w["ticket"], price=px,
                         elapsed_min=round(elapsed_min, 1), broke_2r=w["broke_2r"], delivery=res)

                if not w.get("hit_tp100") and ((d_sign > 0 and px >= tp100) or (d_sign < 0 and px <= tp100)):
                    w["hit_tp100"] = True
                    dirty = True
                    counts["sl_rec"] += 1
                    led = self._today_ledger(ny_date)
                    led["sl_rec_tp100"] += 1
                    if not w.get("broke_2r"):
                        led["sl_rec_clean"] += 1
                    payload = format_sl_recovery_alert(w, "tp100", px, elapsed_min, panel_url=self.panel_url)
                    res = self.dispatcher.send_all(payload)
                    jlog("sl_recovery_tp100", self.log_path, ticket=w["ticket"], price=px,
                         elapsed_min=round(elapsed_min, 1), broke_2r=w["broke_2r"], delivery=res)
                    watches.pop(wtk, None)

        # 4. Daily End-of-NY-Session Summary (opt-in only; disabled by default)
        ny_now = now_dt.astimezone(NY_TZ)
        if (
            self.notify_daily_summary
            and ny_now.weekday() < 5
            and (ny_now.hour * 60 + ny_now.minute) >= (DAILY_SUMMARY_NY_HOUR * 60 + DAILY_SUMMARY_NY_MINUTE)
            and self.state.get("last_summary_ny_date") != ny_date
        ):
            led = self._today_ledger(ny_date)
            has_activity = bool(led["opened"] or led["closed"] or led["sl_rec_tp50"] or led["sl_rec_tp100"])
            self.state["last_summary_ny_date"] = ny_date
            dirty = True
            if has_activity:
                vix_ctx = self.vix_cache.get(force=True)
                payload = format_daily_summary(ny_date, led, vix_ctx, panel_url=self.panel_url)
                res = self.dispatcher.send_all(payload)
                counts["summary"] += 1
                jlog("daily_summary", self.log_path, ny_date=ny_date, opened=led["opened"],
                     closed=len(led["closed"]), delivery=res)

        if dirty:
            self._save()
        return counts


# ── MT5 Connection (read-only attach, exact Pepperstone terminal) ───────────

def connect_mt5(mt5: Any, settings: dict[str, Any]) -> bool:
    term_path = settings.get("MT5_TERMINAL_PATH") or ""
    ok = mt5.initialize(term_path) if term_path else mt5.initialize()
    if not ok:
        log.error("MT5 initialize başarısız: %s", mt5.last_error())
        return False
    acc = mt5.account_info()
    if acc is None:
        log.error("MT5 account_info None")
        mt5.shutdown()
        return False
    expected_login = int(settings.get("MT5_ACCOUNT") or 0)
    if expected_login and int(acc.login) != expected_login:
        log.error("Yanlış MT5 hesabı: %s (beklenen %s) — çıkılıyor", acc.login, expected_login)
        mt5.shutdown()
        return False
    if "DBG" in str(getattr(acc, "server", "")).upper():
        log.error("DBG hesabına bağlanıldı (%s) — bot Pepperstone hesabında olmalı!", acc.server)
        mt5.shutdown()
        return False
    log.info("MT5 bağlı (salt-okuma): %s @ %s", acc.login, acc.server)
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="ForexSAI NAS100 anlık sinyal ve SL dönüş bildiricisi")
    ap.add_argument("--test", action="store_true", help="İstatistikleri tazele ve aktif kanallara canlı TEST bildirimi gönder")
    ap.add_argument("--refresh-stats", action="store_true", help="İstatistik önbelleğini güncelle ve çık")
    args = ap.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings = load_settings(REPO_ROOT)
    dispatcher = build_dispatcher_from_settings(settings)
    vix_cache = VixContextCache(settings.get("FOREXSAI_API"))
    catalog_rules = load_catalog_rules(REPO_ROOT)

    try:
        import MetaTrader5 as mt5  # type: ignore
    except ImportError:
        log.error("MetaTrader5 paketi yok — bu betik Windows MT5 kutusunda çalışır.")
        return 1

    if args.test or args.refresh_stats:
        if not connect_mt5(mt5, settings):
            return 1
        try:
            stats = refresh_stats_cache(
                mt5=mt5,
                symbol=settings["NASDAQ_SYMBOL"],
                cache_path=STATS_CACHE_FILE,
                supabase_url=settings["SUPABASE_URL"],
                supabase_key=settings["SUPABASE_KEY"],
                magic_base=settings["MAGIC_NUMBER"],
                catalog_rules=catalog_rules,
                excluded_strategies=settings["EXCLUDED_STRATEGIES"],
            )
            if args.refresh_stats:
                ov = stats.get("overall") or {}
                print(json.dumps({"total_trades": stats.get("total_trades"), "overall": ov}, ensure_ascii=False, indent=2))
                return 0
            open_pos = [
                p for p in (mt5.positions_get() or [])
                if is_nasdaq_symbol(getattr(p, "symbol", ""))
                and not is_excluded_strategy(
                    resolve_strategy(getattr(p, "magic", 0), str(getattr(p, "comment", "") or ""), settings["MAGIC_NUMBER"])["code"],
                    settings["EXCLUDED_STRATEGIES"],
                )
            ]
            vix_ctx = vix_cache.get(force=True)
            sess = session_time_quality()
            payload = format_test_alert(
                stats_cache=stats,
                vix_ctx=vix_ctx,
                session_ctx=sess,
                active_channels=dispatcher.active_channel_names(),
                open_nas_count=len(open_pos),
                panel_url=settings["PANEL_URL"],
            )
            results = dispatcher.send_all(payload)
            jlog("test_sent", LOG_FILE, active=dispatcher.active_channel_names(), results=results)
            print("TEST BILDIRIM SONUCU:", json.dumps(results, ensure_ascii=False))
            any_ok = any(r.get("ok") for r in results)
            return 0 if any_ok else 2
        finally:
            mt5.shutdown()

    if OFF_FILE.exists():
        log.info("Durdurma dosyası mevcut (%s) — çıkılıyor.", OFF_FILE)
        return 0

    if not acquire_single_instance_lock(LOCK_FILE):
        log.warning("Başka bir nasdaq_bildirici kopyası zaten çalışıyor — çıkılıyor.")
        return 0

    log.info("Nasdaq Bildirici başlatılıyor · kanallar=%s · sembol=%s",
             dispatcher.active_channel_names() or ["YOK!"], settings["NASDAQ_SYMBOL"])

    while not connect_mt5(mt5, settings):
        if OFF_FILE.exists():
            return 0
        jlog("mt5_wait", LOG_FILE)
        time.sleep(RECONNECT_SECONDS)

    stats = load_stats_cache(STATS_CACHE_FILE)
    try:
        stats = refresh_stats_cache(
            mt5=mt5,
            symbol=settings["NASDAQ_SYMBOL"],
            cache_path=STATS_CACHE_FILE,
            supabase_url=settings["SUPABASE_URL"],
            supabase_key=settings["SUPABASE_KEY"],
            magic_base=settings["MAGIC_NUMBER"],
            catalog_rules=catalog_rules,
            excluded_strategies=settings["EXCLUDED_STRATEGIES"],
        )
    except Exception as exc:
        log.warning("İlk istatistik tazeleme başarısız (önbellekle devam): %s", exc)

    watcher = NasdaqWatcher(
        mt5=mt5,
        dispatcher=dispatcher,
        vix_cache=vix_cache,
        stats_cache=stats,
        settings=settings,
    )
    last_hb = 0.0
    last_stats = time.time()
    jlog("started", LOG_FILE, channels=dispatcher.active_channel_names(),
         total_trades=stats.get("total_trades", 0))

    try:
        while True:
            if OFF_FILE.exists():
                log.info("NASDAQ_BILDIRICI_DURDUR algılandı — temiz kapanış.")
                jlog("stopped_by_file", LOG_FILE)
                break
            now_m = time.time()
            try:
                counts = watcher.step()
                if counts["closed"] > 0 and (now_m - last_stats) > 300:
                    # Quick stats refresh after a trade closes so live WR & form stay fresh
                    watcher.stats_cache = refresh_stats_cache(
                        mt5=mt5,
                        symbol=settings["NASDAQ_SYMBOL"],
                        cache_path=STATS_CACHE_FILE,
                        supabase_url=settings["SUPABASE_URL"],
                        supabase_key=settings["SUPABASE_KEY"],
                        magic_base=settings["MAGIC_NUMBER"],
                        catalog_rules=catalog_rules,
                        excluded_strategies=settings["EXCLUDED_STRATEGIES"],
                    )
                    last_stats = now_m
            except ConnectionError as exc:
                log.warning("MT5 bağlantısı koptu (%s) — yeniden bağlanılıyor...", exc)
                jlog("mt5_reconnect", LOG_FILE, err=str(exc))
                try:
                    mt5.shutdown()
                except Exception:
                    pass
                time.sleep(5.0)
                if not connect_mt5(mt5, settings):
                    time.sleep(RECONNECT_SECONDS)
                continue
            except Exception as exc:
                log.exception("İzleme döngü hatası: %s", exc)
                jlog("error", LOG_FILE, err=str(exc))

            if (now_m - last_stats) >= STATS_REFRESH_SECONDS:
                try:
                    watcher.stats_cache = refresh_stats_cache(
                        mt5=mt5,
                        symbol=settings["NASDAQ_SYMBOL"],
                        cache_path=STATS_CACHE_FILE,
                        supabase_url=settings["SUPABASE_URL"],
                        supabase_key=settings["SUPABASE_KEY"],
                        magic_base=settings["MAGIC_NUMBER"],
                        catalog_rules=catalog_rules,
                        excluded_strategies=settings["EXCLUDED_STRATEGIES"],
                    )
                    last_stats = now_m
                except Exception as exc:
                    log.warning("Periyodik istatistik tazeleme hatası: %s", exc)

            if (now_m - last_hb) >= HEARTBEAT_SECONDS:
                jlog("nabiz", LOG_FILE,
                     open_nas=len(watcher.state.get("known_positions") or {}),
                     sl_watches=len(watcher.state.get("sl_watches") or {}),
                     channels=dispatcher.active_channel_names())
                last_hb = now_m

            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        log.info("Kullanıcı tarafından durduruldu.")
    finally:
        try:
            mt5.shutdown()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

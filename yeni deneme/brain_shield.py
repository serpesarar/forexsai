"""Fail-Open CORTEX v2 Brain Shield for Windows MT5 Bot (`yeni deneme/`).

Queries `/api/brain/cio` with a 5-minute in-memory cache and strict 2.0s timeout.
Default mode is STRICTLY SHADOW (`BRAIN_SHIELD_BLOCK = False`): logs every
shield decision (`WAIT_NEWS_ABSORPTION`, `PAUSE_DANGER_ZONE`, `REDUCE_HALF`, `HOLD`)
into `yeni deneme/brain_shield_shadow.jsonl` without blocking or modifying a
single live order until explicitly promoted by the user.

Zero external LLM dependency — purely consumes CORTEX v2's deterministic
Meta-CIO directives & T80 news absorption clock.
"""
from __future__ import annotations

import json
import logging
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

DEFAULT_API_BASE = "https://upbeat-flow-production.up.railway.app"
CACHE_TTL_S = 300.0
HTTP_TIMEOUT_S = 2.0
SHADOW_LOG_PATH = Path(__file__).resolve().parent / "brain_shield_shadow.jsonl"

_CACHE: dict[str, Any] = {"ts": 0.0, "by_symbol": {}}

_SYM_MAP = {
    "NAS100": "NDX.INDX",
    "USTEC": "NDX.INDX",
    "NDX": "NDX.INDX",
    "NDX.INDX": "NDX.INDX",
    "GER40": "GDAXI.INDX",
    "DAX": "GDAXI.INDX",
    "GDAXI": "GDAXI.INDX",
    "GDAXI.INDX": "GDAXI.INDX",
    "XAUUSD": "XAUUSD",
    "GOLD": "XAUUSD",
    "SPOTCRUDE": "USOIL.FOREX",
    "XTIUSD": "USOIL.FOREX",
    "USOIL": "USOIL.FOREX",
    "USOIL.FOREX": "USOIL.FOREX",
}


def _normalize(sym: str) -> str:
    return _SYM_MAP.get(str(sym or "").strip().upper(), str(sym or "").strip().upper())


def _fetch_cio_directives(api_base: str) -> dict[str, dict[str, Any]]:
    now = time.monotonic()
    if _CACHE["by_symbol"] and (now - _CACHE["ts"] < CACHE_TTL_S):
        return _CACHE["by_symbol"]
    url = f"{api_base.rstrip('/')}/api/brain/cio"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ForexSAI-Bot-BrainShield/1.0"})
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        by_sym: dict[str, dict[str, Any]] = {}
        for d in data.get("directives") or []:
            sym = _normalize(d.get("symbol", ""))
            if sym:
                by_sym[sym] = d
        if by_sym:
            _CACHE["ts"] = now
            _CACHE["by_symbol"] = by_sym
        return by_sym
    except Exception as exc:
        logger.debug("[brain_shield] fail-open fetch error: %s", exc)
        return _CACHE["by_symbol"]


def check_brain_shield(
    symbol: str,
    scope_key: str,
    direction: str,
    config_obj: Any = None,
    directive_override: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Evaluate CORTEX v2 Brain Shield for a candidate MT5 order.

    Returns dict:
      - allow (bool): True unless BRAIN_SHIELD_BLOCK=True AND shield blocks
      - lot_multiplier (float): 1.0 in shadow mode, or CIO multiplier if enforce enabled
      - shadow_would_block (bool): True if shield recommends WAIT/PAUSE/HOLD
      - action (str): ALLOCATE | REDUCE_HALF | WAIT_NEWS_ABSORPTION | PAUSE_DANGER_ZONE | HOLD | PASS_FAIL_OPEN
      - reason (str)
    """
    enabled = bool(getattr(config_obj, "BRAIN_SHIELD_ENABLED", True))
    enforce_block = bool(getattr(config_obj, "BRAIN_SHIELD_BLOCK", False))
    api_base = str(getattr(config_obj, "FOREXSAI_API_BASE", DEFAULT_API_BASE))

    if not enabled:
        return {"allow": True, "lot_multiplier": 1.0, "shadow_would_block": False, "action": "DISABLED", "reason": "disabled"}

    canon = _normalize(symbol)
    if directive_override is not None:
        directive = directive_override
    else:
        directives = _fetch_cio_directives(api_base)
        directive = directives.get(canon)

    if not directive:
        return {
            "allow": True,
            "lot_multiplier": 1.0,
            "shadow_would_block": False,
            "action": "PASS_FAIL_OPEN",
            "reason": "no_directive_available",
        }

    action = str(directive.get("action") or "ALLOCATE").upper()
    cio_mult = float(directive.get("lot_multiplier", 1.0))
    reason = str(directive.get("reasoning") or "")
    would_block = action in ("WAIT_NEWS_ABSORPTION", "PAUSE_DANGER_ZONE", "HOLD") or cio_mult <= 0.0

    # Append shadow audit log (non-blocking, fail-open)
    try:
        record = {
            "ts_utc": datetime.now(timezone.utc).isoformat(),
            "symbol": canon,
            "scope": scope_key,
            "direction": direction,
            "action": action,
            "cio_lot_multiplier": cio_mult,
            "shadow_would_block": would_block,
            "enforced": enforce_block,
            "news_phase": directive.get("news_phase"),
            "regime": directive.get("regime"),
            "reason": reason[:200],
        }
        with SHADOW_LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass

    allow = (not would_block) if enforce_block else True
    eff_mult = cio_mult if enforce_block else 1.0
    return {
        "allow": allow,
        "lot_multiplier": round(eff_mult, 2),
        "shadow_would_block": would_block,
        "action": action,
        "news_phase": directive.get("news_phase"),
        "regime": directive.get("regime"),
        "reason": reason,
    }

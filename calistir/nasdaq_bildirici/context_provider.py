"""context_provider.py — Strategy metadata, VIX spot-nowcast regime, and session time quality.

Pure-logic helpers plus a fail-open HTTP fetch for spot-nowcast VIX from the
ForexSAI backend (/api/macro-gauges). Never calls MT5 order APIs.
"""
from __future__ import annotations

import json
import logging
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo

logger = logging.getLogger("nasdaq_bildirici.context")

NY_TZ = ZoneInfo("America/New_York")
DEFAULT_MAGIC_BASE = 52890969
VIX_REGIME_THRESHOLD = 18.4
VIX_CACHE_TTL_SEC = 120.0
VIX_MAX_AGE_MIN = 30.0
NASDAQ_SYMBOL_HINTS = ("NAS100", "NAS", "NDX", "USTEC", "US100")
# Exclude non-bot/experimental sources by default (Claude Decider + manual magic=0).
DEFAULT_EXCLUDED_STRATEGIES = frozenset({"DECIDER", "MANUEL"})

# Magic offset (magic - MAGIC_NUMBER) -> strategy profile.
STRATEGY_PROFILES: dict[int, dict[str, str]] = {
    0:  {"code": "MOM_SR",      "label": "Momentum / Destek-Direnç",    "label_en": "Momentum / S&R",           "rule_id": ""},
    1:  {"code": "CHREV",       "label": "Kanal Dönüşü (CHREV)",        "label_en": "Channel Reversion",        "rule_id": ""},
    2:  {"code": "VIXREG",      "label": "VIX Rejimi (VIXREG)",         "label_en": "VIX Regime",               "rule_id": ""},
    3:  {"code": "REFLEX",      "label": "Reflex Scalp",                "label_en": "Reflex Scalp",             "rule_id": ""},
    4:  {"code": "DAYCOMBO",    "label": "Gün Kombo (DAYCOMBO)",        "label_en": "Day Combo",                "rule_id": ""},
    6:  {"code": "REENTRY",     "label": "Yeniden Giriş (REENTRY)",     "label_en": "Re-Entry",                 "rule_id": ""},
    7:  {"code": "CAPREV",      "label": "CAPREV — Kapitülasyon Alımı", "label_en": "CAPREV Capitulation Buy",  "rule_id": "CAPREV"},
    8:  {"code": "C3B",         "label": "C3b — RSI2 Geri Dönüşü",      "label_en": "C3b RSI2 Reversion",       "rule_id": "C3B"},
    9:  {"code": "ORBVIX",      "label": "ORB × VIX — Açılış Kırılımı", "label_en": "ORB × VIX Breakout",       "rule_id": "ORBVIX"},
    10: {"code": "CEKIC",       "label": "FR-15 — Teyitli Çekiç (1h)",  "label_en": "FR-15 Confirmed Hammer",   "rule_id": "CEKIC"},
    11: {"code": "KSG",         "label": "KSG — Kapanış Saati Gecesi",  "label_en": "KSG Overnight Close",      "rule_id": "KSG"},
    12: {"code": "AYSONU_SON",  "label": "AY SONU — Son Seans Akışı",   "label_en": "Month-End Final Session",  "rule_id": "AYSONU_SON"},
    13: {"code": "AYSONU_E2",   "label": "AY BAŞI — Dengeleme Uzun",    "label_en": "Month-Start Rebound",      "rule_id": "AYSONU_E2"},
    16: {"code": "KORKU",       "label": "KORKU GECESİ — K1-T30 + XP",  "label_en": "Fear Night K1-T30",        "rule_id": "KORKU"},
    19: {"code": "SOMA_E2_NDX", "label": "SOMA E2X3 — Klon Modeli",     "label_en": "SOMA E2X3 Model",          "rule_id": "SOMA_E2_NDX"},
    20: {"code": "DECIDER",     "label": "Claude Decider (AI)",         "label_en": "Claude Decider (AI)",      "rule_id": ""},
}


def is_nasdaq_symbol(symbol: str) -> bool:
    """Return True if broker or canonical symbol refers to Nasdaq 100."""
    s = (symbol or "").strip().upper()
    if not s:
        return False
    return any(h in s for h in NASDAQ_SYMBOL_HINTS)


def parse_excluded_strategies(raw: Any = None) -> frozenset[str]:
    """Normalize excluded strategy list/tuple/comma-string into uppercase frozenset."""
    if raw is None:
        return DEFAULT_EXCLUDED_STRATEGIES
    if isinstance(raw, str):
        items = [x.strip().upper() for x in raw.split(",") if x.strip()]
        return frozenset(items)
    return frozenset(str(x).strip().upper() for x in raw if str(x).strip())


def is_excluded_strategy(code: str, excluded: Any = DEFAULT_EXCLUDED_STRATEGIES) -> bool:
    """Return True if resolved strategy code should be filtered out."""
    c = (code or "").strip().upper()
    ex = excluded if isinstance(excluded, (set, frozenset)) else parse_excluded_strategies(excluded)
    return c in ex


def resolve_strategy(magic: Optional[int], comment: str = "", magic_base: int = DEFAULT_MAGIC_BASE) -> dict[str, str]:
    """Resolve MT5 magic number + order comment into strategy code, Turkish label, and catalog rule_id."""
    if magic is None or int(magic) == 0:
        return {"code": "MANUEL", "label": "Manuel / Harici İşlem", "rule_id": ""}
    off = int(magic) - int(magic_base)
    c = (comment or "").strip()
    # Guard legacy +20 overlap: comments starting with 'fxs' belong to catalog rules, not decider.
    if off == 20 and c.lower().startswith("fxs"):
        return {"code": "KATALOG_ESKI", "label": "Katalog Kuralı (Eski +20)", "rule_id": ""}
    prof = STRATEGY_PROFILES.get(off)
    if prof:
        return dict(prof)
    return {
        "code": f"MAGIC_{off:+d}" if abs(off) < 1000 else f"MAGIC_{magic}",
        "label": f"Diğer Bot Kuralı (magic {magic})",
        "rule_id": "",
    }


def session_time_quality(now_utc: Optional[datetime] = None) -> dict[str, Any]:
    """Compute ForexSAI Nasdaq session & time-quality tag (matches CLAUDE.md TQ rules).

    - Golden hours: 13-14 UTC (NY pre-open / open transition)
    - Cool / pit hours: 15, 16, 17, 19 UTC (and 18 UTC hard block window)
    - Friday brake: Friday >= 12 UTC
    - Night / Asia: 22:00-07:00 UTC
    """
    dt = now_utc or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    ny = dt.astimezone(NY_TZ)
    utc_h = dt.hour
    dow = dt.weekday()  # 0=Mon .. 4=Fri

    tags: list[str] = []
    if dow >= 5:
        quality, label, label_en, emoji = "closed", "Hafta Sonu", "Weekend", "⏸️"
    elif dow == 4 and utc_h >= 12:
        quality, label, label_en, emoji = "friday_brake", "Cuma Öğleden Sonra", "Friday Afternoon", "⚠️"
        tags.append("cuma_freni")
    elif utc_h in (13, 14):
        quality, label, label_en, emoji = "golden", "Altın Saat", "Golden Hour", "⭐"
    elif utc_h in (15, 16, 17, 18, 19):
        quality, label, label_en, emoji = "cool", f"Çukur Saat ({utc_h:02d} UTC)", f"Cool Hour ({utc_h:02d} UTC)", "⚠️"
    elif utc_h >= 22 or utc_h < 7:
        quality, label, label_en, emoji = "night", "Gece / Asya", "Overnight / Asia", "🌙"
    else:
        quality, label, label_en, emoji = "normal", "Normal Seans", "Normal Session", "🟢"

    # Market session name in NY wall clock
    ny_min = ny.hour * 60 + ny.minute
    if dow >= 5:
        session_name, session_name_en = "Kapalı", "Closed"
    elif 9 * 60 + 30 <= ny_min < 16 * 60:
        session_name, session_name_en = "NY Nakit", "NY RTH"
    elif 4 * 60 <= ny_min < 9 * 60 + 30:
        session_name, session_name_en = "Londra / Pre-Market", "London / Pre-Market"
    elif 16 * 60 <= ny_min < 18 * 60:
        session_name, session_name_en = "NY Kapanış Sonrası", "NY After-Hours"
    else:
        session_name, session_name_en = "Asya / Gece", "Asia / Overnight"

    return {
        "quality": quality,
        "label": label,
        "label_en": label_en,
        "emoji": emoji,
        "session_name": session_name,
        "session_name_en": session_name_en,
        "ny_time": ny.strftime("%H:%M ET"),
        "ny_date": ny.strftime("%Y-%m-%d"),
        "utc_time": dt.strftime("%H:%M UTC"),
        "utc_hour": utc_h,
        "weekday": dow,
        "tags": tags,
    }


def interpret_vix(value: Optional[float], source: str = "", age_s: Optional[float] = None,
                  threshold: float = VIX_REGIME_THRESHOLD) -> dict[str, Any]:
    """Turn a VIX spot/nowcast reading into concise Turkish & English regime descriptors."""
    if value is None:
        return {
            "available": False,
            "value": None,
            "regime": "unknown",
            "label": "VIX yok",
            "label_en": "VIX N/A",
            "source": source or "none",
            "stale": True,
        }
    v = float(value)
    stale = age_s is not None and (age_s / 60.0) > VIX_MAX_AGE_MIN
    if v >= 25.0:
        regime, tag_tr, tag_en = "panic", "Yüksek Stres", "High Stress"
    elif v >= threshold:
        regime, tag_tr, tag_en = "high", "Yüksek Vol", "Elevated Vol"
    else:
        regime, tag_tr, tag_en = "calm", "Sakin", "Calm"
    stale_tr = f" · bayat {int(age_s // 60)}dk" if (stale and age_s is not None) else ""
    stale_en = f" · stale {int(age_s // 60)}m" if (stale and age_s is not None) else ""
    return {
        "available": True,
        "value": round(v, 2),
        "regime": regime,
        "label": f"VIX {v:.2f} ({tag_tr}{stale_tr})",
        "label_en": f"VIX {v:.2f} ({tag_en}{stale_en})",
        "short_bilingual": f"VIX {v:.2f} ({tag_tr} / {tag_en})",
        "source": source or "api",
        "age_s": round(age_s) if age_s is not None else None,
        "stale": stale,
    }


def _build_ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_SSL_CTX = _build_ssl_context()


def _default_http_get_json(url: str, timeout: float = 6.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "ForexSAI-NasdaqBildirici/1.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


class VixContextCache:
    """TTL-cached fetcher for spot-nowcast VIX from ForexSAI backend (/api/macro-gauges)."""

    def __init__(
        self,
        api_base: Optional[str],
        ttl_sec: float = VIX_CACHE_TTL_SEC,
        http_get_json: Callable[[str, float], dict[str, Any]] = _default_http_get_json,
        now_fn: Callable[[], float] = time.time,
    ) -> None:
        self.api_base = (api_base or "").rstrip("/")
        self.ttl_sec = ttl_sec
        self._http_get = http_get_json
        self._now = now_fn
        self._cached: Optional[dict[str, Any]] = None
        self._cached_at: float = 0.0

    def get(self, force: bool = False) -> dict[str, Any]:
        now = self._now()
        if not force and self._cached is not None and (now - self._cached_at) < self.ttl_sec:
            return dict(self._cached)
        if not self.api_base:
            return interpret_vix(None, source="unconfigured")
        url = f"{self.api_base}/api/macro-gauges"
        try:
            data = self._http_get(url, 6.0)
            vix_obj = data.get("vix") if isinstance(data, dict) else None
            if isinstance(vix_obj, dict):
                val = vix_obj.get("value")
                if val is None:
                    val = vix_obj.get("price")
                src = str(vix_obj.get("source") or "macro-gauges")
                age_s = vix_obj.get("age_s")
                res = interpret_vix(float(val) if val is not None else None, source=src,
                                    age_s=float(age_s) if age_s is not None else None)
            else:
                res = interpret_vix(None, source="missing_field")
            self._cached = res
            self._cached_at = now
            return dict(res)
        except Exception as exc:
            logger.debug("VIX fetch failed (%s): %s", url, exc)
            if self._cached is not None:
                return dict(self._cached)
            return interpret_vix(None, source="fetch_error")


def load_catalog_rules(repo_root: Any) -> dict[str, dict[str, Any]]:
    """Best-effort load of yeni deneme/kural_katalogu.py RULES dict (pure read)."""
    import sys
    from pathlib import Path
    bot_dir = Path(repo_root) / "yeni deneme"
    if not (bot_dir / "kural_katalogu.py").exists():
        return {}
    if str(bot_dir) not in sys.path:
        sys.path.insert(0, str(bot_dir))
    try:
        import kural_katalogu as kk  # type: ignore
        return dict(getattr(kk, "RULES", {}) or {})
    except Exception as exc:
        logger.debug("kural_katalogu import failed: %s", exc)
        return {}

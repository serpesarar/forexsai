"""
COT (Commitment of Traders) Report Service
==========================================
CFTC haftalık pozisyon raporu — resmî açık veri API'si (anahtar gerekmez):
https://publicreporting.cftc.gov/resource/6dca-aqww.json (Legacy, Futures Only).

Rapor Salı pozisyonlarını taşır, Cuma ~15:30 ET yayımlanır.

Veri kuralı: sayı UYDURULMAZ. Sözleşmesi olmayan sembol (DAX: CFTC'de yok),
alınamayan veya bayat rapor → `fetch_cot_data` None döner, ML çarpanı nötr (1,0)
kalır. Eski sürüm bu durumda sabit yedek sayılar kullanıyordu (2026-12-22'de kaldırıldı).
"""

import asyncio
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional

import httpx

logger = logging.getLogger(__name__)

CFTC_API_URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
REQUEST_TIMEOUT_S = 15.0
CACHE_TTL = timedelta(hours=6)              # rapor haftalık
RETRY_AFTER_ERROR = timedelta(minutes=10)
MAX_REPORT_AGE = timedelta(days=14)         # normalde en çok ~10 gün; tatil gecikmesi payı
HISTORY_WEEKS = 52
MIN_HISTORY_FOR_PERCENTILE = 4
NEUTRAL_PERCENTILE = 50.0

# Sözleşme kodları API'den doğrulandı (2026-12-22, son rapor 2026-12-16).
COT_CONTRACTS: Dict[str, Dict[str, str]] = {
    "XAUUSD": {"code": "088691", "name": "Gold", "exchange": "COMEX"},
    "SILVER": {"code": "084691", "name": "Silver", "exchange": "COMEX"},
    "NASDAQ": {"code": "209742", "name": "NASDAQ Mini", "exchange": "CME"},
    "SP500": {"code": "13874A", "name": "E-mini S&P 500", "exchange": "CME"},
    "USOIL": {"code": "067651", "name": "WTI-Physical", "exchange": "NYMEX"},
}

# Tam eşleşme: alt dize araması "GDAXI.INDX" içindeki "NDX"i NASDAQ sanıyordu.
_SYMBOL_ALIASES: Dict[str, str] = {
    "XAUUSD": "XAUUSD", "XAU": "XAUUSD", "GOLD": "XAUUSD",
    "XAGUSD": "SILVER", "SILVER": "SILVER",
    "NDX": "NASDAQ", "NASDAQ": "NASDAQ", "NAS100": "NASDAQ", "USTEC": "NASDAQ", "NQ": "NASDAQ",
    "SPX": "SP500", "SP500": "SP500", "US500": "SP500", "GSPC": "SP500", "ES": "SP500",
    "USOIL": "USOIL", "WTI": "USOIL", "SPOTCRUDE": "USOIL", "CL": "USOIL",
}
SUMMARY_SYMBOLS = ("XAUUSD", "NASDAQ", "USOIL", "DAX")

_REQUIRED_FIELDS = {
    "speculators_long": "noncomm_positions_long_all",
    "speculators_short": "noncomm_positions_short_all",
    "commercials_long": "comm_positions_long_all",
    "commercials_short": "comm_positions_short_all",
    "total_open_interest": "open_interest_all",
}


@dataclass
class COTData:
    report_date: str
    symbol: str
    commercials_long: int
    commercials_short: int
    commercials_net: int
    speculators_long: int
    speculators_short: int
    speculators_net: int
    total_open_interest: int
    spec_long_percent: float
    confidence_adjustment: float
    signal: Literal["BULLISH", "BEARISH", "NEUTRAL", "TREND_EXHAUSTION"]
    reason: str
    # Week-over-week changes
    commercials_net_change: int = 0
    speculators_net_change: int = 0
    oi_change: int = 0
    oi_change_pct: float = 0.0
    # Historical percentile (0-100)
    spec_positioning_percentile: float = NEUTRAL_PERCENTILE
    data_source: str = "live"


# sembol → {"rows": [...], "fetched_at": dt, "last_try": dt}; rows eskiden yeniye
_cache: Dict[str, Dict[str, Any]] = {}
_locks: Dict[str, asyncio.Lock] = {}


def _normalize_symbol(symbol: str) -> Optional[str]:
    """Panel sembolünü COT anahtarına çevirir; sözleşmesi yoksa None."""
    key = (symbol or "").upper().strip()
    for suffix in (".INDX", ".FOREX"):
        key = key.removesuffix(suffix)
    return _SYMBOL_ALIASES.get(key)


def parse_rows(raw: Any) -> List[Dict[str, Any]]:
    """API satırlarını tarihe göre sıralı kayıtlara çevirir; eksik satırı atlar."""
    rows: List[Dict[str, Any]] = []
    for item in raw if isinstance(raw, list) else []:
        try:
            row: Dict[str, Any] = {k: int(item[f]) for k, f in _REQUIRED_FIELDS.items()}
            row["report_date"] = datetime.fromisoformat(item["report_date_as_yyyy_mm_dd"]).date().isoformat()
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("COT satırı atlandı: %s", exc)
            continue
        if row["total_open_interest"] <= 0 or row["speculators_long"] + row["speculators_short"] <= 0:
            logger.warning("COT satırı atlandı: boş pozisyon (%s)", row["report_date"])
            continue
        row["commercials_net"] = row["commercials_long"] - row["commercials_short"]
        row["speculators_net"] = row["speculators_long"] - row["speculators_short"]
        row["spec_long_percent"] = row["speculators_long"] / (row["speculators_long"] + row["speculators_short"]) * 100
        rows.append(row)
    return sorted(rows, key=lambda r: r["report_date"])


async def _download(code: str) -> List[Dict[str, Any]]:
    params = {
        "cftc_contract_market_code": code,
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": str(HISTORY_WEEKS + 1),
    }
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_S) as client:
        response = await client.get(CFTC_API_URL, params=params)
        response.raise_for_status()
        rows = parse_rows(response.json())
    if not rows:
        raise ValueError("CFTC boş yanıt döndü")
    return rows


async def _get_rows(symbol: str, now: datetime) -> List[Dict[str, Any]]:
    """Önbellekli rapor satırları; indirme hatasında eldeki gerçek satırlar korunur."""
    async with _locks.setdefault(symbol, asyncio.Lock()):
        entry = _cache.setdefault(symbol, {"rows": [], "fetched_at": None, "last_try": None})
        fresh = entry["fetched_at"] and now - entry["fetched_at"] < CACHE_TTL
        backing_off = entry["last_try"] and now - entry["last_try"] < RETRY_AFTER_ERROR
        if not fresh and not backing_off:
            entry["last_try"] = now
            try:
                entry["rows"] = await _download(COT_CONTRACTS[symbol]["code"])
                entry["fetched_at"] = now
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("COT alınamadı (%s): %s", symbol, exc)
        return entry["rows"]


async def fetch_cot_data(symbol: str = "XAUUSD", now: Optional[datetime] = None) -> Optional[COTData]:
    """Sembolün son COT raporu; sözleşme yoksa, veri yoksa veya bayatsa None."""
    normalized = _normalize_symbol(symbol)
    if normalized is None:
        return None
    now = now or datetime.now(timezone.utc)
    rows = await _get_rows(normalized, now)
    if not rows:
        return None
    report_day = datetime.fromisoformat(rows[-1]["report_date"]).replace(tzinfo=timezone.utc)
    if now - report_day > MAX_REPORT_AGE:
        logger.warning("COT raporu bayat (%s, %s) — kullanılmıyor", normalized, rows[-1]["report_date"])
        return None
    return _build_cot_data(normalized, rows)


def _build_cot_data(symbol: str, rows: List[Dict[str, Any]]) -> COTData:
    """Son satırı önceki haftalara göre (değişim, 52 haftalık yüzdelik) yorumlar."""
    current, history = rows[-1], rows[:-1][-HISTORY_WEEKS:]
    previous = history[-1] if history else current
    oi_change = current["total_open_interest"] - previous["total_open_interest"]
    oi_change_pct = oi_change / previous["total_open_interest"] * 100

    percentile = NEUTRAL_PERCENTILE
    if len(history) >= MIN_HISTORY_FOR_PERCENTILE:
        below = sum(1 for h in history if h["spec_long_percent"] <= current["spec_long_percent"])
        percentile = round(below / len(history) * 100, 1)

    adjustment, signal, reason = _analyze_cot_positioning(
        commercials_net=current["commercials_net"],
        speculators_net=current["speculators_net"],
        spec_long_pct=current["spec_long_percent"],
        symbol=symbol,
        oi_change_pct=oi_change_pct,
        spec_percentile=percentile,
    )
    return COTData(
        report_date=current["report_date"],
        symbol=symbol,
        commercials_long=current["commercials_long"],
        commercials_short=current["commercials_short"],
        commercials_net=current["commercials_net"],
        speculators_long=current["speculators_long"],
        speculators_short=current["speculators_short"],
        speculators_net=current["speculators_net"],
        total_open_interest=current["total_open_interest"],
        spec_long_percent=round(current["spec_long_percent"], 1),
        confidence_adjustment=adjustment,
        signal=signal,
        reason=reason,
        commercials_net_change=current["commercials_net"] - previous["commercials_net"],
        speculators_net_change=current["speculators_net"] - previous["speculators_net"],
        oi_change=oi_change,
        oi_change_pct=round(oi_change_pct, 2),
        spec_positioning_percentile=percentile,
    )


def _analyze_cot_positioning(
    commercials_net: int,
    speculators_net: int,
    spec_long_pct: float,
    symbol: str,
    oi_change_pct: float = 0.0,
    spec_percentile: float = 50.0,
) -> tuple:
    """
    Analyze COT positioning and determine confidence adjustment.
    
    Key rules:
    1. Commercials (hedgers) are usually right at extremes
    2. Speculators (funds) are usually wrong at extremes  
    3. When speculators are >80% long, trend reversal is near
    4. When speculators are >80% short, bottom is near
    5. Large OI changes + positioning = new whale activity
    """
    
    # Commodity-specific thresholds (Gold, Silver)
    if symbol in ("XAUUSD", "SILVER"):
        if spec_long_pct > 85 or spec_percentile > 95:
            return (-0.20, "TREND_EXHAUSTION",
                    f"Speculators {spec_long_pct:.0f}% long (P{spec_percentile:.0f}) - CROWDED, reversal risk high")
        
        elif spec_long_pct > 75 or spec_percentile > 80:
            return (-0.10, "BEARISH",
                    f"Speculators {spec_long_pct:.0f}% long (P{spec_percentile:.0f}) - elevated, caution on longs")
        
        elif spec_long_pct < 25 or spec_percentile < 5:
            return (+0.15, "BULLISH",
                    f"Speculators only {spec_long_pct:.0f}% long (P{spec_percentile:.0f}) - extreme pessimism, contrarian bullish")
        
        elif spec_long_pct < 40 or spec_percentile < 20:
            return (+0.08, "BULLISH",
                    f"Speculators {spec_long_pct:.0f}% long (P{spec_percentile:.0f}) - below average, slight bullish bias")
        
        elif speculators_net > 200000:
            return (-0.12, "BEARISH",
                    f"Speculators net +{speculators_net:,} - heavy positioning, unwind risk")
        
        elif abs(oi_change_pct) > 10:
            direction = "bullish" if oi_change_pct > 0 and commercials_net > 0 else "bearish"
            return (0.05 if direction == "bullish" else -0.05, 
                    "BULLISH" if direction == "bullish" else "BEARISH",
                    f"OI surged {oi_change_pct:+.1f}% - new large positions detected ({direction})")
        
        else:
            return (0, "NEUTRAL", "COT positioning neutral")
    
    else:  # NASDAQ, SP500, USOIL (altına özgü mutlak eşikler WTI ölçeğine uymaz)
        if spec_long_pct > 80 or spec_percentile > 90:
            return (-0.15, "TREND_EXHAUSTION",
                    f"Speculators {spec_long_pct:.0f}% long (P{spec_percentile:.0f}) - crowded, pullback likely")
        
        elif spec_long_pct < 30 or spec_percentile < 10:
            return (+0.12, "BULLISH",
                    f"Speculators only {spec_long_pct:.0f}% long (P{spec_percentile:.0f}) - pessimistic, contrarian bullish")
        
        elif abs(oi_change_pct) > 10:
            direction = "bullish" if oi_change_pct > 0 and commercials_net > 0 else "bearish"
            return (0.05 if direction == "bullish" else -0.05,
                    "BULLISH" if direction == "bullish" else "BEARISH",
                    f"OI surged {oi_change_pct:+.1f}% - new large positions detected ({direction})")
        
        else:
            return (0, "NEUTRAL", "COT positioning neutral")


# ═══════════════════════════════════════════════════════════════════
# Public API (backward compatible)
# ═══════════════════════════════════════════════════════════════════

def _neutral_adjustment(reason: str, source: str) -> Dict[str, Any]:
    """Veri yokken ML güvenine dokunmayan (çarpan 1,0) yanıt."""
    return {
        "confidence_adjustment": 0,
        "signal": "NEUTRAL",
        "reason": reason,
        "spec_long_percent": None,
        "commercials_net": None,
        "speculators_net": None,
        "report_date": None,
        "warning": None,
        "oi_change_pct": None,
        "spec_percentile": None,
        "data_source": source,
    }


async def get_cot_adjustment(symbol: str) -> Dict[str, Any]:
    """ML güven ayarı (ml_prediction_service çağırır); veri yoksa nötr."""
    try:
        cot = await fetch_cot_data(symbol)
    except Exception as exc:  # fail-open: ML tahmini COT yüzünden düşmesin
        logger.warning("COT adjustment failed (%s): %s", symbol, exc)
        return _neutral_adjustment("COT data unavailable", "error")
    if cot is None:
        return _neutral_adjustment("COT data unavailable", "unavailable")
    return {
        "confidence_adjustment": cot.confidence_adjustment,
        "signal": cot.signal,
        "reason": cot.reason,
        "spec_long_percent": cot.spec_long_percent,
        "commercials_net": cot.commercials_net,
        "speculators_net": cot.speculators_net,
        "report_date": cot.report_date,
        "warning": cot.reason if cot.signal == "TREND_EXHAUSTION" else None,
        "oi_change_pct": cot.oi_change_pct,
        "spec_percentile": cot.spec_positioning_percentile,
        "data_source": cot.data_source,
    }


async def get_cot_summary() -> Dict[str, Any]:
    """Panel özeti: yalnız gerçek verisi olan semboller; diğerleri `unavailable`."""
    reports = await asyncio.gather(*(fetch_cot_data(s) for s in SUMMARY_SYMBOLS))
    results = {s: asdict(r) for s, r in zip(SUMMARY_SYMBOLS, reports) if r is not None}
    fetched = [e["fetched_at"] for e in _cache.values() if e["fetched_at"]]
    return {
        **results,
        "last_update": max(fetched).isoformat() if fetched else None,
        "symbols": list(results),
        "unavailable": [s for s in SUMMARY_SYMBOLS if s not in results],
    }


def get_cot_history(symbol: str) -> List[Dict[str, Any]]:
    """Önbellekteki haftalık geçmiş (en çok 53 hafta); sözleşme yoksa boş."""
    entry = _cache.get(_normalize_symbol(symbol) or "")
    keys = ("report_date", "commercials_net", "speculators_net", "total_open_interest", "spec_long_percent")
    return [{k: row[k] for k in keys} for row in entry["rows"]] if entry else []

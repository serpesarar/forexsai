"""Central Auto-Adaptive Symbol Registry & Timeframe Profiler for Aether Studio.

Single source of truth for:
  - Registered trading symbols (adding a new symbol here automatically enables it
    across backend detection engines, news matching, and the frontend UI).
  - Dynamic auto-profiling for ANY unknown/newly added symbol (FX, Metals, Indices,
    Energy, Crypto, Equities): automatically calibrates decimal precision, 5m news
    verification threshold from live ATR/candle volatility, SMC displacement/swing
    parameters, volatility-scaled Harmonic zigzag deviation, and news alias tokens.
  - Per-timeframe calibration across 5m, 15m, 30m, 1h, 4h, and 1d.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Sequence


@dataclass(frozen=True)
class SymbolProfile:
    symbol: str
    label: str
    full_name: str
    asset_class: str  # index | metal | energy | fx | jpy_fx | crypto | equity
    decimals: int
    threshold_pct: float  # 5m news impact verification threshold (%)
    has_gex: bool = False
    smc_swing_period: int = 3
    smc_min_displacement_atr: float = 1.2
    news_aliases: tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["news_aliases"] = list(self.news_aliases)
        return d


# ── REGISTERED SYMBOLS (Add any new symbol here in 1 entry!) ─────────────────
SYMBOL_REGISTRY: List[SymbolProfile] = [
    SymbolProfile(
        symbol="NDX.INDX",
        label="NDX",
        full_name="NASDAQ 100",
        asset_class="index",
        decimals=2,
        threshold_pct=0.25,
        has_gex=True,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("NDX", "NDX.INDX", "NASDAQ", "QQQ", "NAS100", "USTEC"),
    ),
    SymbolProfile(
        symbol="GDAXI.INDX",
        label="DAX",
        full_name="DAX 40",
        asset_class="index",
        decimals=2,
        threshold_pct=0.25,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.3,
        news_aliases=("DAX", "GDAXI", "GDAXI.INDX", "DE40", "GER40"),
    ),
    SymbolProfile(
        symbol="XAUUSD",
        label="XAUUSD",
        full_name="GOLD / XAUUSD",
        asset_class="metal",
        decimals=2,
        threshold_pct=0.15,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.35,
        news_aliases=("XAUUSD", "XAU", "GOLD", "GC"),
    ),
    SymbolProfile(
        symbol="USOIL.FOREX",
        label="USOIL",
        full_name="WTI CRUDE OIL",
        asset_class="energy",
        decimals=2,
        threshold_pct=0.40,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.15,
        news_aliases=("USOIL", "USOIL.FOREX", "WTI", "CL", "OIL", "CRUDE", "OPEC"),
    ),
    # ── Additional 15 Top Trader Instruments (Live Pepperstone MT5 Feed) ─────
    SymbolProfile(
        symbol="US500",
        label="US500",
        full_name="S&P 500",
        asset_class="index",
        decimals=2,
        threshold_pct=0.20,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("US500", "SPX", "SP500", "S&P 500", "SPY", "FED", "FOMC", "CPI"),
    ),
    SymbolProfile(
        symbol="US30",
        label="US30",
        full_name="DOW JONES 30",
        asset_class="index",
        decimals=2,
        threshold_pct=0.20,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("US30", "DJI", "DOW", "DOW JONES", "YM", "FED"),
    ),
    SymbolProfile(
        symbol="XAGUSD",
        label="XAGUSD",
        full_name="SILVER / USD",
        asset_class="metal",
        decimals=3,
        threshold_pct=0.28,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.25,
        news_aliases=("XAGUSD", "XAG", "SILVER", "GÜMÜŞ", "SI", "METALS"),
    ),
    SymbolProfile(
        symbol="UKOIL",
        label="BRENT",
        full_name="BRENT CRUDE OIL",
        asset_class="energy",
        decimals=2,
        threshold_pct=0.40,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.15,
        news_aliases=("UKOIL", "BRENT", "SPOTBRENT", "OIL", "OPEC", "CRUDE"),
    ),
    SymbolProfile(
        symbol="EURUSD",
        label="EURUSD",
        full_name="EUR / USD",
        asset_class="fx",
        decimals=5,
        threshold_pct=0.12,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("EURUSD", "EUR/USD", "EUR", "EURO", "ECB", "LAGARDE", "DXY", "FED"),
    ),
    SymbolProfile(
        symbol="GBPUSD",
        label="GBPUSD",
        full_name="GBP / USD",
        asset_class="fx",
        decimals=5,
        threshold_pct=0.14,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("GBPUSD", "GBP/USD", "GBP", "POUND", "STERLING", "BOE", "UK"),
    ),
    SymbolProfile(
        symbol="USDJPY",
        label="USDJPY",
        full_name="USD / JPY",
        asset_class="jpy_fx",
        decimals=3,
        threshold_pct=0.15,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("USDJPY", "USD/JPY", "JPY", "YEN", "BOJ", "JAPAN", "US10Y"),
    ),
    SymbolProfile(
        symbol="USDCHF",
        label="USDCHF",
        full_name="USD / CHF",
        asset_class="fx",
        decimals=5,
        threshold_pct=0.12,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("USDCHF", "USD/CHF", "CHF", "FRANC", "SNB", "SWISS"),
    ),
    SymbolProfile(
        symbol="AUDUSD",
        label="AUDUSD",
        full_name="AUD / USD",
        asset_class="fx",
        decimals=5,
        threshold_pct=0.15,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("AUDUSD", "AUD/USD", "AUD", "AUSSIE", "RBA", "CHINA"),
    ),
    SymbolProfile(
        symbol="USDCAD",
        label="USDCAD",
        full_name="USD / CAD",
        asset_class="fx",
        decimals=5,
        threshold_pct=0.13,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("USDCAD", "USD/CAD", "CAD", "LOONIE", "BOC", "CANADA", "OIL"),
    ),
    SymbolProfile(
        symbol="GBPJPY",
        label="GBPJPY",
        full_name="GBP / JPY",
        asset_class="jpy_fx",
        decimals=3,
        threshold_pct=0.18,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.25,
        news_aliases=("GBPJPY", "GBP/JPY", "GBP", "JPY", "BOE", "BOJ"),
    ),
    SymbolProfile(
        symbol="USDTRY",
        label="USDTRY",
        full_name="USD / TRY",
        asset_class="fx",
        decimals=4,
        threshold_pct=0.18,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=("USDTRY", "USD/TRY", "TRY", "LIRA", "TCMB", "CBRT", "TURKEY"),
    ),
    SymbolProfile(
        symbol="BTCUSD",
        label="BTCUSD",
        full_name="BITCOIN / USD",
        asset_class="crypto",
        decimals=2,
        threshold_pct=0.75,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.3,
        news_aliases=("BTCUSD", "BTC", "BITCOIN", "CRYPTO", "ETF", "SEC"),
    ),
    SymbolProfile(
        symbol="ETHUSD",
        label="ETHUSD",
        full_name="ETHEREUM / USD",
        asset_class="crypto",
        decimals=2,
        threshold_pct=0.80,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.3,
        news_aliases=("ETHUSD", "ETH", "ETHEREUM", "CRYPTO", "ETF", "DEFI"),
    ),
    SymbolProfile(
        symbol="SOLUSD",
        label="SOLUSD",
        full_name="SOLANA / USD",
        asset_class="crypto",
        decimals=2,
        threshold_pct=1.00,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.35,
        news_aliases=("SOLUSD", "SOL", "SOLANA", "CRYPTO", "ALTCOIN"),
    ),
]

_REGISTRY_BY_SYMBOL: Dict[str, SymbolProfile] = {p.symbol.upper(): p for p in SYMBOL_REGISTRY}
def _build_alias_map() -> Dict[str, str]:
    """Map aliases to symbols. Topic words shared by several profiles ("OIL", "FED", "GBP",
    "CRYPTO"...) used to resolve to whichever profile came LAST (OIL→USDCAD, FED→EURUSD); they
    are news-matching hints, not symbol names, so only unambiguous aliases are kept here and a
    profile's own symbol/label always wins (2026-12-09 audit)."""
    claims: Dict[str, set] = {}
    for p in SYMBOL_REGISTRY:
        for alias in p.news_aliases:
            claims.setdefault(alias.upper(), set()).add(p.symbol)
    out: Dict[str, str] = {a: next(iter(syms)) for a, syms in claims.items() if len(syms) == 1}
    # Bare "oil"/"crude" means the core WTI market in this project.
    out.update({"OIL": "USOIL.FOREX", "CRUDE": "USOIL.FOREX"})
    for p in SYMBOL_REGISTRY:
        out[p.label.upper()] = p.symbol
    for p in SYMBOL_REGISTRY:
        out[p.symbol.upper()] = p.symbol
    return out


_ALIAS_TO_SYMBOL: Dict[str, str] = _build_alias_map()


# ── TIMEFRAME CALIBRATION MATRIX (5m | 15m | 30m | 1h | 4h | 1d) ─────────────
TIMEFRAME_CONFIGS: Dict[str, Dict[str, Any]] = {
    "5m": {
        "minutes": 5,
        "swing_period": 3,
        "channel_lookback": 60,
        "fibo_lookback": 90,
        "tm_horizon_bars": 12,
        "tm_horizon_label": "60m",
        "displacement_mult": 1.0,
    },
    "15m": {
        "minutes": 15,
        "swing_period": 3,
        "channel_lookback": 60,
        "fibo_lookback": 96,
        "tm_horizon_bars": 12,
        "tm_horizon_label": "3h",
        "displacement_mult": 1.0,
    },
    "30m": {
        "minutes": 30,
        "swing_period": 4,
        "channel_lookback": 60,
        "fibo_lookback": 100,
        "tm_horizon_bars": 12,
        "tm_horizon_label": "6h",
        "displacement_mult": 1.0,
    },
    "1h": {
        "minutes": 60,
        "swing_period": 4,
        "channel_lookback": 64,
        "fibo_lookback": 120,
        "tm_horizon_bars": 12,
        "tm_horizon_label": "12h",
        "displacement_mult": 1.05,
    },
    "4h": {
        "minutes": 240,
        "swing_period": 4,
        "channel_lookback": 52,
        "fibo_lookback": 110,
        "tm_horizon_bars": 10,
        "tm_horizon_label": "40h",
        "displacement_mult": 1.05,
    },
    "1d": {
        "minutes": 1440,
        "swing_period": 3,
        "channel_lookback": 45,
        "fibo_lookback": 90,
        "tm_horizon_bars": 10,
        "tm_horizon_label": "10d",
        "displacement_mult": 1.0,
    },
}


def get_timeframe_config(timeframe: str) -> Dict[str, Any]:
    """Return timeframe-specific calibration parameters."""
    tf = (timeframe or "1h").strip().lower()
    return TIMEFRAME_CONFIGS.get(tf, TIMEFRAME_CONFIGS["1h"])


def list_registered_symbols() -> List[Dict[str, Any]]:
    """Return all registered symbols for frontend dynamic rendering."""
    return [p.to_dict() for p in SYMBOL_REGISTRY]


def _classify_unknown_symbol(raw_symbol: str) -> tuple[str, int, float, tuple[str, ...]]:
    """Auto-classify any new symbol by naming convention into (asset_class, decimals, base_threshold, aliases)."""
    u = raw_symbol.upper().replace("/", "").strip()
    base = u.split(".")[0]

    # Crypto
    if any(tok in base for tok in ("BTC", "ETH", "SOL", "XRP", "BNB", "ADA", "DOGE")):
        coin = base.replace("USD", "").replace("USDT", "")
        return "crypto", 2, 0.75, (u, base, coin, "CRYPTO")

    # Precious metals
    if base.startswith(("XAU", "XAG", "XPT", "XPD")):
        metal = "GOLD" if base.startswith("XAU") else "SILVER" if base.startswith("XAG") else base[:3]
        return "metal", 2 if base.startswith("XAU") else 3, 0.20, (u, base, base[:3], metal)

    # Energy / Commodities
    if any(tok in base for tok in ("OIL", "BRENT", "WTI", "NATGAS", "NG")):
        return "energy", 2, 0.40, (u, base, "OIL", "CRUDE", "ENERGY")

    # Indices
    if ".INDX" in u or any(tok in base for tok in ("SPX", "US500", "US30", "DJI", "NDX", "NAS", "DAX", "FTSE", "NIKKEI", "NI225", "CAC", "HSI", "VIX")):
        return "index", 2, 0.25, (u, base)

    # FX pairs (6 letters like EURUSD, GBPJPY, USDCHF)
    fx_ccys = {"EUR", "USD", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD", "TRY"}
    if len(base) == 6 and base[:3] in fx_ccys and base[3:] in fx_ccys:
        is_jpy = base.endswith("JPY")
        return ("jpy_fx" if is_jpy else "fx"), (3 if is_jpy else 5), 0.12, (u, base, f"{base[:3]}/{base[3:]}", base[:3], base[3:])

    # Default equity / CFD
    return "equity", 2, 0.35, (u, base)


def _infer_decimals_from_candles(candles: Sequence[Dict[str, Any]], fallback: int) -> int:
    """Refine price decimal places from actual live candle values when available."""
    if not candles:
        return fallback
    last_close = float(candles[-1].get("close", 0) or 0)
    if last_close <= 0:
        return fallback
    if last_close < 5.0:
        return max(fallback, 4)
    if last_close < 20.0:
        return max(fallback, 3)
    return fallback


def _calibrate_threshold_from_candles(candles: Sequence[Dict[str, Any]], fallback: float) -> float:
    """Auto-calibrate the 5m news verification threshold from live candle volatility."""
    if len(candles) < 20:
        return fallback
    moves: List[float] = []
    for c in candles[-80:]:
        o = float(c.get("open", 0) or 0)
        cl = float(c.get("close", 0) or 0)
        if o > 0:
            moves.append(abs((cl - o) / o) * 100.0)
    if len(moves) < 10:
        return fallback
    med = statistics.median(moves)
    # 2.2x median bar body move captures statistically meaningful displacement
    calibrated = round(max(0.08, min(1.50, med * 2.2)), 2)
    return calibrated


def resolve_symbol_profile(
    symbol: str,
    candles: Optional[Sequence[Dict[str, Any]]] = None,
) -> SymbolProfile:
    """Resolve a registered symbol OR dynamically auto-profile ANY brand-new symbol."""
    clean = (symbol or "NDX.INDX").strip()
    upper = clean.upper()

    canonical = _ALIAS_TO_SYMBOL.get(upper)
    if canonical and canonical.upper() in _REGISTRY_BY_SYMBOL:
        return _REGISTRY_BY_SYMBOL[canonical.upper()]

    # Dynamic auto-profile for any newly introduced symbol!
    asset_class, base_dec, base_thresh, aliases = _classify_unknown_symbol(clean)
    decimals = _infer_decimals_from_candles(candles or [], base_dec)
    threshold_pct = _calibrate_threshold_from_candles(candles or [], base_thresh)
    short_label = upper.split(".")[0][:8]

    return SymbolProfile(
        symbol=clean,
        label=short_label,
        full_name=f"{short_label} ({asset_class.upper()})",
        asset_class=asset_class,
        decimals=decimals,
        threshold_pct=threshold_pct,
        has_gex=False,
        smc_swing_period=3,
        smc_min_displacement_atr=1.2,
        news_aliases=aliases,
    )


def compute_volatility_harmonic_deviation(
    candles: Sequence[Dict[str, Any]],
    atr: float,
) -> float:
    """Compute a volatility-adaptive ZigZag pivot deviation for Harmonic detection.

    Automatically scales to BOTH timeframe and instrument volatility (e.g.,
    low-vol EURUSD 5m vs high-vol BTCUSD 1d).
    """
    if not candles or atr <= 0:
        return 0.008
    last_close = float(candles[-1].get("close", 0) or 0)
    if last_close <= 0:
        return 0.008
    atr_pct = atr / last_close
    # 1.75x ATR% catches genuine structural swings across any symbol/TF without noise
    return round(max(0.0012, min(0.045, atr_pct * 1.75)), 5)

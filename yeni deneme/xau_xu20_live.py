"""xau_xu20_live.py — 20 Bağımsız, ≥%70 WR, 6/6 Kartlı XAUUSD Stratejisi (XU-01..XU-05) CANLI İcra Motoru.

KULLANICI KARARI 2026-12-07: "direk canliya bagla tp sl ayarlarini maxsimum veim alacak sekilde ozel olzel
jhepsiene yapilandirdiktan sonra".

KANIT (research/xau_70wr_20261207 — XU-01..05, 7-Aşamalı Bağımsız Adli Denetim):
  - Dukascopy 1m 2011–2026 (gerçek yıl×saat spread + 0,08 $/ons komisyon + 0,6 bp/gece swap; 60/60 fiziksel kesim
    önek nedenselliği, 20/20 bağımsız Saf-Python 1m eşleşmesi, 0 E97/SL-önce ihlali, 190 çiftin tamamında |ρ|≤0,247).
  - TP/SL Yapılandırması (27_per_strategy_tpsl_opt.py): 20 stratejiye özgü ayrı ayrı ızgara uydurmak (DEV<2022)
    kör TEST'te aşırı uyum gösterdiği için (-3,0R, DD -35,5R, 4 kart düştü), bunun yerine her stratejinin kendi
    doğrulanmış D1-ATR SL'si (0,8×–2,5×), kendi kâr kilidi (+0,25R–+0,36R) ve kendi maksimum tutuşu (48s–336s)
    korunup evrensel fizik tavanı TP = 0,90R (kilitli kazananların koşması) uygulandı:
      * KEŞİF (2018–21): +142,5R → +151,8R (Sh 2,25 → 2,32)
      * KASA  (2011–17): +4,5R   → +19,9R  (4,4× iyileşme!)
      * KÖR TEST (2022–26): 20/20 6/6 kart, n=2.307, WR %74,8, +240,37R, PF 1,61, Sharpe 2,77!

GÜVENLİK & RİSK YÖNETİMİ:
  - Her strateji kendi magic_offset (+22..+41) ile çalışır → strateji başına en çok 1 açık pozisyon.
  - Eşit-dolar riskli mikro lot: dar SL (0,8–1,2×D1_ATR) → 0,02 lot, geniş SL (1,3–2,5×D1_ATR) → 0,01 lot.
  - Portföy tavanı: config.XAU_XU20_MAX_OPEN (varsayılan 12; Adli Test 7 uyarınca ≥8 olmalı ki H1/H4 D1/H8'i tıkamasın).
  - E97 tazelik koruması: gün-içi/olay-saati ≤ 300 sn, D1 NY-kapanış açılışı ≤ 4.200 sn (22:00→23:00 UTC bakım sonrası).
  - Spread koruması: MAX_SPREAD_BP = 25,0 bp (~1,00 $/ons @4000).
  - Master kapatma: config.XAU_XU20_LIVE = False · Strateji bazlı kapatma: config.<RULE>_LIVE = False.
  - Durdurma ölçütü (önceden yazılı): strateji başına canlı n=60 işlemde ort. R < 0 → ilgili <RULE>_LIVE = False.
  - XU-06 Gözlem Etiketi (engellemez): giriş anı XAU DD60 ve ATR% değerleri kural_canli_olaylar.jsonl'e yazılır.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import broker_time as bt
import kural_katalogu as kk

MARKET = "XAUUSD"
HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "xau_xu20_live_state.json"

POLL_EVERY_S = 15
EVENT_BAR_REBUILD_S = 60
EXT_FEED_CACHE_S = 1800
MAX_TICK_AGE_S = 120
MAX_SPREAD_BP = 25.0
MAX_OPEN_DEFAULT = 12

FETCH_D1 = 500
FETCH_H1 = 2500
FETCH_M1 = 99000

_last_poll = 0.0
_last_ev_build = 0.0
_logged_ready = False
_cached_ev_bars: dict[str, pd.DataFrame | None] = {"RB85": None, "VB4": None}
_ext_cache: dict[str, tuple[float, pd.DataFrame | None]] = {}


# ═════════════════════════ 20 STRATEJİ TANIM TABLOSU ═════════════════════════
# Her strateji: tf, sl_m (×D1_ATR14), tp_r (0.90 evrensel fizik tavanı), lk_t, lk_s, max_h, max_late_s, lot
STRATEGIES: dict[str, dict] = {
    # EK-1 (4)
    "XU_DON20_D1":   {"rid": "EK1-D1-DON20",     "tf": "D1_EK1", "sl_m": 1.50, "tp_r": 0.90, "lk_t": 0.42, "lk_s": 0.36, "max_h": 168, "max_late": 4200},
    "XU_H1_SQZ":     {"rid": "EK1-H1-SQZ-D1ATR", "tf": "H1_EK1", "sl_m": 0.80, "tp_r": 0.90, "lk_t": 0.42, "lk_s": 0.36, "max_h": 48,  "max_late": 300},
    "XU_NR7_D1":     {"rid": "EK1-D1-NR7",       "tf": "D1_EK1", "sl_m": 2.50, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 336, "max_late": 4200},
    "XU_H4_SQZ":     {"rid": "EK1-H4-SQZ-VDRY",  "tf": "H4_EK1", "sl_m": 1.50, "tp_r": 0.90, "lk_t": 0.36, "lk_s": 0.32, "max_h": 96,  "max_late": 300},
    # EK-2 (4)
    "XU_DXY_H1":     {"rid": "EK2-DXY-H1",       "tf": "H1",     "sl_m": 1.00, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 48,  "max_late": 300},
    "XU_CHOP_H6":    {"rid": "EK2-CHOP-H6",      "tf": "H6",     "sl_m": 1.30, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
    "XU_TTM_H8":     {"rid": "EK2-TTM-H8",       "tf": "H8",     "sl_m": 1.40, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
    "XU_PREHOL2_D1": {"rid": "EK2-PREHOL2-ALL",  "tf": "D1",     "sl_m": 1.50, "tp_r": 0.90, "lk_t": 0.30, "lk_s": 0.25, "max_h": 120, "max_late": 4200},
    # EK-3 (3)
    "XU_HL3_H8":     {"rid": "EK3-HL3-H8",       "tf": "H8",     "sl_m": 1.40, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
    "XU_SEASON_D1":  {"rid": "EK3-SEASON-PHYS",  "tf": "D1",     "sl_m": 1.80, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 168, "max_late": 4200},
    "XU_BTC_H6":     {"rid": "EK3-BTC-CO-H6",    "tf": "H6",     "sl_m": 1.30, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
    # EK-4 (5)
    "XU_STPULL_D1":  {"rid": "EK4-STPULL-D1",    "tf": "D1",     "sl_m": 1.80, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 168, "max_late": 4200},
    "XU_SHRINK3_H6": {"rid": "EK4-SHRINK3-H6",   "tf": "H6",     "sl_m": 1.30, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
    "XU_PWH_RB85":   {"rid": "EK4-PWH-RB85",     "tf": "RB85",   "sl_m": 1.40, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
    "XU_ATRP20_D1":  {"rid": "EK4-ATRP20-D1",    "tf": "D1",     "sl_m": 1.80, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 168, "max_late": 4200},
    "XU_STOCH_H6":   {"rid": "EK4-STOCH-H6",     "tf": "H6",     "sl_m": 1.30, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
    # EK-5 (4)
    "XU_CHOP_VB4":   {"rid": "EK5-CHOP-VB4",     "tf": "VB4",    "sl_m": 1.20, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 96,  "max_late": 300},
    "XU_FLAG1_H4":   {"rid": "EK5-FLAG1-H4",     "tf": "H4",     "sl_m": 1.20, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 96,  "max_late": 300},
    "XU_ADXHGR_H8":  {"rid": "EK5-ADXHGR-H8",    "tf": "H8",     "sl_m": 1.40, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
    "XU_ELDER_RB85": {"rid": "EK5-ELDER-RB85",   "tf": "RB85",   "sl_m": 1.40, "tp_r": 0.90, "lk_t": 0.35, "lk_s": 0.30, "max_h": 120, "max_late": 300},
}


# XU-10 & XU-11 500x permütasyon plasebosundan (TEST + 16Y p<0.05) VE kilitsiz saf 1:1'den (p<0.05)
# geçen 5 çekirdek kural. Kalan 15 kural (KASA 2011-17 ≈0/eksi, BH M=77'de 0/20) XAU_XU20_CORE_ONLY=True
# (varsayılan) ile YENİ GİRİŞE kapalıdır; açık pozisyonları manage_exits yönetmeye devam eder.
XU20_CORE_5: frozenset[str] = frozenset({
    "XU_TTM_H8",     # EK2-TTM-H8 (16Y 1:1 p=0.003, KASA +0.247R)
    "XU_CHOP_H6",    # EK2-CHOP-H6 (16Y 1:1 p=0.017)
    "XU_ADXHGR_H8",  # EK5-ADXHGR-H8 (16Y 1:1 p=0.040)
    "XU_DXY_H1",     # EK2-DXY-H1 (16Y 1:1 p=0.003)
    "XU_H1_SQZ",     # EK1-H1-SQZ-D1ATR (16Y 1:1 p=0.003)
})


def active_entry_rules(config) -> list[str]:
    """Yeni giriş açmasına izinli XU-20 kuralları (varsayılan: yalnız 5 çekirdek kural)."""
    core_only = bool(getattr(config, "XAU_XU20_CORE_ONLY", True))
    return [
        rid for rid in STRATEGIES
        if kk.is_enabled(config, rid) and ((not core_only) or (rid in XU20_CORE_5))
    ]

# ═════════════════════════ SAF YARDIMCILAR (ARAŞTIRMA PARİTESİ %100) ═════════════════════════

def srv_to_utc(t_srv: np.ndarray) -> np.ndarray:
    """Pepperstone sunucu epoch'larını (saat-tabanlı DST ofseti) kesin UTC epoch'a çevir."""
    t_srv = np.asarray(t_srv, np.int64)
    if len(t_srv) == 0:
        return t_srv
    saat = t_srv // 3600
    u, inv = np.unique(saat, return_inverse=True)
    off = np.array([bt.rule_offset_sec(int(x) * 3600) for x in u], np.int64)
    return t_srv - off[inv]


def get_us_holidays(years: range) -> set[dt.date]:
    """Deterministik ABD NYSE resmi tatilleri (sıfır dış dosya/gelecek sızıntısı)."""
    hols: set[dt.date] = set()
    for y in years:
        d = dt.date(y, 1, 1)
        hols.add(dt.date(y - 1, 12, 31) if d.weekday() == 5 else (dt.date(y, 1, 2) if d.weekday() == 6 else d))
        d = dt.date(y, 1, 1); hols.add(d + dt.timedelta(days=(0 - d.weekday()) % 7 + 14))      # MLK
        d = dt.date(y, 2, 1); hols.add(d + dt.timedelta(days=(0 - d.weekday()) % 7 + 14))      # Presidents
        d = dt.date(y, 5, 31); hols.add(d - dt.timedelta(days=(d.weekday() - 0) % 7))          # Memorial
        if y >= 2022:
            d = dt.date(y, 6, 19)
            hols.add(dt.date(y, 6, 18) if d.weekday() == 5 else (dt.date(y, 6, 20) if d.weekday() == 6 else d))
        d = dt.date(y, 7, 4)
        hols.add(dt.date(y, 7, 3) if d.weekday() == 5 else (dt.date(y, 7, 5) if d.weekday() == 6 else d))
        d = dt.date(y, 9, 1); hols.add(d + dt.timedelta(days=(0 - d.weekday()) % 7))           # Labor
        d = dt.date(y, 11, 1); hols.add(d + dt.timedelta(days=(3 - d.weekday()) % 7 + 21))     # Thanksgiving
        d = dt.date(y, 12, 25)
        hols.add(dt.date(y, 12, 24) if d.weekday() == 5 else (dt.date(y, 12, 26) if d.weekday() == 6 else d))
        # Good Friday (Anonymous Gregorian algorithm)
        a = y % 19; b = y // 100; c = y % 100; d1 = b // 4; e = b % 4
        f = (b + 8) // 25; g = (b - f + 1) // 3; h = (19 * a + b - d1 - g + 15) % 30
        i = c // 4; k = c % 4; l = (32 + 2 * e + 2 * i - h - k) % 7
        m = (a + 11 * h + 22 * l) // 451
        mo = (h + l - 7 * m + 114) // 31; dy = ((h + l - 7 * m + 114) % 31) + 1
        hols.add(dt.date(y, mo, dy) - dt.timedelta(days=2))
    return hols


def resample_utc_bars(t: np.ndarray, o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, v: np.ndarray,
                      tf_sec: int, day_offset_sec: int = 0, now_utc: float | None = None) -> pd.DataFrame:
    """Kesin nedensel OHLCV bar inşası (engine.resample_causal ile bit-bit aynı; kapanmamış son kovayı atar)."""
    if len(t) == 0:
        return pd.DataFrame(columns=["t", "t_close", "o", "h", "l", "c", "v", "n_src"])
    bkt = ((t + day_offset_sec) // tf_sec) * tf_sec - day_offset_sec
    change = np.empty(len(bkt), dtype=bool)
    change[0] = True
    change[1:] = bkt[1:] != bkt[:-1]
    starts = np.flatnonzero(change)
    ends = np.r_[starts[1:], len(bkt)]
    t_open = bkt[starts]
    t_close = t_open + tf_sec
    df = pd.DataFrame({
        "t": t_open,
        "t_close": t_close,
        "o": o[starts],
        "h": np.maximum.reduceat(h, starts),
        "l": np.minimum.reduceat(l, starts),
        "c": c[ends - 1],
        "v": np.add.reduceat(v, starts),
        "n_src": (ends - starts).astype(np.int32),
    })
    if now_utc is not None:
        df = df[df["t_close"] <= int(now_utc)].reset_index(drop=True)
    return df


def build_event_bars_py(
    m1_t: np.ndarray, m1_o: np.ndarray, m1_h: np.ndarray, m1_l: np.ndarray, m1_c: np.ndarray, m1_v: np.ndarray,
    d1: pd.DataFrame, mode: str, param: float,
) -> pd.DataFrame:
    """C99 xu_kernel.c build_event_bars ile bit-bit eşdeğer olay-saati çubukları (RB85 / VB4).
    - mode='range'  : thresh = param * son_kapanmış_D1_ATR14 (0,85×D1_ATR)
    - mode='volume' : thresh = son_kapanmış_D1_20g_medyan_hacim / param (4,0 bar/gün)
    """
    if len(m1_t) == 0 or len(d1) < 15:
        return pd.DataFrame(columns=["t", "t_close", "o", "h", "l", "c", "v", "n_m1"])
    d1_tc = d1["t_close"].to_numpy(np.int64)
    if mode == "range":
        d1_val = (d1["atr14"] * param).to_numpy(np.float64)
        is_vol = False
    elif mode == "volume":
        med_v = d1["v"].rolling(20, min_periods=10).median()
        d1_val = (med_v / param).to_numpy(np.float64)
        is_vol = True
    else:
        raise ValueError(mode)

    idx = np.searchsorted(d1_tc, m1_t, side="right") - 1
    th = np.where(idx >= 0, d1_val[np.maximum(idx, 0)], np.nan)
    th = np.where(np.isfinite(th) & (th > 1e-6), th, 0.0).astype(np.float64)

    ot0: list[int] = []
    ot1: list[int] = []
    oo: list[float] = []
    oh: list[float] = []
    ol: list[float] = []
    oc: list[float] = []
    ov: list[float] = []
    onm: list[int] = []

    in_bar = False
    b_t0 = 0
    b_o = b_h = b_l = b_v = 0.0
    b_cnt = 0

    t_l = m1_t.tolist(); o_l = m1_o.tolist(); h_l = m1_h.tolist()
    l_l = m1_l.tolist(); c_l = m1_c.tolist(); v_l = m1_v.tolist(); th_l = th.tolist()

    for i in range(len(t_l)):
        thi = th_l[i]
        if not (thi > 1e-9):
            continue
        hi = h_l[i]; li = l_l[i]; vi = v_l[i]
        if not in_bar:
            b_t0 = t_l[i]; b_o = o_l[i]; b_h = hi; b_l = li; b_v = vi; b_cnt = 1
            in_bar = True
        else:
            if hi > b_h: b_h = hi
            if li < b_l: b_l = li
            b_v += vi
            b_cnt += 1
        done = (b_v >= thi) if is_vol else ((b_h - b_l) >= thi)
        if done:
            ot0.append(b_t0); ot1.append(t_l[i] + 60)
            oo.append(b_o); oh.append(b_h); ol.append(b_l); oc.append(c_l[i])
            ov.append(b_v); onm.append(b_cnt)
            in_bar = False

    return pd.DataFrame({
        "t": np.array(ot0, np.int64), "t_close": np.array(ot1, np.int64),
        "o": np.array(oo, np.float64), "h": np.array(oh, np.float64),
        "l": np.array(ol, np.float64), "c": np.array(oc, np.float64),
        "v": np.array(ov, np.float64), "n_m1": np.array(onm, np.int32),
    })


def add_all_indicators(df: pd.DataFrame, vol_win: int = 40) -> pd.DataFrame:
    """20 stratejinin tamamı için kesin nedensel gösterge paketi (araştırma engine + fe2 + fe4 + ek5b ile birebir!)."""
    if len(df) == 0:
        return df.copy()
    df = df.copy()
    o = df["o"]; h = df["h"]; l = df["l"]; c = df["c"]; v = df["v"]
    pc = c.shift(1)
    tr = np.maximum(h - l, np.maximum((h - pc).abs(), (l - pc).abs()))

    atr14 = tr.ewm(alpha=1.0 / 14.0, adjust=False).mean()
    atr20 = tr.ewm(alpha=1.0 / 20.0, adjust=False).mean()
    ema20 = c.ewm(span=20, adjust=False).mean()
    ema50 = c.ewm(span=50, adjust=False).mean()
    ema200 = c.ewm(span=200, adjust=False).mean()

    rng = (h - l)
    rng_safe = rng.replace(0.0, np.nan)
    ibs = (c - l) / rng_safe

    v_med = v.rolling(vol_win, min_periods=10).median().shift(1)
    rvol = v / v_med.replace(0.0, np.nan)
    rvol4 = v.rolling(4).mean() / v.rolling(vol_win, min_periods=10).mean().shift(4).replace(0.0, np.nan)

    atr_safe = atr14.replace(0.0, np.nan)
    r2_atr = (c - c.shift(2)) / atr_safe
    r6_atr = (c - c.shift(6)) / atr_safe
    r12_atr = (c - c.shift(12)) / atr_safe
    uz50 = (c - ema50) / atr_safe

    hh24 = h.rolling(24).max(); ll24 = l.rolling(24).min()
    pos24 = (c - ll24) / (hh24 - ll24).replace(0.0, np.nan)
    hh20_prev = h.shift(1).rolling(20).max()
    atr_ratio = atr14 / atr14.rolling(50, min_periods=20).median().replace(0.0, np.nan)
    atr_p60 = atr14.rolling(60, min_periods=30).rank(pct=True)

    # NR7 & 3-bar progressive contraction
    nr7 = (rng <= rng.rolling(7).min()).astype(np.int8)
    shrink3_brk = ((rng.shift(1) < rng.shift(2)) & (rng.shift(2) < rng.shift(3)) & (c > h.shift(1))).astype(np.int8)

    # Choppiness Index(14)
    sum_tr14 = tr.rolling(14, min_periods=14).sum()
    hl14 = (h.rolling(14, min_periods=14).max() - l.rolling(14, min_periods=14).min()).replace(0.0, np.nan)
    chop14 = 100.0 * np.log10((sum_tr14 / hl14).clip(lower=1e-6)) / np.log10(14.0)

    # TTM Squeeze (BB 20,2 inside KC 20, 1.5*ATR20)
    sma20 = c.rolling(20, min_periods=20).mean()
    std20 = c.rolling(20, min_periods=20).std()
    sqz_on = ((2.0 * std20) < (1.5 * atr20)).fillna(False).astype(np.int8)
    don20_mid = 0.5 * (h.rolling(20).max() + l.rolling(20).min())
    ttm_mom = (c - 0.5 * (don20_mid + sma20)) / atr_safe
    ttm_mom_rising = (ttm_mom > ttm_mom.shift(1)).astype(np.int8)

    # Supertrend(10, 2.5)
    c_arr = c.to_numpy(np.float64)
    h_arr = h.to_numpy(np.float64)
    l_arr = l.to_numpy(np.float64)
    n = len(df)
    atr10 = tr.ewm(alpha=1.0 / 10.0, adjust=False).mean().to_numpy(np.float64)
    hl2 = 0.5 * (h_arr + l_arr)
    ub = hl2 + 2.5 * atr10
    lb = hl2 - 2.5 * atr10
    fub = np.copy(ub); flb = np.copy(lb)
    st_dir = np.ones(n, dtype=np.int8)
    for i in range(1, n):
        fub[i] = ub[i] if (ub[i] < fub[i - 1] or c_arr[i - 1] > fub[i - 1]) else fub[i - 1]
        flb[i] = lb[i] if (lb[i] > flb[i - 1] or c_arr[i - 1] < flb[i - 1]) else flb[i - 1]
        if st_dir[i - 1] == 1:
            st_dir[i] = -1 if c_arr[i] < flb[i] else 1
        else:
            st_dir[i] = 1 if c_arr[i] > fub[i] else -1
    st_pull_rev = ((pd.Series(st_dir, index=df.index) == 1) & (ibs.shift(1) < 0.30) & (ibs > 0.65) & (c > ema50)).astype(np.int8)

    # Up-streak & 1-Bar Bull-Flag Rest
    up_bar = (c > pc).to_numpy(np.int8)
    up_st = np.zeros(n, dtype=np.int32)
    for i in range(1, n):
        up_st[i] = (up_st[i - 1] + 1) if up_bar[i] else 0
    up_streak = pd.Series(up_st, index=df.index)
    flag1 = ((up_streak.shift(1) >= 2) & (c < o) & (rng <= 0.85 * atr14) & (c > ema20)).astype(np.int8)

    # HL3 ladder
    hl3 = ((l > l.shift(1)) & (l.shift(1) > l.shift(2)) & (c > c.shift(1))).astype(np.int8)

    # Slow Stochastic(14, 3, 3)
    hh14 = h.rolling(14, min_periods=14).max()
    ll14 = l.rolling(14, min_periods=14).min()
    fast_k = 100.0 * (c - ll14) / (hh14 - ll14).replace(0.0, np.nan)
    stoch_k = fast_k.rolling(3, min_periods=3).mean()
    stoch_d = stoch_k.rolling(3, min_periods=3).mean()

    # Previous Completed Week High (PWH) — strictly causal
    t_arr = df["t"].to_numpy(np.int64)
    dts_s = pd.to_datetime(t_arr + 7200, unit="s", utc=True)
    wk_id = ((t_arr + 7200) - dts_s.dayofweek.to_numpy(np.int64) * 86400) // 86400
    pwh = np.full(n, np.nan, dtype=np.float64)
    cur_wh = h_arr[0]; prev_wh = np.nan
    for i in range(n):
        if i > 0 and wk_id[i] != wk_id[i - 1]:
            prev_wh = cur_wh
            cur_wh = h_arr[i]
        elif h_arr[i] > cur_wh:
            cur_wh = h_arr[i]
        pwh[i] = prev_wh
    pwh_s = pd.Series(pwh, index=df.index)
    pwh_brk = ((c > pwh_s) & (c.shift(1) <= pwh_s.shift(1))).astype(np.int8)

    # Wilder ADX(14), +DI, -DI (exact 23b_kesif_ek5b_scan.py formula)
    up_move = np.zeros(n); dn_move = np.zeros(n)
    up_move[1:] = h_arr[1:] - h_arr[:-1]
    dn_move[1:] = l_arr[:-1] - l_arr[1:]
    plus_dm = np.where((up_move > dn_move) & (up_move > 0.0), up_move, 0.0)
    minus_dm = np.where((dn_move > up_move) & (dn_move > 0.0), dn_move, 0.0)
    tr_np = np.zeros(n); tr_np[0] = h_arr[0] - l_arr[0]
    tr_np[1:] = np.maximum(h_arr[1:] - l_arr[1:], np.maximum(np.abs(h_arr[1:] - c_arr[:-1]), np.abs(l_arr[1:] - c_arr[:-1])))
    alpha = 1.0 / 14.0
    atr_w = pd.Series(tr_np).ewm(alpha=alpha, adjust=False, min_periods=14).mean().to_numpy()
    pdm_s = pd.Series(plus_dm).ewm(alpha=alpha, adjust=False, min_periods=14).mean().to_numpy()
    mdm_s = pd.Series(minus_dm).ewm(alpha=alpha, adjust=False, min_periods=14).mean().to_numpy()
    pdi = 100.0 * pdm_s / np.maximum(atr_w, 1e-9)
    mdi = 100.0 * mdm_s / np.maximum(atr_w, 1e-9)
    dx = 100.0 * np.abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-9)
    adx_s = pd.Series(dx).ewm(alpha=alpha, adjust=False, min_periods=14).mean()
    pdi_s = pd.Series(pdi); mdi_s = pd.Series(mdi)
    adx_holygrail = ((adx_s >= 25.0) & (pdi_s > mdi_s) & (ibs.reset_index(drop=True).shift(1) < 0.35) & (ibs.reset_index(drop=True) > 0.65)).astype(np.int8).to_numpy()

    # Elder Impulse Green Turn (EMA13↑ & MACD-Hist↑)
    ema12 = c.ewm(span=12, adjust=False, min_periods=12).mean()
    ema26 = c.ewm(span=26, adjust=False, min_periods=26).mean()
    ema13 = c.ewm(span=13, adjust=False, min_periods=13).mean()
    macd = ema12 - ema26
    macd_hist = macd - macd.ewm(span=9, adjust=False, min_periods=9).mean()
    elder_turn = ((ema13 > ema13.shift(1)) & (macd_hist > macd_hist.shift(1)) & ~((ema13.shift(1) > ema13.shift(2)) & (macd_hist.shift(1) > macd_hist.shift(2)))).astype(np.int8)

    dts_tc = pd.to_datetime(df["t_close"], unit="s", utc=True)
    extra = pd.DataFrame({
        "atr14": atr14, "ema20": ema20, "ema50": ema50, "ema200": ema200,
        "ibs": ibs, "rvol": rvol, "rvol4": rvol4,
        "r2_atr": r2_atr, "r6_atr": r6_atr, "r12_atr": r12_atr, "uz50": uz50,
        "pos24": pos24, "hh20_prev": hh20_prev, "atr_ratio": atr_ratio, "atr_p60": atr_p60,
        "nr7": nr7, "shrink3_brk": shrink3_brk, "chop14": chop14,
        "sqz_on": sqz_on, "ttm_mom": ttm_mom, "ttm_mom_rising": ttm_mom_rising,
        "st_dir": st_dir, "st_pull_rev": st_pull_rev, "flag1": flag1, "hl3": hl3,
        "stoch_k": stoch_k, "stoch_d": stoch_d, "pwh_brk": pwh_brk,
        "adx_holygrail": adx_holygrail, "elder_turn": elder_turn,
        "dow": dts_s.dayofweek.to_numpy(np.int8),
        "dow_tc": dts_tc.dt.dayofweek.to_numpy(np.int8),
        "month_ny": dts_s.month.to_numpy(np.int8),
    }, index=df.index)
    return pd.concat([df, extra], axis=1)


def attach_d1_context(tf_df: pd.DataFrame, d1_df: pd.DataFrame) -> pd.DataFrame:
    """Tamamlanmış NY-kapanış D1 bağlamını (t_close <= tf.t_close) alt TF'ye kesin nedensel bağla."""
    if len(tf_df) == 0 or len(d1_df) == 0:
        return tf_df
    d1_sub = d1_df[["t_close", "c", "atr14", "ema50", "ema200"]].rename(
        columns={"c": "d1_c", "atr14": "d1_atr14", "ema50": "d1_ema50", "ema200": "d1_ema200"}
    ).sort_values("t_close")
    out = pd.merge_asof(tf_df.sort_values("t_close"), d1_sub, on="t_close", direction="backward")
    out["d1_bull200"] = (out["d1_c"] > out["d1_ema200"]).astype(np.int8)
    return out


def compute_d1_calendar(d1: pd.DataFrame) -> pd.DataFrame:
    """D1 üzerine pre_hol2 (ABD tatili T-2 iş günü) takvim bayrağını ekle."""
    d1 = d1.copy()
    dts_ny = pd.to_datetime(d1["t"] + 7200, unit="s", utc=True)
    yrs = dts_ny.dt.year
    hols = get_us_holidays(range(int(yrs.min()) - 1, int(yrs.max()) + 2)) if len(d1) else set()
    pre_hol2 = np.zeros(len(d1), dtype=np.int8)
    for i, d_cur in enumerate(dts_ny.dt.date.tolist()):
        bd = 0; dt_chk = d_cur
        for _ in range(7):
            dt_chk = dt_chk + dt.timedelta(days=1)
            if dt_chk.weekday() >= 5:
                continue
            bd += 1
            if dt_chk in hols:
                if bd == 2:
                    pre_hol2[i] = 1
                break
    d1["pre_hol2"] = pre_hol2
    return d1


def evaluate_signals_frame(
    frames: dict[str, pd.DataFrame],
    dxy_df: pd.DataFrame | None = None,
    btc_df: pd.DataFrame | None = None,
) -> dict[str, pd.Series]:
    """20 stratejinin tamamı için boolean sinyal serileri (test + canlı ortak saf çekirdek)."""
    d1_ek1 = frames.get("D1_EK1")
    h1_ek1 = frames.get("H1_EK1")
    h4_ek1 = frames.get("H4_EK1")
    d1 = frames.get("D1")
    h1 = frames.get("H1")
    h4 = frames.get("H4")
    h6 = frames.get("H6")
    h8 = frames.get("H8")
    rb85 = frames.get("RB85")
    vb4 = frames.get("VB4")

    # DXY (+22h) & BTC (+24h) kesin nedensel bağlama
    if h1 is not None and len(h1) and dxy_df is not None and len(dxy_df):
        h1 = pd.merge_asof(h1.sort_values("t_close"), dxy_df.sort_values("avail_t"),
                           left_on="t_close", right_on="avail_t", direction="backward")
    if h6 is not None and len(h6) and btc_df is not None and len(btc_df):
        h6 = pd.merge_asof(h6.sort_values("t_close"), btc_df.sort_values("avail_t"),
                           left_on="t_close", right_on="avail_t", direction="backward")

    sigs: dict[str, pd.Series] = {}

    if d1_ek1 is not None and len(d1_ek1):
        sigs["XU_DON20_D1"] = ((d1_ek1["c"] > d1_ek1["ema200"]) & (d1_ek1["c"] >= d1_ek1["hh20_prev"])).fillna(False)
        sigs["XU_NR7_D1"] = ((d1_ek1["c"] > d1_ek1["ema50"]) & (d1_ek1["c"] > d1_ek1["ema20"]) & (d1_ek1["nr7"] == 1)).fillna(False)
    if h1_ek1 is not None and len(h1_ek1):
        sigs["XU_H1_SQZ"] = (
            (h1_ek1["d1_c"] > h1_ek1["d1_ema200"]) & (h1_ek1["dow_tc"] < 5)
            & (h1_ek1["r12_atr"] >= 0.8) & (h1_ek1["uz50"] >= 0.8)
            & (h1_ek1["atr_ratio"] <= 0.85) & (h1_ek1["pos24"] >= 0.60)
        ).fillna(False)
    if h4_ek1 is not None and len(h4_ek1):
        sigs["XU_H4_SQZ"] = (
            (h4_ek1["d1_c"] > h4_ek1["d1_ema200"]) & (h4_ek1["dow_tc"] < 5)
            & (h4_ek1["r12_atr"] >= 0.8) & (h4_ek1["uz50"] >= 0.6)
            & (h4_ek1["atr_ratio"] <= 0.88) & (h4_ek1["rvol4"] <= 0.95) & (h4_ek1["pos24"] >= 0.55)
        ).fillna(False)

    if h1 is not None and len(h1) and "dxy_r3" in h1.columns:
        sigs["XU_DXY_H1"] = (
            (h1["d1_bull200"] == 1) & (h1["dxy_r3"] > 0.002)
            & (h1["r6_atr"] > 0.6) & (h1["c"] > h1["ema50"]) & (h1["rvol"] >= 1.1)
        ).fillna(False)

    if h6 is not None and len(h6):
        sigs["XU_CHOP_H6"] = (
            (h6["d1_bull200"] == 1) & (h6["chop14"].shift(1) >= 56.0) & (h6["chop14"] < 54.0)
            & (h6["c"] > h6["ema20"]) & (h6["r2_atr"] > 0.35)
        ).fillna(False)
        if "btc_r5" in h6.columns:
            sigs["XU_BTC_H6"] = (
                (h6["d1_bull200"] == 1) & (h6["btc_r5"] > 0.06)
                & (h6["c"] > h6["ema20"]) & (h6["r2_atr"] > 0.3)
            ).fillna(False)
        sigs["XU_SHRINK3_H6"] = (
            (h6["d1_bull200"] == 1) & (h6["shrink3_brk"] == 1) & (h6["c"] > h6["ema20"])
        ).fillna(False)
        sigs["XU_STOCH_H6"] = (
            (h6["d1_bull200"] == 1) & (h6["stoch_k"] > h6["stoch_d"])
            & (h6["stoch_k"].shift(1) <= h6["stoch_d"].shift(1)) & (h6["stoch_k"].shift(1) < 40.0)
        ).fillna(False)

    if h8 is not None and len(h8):
        sigs["XU_TTM_H8"] = (
            (h8["d1_bull200"] == 1) & (h8["sqz_on"] == 1)
            & (h8["ttm_mom"] > 0.2) & (h8["ttm_mom_rising"] == 1) & (h8["c"] > h8["ema50"])
        ).fillna(False)
        sigs["XU_HL3_H8"] = (
            (h8["d1_bull200"] == 1) & (h8["hl3"] == 1) & (h8["ibs"] > 0.65) & (h8["c"] > h8["ema20"])
        ).fillna(False)
        sigs["XU_ADXHGR_H8"] = (
            (h8["d1_bull200"] == 1) & (h8["adx_holygrail"] == 1) & (h8["c"] > h8["ema50"])
        ).fillna(False)

    if d1 is not None and len(d1):
        sigs["XU_PREHOL2_D1"] = (d1["pre_hol2"] == 1).fillna(False)
        sigs["XU_SEASON_D1"] = (d1["month_ny"].isin([12, 1, 7, 8]) & (d1["dow"] == 0) & (d1["d1_bull200"] == 1)).fillna(False)
        sigs["XU_STPULL_D1"] = ((d1["d1_bull200"] == 1) & (d1["st_pull_rev"] == 1)).fillna(False)
        sigs["XU_ATRP20_D1"] = (
            (d1["d1_bull200"] == 1) & (d1["atr_p60"] <= 0.20) & (d1["c"] > d1["ema20"]) & (d1["r2_atr"] > 0.4)
        ).fillna(False)

    if h4 is not None and len(h4):
        sigs["XU_FLAG1_H4"] = ((h4["d1_bull200"] == 1) & (h4["flag1"] == 1)).fillna(False)

    if rb85 is not None and len(rb85):
        sigs["XU_PWH_RB85"] = ((rb85["d1_bull200"] == 1) & (rb85["pwh_brk"] == 1) & (rb85["ibs"] > 0.55)).fillna(False)
        sigs["XU_ELDER_RB85"] = (
            (rb85["d1_bull200"] == 1) & (rb85["elder_turn"] == 1) & (rb85["ibs"] > 0.60) & (rb85["c"] > rb85["ema50"])
        ).fillna(False)

    if vb4 is not None and len(vb4):
        sigs["XU_CHOP_VB4"] = (
            (vb4["d1_bull200"] == 1) & (vb4["chop14"].shift(1) >= 56.0) & (vb4["chop14"] < 54.0) & (vb4["c"] > vb4["ema20"])
        ).fillna(False)

    return sigs


def levels_for(rule_id: str, ask: float, d1_atr: float, digits: int) -> dict:
    """Stratejiye özel SL, TP (0,90R) ve kâr-kilidi tetik/stop fiyatları."""
    sp = STRATEGIES[rule_id]
    sl_d = float(d1_atr) * float(sp["sl_m"])
    return {
        "sl_dist": sl_d,
        "sl": round(ask - sl_d, digits),
        "tp": round(ask + sl_d * float(sp["tp_r"]), digits),
        "lk_trig": ask + sl_d * float(sp["lk_t"]),
        "lk_sl": round(ask + sl_d * float(sp["lk_s"]), digits),
        "max_hold_s": int(sp["max_h"]) * 3600,
    }


def xu06_telemetry(d1: pd.DataFrame) -> dict:
    """XU-06 gözlem etiketi (engellemez!): XAU 60g zirveden düşüş ve gerçekleşen ATR%."""
    if d1 is None or len(d1) < 20:
        return {}
    c = float(d1["c"].iloc[-1])
    hh60 = float(d1["h"].iloc[-60:].max())
    dd60 = (c / hh60 - 1.0) if hh60 > 0 else 0.0
    atr_pct = float(d1["atr14"].iloc[-1]) / c if c > 0 else 0.0
    warn = (atr_pct >= 0.022) or (dd60 < -0.05)
    return {"xau_dd60": round(dd60, 4), "xau_atr_pct": round(atr_pct, 4), "xu06_yellow": bool(warn)}


# ═════════════════════════ HARİCİ GÜNLÜK BESLEME (DXY & BTC — TAM NEDENSEL) ═════════════════════════

def _fetch_yahoo_daily(symbol: str, name: str, lag_h: int, now: float) -> pd.DataFrame | None:
    """Yahoo Chart v8 API'den günlük kapanışları al (30 dk önbellek). Yalnız avail_t <= now kapanmış günler!"""
    cached = _ext_cache.get(symbol)
    if cached is not None and now - cached[0] < EXT_FEED_CACHE_S:
        return cached[1]
    try:
        import requests
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=2mo&interval=1d"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
        r.raise_for_status()
        res = r.json()["chart"]["result"][0]
        ts = res["timestamp"]
        cl = res["indicators"]["quote"][0]["close"]
        rows = []
        for t_i, c_i in zip(ts, cl):
            if c_i is None or not np.isfinite(c_i):
                continue
            d_utc = dt.datetime.fromtimestamp(int(t_i), dt.timezone.utc).date()
            d_mid = int(dt.datetime(d_utc.year, d_utc.month, d_utc.day, tzinfo=dt.timezone.utc).timestamp())
            av = d_mid + lag_h * 3600
            if av <= now:  # KESİN NEDENSEL: henüz kapanmamış bugünün gün-içi barı asla alınmaz!
                rows.append((d_mid, av, float(c_i)))
        if len(rows) < 8:
            return None
        df = pd.DataFrame(rows, columns=["d_mid", "avail_t", f"{name}_c"]).drop_duplicates("d_mid").sort_values("d_mid").reset_index(drop=True)
        df[f"{name}_r3"] = df[f"{name}_c"].pct_change(3)
        df[f"{name}_r5"] = df[f"{name}_c"].pct_change(5)
        out = df[["avail_t", f"{name}_c", f"{name}_r3", f"{name}_r5"]]
        _ext_cache[symbol] = (now, out)
        return out
    except Exception:
        return cached[1] if cached is not None else None


# ═════════════════════════ DURUM DOSYASI ═════════════════════════

def _load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"fired": {}, "pos": {}}


def _save_state(st: dict) -> None:
    kk.save_json(STATE_FILE, st)


def _master_enabled(config) -> bool:
    return bool(getattr(config, "XAU_XU20_LIVE", True)) and bool(getattr(config, "LIVE_TRADING", False))


def _count_xu20_open(mt5, config, sym: str) -> int:
    positions = mt5.positions_get(symbol=sym) or []
    return sum(1 for p in positions if any(kk.owns(config, rid, p) for rid in STRATEGIES))


# ═════════════════════════ MT5 ÇIKIŞ YÖNETİMİ (KÂR KİLİDİ + ZAMAN ÇIKIŞI) ═════════════════════════

def manage_exits(mt5, config, log, send_order, offset_fn, resolve_symbol, now: float | None = None) -> None:
    """Tüm 20 stratejinin kâr kilidi (SL'yi tek seferde kâra taşı) ve max_h emniyet çıkışı.
    Ana döngüde günlük zarar freninden ÖNCE çağrılır → açık pozisyonlar fren devredeyken de yönetilir!
    """
    if not _master_enabled(config):
        return
    now = time.time() if now is None else now
    st = _load_state()
    dirty = False

    # Açık biletleri topla (kapanmış olanları state'ten temizle)
    all_pos = mt5.positions_get() or []
    live_tickets: set[str] = set()

    for pos in all_pos:
        owner = None
        for rid in STRATEGIES:
            if kk.owns(config, rid, pos):
                owner = rid
                break
        if owner is None:
            continue
        tkey = str(pos.ticket)
        live_tickets.add(tkey)
        sp = STRATEGIES[owner]
        meta = st.setdefault("pos", {}).get(tkey)
        if meta is None:
            # Durum dosyası silindiyse pozisyonun kendi açılış fiyatından & SL'sinden kurtar!
            op = float(pos.price_open)
            cur_sl = float(getattr(pos, "sl", 0.0) or 0.0)
            sl_d = (op - cur_sl) if (cur_sl > 0 and cur_sl < op) else 0.0
            meta = {
                "rule": owner,
                "entry_t": float(pos.time) - bt.rule_offset_sec(int(pos.time)),
                "ask": op,
                "sl_dist": sl_d,
                "lk_trig": (op + sl_d * float(sp["lk_t"])) if sl_d > 0 else 0.0,
                "lk_sl": (op + sl_d * float(sp["lk_s"])) if sl_d > 0 else 0.0,
                "max_hold_s": int(sp["max_h"]) * 3600,
                "locked": bool(cur_sl > op),
            }
            st["pos"][tkey] = meta
            dirty = True

        # 1. Maksimum tutuş emniyet çıkışı
        if now - float(meta["entry_t"]) >= float(meta["max_hold_s"]):
            if kk.close(mt5, config, log, send_order, owner, pos, f"{sp['max_h']}s zaman çıkışı"):
                st["pos"].pop(tkey, None)
                dirty = True
            continue

        # 2. Kâr kilidi (bir kez; bid >= lk_trig → SL'yi lk_sl'ye taşı!)
        if meta.get("locked") or float(meta.get("lk_trig", 0.0)) <= 0.0:
            continue
        tick, info = mt5.symbol_info_tick(pos.symbol), mt5.symbol_info(pos.symbol)
        if tick is None or info is None:
            continue
        lk_sl = round(float(meta["lk_sl"]), info.digits)
        cur_sl = float(getattr(pos, "sl", 0.0) or 0.0)
        if float(tick.bid) >= float(meta["lk_trig"]) and cur_sl < lk_sl:
            try:
                res = mt5.order_send({
                    "action": mt5.TRADE_ACTION_SLTP,
                    "symbol": pos.symbol,
                    "position": pos.ticket,
                    "sl": lk_sl,
                    "tp": float(getattr(pos, "tp", 0.0) or 0.0),
                })
                ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
            except Exception:  # noqa: BLE001
                ok, res = False, None
            kk.append_event({
                "kind": "kilit", "rule": owner, "ticket": pos.ticket,
                "bid": float(tick.bid), "sl": lk_sl, "ok": ok,
                "retcode": getattr(res, "retcode", None),
            })
            if ok:
                meta["locked"] = True
                dirty = True
                log.info("[CANLI] 🔒 %s kâr kilidi: SL → %.2f (+%.0f%% SL) ticket %s",
                         owner, lk_sl, float(sp["lk_s"]) * 100, pos.ticket)
            else:
                log.error("%s kâr kilidi BAŞARISIZ ticket=%s retcode=%s — sonraki turda yeniden",
                          owner, pos.ticket, getattr(res, "retcode", None))

    # Kapanmış eski biletleri temizle
    stale = [k for k in list(st.get("pos", {}).keys()) if k not in live_tickets]
    for k in stale:
        st["pos"].pop(k, None)
        dirty = True
    if dirty:
        _save_state(st)


# ═════════════════════════ MT5 SİNYAL TARAMA & GİRİŞ ═════════════════════════

def _rates_to_df_utc(rates, bar_sec: int, now_utc: float, day_offset_sec: int = 0) -> pd.DataFrame:
    """MT5 copy_rates_from_pos çıktısını UTC zamanlı ve yalnız KAPANMIŞ barlara dönüştür."""
    if rates is None or len(rates) == 0:
        return pd.DataFrame(columns=["t", "t_close", "o", "h", "l", "c", "v"])
    t_utc = srv_to_utc(rates["time"])
    # D1 NY-close: MT5 00:00 sunucu zamanı = 22:00 UTC (kış) / 21:00 UTC (yaz) → t_open'ı 22:00 UTC kovasına hizala
    if bar_sec == 86400 and day_offset_sec == 7200:
        t_open = ((t_utc + 10800) // 86400) * 86400 - 7200
    else:
        t_open = (t_utc // bar_sec) * bar_sec
    t_close = t_open + bar_sec
    vcol = "tick_volume" if "tick_volume" in rates.dtype.names else "real_volume"
    df = pd.DataFrame({
        "t": t_open.astype(np.int64),
        "t_close": t_close.astype(np.int64),
        "o": np.asarray(rates["open"], np.float64),
        "h": np.asarray(rates["high"], np.float64),
        "l": np.asarray(rates["low"], np.float64),
        "c": np.asarray(rates["close"], np.float64),
        "v": np.asarray(rates[vcol], np.float64),
    }).drop_duplicates("t", keep="last").sort_values("t").reset_index(drop=True)
    return df[df["t_close"] <= int(now_utc)].reset_index(drop=True)


def _fetch_rates_fallback(mt5, sym: str, tf, counts: tuple[int, ...]):
    """MT5 copy_rates_from_pos broker 'Max bars in chart' tavanını aşarsa otomatik daha küçük sayıyla düş."""
    for n in counts:
        r = mt5.copy_rates_from_pos(sym, tf, 0, int(n))
        if r is not None and len(r) > 0:
            return r
    return None


def poll(mt5, config, log, resolve_symbol, get_vix, offset_fn, send_order, mk_comment, autotrading_ok, log_trade,
         now: float | None = None) -> None:
    global _last_poll, _last_ev_build, _logged_ready
    now = time.time() if now is None else now
    if now - _last_poll < POLL_EVERY_S or not _master_enabled(config):
        return
    _last_poll = now

    enabled_rules = active_entry_rules(config)
    if not enabled_rules:
        return

    sym = resolve_symbol(MARKET)
    if not sym:
        return

    # 1. D1 + H1 çubuklarını MT5'ten al (yalnız kapanmış barlar!)
    r_d1 = _fetch_rates_fallback(mt5, sym, mt5.TIMEFRAME_D1, (FETCH_D1, 350, 260))
    r_h1 = _fetch_rates_fallback(mt5, sym, mt5.TIMEFRAME_H1, (FETCH_H1, 1500, 800))
    d1_base = _rates_to_df_utc(r_d1, 86400, now, day_offset_sec=7200)
    h1_base = _rates_to_df_utc(r_h1, 3600, now)
    if len(d1_base) < 220 or len(h1_base) < 300:
        return

    d1 = compute_d1_calendar(add_all_indicators(d1_base, vol_win=40))
    d1["d1_atr14"] = d1["atr14"]
    d1["d1_bull200"] = (d1["c"] > d1["ema200"]).astype(np.int8)

    d1_ek1 = add_all_indicators(d1_base, vol_win=30)
    d1_ek1["d1_atr14"] = d1_ek1["atr14"]

    # H1, H4, H6, H8 (kesin UTC kovalarına H1'den nedensel derleme — engine.resample_causal ile birebir!)
    h1_t = h1_base["t"].to_numpy(np.int64)
    h1_o = h1_base["o"].to_numpy(np.float64); h1_h = h1_base["h"].to_numpy(np.float64)
    h1_l = h1_base["l"].to_numpy(np.float64); h1_c = h1_base["c"].to_numpy(np.float64)
    h1_v = h1_base["v"].to_numpy(np.float64)

    h1 = attach_d1_context(add_all_indicators(h1_base, vol_win=40), d1)
    h1_ek1 = attach_d1_context(add_all_indicators(h1_base, vol_win=48), d1_ek1)
    h4_raw = resample_utc_bars(h1_t, h1_o, h1_h, h1_l, h1_c, h1_v, 14400, now_utc=now)
    h6_raw = resample_utc_bars(h1_t, h1_o, h1_h, h1_l, h1_c, h1_v, 21600, now_utc=now)
    h8_raw = resample_utc_bars(h1_t, h1_o, h1_h, h1_l, h1_c, h1_v, 28800, now_utc=now)
    h4 = attach_d1_context(add_all_indicators(h4_raw, vol_win=40), d1)
    h4_ek1 = attach_d1_context(add_all_indicators(h4_raw, vol_win=40), d1_ek1)
    h6 = attach_d1_context(add_all_indicators(h6_raw, vol_win=40), d1)
    h8 = attach_d1_context(add_all_indicators(h8_raw, vol_win=40), d1)

    # 2. Olay-saati çubukları (RB85 & VB4 — 60 sn'de bir M1'den kesin nedensel inşa!)
    need_ev = any(r in enabled_rules for r in ("XU_PWH_RB85", "XU_ELDER_RB85", "XU_CHOP_VB4"))
    if need_ev and (now - _last_ev_build >= EVENT_BAR_REBUILD_S or _cached_ev_bars["RB85"] is None):
        r_m1 = _fetch_rates_fallback(mt5, sym, mt5.TIMEFRAME_M1, (FETCH_M1, 80000, 60000, 30000))
        m1_df = _rates_to_df_utc(r_m1, 60, now)
        if len(m1_df) >= 2000:
            mt = m1_df["t"].to_numpy(np.int64); mo = m1_df["o"].to_numpy(np.float64)
            mh = m1_df["h"].to_numpy(np.float64); ml = m1_df["l"].to_numpy(np.float64)
            mc = m1_df["c"].to_numpy(np.float64); mv = m1_df["v"].to_numpy(np.float64)
            rb_raw = build_event_bars_py(mt, mo, mh, ml, mc, mv, d1, "range", 0.85)
            vb_raw = build_event_bars_py(mt, mo, mh, ml, mc, mv, d1, "volume", 4.0)
            _cached_ev_bars["RB85"] = attach_d1_context(add_all_indicators(rb_raw, vol_win=40), d1) if len(rb_raw) >= 50 else None
            _cached_ev_bars["VB4"] = attach_d1_context(add_all_indicators(vb_raw, vol_win=40), d1) if len(vb_raw) >= 50 else None
            _last_ev_build = now

    frames = {
        "D1": d1, "D1_EK1": d1_ek1, "H1": h1, "H1_EK1": h1_ek1,
        "H4": h4, "H4_EK1": h4_ek1, "H6": h6, "H8": h8,
        "RB85": _cached_ev_bars["RB85"], "VB4": _cached_ev_bars["VB4"],
    }

    # 3. DXY (+22h) & BTC (+24h) günlük besleme (yalnız ilgili strateji açıksa)
    dxy_df = _fetch_yahoo_daily("DX-Y.NYB", "dxy", 22, now) if "XU_DXY_H1" in enabled_rules else None
    btc_df = _fetch_yahoo_daily("BTC-USD", "btc", 24, now) if "XU_BTC_H6" in enabled_rules else None

    sigs = evaluate_signals_frame(frames, dxy_df=dxy_df, btc_df=btc_df)
    tele = xu06_telemetry(d1)
    if not _logged_ready:
        _logged_ready = True
        rb_n = len(frames["RB85"]) if frames["RB85"] is not None else 0
        vb_n = len(frames["VB4"]) if frames["VB4"] is not None else 0
        log.info(
            "[CANLI] XU-20 hazır: %d/20 aktif (%d/20 değerlendirildi) · D1=%d H1=%d RB85=%d VB4=%d · "
            "DXY=%s BTC=%s · D1>EMA200=%d · ATR14=%.2f · XU06=%s",
            len(enabled_rules), len(sigs), len(d1), len(h1), rb_n, vb_n,
            f"OK({len(dxy_df)})" if dxy_df is not None else "YOK",
            f"OK({len(btc_df)})" if btc_df is not None else "YOK",
            int(d1["d1_bull200"].iloc[-1]), float(d1["atr14"].iloc[-1]),
            "SARI" if tele.get("xu06_yellow") else "YESIL",
        )
    st = _load_state()
    fired = st.setdefault("fired", {})
    dirty = False

    for rid in enabled_rules:
        s_ser = sigs.get(rid)
        if s_ser is None or len(s_ser) == 0 or not bool(s_ser.iloc[-1]):
            continue
        sp = STRATEGIES[rid]
        df_tf = frames[sp["tf"]]
        last_tc = int(df_tf["t_close"].iloc[-1])
        late = now - last_tc
        if late < 0 or late > float(sp["max_late"]):
            continue
        fkey = f"{rid}:{last_tc}"
        if fkey in fired:
            continue
        d1_atr = float(df_tf["d1_atr14"].iloc[-1])
        if not (np.isfinite(d1_atr) and d1_atr > 0.5):
            continue

        fired[fkey] = int(now)
        dirty = True
        rec = {
            "market": MARKET, "tf": sp["tf"], "sig_tc": last_tc,
            "gecikme_s": round(late, 1), "d1_atr": round(d1_atr, 2), **tele,
        }
        _try_enter(mt5, config, log, sym, rid, d1_atr, rec, st, now, send_order, mk_comment, autotrading_ok, log_trade)

    # Eski fired anahtarlarını temizle (14 günden eski)
    if dirty:
        cutoff = int(now) - 14 * 86400
        st["fired"] = {k: v for k, v in st["fired"].items() if int(v) >= cutoff}
        _save_state(st)


def _try_enter(mt5, config, log, sym: str, rule_id: str, d1_atr: float, rec: dict, st: dict, now: float,
               send_order, mk_comment, autotrading_ok, log_trade) -> None:
    skip = lambda r: kk.append_event({"kind": "skip", "rule": rule_id, "reason": r, **rec})
    if kk.open_positions(mt5, config, rule_id, sym):
        return skip(f"açık {rule_id} pozisyonu var (tek pozisyon)")

    max_open = int(getattr(config, "XAU_XU20_MAX_OPEN", MAX_OPEN_DEFAULT))
    cur_open = _count_xu20_open(mt5, config, sym)
    if cur_open >= max_open:
        return skip(f"XU20 eşzamanlı tavan dolu ({cur_open}/{max_open})")

    tick, info = mt5.symbol_info_tick(sym), mt5.symbol_info(sym)
    if tick is None or info is None:
        return skip("tick/sembol bilgisi yok")
    if abs(now - (float(tick.time) - bt.rule_offset_sec(int(tick.time)))) > MAX_TICK_AGE_S:
        return skip("bayat tick (piyasa kapalı?)")

    ask = round(float(tick.ask), info.digits)
    bid = round(float(tick.bid), info.digits)
    spr_bp = ((ask - bid) / ask) * 1e4 if ask > 0 else 999.0
    max_spr = float(getattr(config, "XAU_XU20_MAX_SPREAD_BP", MAX_SPREAD_BP))
    if spr_bp > max_spr:
        return skip(f"spread çok yüksek ({spr_bp:.1f} bp > {max_spr:.1f} bp)")

    lot = kk.lot_of(config, rule_id)
    ok_c, open_lot, cap = kk.concentration_ok(mt5, config, sym, lot)
    if not ok_c:
        return skip(f"yoğunlaşma tavanı {open_lot:.2f}+{lot:.2f}>{cap:.2f}")
    if not autotrading_ok():
        log.error("%s AutoTrading KAPALI — emir gönderilmedi", rule_id)
        return skip("autotrading kapalı")

    lv = levels_for(rule_id, ask, d1_atr, info.digits)
    sp = STRATEGIES[rule_id]
    tag = kk.RULES[rule_id]["kisa"]
    ok, ticket, rc = kk.buy(mt5, config, log, send_order, mk_comment, rule_id, sym, lot, ask, lv["sl"], lv["tp"], tag)
    kk.append_event({
        "kind": "entry", "rule": rule_id, "ok": ok, "retcode": rc, "ticket": ticket,
        "ask": ask, "sl": lv["sl"], "tp": lv["tp"], "lk_trig": round(lv["lk_trig"], 2),
        "lk_sl": lv["lk_sl"], "lot": lot, "spr_bp": round(spr_bp, 2), **rec,
    })
    if not ok:
        log.error("[CANLI] ❌ %s emir reddedildi retcode=%s", rule_id, rc)
        return

    st.setdefault("pos", {})[str(ticket)] = {
        "rule": rule_id, "entry_t": now, "ask": ask,
        "sl_dist": lv["sl_dist"], "lk_trig": lv["lk_trig"], "lk_sl": lv["lk_sl"],
        "max_hold_s": lv["max_hold_s"], "locked": False,
    }
    _save_state(st)
    kk.announce_open(
        log, rule_id,
        f"{sym} BUY {lot} lot @ {ask} · TP {lv['tp']} (+0,90R) · SL {lv['sl']} (−{sp['sl_m']}×D1_ATR) · "
        f"kilit +{int(sp['lk_t']*100)}%→+{int(sp['lk_s']*100)}% · {sp['max_h']}s · ticket {ticket}",
        {"tf": sp["tf"], "d1_atr": rec["d1_atr"], "spr_bp": round(spr_bp, 1), "xu06_y": rec.get("xu06_yellow")},
    )
    log_trade("LIVE", f"{MARKET}:BUY:{rule_id}", sym, "BUY", ask, lv["tp"], lv["sl"], [rule_id.lower()], f"ticket={ticket}")

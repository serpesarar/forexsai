"""Zaman Makinesi v3 (Log-HAR Garman-Klass + Blok-3 + Eşlenik) sızıntı, kalibrasyon ve rejim testleri.

E74 uyumlu prefix tutarlılığı ve gelecek-değiştirme sınamaları:
  - Sorgu anı q'dan sonraki barları (q+1..N) 5x büyütmek veya kesmek, hem run_plan hem range_band
    çıktısını (olasılıklar, bantlar, vol_regime) tek bit bile değiştirmemelidir.
"""
from datetime import datetime, timezone

import numpy as np
import pytest

from services import time_machine_service as tm


def _regime_bars(days: int = 45, vol_scale_last_2_days: float = 1.0, seed: int = 7) -> tm.Bars:
    """NY 17:00 başlangıçlı, 23 saatlik (276 bar) sentetik 5m broker günleri."""
    rng = np.random.default_rng(seed)
    start = int(datetime(2026, 3, 2, 22, 0, tzinfo=timezone.utc).timestamp())
    ts = []
    sigma = []
    for d in range(days):
        base = start + d * 86400
        mult = vol_scale_last_2_days if d >= days - 2 else 1.0
        for k in range(276):
            ts.append(base + k * 300)
            sigma.append(4e-4 * mult)
    sig = np.array(sigma)
    r = rng.normal(0.0, sig)
    close = 100.0 * np.exp(np.cumsum(r))
    op = np.r_[100.0, close[:-1]]
    hi = np.maximum(op, close) * (1.0 + np.abs(rng.normal(0.0, sig * 0.75)))
    lo = np.minimum(op, close) * (1.0 - np.abs(rng.normal(0.0, sig * 0.75)))
    return tm.Bars(np.array(ts, dtype=np.int64), op, hi, lo, close)


def test_v3_zero_lookahead_future_perturbation_and_prefix_truncation():
    """E74: Gelecek barları 5x bozmak ya da kesmek, q anındaki v3 çıktısını bit-birebir korur."""
    b = _regime_bars(days=35, seed=11)
    q = len(b.ts) - 180

    plan_full = tm.run_plan(b, "buy", 1.0, 1.0, 24, replays=1000, seed=19, query_index=q, engine="v3")
    band_full = tm.range_band(b, n_bars=12, bar_min=5, replays=800, seed=19, query_index=q, engine="v3")

    # 1) Future perturbation (extreme shock after q)
    b_shock = tm.Bars(b.ts.copy(), b.o.copy(), b.h.copy(), b.l.copy(), b.c.copy())
    b_shock.o[q + 1:] *= 5.0
    b_shock.h[q + 1:] *= 5.0
    b_shock.l[q + 1:] *= 0.2
    b_shock.c[q + 1:] *= 3.0
    plan_shock = tm.run_plan(b_shock, "buy", 1.0, 1.0, 24, replays=1000, seed=19, query_index=q, engine="v3")
    band_shock = tm.range_band(b_shock, n_bars=12, bar_min=5, replays=800, seed=19, query_index=q, engine="v3")

    assert plan_shock["mc"]["p_target"] == plan_full["mc"]["p_target"]
    assert plan_shock["mc"]["p_stop"] == plan_full["mc"]["p_stop"]
    assert plan_shock["mc"]["bands"] == plan_full["mc"]["bands"]
    assert plan_shock["vol_regime"] == plan_full["vol_regime"]
    assert band_shock["bands"] == band_full["bands"]
    assert band_shock["vol_regime"] == band_full["vol_regime"]

    # 2) Strict prefix truncation (drop all bars > q completely)
    b_pref = tm.Bars(b.ts[: q + 1].copy(), b.o[: q + 1].copy(), b.h[: q + 1].copy(), b.l[: q + 1].copy(), b.c[: q + 1].copy())
    plan_pref = tm.run_plan(b_pref, "buy", 1.0, 1.0, 24, replays=1000, seed=19, query_index=q, engine="v3")
    band_pref = tm.range_band(b_pref, n_bars=12, bar_min=5, replays=800, seed=19, query_index=q, engine="v3")

    assert plan_pref["mc"]["p_target"] == plan_full["mc"]["p_target"]
    assert plan_pref["mc"]["bands"] == plan_full["mc"]["bands"]
    assert band_pref["bands"] == band_full["bands"]


def test_v3_vol_regime_adapts_band_width_monotonically():
    """Sakin rejimde bant daralmalı, yüksek oynaklık rejiminde genişlemeli ve etiketler doğru olmalı."""
    b_calm = _regime_bars(days=35, vol_scale_last_2_days=0.45, seed=21)
    b_norm = _regime_bars(days=35, vol_scale_last_2_days=1.00, seed=21)
    b_high = _regime_bars(days=35, vol_scale_last_2_days=2.10, seed=21)

    band_calm = tm.range_band(b_calm, n_bars=12, bar_min=5, replays=1000, seed=19, engine="v3")
    band_norm = tm.range_band(b_norm, n_bars=12, bar_min=5, replays=1000, seed=19, engine="v3")
    band_high = tm.range_band(b_high, n_bars=12, bar_min=5, replays=1000, seed=19, engine="v3")

    assert band_calm["width_pct"] < band_norm["width_pct"] < band_high["width_pct"]
    assert band_calm["vol_regime"]["label"] == "calm"
    assert band_calm["vol_regime"]["multiplier"] < 0.78
    assert band_high["vol_regime"]["label"] in ("elevated", "high")
    assert band_high["vol_regime"]["multiplier"] > 1.25


def test_v3_dual_cone_and_probability_conservation():
    """Adım adım çift-koni monoton olmalı ve olasılıklar 1.0'a tam toplanmalı."""
    b = _regime_bars(days=35, seed=5)
    band = tm.range_band(b, n_bars=12, bar_min=5, replays=1000, seed=19, engine="v3")
    assert "bands" in band and len(band["bands"]) == 13
    # Step 0 starts at exact entry price; final step strictly ordered p5 < p25 < p50 < p75 < p95
    assert all(abs(v - band["price"]) < 1e-3 for v in band["bands"][0])
    p5, p25, p50, p75, p95 = band["bands"][-1]
    assert p5 < p25 < p50 < p75 < p95

    for side in ("buy", "sell"):
        res = tm.run_plan(b, side=side, stop_atr=1.0, target_r=1.5, n_bars=24, replays=1000, seed=19, engine="v3")
        mc = res["mc"]
        assert abs(mc["p_target"] + mc["p_stop"] + mc["p_neither"] - 1.0) < 1e-9
        assert mc["engine"] == tm.ENGINE_VERSION
        assert res["vol_regime"] is not None
        assert "label_tr" in res["vol_regime"] and "label_en" in res["vol_regime"]


def test_v3_antithetic_symmetry_eliminates_spurious_drift_bias():
    """Eşlenik örnekleme simetrik 1R brakette BUY ve SELL hedef olasılıklarını dengelemeli."""
    b = _regime_bars(days=35, seed=99)
    buy_res = tm.run_plan(b, side="buy", stop_atr=1.0, target_r=1.0, n_bars=24, replays=2000, seed=19, engine="v3")
    sell_res = tm.run_plan(b, side="sell", stop_atr=1.0, target_r=1.0, n_bars=24, replays=2000, seed=19, engine="v3")
    # Antithetic pairing ensures symmetric log-return distribution (within tiny 1-2% exp nonlinearity)
    assert abs(buy_res["mc"]["p_target"] - sell_res["mc"]["p_target"]) < 0.03

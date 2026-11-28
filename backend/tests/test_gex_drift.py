"""GEX + net drift gölge servisi — saf çekirdek testleri (ağ yok)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from services import gex_drift_service as g


def _chain(rows):
    return pd.DataFrame(rows, columns=["contract", "typ", "strike", "oi", "volume", "iv", "last", "bid", "ask", "t_years"])


def test_bs_gamma_matches_closed_form():
    s, k, t, iv = 100.0, 100.0, 0.25, 0.2
    d1 = (0.5 * iv * iv * t) / (iv * math.sqrt(t))
    expect = math.exp(-0.5 * d1 * d1) / (math.sqrt(2 * math.pi) * s * iv * math.sqrt(t))
    assert g.bs_gamma(s, np.array([k]), np.array([t]), np.array([iv]))[0] == pytest.approx(expect, rel=1e-12)


def test_walls_and_flip_on_synthetic_chain():
    t = 10 / 365
    ch = _chain([
        ("C103", "C", 103.0, 50_000, 0, 0.2, 1, 0.9, 1.1, t),   # büyük call → tavan
        ("C106", "C", 106.0, 5_000, 0, 0.2, 1, 0.9, 1.1, t),
        ("P97", "P", 97.0, 50_000, 0, 0.2, 1, 0.9, 1.1, t),     # büyük put → taban
        ("P94", "P", 94.0, 5_000, 0, 0.2, 1, 0.9, 1.1, t),
    ])
    p = g.compute_profile(ch, 100.0)
    assert p["ok"] and p["call_wall"] == 103.0 and p["put_wall"] == 97.0
    assert p["gamma_flip"] is not None and 94.0 < p["gamma_flip"] < 106.0


def test_signed_flow_quote_rule_and_baseline():
    ch1 = _chain([("C1", "C", 100.0, 1, 10, 0.2, 2.0, 1.9, 2.1, 0.1), ("P1", "P", 100.0, 1, 10, 0.2, 2.0, 1.9, 2.1, 0.1)])
    c, p, gross, vol = g.signed_flow(ch1, {})
    assert (c, p, gross) == (0.0, 0.0, 0.0)  # ilk görüntü = taban
    ch2 = ch1.copy()
    ch2["volume"] = [15, 14]
    ch2.loc[0, "last"] = 2.1   # call asktan → alıcı (+)
    ch2.loc[1, "last"] = 1.9   # put bidden → satıcı (−)
    c, p, gross, _ = g.signed_flow(ch2, vol)
    assert c == pytest.approx(5 * 2.1 * 100) and p == pytest.approx(-4 * 1.9 * 100)
    assert gross == pytest.approx(5 * 2.1 * 100 + 4 * 1.9 * 100)


@pytest.mark.parametrize("cs,ps,wall,expect", [
    (100, 0, "put", "A_HOLD"),   # put wall'da call tırmanıyor → tutar
    (0, 100, "put", "BREAK"),    # put wall'da put patlıyor → kırılır
    (1, 1, "put", "WAIT"),       # düz
    (0, 100, "call", "A_HOLD"),  # call wall'da put tırmanıyor → tavan tutar
    (100, 0, "call", "BREAK"),
])
def test_drift_state_table(cs, ps, wall, expect):
    assert g.drift_state(cs, ps, flat=10, wall=wall) == expect


def _bars(prices):
    idx = pd.date_range("2026-11-24 10:00", periods=len(prices), freq="1min", tz=g.NY)
    p = np.asarray(prices, dtype=float)
    return pd.DataFrame({"o": p, "h": p + 0.05, "l": p - 0.05, "c": p}, index=idx)


def test_detect_events_uses_only_prior_snapshot_and_first_touch():
    bars = _bars([101.0, 100.5, 99.98, 100.4, 101.0] + [101.0] * 10 + [99.9] * 5)
    snaps = [{"snap_ts": "2026-11-24T15:01:00+00:00", "writer": "t", "ny_date": "2026-11-24", "spot": 100.5,
              "put_wall": 100.0, "call_wall": 105.0, "gamma_flip": 99.0, "regime": "above_flip",
              "state_put_wall": "A_HOLD", "state_call_wall": "WAIT"}]
    ev = g.detect_events(snaps, bars)
    assert len(ev) == 1  # 10:01 öncesi görüntü yok; dokunuş 10:02 barında, ikinci dokunuş sayılmaz
    assert ev[0]["wall"] == "put" and ev[0]["state"] == "A_HOLD"
    assert ev[0]["touch_ts"].startswith("2026-11-24T15:02")


def test_detect_events_ignores_snapshot_after_touch():
    bars = _bars([101.0, 100.5, 99.98, 100.4, 101.0])
    snaps = [{"snap_ts": "2026-11-24T15:03:00+00:00", "writer": "t", "ny_date": "2026-11-24", "spot": 100.5,
              "put_wall": 100.0, "call_wall": None, "state_put_wall": "A_HOLD", "state_call_wall": "WAIT"}]
    assert g.detect_events(snaps, bars) == []

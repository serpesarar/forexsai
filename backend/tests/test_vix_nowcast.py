"""VA-07: spot VIX tahmini (services/vix_nowcast + macro_data_service bağlantısı)."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from services import macro_data_service as macro
from services import vix_nowcast as vn

T0 = 1_797_000_000.0          # Yahoo bar başlangıcı; kapanış T0+60


def _pts(*pairs):
    return [(T0 + 60 + dt, v) for dt, v in pairs]


def test_applies_beta_times_pep_change() -> None:
    nc = vn.compute(18.0, T0, _pts((0, 19.0), (900, 19.5)), now_ts=T0 + 60 + 930, beta=1.48)
    assert nc.source == vn.SOURCE_NOWCAST and nc.reason == "ok"
    assert nc.value == pytest.approx(18.0 + 1.48 * 0.5)
    assert nc.gap_min == pytest.approx(15.0)


def test_never_returns_raw_futures_level() -> None:
    # vadeli 2 puan aşağıda ama hareket yok → tahmin spot'ta kalır, vadeli seviye sızmaz
    nc = vn.compute(18.6, T0, _pts((0, 16.6), (900, 16.6)), now_ts=T0 + 960)
    assert nc.value == pytest.approx(18.6)


@pytest.mark.parametrize("pts,now_off,reason", [
    ([], 960, "pep_yok"),
    ([(900, 19.0)], 900 + 400, "pep_bayat"),
    ([(0, 19.0), (40 * 60, 19.4)], 40 * 60 + 30, "bosluk_buyuk"),
    ([(300, 19.0), (900, 19.4)], 930, "pep_tau_yok"),
    ([(-700, 19.0), (900, 19.4)], 930, "pep_tau_yok"),
    ([(0, 19.0), (900, 24.0)], 930, "asiri_sicrama"),
])
def test_falls_back_to_spot(pts, now_off, reason) -> None:
    nc = vn.compute(18.0, T0, _pts(*pts), now_ts=T0 + 60 + now_off)
    assert nc.source == vn.SOURCE_SPOT and nc.reason == reason and nc.value == 18.0


def test_spot_newer_than_pep_keeps_spot() -> None:
    nc = vn.compute(18.0, T0, _pts((-120, 19.0)), now_ts=T0 + 60)
    assert nc.reason == "spot_guncel" and nc.value == 18.0


def _reset(monkeypatch) -> None:
    macro._pep_hist.clear()
    macro._yf_spot.update(value=None, bar_ts=None, fetched=0.0)
    macro._vix_meta.update(value=None, fetched_ts=0.0, bar_ts=None, source=None, nowcast=None)
    df = pd.DataFrame({"close": [17.0, 17.5]}, index=pd.date_range("2026-12-10", periods=2, freq="D", tz="UTC"))
    monkeypatch.setitem(macro._history_d1, "VIX", df)


def test_apply_injects_nowcast_and_meta(monkeypatch) -> None:
    _reset(monkeypatch)
    bar = datetime.fromtimestamp(T0, timezone.utc)
    macro._yf_spot.update(value=18.2, bar_ts=bar, fetched=T0)
    macro._record_pep((T0 + 60, 18.9))
    macro._record_pep((T0 + 60, 18.9))                 # aynı zaman damgası iki kez eklenmez
    macro._record_pep((T0 + 60 + 900, 18.7))
    assert len(macro._pep_hist) == 2
    macro._apply_vix_nowcast(T0 + 60 + 920)
    m = macro.get_vix_meta()
    assert m["source"] == vn.SOURCE_NOWCAST
    assert m["value"] == pytest.approx(18.2 - 1.48 * 0.2)
    assert macro._history_d1["VIX"]["close"].iloc[-1] == pytest.approx(m["value"])
    assert m["nowcast"]["pep_base"] == pytest.approx(18.9)


def test_apply_disabled_uses_spot(monkeypatch) -> None:
    _reset(monkeypatch)
    monkeypatch.setenv("VIX_NOWCAST_ENABLED", "0")
    macro._yf_spot.update(value=18.2, bar_ts=datetime.fromtimestamp(T0, timezone.utc), fetched=T0)
    macro._record_pep((T0 + 60, 18.9)); macro._record_pep((T0 + 960, 19.9))
    macro._apply_vix_nowcast(T0 + 980)
    assert macro.get_vix_meta()["source"] == vn.SOURCE_SPOT and macro.get_vix_meta()["value"] == 18.2


def test_apply_without_spot_does_nothing(monkeypatch) -> None:
    _reset(monkeypatch)
    macro._record_pep((T0, 18.9))
    macro._apply_vix_nowcast(T0 + 30)
    assert macro.get_vix_meta()["source"] is None


def test_base_uses_last_value_before_tau() -> None:
    # τ'da tik yok; τ'dan 5 dk önceki son değer τ değeri sayılır
    nc = vn.compute(18.0, T0, _pts((-300, 19.0), (900, 19.5)), now_ts=T0 + 60 + 930)
    assert nc.reason == "ok" and nc.pep_base == 19.0

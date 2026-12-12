"""VA-06: VIX tazelik künyesi (macro_data_service.get_vix_meta + macro-gauges alanları)."""
from __future__ import annotations

import pandas as pd

from services import macro_data_service as macro
from routers import macro_gauges


def _reset() -> None:
    macro._vix_meta.update(value=None, fetched_ts=0.0, bar_ts=None, source=None)


def test_meta_empty_before_any_write() -> None:
    _reset()
    m = macro.get_vix_meta()
    assert m["as_of"] is None and m["age_s"] is None and m["source"] is None


def test_meta_records_source_and_age() -> None:
    _reset()
    macro._set_vix_meta(18.31, "yfinance_1m", bar_ts=pd.Timestamp("2026-12-11 20:59", tz="UTC").to_pydatetime())
    m = macro.get_vix_meta()
    assert m["value"] == 18.31 and m["source"] == "yfinance_1m"
    assert m["as_of"] is not None and 0 <= m["age_s"] < 5
    assert m["bar_ts"].startswith("2026-12-11T20:59")


def test_gauge_exposes_freshness(monkeypatch) -> None:
    _reset()
    df = pd.DataFrame({"close": [17.9, 18.2]},
                      index=pd.date_range("2026-12-10", periods=2, freq="D", tz="UTC"))
    monkeypatch.setitem(macro._history_d1, "VIX", df)
    macro._set_vix_meta(18.2, "pepperstone_live")
    g = macro_gauges._build_vix()
    assert g["value"] == 18.2 and g["source"] == "pepperstone_live"
    assert g["as_of"] is not None and g["age_s"] is not None


def test_gauge_without_meta_is_fail_open(monkeypatch) -> None:
    _reset()
    df = pd.DataFrame({"close": [18.6]}, index=pd.date_range("2026-12-10", periods=1, tz="UTC"))
    monkeypatch.setitem(macro._history_d1, "VIX", df)
    g = macro_gauges._build_vix()
    assert g["value"] == 18.6 and g["as_of"] is None

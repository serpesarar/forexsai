"""COT: resmî CFTC API'si, sahte yedek yok, eksik/bayat veride nötr ML çarpanı."""
import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from services import cot_report_service as svc
from services import whale_tracker_service as whale

NOW = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
LAST_REPORT = datetime(2026, 12, 16)


def _raw(weeks_ago: int, spec_long: int, spec_short: int = 50_000) -> dict:
    day = LAST_REPORT - timedelta(weeks=weeks_ago)
    return {
        "report_date_as_yyyy_mm_dd": day.strftime("%Y-%m-%dT00:00:00.000"),
        "open_interest_all": "400000",
        "noncomm_positions_long_all": str(spec_long),
        "noncomm_positions_short_all": str(spec_short),
        "comm_positions_long_all": "60000",
        "comm_positions_short_all": "90000",
    }


@pytest.fixture(autouse=True)
def clean_state():
    for store in (svc._cache, svc._locks, whale._whale_cache):
        store.clear()
    yield
    for store in (svc._cache, svc._locks, whale._whale_cache):
        store.clear()


def _serve(monkeypatch, rows, calls=None):
    async def download(code):
        if calls is not None:
            calls.append(code)
        return svc.parse_rows(rows)
    monkeypatch.setattr(svc, "_download", download)


def _fail(monkeypatch, calls=None):
    async def download(code):
        if calls is not None:
            calls.append(code)
        raise httpx.ConnectError("403")
    monkeypatch.setattr(svc, "_download", download)


@pytest.mark.parametrize("symbol,code", [
    ("XAUUSD", "088691"), ("NDX.INDX", "209742"), ("USOIL.FOREX", "067651"),
])
def test_each_symbol_uses_its_own_contract(monkeypatch, symbol, code):
    calls = []
    _serve(monkeypatch, [_raw(0, 60_000)], calls)
    data = asyncio.run(svc.fetch_cot_data(symbol, NOW))
    assert calls == [code] and data.report_date == "2026-12-16" and data.data_source == "live"


@pytest.mark.parametrize("symbol", ["GDAXI.INDX", "DAX", "BTCUSD", ""])
def test_symbols_without_contract_are_unavailable_and_neutral(monkeypatch, symbol):
    calls = []
    _serve(monkeypatch, [_raw(0, 60_000)], calls)
    assert asyncio.run(svc.fetch_cot_data(symbol, NOW)) is None
    adjustment = asyncio.run(svc.get_cot_adjustment(symbol))
    assert calls == []
    assert adjustment["confidence_adjustment"] == 0 and adjustment["signal"] == "NEUTRAL"


def test_failure_is_neutral_and_backs_off(monkeypatch):
    calls = []
    _fail(monkeypatch, calls)
    for _ in range(3):
        assert asyncio.run(svc.fetch_cot_data("XAUUSD", NOW)) is None
    assert len(calls) == 1
    adjustment = asyncio.run(svc.get_cot_adjustment("XAUUSD"))
    assert (adjustment["confidence_adjustment"], adjustment["warning"]) == (0, None)


def test_failed_refresh_keeps_real_report_until_it_is_stale(monkeypatch):
    _serve(monkeypatch, [_raw(0, 60_000)])
    asyncio.run(svc.fetch_cot_data("XAUUSD", NOW))
    _fail(monkeypatch)
    assert asyncio.run(svc.fetch_cot_data("XAUUSD", NOW + timedelta(days=2))) is not None
    assert asyncio.run(svc.fetch_cot_data("XAUUSD", NOW + timedelta(days=10))) is None


def test_old_report_from_api_is_not_used(monkeypatch):
    _serve(monkeypatch, [_raw(3, 60_000)])
    assert asyncio.run(svc.fetch_cot_data("NDX.INDX", NOW)) is None


def test_weekly_change_and_percentile_come_from_history(monkeypatch):
    _serve(monkeypatch, [_raw(w, 60_000 + 100 * w) for w in range(1, 53)] + [_raw(0, 90_000)])
    data = asyncio.run(svc.fetch_cot_data("NDX.INDX", NOW))
    assert data.speculators_net_change == 90_000 - 60_100
    assert data.spec_positioning_percentile == 100.0 and data.signal == "TREND_EXHAUSTION"
    assert len(svc.get_cot_history("NDX.INDX")) == 53
    assert svc.get_cot_history("GDAXI.INDX") == []


def test_broken_rows_are_skipped():
    broken = {**_raw(0, 1), "open_interest_all": None}
    assert [r["report_date"] for r in svc.parse_rows([broken, _raw(1, 60_000)])] == ["2026-12-09"]
    assert svc.parse_rows({"error": True}) == []


def test_summary_and_whale_panel_omit_dax(monkeypatch):
    today = datetime.now(timezone.utc)
    row = {**_raw(0, 60_000), "report_date_as_yyyy_mm_dd": today.strftime("%Y-%m-%dT00:00:00.000")}
    _serve(monkeypatch, [row])
    summary = asyncio.run(svc.get_cot_summary())
    assert summary["symbols"] == ["XAUUSD", "NASDAQ", "USOIL"] and summary["unavailable"] == ["DAX"]
    dashboard = asyncio.run(whale.get_whale_dashboard())
    assert set(dashboard["symbols"]) == {"XAUUSD", "NASDAQ", "USOIL"}
    assert asyncio.run(whale.get_whale_features("GDAXI.INDX")) == {}

"""VA-07: kaydedici Pepperstone VIX'ini vix_live `VIX_PEP_FUT` satırına yazar (MT5 gerekmez — sahte modül).
Çalıştır: cd 'yeni deneme' && python3 -m pytest -q test_recorder_vix_live.py"""
import importlib
import logging
import sys
import time
import types

import pytest

fake = types.ModuleType("MetaTrader5")
for k, v in {"TIMEFRAME_M1": 1, "TIMEFRAME_M5": 5, "TIMEFRAME_M15": 15,
             "TIMEFRAME_M30": 30, "TIMEFRAME_H1": 16385}.items():
    setattr(fake, k, v)


@pytest.fixture
def rec(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = types.ModuleType("config")
    cfg.MT5_ACCOUNT, cfg.MT5_PASSWORD, cfg.MT5_SERVER = 0, "", "Pepperstone-Demo"
    cfg.MT5_TERMINAL_PATH = r"C:\x\terminal64.exe"
    cfg.RECORDER_SYMBOLS = {"NDX.INDX": "NAS100"}
    monkeypatch.setitem(sys.modules, "config", cfg)
    monkeypatch.setitem(sys.modules, "MetaTrader5", fake)
    monkeypatch.setitem(sys.modules, "supabase", types.SimpleNamespace(create_client=lambda *a: None))
    sys.modules.pop("data_recorder", None)
    m = importlib.import_module("data_recorder")
    monkeypatch.setattr(m, "_utc_epoch", lambda e: e)
    monkeypatch.setattr(m, "_iso", lambda e: f"iso:{e}")
    yield m
    for h in list(logging.getLogger().handlers):
        if isinstance(h, logging.FileHandler):
            logging.getLogger().removeHandler(h)


class _Client:
    def __init__(self):
        self.rows = []

    def table(self, name):
        self.name = name
        return self

    def upsert(self, row):
        self.rows.append((self.name, row))
        return self

    def execute(self):
        return None


def _tick(t, bid=19.0, ask=19.1, last=0.0):
    return types.SimpleNamespace(time=t, bid=bid, ask=ask, last=last)


def test_writes_mid_with_futures_label(rec, monkeypatch):
    now = int(time.time())
    monkeypatch.setattr(rec.mt5, "symbol_info_tick", lambda s: _tick(now - 10), raising=False)
    c = _Client()
    assert rec.record_vix_live(c, "VIX") is True
    name, row = c.rows[0]
    assert name == "vix_live" and row["symbol"] == "VIX_PEP_FUT"
    assert row["value"] == pytest.approx(19.05) and row["source"].endswith("futures_cfd")
    assert row["ts_utc"] == f"iso:{now - 10}"


def test_stale_tick_not_written(rec, monkeypatch):
    monkeypatch.setattr(rec.mt5, "symbol_info_tick", lambda s: _tick(int(time.time()) - 3600), raising=False)
    c = _Client()
    assert rec.record_vix_live(c, "VIX") is False and c.rows == []


def test_disabled_or_missing_symbol(rec, monkeypatch):
    c = _Client()
    assert rec.record_vix_live(c, None) is False
    monkeypatch.setattr(rec.config, "RECORDER_VIX_LIVE", False, raising=False)
    assert rec.record_vix_live(c, "VIX") is False and c.rows == []

"""Ortak buy/sell lot yuvarlaması (2026-11-30: ORB×VIX 0,75 lot NAS100'de 6/6 emir 10014)."""
import types

import kural_katalogu as kk


def _mt5(step=0.1, vmin=0.1, vmax=100.0, retcode=10009):
    sent = []
    m = types.SimpleNamespace(TRADE_ACTION_DEAL=1, ORDER_TYPE_BUY=0, ORDER_TYPE_SELL=1, ORDER_TIME_GTC=0,
                              TRADE_RETCODE_DONE=10009,
                              symbol_info=lambda s: types.SimpleNamespace(volume_step=step, volume_min=vmin, volume_max=vmax))
    send = lambda req, sym: sent.append(req) or types.SimpleNamespace(retcode=retcode, order=77)
    return m, send, sent


LOG = types.SimpleNamespace(warning=lambda *a: None, error=lambda *a: None, info=lambda *a: None)
CFG = types.SimpleNamespace(DEVIATION_POINTS=20, MAGIC_NUMBER=52890969)


def test_normalize_rounds_down_to_step():
    m, _, _ = _mt5()
    assert kk.normalize_lot(m, "NAS100", 0.75) == 0.7
    assert kk.normalize_lot(m, "NAS100", 2.0) == 2.0
    assert kk.normalize_lot(m, "NAS100", 0.05) == 0.0          # min altında
    m2, _, _ = _mt5(step=0.01, vmin=0.01)
    assert kk.normalize_lot(m2, "XAUUSD", 0.05) == 0.05


def test_buy_sends_normalized_volume():
    m, send, sent = _mt5()
    ok, ticket, rc = kk.buy(m, CFG, LOG, send, lambda *a: "c", "ORBVIX", "NAS100", 0.75, 100.0, 90.0, 120.0, "t")
    assert ok and ticket == 77 and sent[0]["volume"] == 0.7


def test_below_min_not_sent():
    m, send, sent = _mt5()
    ok, ticket, rc = kk.sell(m, CFG, LOG, send, lambda *a: "c", "AYSONU_SON", "NAS100", 0.04, 100.0, 110.0, 90.0, "t")
    assert not ok and sent == []


def test_us_holiday_and_half_day_guard():
    from datetime import datetime, timezone
    ts = lambda *a: datetime(*a, tzinfo=timezone.utc).timestamp()
    assert kk.us_session_block("NAS100", ts(2026, 11, 26, 21, 0)) is not None     # Şükran Günü (KSG 10018 vakası)
    assert kk.us_session_block("NAS100", ts(2026, 12, 24, 20, 0)) is not None     # yarım gün 15:00 ET
    assert kk.us_session_block("NAS100", ts(2026, 12, 24, 15, 0)) is None         # yarım gün 10:00 ET serbest
    assert kk.us_session_block("NAS100", ts(2026, 12, 1, 21, 0)) is None          # normal gün
    assert kk.us_session_block("GER40", ts(2026, 11, 26, 9, 0)) is None           # ABD dışı sembol
    assert kk.us_session_block("NAS100", ts(2026, 12, 25, 15, 0)) is not None     # Noel


def test_half_day_definition():
    from datetime import date
    assert kk.nyse_half_day(date(2026, 11, 27)) and kk.nyse_half_day(date(2026, 12, 24))
    assert kk.nyse_half_day(date(2028, 7, 3))            # Pazartesi, 4 Temmuz Salı
    assert not kk.nyse_half_day(date(2027, 7, 3))        # Cumartesi
    assert not kk.nyse_half_day(date(2026, 12, 23))
    import caprev_live
    assert not caprev_live.nyse_full_day(date(2028, 7, 3)) and caprev_live.nyse_full_day(date(2026, 12, 1))

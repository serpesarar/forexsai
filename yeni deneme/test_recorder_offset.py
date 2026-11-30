"""Kaydedici saat farkı + gelecek bar reddi (2026-11-30 vakası: hafta sonu bayat tik → +11 saat ileri damga)."""
import types

import broker_time as bt
from test_data_recorder_link import rec  # noqa: F401  (fixture)

WINTER_NOW = 1796000000.0          # 2026-11-30 UTC → kural +2 s


def _ticks(monkeypatch, rec, server_times):
    it = iter(server_times)
    mt = types.SimpleNamespace(symbol_select=lambda s, v: True,
                               symbol_info_tick=lambda s: types.SimpleNamespace(time=next(it)))
    monkeypatch.setattr(rec, "mt5", mt)
    monkeypatch.setattr("time.time", lambda: WINTER_NOW)


def test_rule_offset_for_utc():
    assert bt.rule_offset_for_utc(WINTER_NOW) == 2 * 3600
    assert bt.rule_offset_for_utc(1783000000) == 3 * 3600      # 2026-07


def test_stale_ticks_rejected_even_at_whole_hour(monkeypatch, rec):
    # İki sembolün son tiki 9 saat 'önce' (sunucu saatiyle): eski kod −9 s'i oybirliğiyle kabul ederdi
    stale = WINTER_NOW + 2 * 3600 - 11 * 3600
    _ticks(monkeypatch, rec, [stale, stale])
    assert rec.detect_server_offset() is None


def test_fresh_ticks_follow_rule(monkeypatch, rec):
    fresh = WINTER_NOW + 2 * 3600 - 5
    _ticks(monkeypatch, rec, [fresh, fresh])
    assert rec.detect_server_offset() == 2 * 3600


def test_fresh_but_disagreeing_measurement_kept_out(monkeypatch, rec):
    # taze tik ama +3 s ölçüm (kural +2 diyor) → kaydırma yok, None
    t = WINTER_NOW + 3 * 3600
    _ticks(monkeypatch, rec, [t, t])
    assert rec.detect_server_offset() is None

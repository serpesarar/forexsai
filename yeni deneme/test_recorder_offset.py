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


def test_future_bar_not_written_and_last_seen_stays_on_written(monkeypatch, rec):
    """Gelecek bar yazılmaz; last_seen yazılan son barda kalır ki bar sonra yeniden denensin (2026-11-30 inceleme)."""
    import numpy as np
    monkeypatch.setattr("time.time", lambda: WINTER_NOW)
    monkeypatch.setattr(rec, "_SERVER_OFFSET_SEC", 2 * 3600)
    srv_now = int(WINTER_NOW) + 2 * 3600
    times = [srv_now - 60 * (40 - k) for k in range(40)] + [srv_now + 3 * 3600]      # son bar 3 saat ileride
    rates = np.array([(t, 100.0, 101.0, 99.0, 100.5, 10) for t in times],
                     dtype=[("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"), ("close", "f8"), ("tick_volume", "i8")])
    monkeypatch.setattr(rec, "mt5", types.SimpleNamespace(copy_rates_from_pos=lambda *a: rates))
    written = []

    class T:
        def __init__(self, name): self.name = name
        def upsert(self, rows, on_conflict=None): written.append((self.name, rows)); return self
        def select(self, *a): return self
        def limit(self, *a): return self
        def execute(self): return types.SimpleNamespace(data=[])

    client = types.SimpleNamespace(table=lambda n: T(n))
    monkeypatch.setattr(rec, "_source_column_available", lambda c: False)
    monkeypatch.setattr(rec.config, "RECORDER_MAX_IND_PER_POLL", 5, raising=False)
    monkeypatch.setattr(rec.config, "RECORDER_BACKFILL_BARS", {}, raising=False)
    monkeypatch.setattr(rec, "_upsert_indicators", lambda *a: None)
    last_seen = {("NDX.INDX", "1m"): times[0]}
    rec.record(client, "NDX.INDX", "NAS100", "1m", 1, last_seen)
    cc = [r for n, rows in written if n == "candle_cache" for r in rows]
    assert len(cc) == 39 and last_seen[("NDX.INDX", "1m")] == times[-2]

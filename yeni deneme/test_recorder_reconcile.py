"""R1 yuvarlanan uzlaştırma: yalnız eksik gösterge barı eklenir, gelecek bar ve okuma hatası yazım yaptırmaz."""
import types

import numpy as np

from test_data_recorder_link import rec  # noqa: F401  (fixture)

WINTER_NOW = 1796000000.0
DT = [("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"), ("close", "f8"), ("tick_volume", "i8")]


class FakeDB:
    def __init__(self, existing_iso, fail_read=False):
        self.existing, self.fail_read, self.writes = existing_iso, fail_read, []

    def table(self, name):
        db = self

        class Q:
            def upsert(self, rows, on_conflict=None):
                db.writes.append((name, rows)); return self
            def select(self, *a): return self
            def eq(self, *a): return self
            def gte(self, *a): return self
            def lte(self, *a): return self
            def order(self, *a, **k): return self
            def range(self, a, b):
                self._slice = (a, b); return self
            def execute(self):
                if name == "indicator_snapshots" and db.fail_read and hasattr(self, "_slice"):
                    raise RuntimeError("timeout")
                a, b = getattr(self, "_slice", (0, 10**9))
                return types.SimpleNamespace(data=[{"candle_time": x} for x in db.existing[a:b + 1]])
        return Q()


def _setup(monkeypatch, rec, times):
    monkeypatch.setattr("time.time", lambda: WINTER_NOW)
    monkeypatch.setattr(rec, "_SERVER_OFFSET_SEC", 2 * 3600)
    rates = np.array([(t, 100.0, 101.0, 99.0, 100.5, 10) for t in times], dtype=DT)
    monkeypatch.setattr(rec, "mt5", types.SimpleNamespace(copy_rates_from_pos=lambda *a: rates))
    monkeypatch.setattr(rec, "_source_column_available", lambda c: False)
    monkeypatch.setattr(rec, "compute_all", lambda *a: {"ema_20": 1.0})
    filled = []
    monkeypatch.setattr(rec, "_upsert_indicators", lambda c, fx, tf, rows: filled.extend(rows))
    return filled


def test_only_missing_indicator_rows_filled_and_future_skipped(monkeypatch, rec):
    srv_now = int(WINTER_NOW) + 2 * 3600
    times = [srv_now - 60 * (60 - k) for k in range(60)] + [srv_now + 3 * 3600]   # son bar gelecekte
    filled = _setup(monkeypatch, rec, times)
    existing = [rec._iso(t) for k, t in enumerate(times[:60]) if k not in (40, 41, 55)]   # 3 boşluk
    db = FakeDB(existing)
    n = rec.reconcile(db, "NDX.INDX", "NAS100", "1m", 1, count=61)
    assert n == 3
    assert [r["candle_time"] for r in filled] == [rec._iso(times[k]) for k in (40, 41, 55)]
    cc = [r for name, rows in db.writes if name == "candle_cache" for r in rows]
    assert len(cc) == 60                                        # gelecek bar candle_cache'e de yazılmaz


def test_read_error_writes_no_indicators(monkeypatch, rec):
    srv_now = int(WINTER_NOW) + 2 * 3600
    times = [srv_now - 60 * (60 - k) for k in range(60)]
    filled = _setup(monkeypatch, rec, times)
    assert rec.reconcile(FakeDB([], fail_read=True), "NDX.INDX", "NAS100", "1m", 1, count=60) == 0
    assert filled == []                                         # okunamayan pencere "hepsi eksik" sayılmaz


def test_gap_fill_capped(monkeypatch, rec):
    srv_now = int(WINTER_NOW) + 2 * 3600
    times = [srv_now - 60 * (100 - k) for k in range(100)]
    filled = _setup(monkeypatch, rec, times)
    monkeypatch.setattr(rec, "GAP_FILL_MAX", 10)
    assert rec.reconcile(FakeDB([]), "NDX.INDX", "NAS100", "1m", 1, count=100) == 10
    assert filled[-1]["candle_time"] == rec._iso(times[-1])     # en yeni boşluklar önce

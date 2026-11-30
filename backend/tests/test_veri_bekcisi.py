"""Veri bekçisi (docs/VERI_BEKCISI.md) — saf kararlar + yedeksiz silmeme güvencesi."""
import asyncio
from datetime import datetime, timedelta, timezone

from services import veri_bekcisi as vb

UTC = timezone.utc


def test_closed_windows_weekend_and_friday_evening():
    now = datetime(2026, 11, 30, 4, 0, tzinfo=UTC)               # Pazartesi
    w = vb.closed_windows(now, days=4)
    sat = [x for x in w if x[0] == datetime(2026, 11, 28, tzinfo=UTC)][0]
    sun = [x for x in w if x[0] == datetime(2026, 11, 29, tzinfo=UTC)][0]
    fri = [x for x in w if x[0] == datetime(2026, 11, 27, 22, tzinfo=UTC)][0]
    assert sat[1] == datetime(2026, 11, 29, tzinfo=UTC) and set(sat[2]) == set(vb.SYMBOLS)
    assert sun[1] == datetime(2026, 11, 29, 21, tzinfo=UTC)                  # Pazar açılışı (22/23 UTC) korunur
    assert "GDAXI.INDX" not in fri[2]                                         # DAX Cuma akşamı belirsiz → dokunma


def _no(_): return False


def test_expected_core_minutes_ndx_normal_holiday_half():
    d = lambda y, m, dd: (datetime(y, m, dd, 0, tzinfo=UTC), datetime(y, m, dd, 23, 59, tzinfo=UTC))
    assert len(vb.expected_core_minutes("NDX.INDX", *d(2026, 12, 1), _no, _no)) == 390
    assert len(vb.expected_core_minutes("NDX.INDX", *d(2026, 11, 26), lambda i: i == "2026-11-26", _no)) == 0
    assert len(vb.expected_core_minutes("NDX.INDX", *d(2026, 11, 27), _no, lambda i: i == "2026-11-27")) == 210


def _vol(spike_at, base=50.0, peak=250.0):
    out = {}
    t = spike_at - timedelta(minutes=120)
    while t < spike_at + timedelta(minutes=120):
        out[t] = peak if spike_at <= t < spike_at + timedelta(minutes=30) else base
        t += timedelta(minutes=1)
    return out


def test_open_shift_verdict():
    op = datetime(2026, 12, 1, 14, 30, tzinfo=UTC)
    assert vb.open_shift_verdict(_vol(op), op) == "ok"
    assert vb.open_shift_verdict(_vol(op + timedelta(hours=1)), op) == "kayik"     # saat farkı 1 sa yanlış
    assert vb.open_shift_verdict({}, op) == "belirsiz"


def test_median_dev_bp():
    assert round(vb.median_dev_bp([(101.0, 100.0), (100.0, 100.0), (110.0, 100.0)])) == 100


class _Q:
    def __init__(self, db, t): self.db, self.t, self.f = db, t, {}
    def select(self, *a): return self
    def eq(self, k, v): self.f[k] = v; return self
    def gt(self, *a): return self
    def gte(self, *a): return self
    def lt(self, *a): return self
    def lte(self, *a): return self
    def limit(self, *a): return self
    def order(self, *a, **k): return self
    def in_(self, k, v): self.f[k] = v; return self
    def execute(self):
        rows = [r for r in self.db.rows.get(self.t, []) if r["symbol"] == self.f.get("symbol") and r["timeframe"] == self.f.get("timeframe")]
        return {"data": rows, "error": None}
    def delete(self): self.db.deleted += list(self.f.get("id", [])); return {"data": None, "error": None}
    def insert(self, row): self.db.inserted.append((self.t, row)); return {"data": [row], "error": None}


class _DB:
    def __init__(self, rows): self.rows, self.deleted, self.inserted = rows, [], []
    def table(self, t): return _Q(self, t)


def test_g1_deletes_only_with_backup(monkeypatch):
    fut = {"id": 7, "symbol": "NDX.INDX", "timeframe": "1m", "candle_time": "2026-12-01T10:54:00+00:00"}
    monkeypatch.setenv("VERI_BEKCISI_REPAIR", "1")

    async def _quiet(*a, **k): return None
    monkeypatch.setattr(vb, "_alert", _quiet)
    db = _DB({"indicator_snapshots": [fut]})
    monkeypatch.setattr(vb, "_backup", lambda *a: None)                 # yedek başarısız
    asyncio.run(vb.g1_future_bars(db, datetime(2026, 12, 1, 3, tzinfo=UTC)))
    assert db.deleted == []
    db = _DB({"indicator_snapshots": [fut]})
    monkeypatch.setattr(vb, "_backup", lambda *a: "veri_bekcisi/x.json")
    vb._state["last_restart"] = 0.0
    asyncio.run(vb.g1_future_bars(db, datetime(2026, 12, 1, 3, tzinfo=UTC)))
    assert db.deleted == [7] and any(t == "evolution_commands" for t, _ in db.inserted)


def test_run_once_threaded_does_not_block_event_loop(monkeypatch):
    """Senkron DB çağrıları ana döngüyü kilitlememeli: tur sürerken başka görev ilerler."""
    import asyncio
    import time as _t

    async def slow_step(db, now):
        _t.sleep(0.3)                       # bloklayan Supabase çağrısı taklidi

    for name in ("g1_future_bars", "g2_closed_market_bars", "g3_frozen_feed", "g4_signal_price",
                 "g5_open_minute", "g6_gaps", "g7_box_health"):
        monkeypatch.setattr(vb, name, slow_step if name == "g1_future_bars" else (lambda db, now: asyncio.sleep(0)))

    async def g8(now):
        return None
    monkeypatch.setattr(vb, "g8_calendar", g8)

    async def main():
        ticks = 0

        async def ticker():
            nonlocal ticks
            for _ in range(20):
                await asyncio.sleep(0.01)
                ticks += 1
        t = asyncio.create_task(ticker())
        await vb.run_once_threaded(object())
        during = ticks                      # bloklasaydı tur bitene dek 0 kalırdı
        await t
        return during
    assert asyncio.run(main()) >= 10

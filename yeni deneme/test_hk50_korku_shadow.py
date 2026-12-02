import logging
from datetime import date, datetime, timedelta, timezone

import hk50_korku_shadow as hk

LOG = logging.getLogger("t")


def _bars(d: date, o: float, path: list[float]) -> list[dict]:
    """09:30 HKT'den başlayarak dakikalık barlar; path kapanışlar."""
    t0 = datetime(d.year, d.month, d.day, 9, 30, tzinfo=timezone.utc) - timedelta(hours=8)
    out, prev = [], o
    for i, c in enumerate(path):
        out.append({"t": t0.timestamp() + 60 * i, "open": prev, "high": max(prev, c), "low": min(prev, c), "close": c})
        prev = c
    return out


def _fear_day(d, n=300):
    # yükseliş sonra sert düşüş: kırmızı, ortanın altında kapanış
    up = [100 + 0.02 * i for i in range(n // 2)]
    dn = [up[-1] - 0.05 * i for i in range(1, n - n // 2 + 1)]
    return _bars(d, 100.0, up + dn)


def test_to_hk_and_session_stats():
    d = date(2026, 12, 1)
    st = hk.day_stats(_fear_day(d))
    assert st[d]["n"] == 300 and st[d]["c"] < st[d]["o"]


def test_signal_needs_high_vix_and_fear():
    d = date(2026, 12, 1)
    r = hk.day_stats(_fear_day(d))[d]
    assert hk.signal(r, 20.0) is not None
    assert hk.signal(r, 17.0) is None
    assert hk.signal(r, None) is None
    calm = hk.day_stats(_bars(d, 100.0, [100 + 0.01 * i for i in range(300)]))[d]
    assert hk.signal(calm, 25.0) is None


def test_step_entry_then_exit(tmp_path, monkeypatch):
    monkeypatch.setattr(hk, "EVENTS_JSONL", tmp_path / "e.jsonl")
    d1, d2 = date(2026, 12, 1), date(2026, 12, 2)
    bars = _fear_day(d1)
    st = {"pos": None, "last_d": None}
    assert hk.step(st, hk.day_stats(bars), d1, 961, 22.0, 3.0, LOG)
    assert st["pos"]["E"] == hk.day_stats(bars)[d1]["c"]
    bars += _bars(d2, 95.0, [95 + 0.01 * i for i in range(300)])
    hk.step(st, hk.day_stats(bars), d2, 961, 22.0, 3.0, LOG)
    assert st["pos"] is None
    recs = [l for l in (tmp_path / "e.jsonl").read_text().splitlines()]
    assert len(recs) == 2 and '"result"' in recs[1]


def test_no_entry_before_close_or_short_session(tmp_path, monkeypatch):
    monkeypatch.setattr(hk, "EVENTS_JSONL", tmp_path / "e.jsonl")
    d = date(2026, 12, 1)
    st = {"pos": None, "last_d": None}
    assert not hk.step(st, hk.day_stats(_fear_day(d)), d, 900, 22.0, 3.0, LOG)
    assert not hk.step(st, hk.day_stats(_fear_day(d, n=100)), d, 961, 22.0, 3.0, LOG)


def test_summarize():
    s = hk.summarize([{"kind": "result", "bp_model": 10.0}, {"kind": "result", "bp_model": -4.0}])
    assert s["n"] == 2 and s["ort_bp"] == 3.0

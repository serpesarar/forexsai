"""Haber önem seviyesi + ölçülen tepki + haber toplama testleri (ağsız)."""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pytest

from services.newsfeed import reaction
from services.newsfeed.importance import assess
from services.newsfeed.reaction import MinuteSeries, measure
from services.newsfeed.reaction_service import ReactionService, cluster, event_time, surprise_note

CPI = "FinancialJuice: US CPI YoY Actual 3.7% (Forecast 3.7%, Previous 3.6%)"
RELEASE = datetime(2026, 12, 10, 13, 30, 3, tzinfo=timezone.utc).timestamp()   # 08:30 New York


@pytest.mark.parametrize("title,tier,ts,level", [
    (CPI, "squawk", RELEASE, "critical"),
    (CPI, "squawk", RELEASE + 7200, "medium"),                                   # aynı veri, saatinde değil
    ("BoC Core CPI YoY Actual 1.8% (Forecast 2%, Previous 2.0%)", "squawk", RELEASE, "medium"),
    ("JUST IN: 85% CHANCE THE FED HIKES INTEREST RATES BY 25 BASIS POINTS", "squawk", RELEASE, "low"),
    ("Federal Reserve issues FOMC statement", "official", datetime(2026, 12, 9, 19, 0, tzinfo=timezone.utc).timestamp(), "critical"),
    ("Nasdaq closes higher after CPI data", "media", RELEASE, "low"),
    ("Gold price today: what to watch", "aggregator", RELEASE, "low"),
])
def test_importance(title: str, tier: str, ts: float, level: str) -> None:
    assert assess(title, tier, ts, event_type="macro_print").level == level


def test_release_slot_follows_new_york_dst() -> None:
    summer = datetime(2026, 7, 14, 12, 30, 5, tzinfo=timezone.utc).timestamp()   # yazın 08:30 NY = 12:30 UTC
    assert assess(CPI, "squawk", summer).level == "critical"
    assert assess(CPI, "squawk", summer + 3600).level != "critical"


def _series(jump: float = 0.0, pre: float = 0.0, back: float = 0.0, days: int = 35, drop_from: float | None = None) -> MinuteSeries:
    """1 dk rastgele yürüyüş; haber anında `jump`, önceki saatte `pre`, 30 dk sonra `back` kadar kayar."""
    end = int(RELEASE // 60) * 60 + 7200
    ts = np.arange(end - days * 86400, end, 60)
    rng = np.random.default_rng(7)
    logp = np.cumsum(rng.normal(0, 1e-4, len(ts)))
    # Son iki saat sakin olsun: sınanan tek şey eklenen hareket
    quiet = ts >= RELEASE - 7200
    logp[quiet] = logp[quiet][0]
    minute = int(RELEASE // 60) * 60
    logp[ts >= minute - 1800] += pre
    logp[ts >= minute] += jump
    logp[ts >= minute + 1800] += back
    keep = ts < drop_from if drop_from else np.ones(len(ts), bool)
    return MinuteSeries(ts[keep], 100 * np.exp(logp[keep]))


@pytest.fixture(autouse=True)
def _no_table(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reaction, "expected_table", lambda: {})


def test_strong_reversed_and_unlinked() -> None:
    assert measure(_series(jump=.01), RELEASE, "critical", "X", "cpi", True)["note"] == "(beklenenden güçlü tepki)"
    assert measure(_series(jump=.01, back=-.02), RELEASE, "critical", "X", "cpi", True)["verdict"] == "reversed"
    assert measure(_series(jump=.01), RELEASE, "medium", "X", "cb_speak")["verdict"] == "unlinked"


def test_priced_in_needs_prior_move_and_schedule() -> None:
    assert measure(_series(pre=.01), RELEASE, "critical", "X", "cpi", True)["note"] == "(önceden fiyatlanmış olabilir)"
    assert "fiyatlanmış" in measure(_series(), RELEASE, "critical", "X", "cpi", True)["note"]
    assert "fiyatlanmış" not in measure(_series(), RELEASE, "high", "X", "tariff", False)["note"]
    assert measure(_series(), RELEASE, "medium", "X", "cb_speak")["verdict"] == "usual"   # önemsiz habere "zayıf" denmez


def test_known_mover_is_judged_against_its_own_kind(monkeypatch: pytest.MonkeyPatch) -> None:
    plain = measure(_series(jump=.0006), RELEASE, "critical", "X", "cpi", True)
    ratio = plain["windows"]["15"]["ratio"]
    monkeypatch.setattr(reaction, "expected_table", lambda: {"X": {"cpi": {"n": 40, "ratio": ratio * 4}}})
    assert measure(_series(jump=.0006), RELEASE, "critical", "X", "cpi", True)["verdict"] == "weak"
    monkeypatch.setattr(reaction, "expected_table", lambda: {"X": {"cpi": {"n": 3, "ratio": ratio * 4}}})
    assert measure(_series(jump=.0006), RELEASE, "critical", "X", "cpi", True)["expected_ratio"] == 1.0   # az örnek


def test_baseline_never_uses_future() -> None:
    full = _series(jump=.01)
    i = reaction._et_minute(RELEASE) - full.start
    before = full.usual(i, 15).copy()
    full.log[i:] += .5
    assert np.array_equal(before, full.usual(i, 15))


def test_pending_and_closed_market() -> None:
    cut = int(RELEASE // 60) * 60
    assert measure(_series(drop_from=cut + 300), RELEASE, "high", "X", "cpi")["status"] == "pending"
    s = _series()
    i = reaction._et_minute(RELEASE) - s.start
    s.log[i - 30:i + 40] = np.nan
    s.raw[i - 30:i + 40] = False
    assert measure(s, RELEASE, "high", "X", "cpi")["status"] == "closed"


def _row(i: str, title: str, sec: int, **kw: object) -> dict:
    seen = datetime.fromtimestamp(RELEASE + sec, timezone.utc).isoformat()
    return {"id": i, "headline": title, "url": "", "first_seen_at": seen, "published_at": seen, "first_source": "financialjuice_tg",
            "tier": "squawk", "event_type": "macro_print", "symbols": ["NDX.INDX"], "urgency": "high", "n_sources": 1, "is_opinion": False, **kw}


def test_event_time_rejects_late_news() -> None:
    row = _row("a", CPI, 40)
    row["published_at"] = datetime.fromtimestamp(RELEASE, timezone.utc).isoformat()
    assert event_time(row) == pytest.approx(RELEASE)
    row["published_at"] = datetime.fromtimestamp(RELEASE - 7200, timezone.utc).isoformat()
    assert event_time(row) is None


def test_build_clusters_filters_and_flags_overlap() -> None:
    rows = [_row("a", CPI, 0), _row("b", "US CPI MoM Actual 0.2% (Forecast 0.3%, Previous 0.1%)", 20),
            _row("c", "US Initial Jobless Claims Actual 200k (Forecast 210k, Previous 205k)", 5),
            _row("d", "ECB's Schnabel speaks", 60), _row("e", CPI, 0, symbols=["XAUUSD"])]
    svc = ReactionService()
    out = svc.build(rows, _series(jump=.01), "NDX.INDX", 72, "high", RELEASE + 7000)
    assert [(e["id"], e["n_headlines"], e["overlap"]) for e in out["events"]] == [("c", 1, 1), ("a", 2, 1)]
    assert out["events"][1]["reaction"]["verdict"] == "strong"
    assert out["events"][1]["surprise"] == "Veri beklentiyle aynı geldi; sürpriz yok."
    assert svc.build(rows, _series(), "NDX.INDX", 72, "low", RELEASE + 7000)["total"] == 3


def test_cluster_splits_after_ten_minutes() -> None:
    base = {"kind": "cpi", "importance": "high", "headline": "x", "url": "", "source": "s"}
    assert len(cluster([{**base, "id": "1", "ts": 0}, {**base, "id": "2", "ts": 500}, {**base, "id": "3", "ts": 700}])) == 2


def test_surprise_note() -> None:
    assert surprise_note("US X Actual 0.2% (Forecast 0.3%, Previous 1)") == "Veri beklentinin altında geldi."
    assert surprise_note("US X Actual 0.2% (Forecast -, Previous 1)") is None
    assert surprise_note("Powell speaks") is None

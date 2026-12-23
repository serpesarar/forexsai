"""Grafik araçları: formasyon yaşam döngüsü, yapı kırılımları, günlük tekilleştirme, sinyal haritası, yarış çizgisi."""
from datetime import datetime, timezone

import pytest

from order_block_detector_v2 import Candle, MarketStructureAnalyzer, StructureDetector, SwingDetector
from services.daily_bars import RANK_BROKER, RANK_CANONICAL, RANK_RUNNING, merge_daily, stamp_rank, trading_day
from services.harmonic_pattern_service import detect_chart_patterns_from_candles, get_pattern_adjustment
from services.signal_map_service import bucket_hours

HOUR = 3600


def _ms(iso: str) -> int:
    return int(datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).timestamp() * 1000)


def _path(points, steps=8, start=1_790_000_000):
    """Köşe noktalarından geçen, fitilleri küçük mumlar."""
    prices = [points[0]]
    for a, b in zip(points, points[1:]):
        prices += [a + (b - a) * k / steps for k in range(1, steps + 1)]
    def wick(i):                       # köşe barı komşusundan biraz daha uzun fitilli (eşit tepe olmasın)
        return 0.1 if (i - 1) % steps == 0 else 0.05
    return [
        {"timestamp": (start + i * HOUR) * 1000, "open": o, "close": c,
         "high": max(o, c) + wick(i), "low": min(o, c) - wick(i), "volume": 1}
        for i, (o, c) in enumerate(zip([prices[0], *prices], prices))
    ]


def _find(result, kind):
    return [p for p in result["patterns"] if p["type"] == kind]


DOUBLE_TOP = [90, 80, 100, 90, 100]


def test_double_top_waits_for_neckline_break():
    result = detect_chart_patterns_from_candles(_path([*DOUBLE_TOP, 94]), "1h")
    (top,) = _find(result, "DOUBLE_TOP")
    assert (top["status"], top["lifecycle"]) == ("FORMING", "awaiting_breakout")
    assert top["breakout_level"] == pytest.approx(90, abs=0.2)
    # Kırılmamış şekil yön kanıtı değildir
    assert result["active_count"] == 0 and result["recommendation"] == "HOLD"


@pytest.mark.parametrize("tail,lifecycle", [([88], "active"), ([79], "target_hit"), ([88, 104], "stopped")])
def test_double_top_lifecycle_after_break(tail, lifecycle):
    result = detect_chart_patterns_from_candles(_path([*DOUBLE_TOP, *tail]), "1h")
    (top,) = _find(result, "DOUBLE_TOP")
    assert (top["status"], top["lifecycle"]) == ("COMPLETED", lifecycle)
    assert top["target_price"] == pytest.approx(80, abs=0.4)
    assert top["confirmed_at"] > max(p["time"] for p in top["points"].values())


def test_double_top_dropped_when_top_is_exceeded_first():
    assert not _find(detect_chart_patterns_from_candles(_path([*DOUBLE_TOP, 95, 106]), "1h"), "DOUBLE_TOP")


def test_head_shoulders_target_is_measured_from_neckline():
    result = detect_chart_patterns_from_candles(_path([90, 80, 100, 92, 110, 92, 100, 90]), "1h")
    (hs,) = _find(result, "HEAD_SHOULDERS")
    assert hs["breakout_level"] == pytest.approx(92, abs=0.2)
    assert hs["target_price"] == pytest.approx(74, abs=0.5)
    assert 100 < hs["stop_loss"] < 110


def test_forming_harmonic_d_is_in_the_future_and_dies_after_touch():
    abc = [100, 200, 138.2, 176.4]
    forming = [p for p in detect_chart_patterns_from_candles(_path([112, *abc, 165]), "1h")["patterns"] if p["status"] == "FORMING"]
    assert forming
    candles = _path([112, *abc, 165])
    for p in forming:
        assert p["projected_d"]["time"] > candles[-1]["timestamp"] / 1000
        if "prz" in p:
            assert p["prz"]["low"] <= p["projected_d"]["price"] <= p["prz"]["high"]
    # D bölgesi görülüp uzaklaşıldıktan sonra Gartley hâlâ "D bekleniyor" görünmemeli
    later = detect_chart_patterns_from_candles(_path([112, *abc, 121.4, 150]), "1h")["patterns"]
    assert not [p for p in later if p["type"] == "GARTLEY" and p["status"] == "FORMING"]


@pytest.mark.asyncio
async def test_adjustment_only_carries_active_patterns(monkeypatch):
    from services import harmonic_pattern_service as svc

    async def fake(*_a, **_k):
        return detect_chart_patterns_from_candles(_path([*DOUBLE_TOP, 79]), "1h")
    monkeypatch.setattr(svc, "detect_chart_patterns", fake)
    assert (await get_pattern_adjustment("NDX.INDX", "1h")).get("patterns") == []


def _candles(points):
    return [Candle(timestamp=c["timestamp"] / 1000, open=c["open"], high=c["high"], low=c["low"], close=c["close"], volume=1)
            for c in _path(points)]


def test_structure_breaks_are_chronological_and_close_confirmed():
    candles = _candles([100, 110, 105, 115, 110, 120, 104, 112, 98])
    chochs, bosses = StructureDetector.detect(candles, SwingDetector.detect(candles, 3), 3)
    assert [b.type for b in bosses][0] == "bullish"
    assert chochs[0].type == "bearish" and chochs[0].prev_swing == pytest.approx(110, abs=0.1)
    assert bosses[-1].type == "bearish" and bosses[-1].broken_level == pytest.approx(104, abs=0.1)
    for events, level in ((chochs, "prev_swing"), (bosses, "broken_level")):
        assert [e.index for e in events] == sorted(e.index for e in events)
        for e in events:
            assert (candles[e.index].close > getattr(e, level)) == (e.type == "bullish")


def test_structure_does_not_look_ahead():
    candles = _candles([100, 110, 105, 115, 110, 120, 104, 112, 98])
    full = StructureDetector.detect(candles, SwingDetector.detect(candles, 3), 3)
    cut = 45
    part = StructureDetector.detect(candles[:cut], SwingDetector.detect(candles[:cut], 3), 3)
    for whole, partial in zip(full, part):
        assert [e.index for e in whole if e.index < cut] == [e.index for e in partial]


def test_latest_bos_is_not_always_bearish():
    structure = MarketStructureAnalyzer.analyze(_candles([120, 112, 116, 104, 110, 98, 112, 106, 118, 112, 124])).to_dict()
    assert structure["bos"][-1]["type"] == "bullish"


@pytest.mark.parametrize("stamp,day,rank", [
    ("2026-12-22T14:30:00", "2026-12-22", RANK_CANONICAL),   # NDX Yahoo
    ("2026-12-22T08:00:00", "2026-12-22", RANK_CANONICAL),   # DAX Yahoo
    ("2026-12-22T05:00:00", "2026-12-22", RANK_CANONICAL),   # vadeli Yahoo
    ("2026-12-23T02:41:07", "2026-12-23", RANK_RUNNING),
    ("2026-12-22T00:00:00", "2026-12-22", RANK_BROKER),
    ("2026-12-20T22:00:00", "2026-12-21", RANK_BROKER),      # Pazar açılışı → Pazartesi
    ("2026-07-06T13:30:00", "2026-07-06", RANK_CANONICAL),   # yaz saati
])
def test_daily_stamps(stamp, day, rank):
    assert (trading_day(_ms(stamp)), stamp_rank(_ms(stamp))) == (day, rank)


def test_merge_daily_keeps_one_sane_bar_per_day():
    def bar(stamp, close):
        return {"timestamp": _ms(stamp), "open": 84.4, "high": 84.5, "low": 84.0, "close": close, "volume": 1}
    rows = [bar("2026-12-22T00:00:00", 80), bar("2026-12-22T05:00:00", 84.3),
            bar("2026-12-23T02:41:07", 84.1), bar("2026-12-23T03:10:25", 83.0)]
    merged = merge_daily(rows)
    assert [c["close"] for c in merged] == [84.3, 83.0]
    assert merged[1]["low"] == 83.0
    # Taze çekim aynı günün eskisini ezer; eski broker damgası ezemez
    assert [c["close"] for c in merge_daily(merged, [bar("2026-12-23T05:00:00", 82.5)])] == [84.3, 82.5]
    assert [c["close"] for c in merge_daily(merged, [bar("2026-12-22T00:00:00", 1)])] == [84.3, 83.0]


def test_signal_map_counts_hours_and_skips_inverse_models():
    rows = [{"created_at": "2026-12-22T10:05:00+00:00", "ml_direction": "BUY", "model_type": "pulse1"},
            {"created_at": "2026-12-22T10:55:00Z", "ml_direction": "SELL", "model_type": "ml"},
            {"created_at": "2026-12-22T10:56:00Z", "ml_direction": "SELL", "model_type": "emel_inverse"},
            {"created_at": "2026-12-22T11:00:00Z", "ml_direction": "SELL", "model_type": "smc"}]
    start = _ms("2026-12-22T10:00:00") // 1000
    assert bucket_hours(rows) == [{"ts": start, "buy": 1, "sell": 1}, {"ts": start + HOUR, "buy": 0, "sell": 1}]


def test_forecast_is_withheld_when_price_already_beyond_level(monkeypatch):
    from services import fakeout_service as fs
    monkeypatch.setattr(fs, "_event_features", lambda *a, **k: {})
    monkeypatch.setattr(fs, "_breakout_score", lambda *a: (0, 40.0))
    snapshot = {"price": 105.0, "atr": 1.0, "channel": {"upper": 103.0, "lower": 100.0}}
    out = fs._pre_breakout_forecast([0], snapshot, {}, 60.0)
    assert out["up"] == {"level_kind": "channel_upper", "level_price": 103.0, "already_beyond": True}
    assert out["down"]["fake_probability"] == 60.0


def test_running_bar_cannot_confirm_a_break():
    from services.harmonic_pattern_service import drop_running_bar
    candles = _path([*DOUBLE_TOP, 88])
    last_open = candles[-1]["timestamp"] / 1000
    assert len(drop_running_bar(candles, now=last_open + HOUR - 1)) == len(candles) - 1
    assert len(drop_running_bar(candles, now=last_open + HOUR)) == len(candles)

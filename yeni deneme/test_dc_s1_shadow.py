"""DC_S1 gölge (2026-11-29) — saf fonksiyonlar."""
import types

import dc_s1_shadow as D


def _bars(n, start=1_700_000_000, step=1800, drift=0.0, px=20000.0):
    out = []
    for i in range(n):
        c = px + drift * i
        out.append({"t": start + i * step, "open": c, "high": c + 10, "low": c - 10, "close": c})
    return out


def test_only_closed_buckets():
    bars = _bars(14)                      # 14 × 30 dk = 2 tam kova
    t_last_end = bars[-1]["t"] + 1800
    b = D.build_buckets(bars, now_utc=t_last_end)
    assert all(x["t"] + D.BUCKET_SEC <= t_last_end for x in b)
    assert len(D.build_buckets(bars, now_utc=bars[0]["t"])) == 0


def test_bucket_alignment_utc_epoch():
    b = D.build_buckets(_bars(400), now_utc=1_800_000_000)
    assert all(x["t"] % D.BUCKET_SEC == 0 for x in b)


def test_crash_flips_and_flat_keeps():
    flat = D.build_buckets(_bars(1800), now_utc=2_000_000_000)
    assert D.decide(D.dist_e50_atr(flat)) == "would_keep"
    crash = _bars(1700) + _bars(100, start=1_700_000_000 + 1700 * 1800, drift=-15.0)
    d = D.dist_e50_atr(D.build_buckets(crash, now_utc=2_000_000_000))
    assert d is not None and d <= D.THRESHOLD and D.decide(d) == "would_flip"


def test_too_few_buckets_none():
    assert D.dist_e50_atr(D.build_buckets(_bars(60), now_utc=2_000_000_000)) is None
    assert D.decide(None) is None


def test_server_to_utc_offset_by_season():
    summer = 1_783_000_000                # 2026-07 → UTC+3
    winter = 1_795_000_000                # 2026-11-17 → UTC+2
    out = D.bars_to_utc([{"time": summer, "open": 1, "high": 1, "low": 1, "close": 1},
                         {"time": winter, "open": 1, "high": 1, "low": 1, "close": 1}])
    assert summer - out[0]["t"] == 3 * 3600 and winter - out[1]["t"] == 2 * 3600


def test_record_ignores_non_daycombo_and_disabled():
    calls = []
    sl = types.SimpleNamespace(record_shadow=lambda *a, **k: calls.append(a))
    log = types.SimpleNamespace(info=lambda *a: None, debug=lambda *a: None)
    mt5 = types.SimpleNamespace(TIMEFRAME_M30=30, copy_rates_from_pos=lambda *a: None)
    D.record(mt5, types.SimpleNamespace(), log, sl, "NDX.INDX:BUY:REENTRY", "NDX.INDX", "NAS100", "BUY", 1, 80, 110, 0)
    D.record(mt5, types.SimpleNamespace(DC_S1_SHADOW_ENABLED=False), log, sl, "NDX.INDX:BUY:DAYCOMBO",
             "NDX.INDX", "NAS100", "BUY", 1, 80, 110, 0)
    assert calls == []

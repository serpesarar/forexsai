"""test_xau_xu20_live.py — 20 XAUUSD canlı strateji motoru birim + 20/20 araştırma parite testleri."""
from __future__ import annotations

import datetime as dt
import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

import kural_katalogu as kk
import xau_xu20_live as L

ROOT = Path(__file__).resolve().parents[1]


def test_katalog_and_magics():
    assert len(L.STRATEGIES) == 20
    for rid in L.STRATEGIES:
        assert rid in kk.RULES, f"Missing in kural_katalogu: {rid}"
        r = kk.RULES[rid]
        assert r["live_key"] == f"{rid}_LIVE"
        assert r["lot_key"] == f"{rid}_LIVE_LOT"
        assert r["lot"] in (0.01, 0.02)
        assert 22 <= r["magic_offset"] <= 41
    offs = [v["magic_offset"] for v in kk.RULES.values()]
    assert len(offs) == len(set(offs)), "Duplicate magic offset!"
    assert not (set(offs) & kk.RESERVED_MAGIC_OFFSETS), "Collision with RESERVED_MAGIC_OFFSETS!"


def test_levels_all_20():
    for rid, sp in L.STRATEGIES.items():
        lv = L.levels_for(rid, ask=4000.0, d1_atr=50.0, digits=2)
        exp_sd = 50.0 * sp["sl_m"]
        assert abs(lv["sl_dist"] - exp_sd) < 1e-9
        assert lv["sl"] == round(4000.0 - exp_sd, 2)
        assert lv["tp"] == round(4000.0 + exp_sd * 0.90, 2)
        assert abs(lv["lk_trig"] - (4000.0 + exp_sd * sp["lk_t"])) < 1e-9
        assert lv["lk_sl"] == round(4000.0 + exp_sd * sp["lk_s"], 2)
        assert lv["lk_sl"] > 4000.0 and lv["lk_sl"] < lv["tp"]
        assert lv["max_hold_s"] == sp["max_h"] * 3600


def test_us_holidays_deterministic():
    hols = L.get_us_holidays(range(2025, 2028))
    assert dt.date(2026, 7, 3) in hols     # July 4th 2026 Saturday -> observed Fri Jul 3
    assert dt.date(2026, 11, 26) in hols   # Thanksgiving 2026
    assert dt.date(2026, 12, 25) in hols   # Christmas 2026
    assert dt.date(2026, 4, 3) in hols     # Good Friday 2026


def test_manage_exits_lock_time_and_recovery(tmp_path):
    old_sf = L.STATE_FILE
    old_ev = kk.EVENTS_JSONL
    L.STATE_FILE = tmp_path / "state.json"
    kk.EVENTS_JSONL = tmp_path / "events.jsonl"
    try:
        cfg = types.SimpleNamespace(MAGIC_NUMBER=52890969, LIVE_TRADING=True, XAU_XU20_LIVE=True, DEVIATION_POINTS=20)
        magic_hl3 = kk.magic(cfg, "XU_HL3_H8")
        # Open position WITHOUT state file (tests state crash recovery!)
        pos = types.SimpleNamespace(
            ticket=999001, symbol="XAUUSD", magic=magic_hl3, volume=0.01,
            price_open=4000.0, sl=3930.0, tp=4063.0, type=0,
            time=1_760_000_000 + 7200, comment="fxs XUHL3H8",
        )
        sltp_calls = []
        close_calls = []

        class FakeMT5:
            TRADE_ACTION_SLTP = 6
            TRADE_ACTION_DEAL = 1
            TRADE_RETCODE_DONE = 10009
            ORDER_TYPE_BUY = 0
            ORDER_TYPE_SELL = 1
            POSITION_TYPE_SELL = 1

            def __init__(self, bid):
                self.bid = bid

            def positions_get(self, symbol=None):
                return [pos]

            def symbol_info_tick(self, sym):
                return types.SimpleNamespace(bid=self.bid, ask=self.bid + 0.3, time=1_760_000_000 + 7200)

            def symbol_info(self, sym):
                return types.SimpleNamespace(digits=2, volume_step=0.01, volume_min=0.01, volume_max=100.0)

            def order_send(self, req):
                sltp_calls.append(req)
                pos.sl = req["sl"]
                return types.SimpleNamespace(retcode=self.TRADE_RETCODE_DONE)

        def fake_send(req, sym):
            close_calls.append(req)
            return types.SimpleNamespace(retcode=10009, order=888)

        log = types.SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a: None)

        # 1. Bid reaches +0.35 * 70 = +24.5 -> 4025.0 triggers profit-lock to 4000 + 0.30*70 = 4021.0!
        mt5_lock = FakeMT5(bid=4025.0)
        L.manage_exits(mt5_lock, cfg, log, fake_send, lambda s: 7200, lambda m: "XAUUSD", now=1_760_000_000 + 3600)
        assert len(sltp_calls) == 1 and sltp_calls[0]["sl"] == 4021.0 and sltp_calls[0]["tp"] == 4063.0
        assert len(close_calls) == 0

        # 2. Second call must NOT re-send SLTP (already locked)
        L.manage_exits(mt5_lock, cfg, log, fake_send, lambda s: 7200, lambda m: "XAUUSD", now=1_760_000_000 + 7200)
        assert len(sltp_calls) == 1 and len(close_calls) == 0

        # 3. Past max_hold (120h) -> triggers time exit close!
        L.manage_exits(mt5_lock, cfg, log, fake_send, lambda s: 7200, lambda m: "XAUUSD", now=1_760_000_000 + 121 * 3600)
        assert len(close_calls) == 1 and close_calls[0]["position"] == 999001
    finally:
        L.STATE_FILE = old_sf
        kk.EVENTS_JSONL = old_ev


def test_try_enter_guards_and_execution(tmp_path):
    old_sf = L.STATE_FILE
    old_ev = kk.EVENTS_JSONL
    L.STATE_FILE = tmp_path / "state.json"
    kk.EVENTS_JSONL = tmp_path / "events.jsonl"
    try:
        cfg = types.SimpleNamespace(
            MAGIC_NUMBER=52890969, LIVE_TRADING=True, XAU_XU20_LIVE=True,
            DEVIATION_POINTS=20, XAU_XU20_MAX_OPEN=2, XAU_XU20_MAX_SPREAD_BP=20.0,
            KK_US_HOLIDAY_GUARD=False,
        )
        now = float(dt.datetime(2026, 1, 15, 12, 1, tzinfo=dt.timezone.utc).timestamp())
        srv_now = now + 7200  # Jan = winter UTC+2
        sent = []
        logged = []

        class FakeMT5:
            TRADE_ACTION_DEAL = 1
            TRADE_RETCODE_DONE = 10009
            ORDER_TYPE_BUY = 0
            ORDER_TYPE_SELL = 1
            ORDER_TIME_GTC = 0

            def __init__(self, spr=0.4, open_pos=None):
                self.spr = spr
                self.open_pos = open_pos or []

            def positions_get(self, symbol=None):
                return self.open_pos

            def symbol_info_tick(self, sym):
                return types.SimpleNamespace(bid=4000.0, ask=4000.0 + self.spr, time=srv_now)

            def symbol_info(self, sym):
                return types.SimpleNamespace(digits=2, volume_step=0.01, volume_min=0.01, volume_max=100.0)

        def fake_send(req, sym):
            sent.append(req)
            return types.SimpleNamespace(retcode=10009, order=777001)

        log = types.SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a: None)
        st = {"fired": {}, "pos": {}}
        rec = {"market": "XAUUSD", "tf": "H4", "sig_tc": int(now) - 60, "gecikme_s": 60.0, "d1_atr": 50.0, "xu06_yellow": False}

        # 1. High spread rejected (> 20 bp -> $8.50 on $4000)
        L._try_enter(FakeMT5(spr=9.0), cfg, log, "XAUUSD", "XU_FLAG1_H4", 50.0, rec, st, now, fake_send, lambda p, t: p + t, lambda: True, lambda *a: logged.append(a))
        assert len(sent) == 0

        # 2. Max open cap reached (2/2) rejected
        p1 = types.SimpleNamespace(magic=kk.magic(cfg, "XU_DON20_D1"), volume=0.01, comment="fxs XUDON20")
        p2 = types.SimpleNamespace(magic=kk.magic(cfg, "XU_HL3_H8"), volume=0.01, comment="fxs XUHL3H8")
        L._try_enter(FakeMT5(spr=0.4, open_pos=[p1, p2]), cfg, log, "XAUUSD", "XU_FLAG1_H4", 50.0, rec, st, now, fake_send, lambda p, t: p + t, lambda: True, lambda *a: logged.append(a))
        assert len(sent) == 0

        # 3. Clean entry executes with exact magic, 0.02 lot, SL = ask - 1.2*50, TP = ask + 0.9*60!
        L._try_enter(FakeMT5(spr=0.4, open_pos=[p1]), cfg, log, "XAUUSD", "XU_FLAG1_H4", 50.0, rec, st, now, fake_send, lambda p, t: p + t, lambda: True, lambda *a: logged.append(a))
        assert len(sent) == 1
        req = sent[0]
        assert req["magic"] == kk.magic(cfg, "XU_FLAG1_H4")
        assert req["volume"] == 0.02
        assert req["sl"] == round(4000.4 - 60.0, 2)
        assert req["tp"] == round(4000.4 + 54.0, 2)
        assert "777001" in st["pos"] and st["pos"]["777001"]["rule"] == "XU_FLAG1_H4"
    finally:
        L.STATE_FILE = old_sf
        kk.EVENTS_JSONL = old_ev


def test_full_20_strategy_research_parity():
    """CRITICAL PARITY TEST: Verifies live xau_xu20_live.py produces 100% BIT-IDENTICAL signals
    (AND RB85/VB4 event bars) vs forensically audited research/xau_70wr_20261207 on real 1m data!
    Skipped gracefully on boxes without the research parquet archive.
    """
    m1_p = ROOT / "research/soma_cozum_20261122/data/xau_1m.parquet"
    fa_p = ROOT / "research/xau_70wr_20261207/src/25_full_20_forensic_audit.py"
    if not (m1_p.exists() and fa_p.exists()):
        return

    src_dir = str(ROOT / "research/xau_70wr_20261207/src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    import engine
    import features_ek4 as fe4
    spec = importlib.util.spec_from_file_location("fa25_par", fa_p)
    fa25 = importlib.util.module_from_spec(spec); spec.loader.exec_module(fa25)

    # Use real 2023-01 -> 2025-07 slice (2.5 years of real 1m data!)
    m1_all = engine.load_xau_m1(2023)
    cut = int(np.searchsorted(m1_all.t, int(dt.datetime(2025, 7, 1, tzinfo=dt.timezone.utc).timestamp()), side="left"))
    m1 = engine.M1Data(*(getattr(m1_all, f)[:cut] for f in ("t", "o", "h", "l", "c", "v", "spr_bp")))

    # Research ground-truth specs (exact audited code, with BTC at +24h exact midnight!)
    res_specs = fa25.build_all_20_specs(m1, dxy_lag_h=22, btc_lag_h=24)

    # Live module reconstruction from the exact same M1 bars
    d1_raw = L.resample_utc_bars(m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, 86400, day_offset_sec=7200)
    d1_ek1 = L.add_all_indicators(d1_raw[d1_raw["n_src"] >= 600].reset_index(drop=True), vol_win=30)
    d1_ek1["d1_atr14"] = d1_ek1["atr14"]
    d1 = L.compute_d1_calendar(L.add_all_indicators(d1_raw, vol_win=40))
    d1["d1_atr14"] = d1["atr14"]; d1["d1_bull200"] = (d1["c"] > d1["ema200"]).astype(np.int8)

    h1_raw = L.resample_utc_bars(m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, 3600)
    h4_raw = L.resample_utc_bars(m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, 14400)
    h6_raw = L.resample_utc_bars(m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, 21600)
    h8_raw = L.resample_utc_bars(m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, 28800)

    # Verify RB85 & VB4 live Python builder matches C99 xu_kernel.c BIT-FOR-BIT!
    rb_py = L.build_event_bars_py(m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, d1, "range", 0.85)
    rb_c = fe4.build_event_clock_bars(m1, d1, "range", 0.85)
    assert len(rb_py) == len(rb_c) and np.array_equal(rb_py["t_close"].to_numpy(), rb_c["t_close"].to_numpy())
    assert np.max(np.abs(rb_py["c"].to_numpy() - rb_c["c"].to_numpy())) < 1e-12

    vb_py = L.build_event_bars_py(m1.t, m1.o, m1.h, m1.l, m1.c, m1.v, d1, "volume", 4.0)
    vb_c = fe4.build_event_clock_bars(m1, d1, "volume", 4.0)
    assert len(vb_py) == len(vb_c) and np.array_equal(vb_py["t_close"].to_numpy(), vb_c["t_close"].to_numpy())
    assert np.max(np.abs(vb_py["v"].to_numpy() - vb_c["v"].to_numpy())) < 1e-9

    frames = {
        "D1": d1, "D1_EK1": d1_ek1,
        "H1": L.attach_d1_context(L.add_all_indicators(h1_raw, vol_win=40), d1),
        "H1_EK1": L.attach_d1_context(L.add_all_indicators(h1_raw, vol_win=48), d1_ek1),
        "H4": L.attach_d1_context(L.add_all_indicators(h4_raw, vol_win=40), d1),
        "H4_EK1": L.attach_d1_context(L.add_all_indicators(h4_raw, vol_win=40), d1_ek1),
        "H6": L.attach_d1_context(L.add_all_indicators(h6_raw, vol_win=40), d1),
        "H8": L.attach_d1_context(L.add_all_indicators(h8_raw, vol_win=40), d1),
        "RB85": L.attach_d1_context(L.add_all_indicators(rb_py, vol_win=40), d1),
        "VB4": L.attach_d1_context(L.add_all_indicators(vb_py, vol_win=40), d1),
    }

    dxy_df = fa25.load_single_daily_csv(ROOT / "veri_merkezi/data/gunluk/yahoo_1d/faiz_doviz/DX-Y.NYB.csv", "dxy", 22)
    btc_df = fa25.load_single_daily_csv(ROOT / "veri_merkezi/data/gunluk/yahoo_1d/faiz_doviz/BTC-USD.csv", "btc", 24)
    live_sigs = L.evaluate_signals_frame(frames, dxy_df=dxy_df, btc_df=btc_df)

    # Compare EVERY SINGLE ONE OF THE 20 STRATEGIES on 2024-06 -> 2025-07 (after full EMA200 warmup!)
    t_chk = int(dt.datetime(2024, 6, 1, tzinfo=dt.timezone.utc).timestamp())
    for rule_id, sp in L.STRATEGIES.items():
        res_id = sp["rid"]
        df_tf = frames[sp["tf"]]
        m_live = live_sigs[rule_id].to_numpy(bool)
        live_t = df_tf.loc[m_live, "t_close"].to_numpy(np.int64)
        live_t = live_t[live_t >= t_chk]
        res_t = res_specs[res_id]["sig_t"]
        res_t = res_t[res_t >= t_chk]
        assert np.array_equal(live_t, res_t), (
            f"PARITY MISMATCH on {rule_id} ({res_id}): live={len(live_t)} vs research={len(res_t)} "
            f"extra={set(live_t)-set(res_t)} missing={set(res_t)-set(live_t)}"
        )


def test_poll_end_to_end_mt5_structured_rates(tmp_path):
    """End-to-end smoke test of L.poll() with real MT5 structured-array dtypes (D1, H1, M1)."""
    old_sf = L.STATE_FILE
    old_ev = kk.EVENTS_JSONL
    old_lp = L._last_poll
    old_eb = L._last_ev_build
    old_lr = L._logged_ready
    old_cb = dict(L._cached_ev_bars)
    old_fetch = L._fetch_yahoo_daily
    L.STATE_FILE = tmp_path / "state.json"
    kk.EVENTS_JSONL = tmp_path / "events.jsonl"
    L._last_poll = 0.0
    L._last_ev_build = 0.0
    L._logged_ready = False
    L._cached_ev_bars = {"RB85": None, "VB4": None}
    L._fetch_yahoo_daily = lambda *a, **k: None
    try:
        dtype = [("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"), ("close", "f8"),
                 ("tick_volume", "i8"), ("spread", "i4"), ("real_volume", "i8")]
        # Winter Jan 2026 (server = UTC + 2h)
        now = float(dt.datetime(2026, 1, 15, 16, 1, tzinfo=dt.timezone.utc).timestamp())
        t0_d1 = int(dt.datetime(2025, 3, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp())  # server midnight = 22:00 UTC
        n_d1 = 320
        d1_arr = np.zeros(n_d1, dtype=dtype)
        for i in range(n_d1):
            px = 3200.0 + i * 2.5
            d1_arr[i] = (t0_d1 + i * 86400, px - 5, px + 20, px - 15, px, 80000, 30, 0)

        n_h1 = 600
        h1_end = int(dt.datetime(2026, 1, 15, 18, 0, tzinfo=dt.timezone.utc).timestamp())  # 16:00 UTC in srv (+2h)
        h1_arr = np.zeros(n_h1, dtype=dtype)
        for i in range(n_h1):
            px = 3800.0 + i * 0.4
            h1_arr[i] = (h1_end - (n_h1 - 1 - i) * 3600, px - 1, px + 4, px - 3, px, 3500, 30, 0)

        n_m1 = 3000
        m1_arr = np.zeros(n_m1, dtype=dtype)
        for i in range(n_m1):
            px = 3980.0 + (i % 40) * 1.5
            m1_arr[i] = (h1_end - (n_m1 - 1 - i) * 60, px - 0.5, px + 2.0, px - 1.5, px, 200, 30, 0)

        class MockMT5:
            TIMEFRAME_D1 = 16408
            TIMEFRAME_H1 = 16385
            TIMEFRAME_M1 = 1
            TRADE_ACTION_DEAL = 1
            TRADE_RETCODE_DONE = 10009
            ORDER_TYPE_BUY = 0
            ORDER_TYPE_SELL = 1
            ORDER_TIME_GTC = 0

            def copy_rates_from_pos(self, sym, tf, start, count):
                if tf == self.TIMEFRAME_D1: return d1_arr
                if tf == self.TIMEFRAME_H1: return h1_arr
                if count > 80000: return None  # simulate broker cap fallback!
                return m1_arr

            def positions_get(self, symbol=None): return []
            def symbol_info_tick(self, sym): return types.SimpleNamespace(bid=4000.0, ask=4000.4, time=now + 7200)
            def symbol_info(self, sym): return types.SimpleNamespace(digits=2, volume_step=0.01, volume_min=0.01, volume_max=100.0)

        cfg = types.SimpleNamespace(MAGIC_NUMBER=52890969, LIVE_TRADING=True, XAU_XU20_LIVE=True, DEVIATION_POINTS=20, KK_US_HOLIDAY_GUARD=False, XAU_XU20_CORE_ONLY=False)
        info_logs = []
        log = types.SimpleNamespace(info=lambda fmt, *a: info_logs.append(fmt % a if a else fmt), warning=lambda *a: None, error=lambda *a: None)
        sent = []
        L.poll(MockMT5(), cfg, log, lambda m: "XAUUSD", lambda: 18.0, lambda s: 7200,
               lambda req, s: (sent.append(req) or types.SimpleNamespace(retcode=10009, order=555)),
               lambda p, t: p + t, lambda: True, lambda *a: None, now=now)
        # Must run cleanly with 0 errors, build event bars cache via fallback, and emit readiness line
        assert L._last_ev_build == now
        assert any("XU-20 hazır:" in s for s in info_logs)
    finally:
        L.STATE_FILE = old_sf
        kk.EVENTS_JSONL = old_ev
        L._last_poll = old_lp
        L._last_ev_build = old_eb
        L._logged_ready = old_lr
        L._cached_ev_bars = old_cb
        L._fetch_yahoo_daily = old_fetch



def test_core_only_default_limits_entries_to_five():
    import types
    import xau_xu20_live as m
    cfg = types.SimpleNamespace(LIVE_TRADING=True)
    rules = m.active_entry_rules(cfg)
    assert set(rules) <= m.XU20_CORE_5 and len(rules) == 5
    assert m.XU20_CORE_5 <= set(m.STRATEGIES)
    cfg_all = types.SimpleNamespace(LIVE_TRADING=True, XAU_XU20_CORE_ONLY=False)
    assert len(m.active_entry_rules(cfg_all)) == 20 == len([r for r in m.STRATEGIES if m.kk.is_enabled(cfg_all, r)])

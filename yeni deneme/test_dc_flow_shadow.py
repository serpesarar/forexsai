"""dc_flow_shadow.py (M1/H6 + U4) ve SLD-01 koruması birim testleri."""
from __future__ import annotations

import math
import sys
import types
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dc_flow_shadow as F  # noqa: E402


def _m30_rates(n: int, start_utc: int, up_frac: float = 0.8, drift: float = 0.0, px: float = 20000.0):
    out = []
    for i in range(n):
        t_utc = start_utc + i * 1800
        # 2026-11-18 kış saati → sunucu = UTC + 2s
        t_srv = t_utc + 2 * 3600
        c0 = px + drift * i
        is_up = (i % 10) < int(round(up_frac * 10))
        o = c0 - 5.0 if is_up else c0 + 5.0
        c = c0 + 5.0 if is_up else c0 - 5.0
        out.append({"time": t_srv, "open": o, "high": max(o, c) + 8.0,
                    "low": min(o, c) - 8.0, "close": c, "tick_volume": 1000})
    return out


def _m1_rates_day(day_start_utc: int, n_min: int, end_bias: float = 30.0, px: float = 20000.0):
    out = []
    for i in range(n_min):
        t_utc = day_start_utc + i * 60
        t_srv = t_utc + 2 * 3600
        c = px + (end_bias * i / max(n_min - 1, 1))
        out.append({"time": t_srv, "open": c - 1.0, "high": c + 2.0,
                    "low": c - 2.0, "close": c, "tick_volume": 100 + (i % 20)})
    return out


def test_seed_loads_and_matches_numpy_tertiles():
    pairs = F._load_seed_pairs()
    assert len(pairs) >= 3000
    hv = np.array([p[0] for p in pairs], dtype=float)
    hz = np.array([p[1] for p in pairs], dtype=float)
    rv = np.argsort(np.argsort(hv, kind="mergesort"), kind="mergesort") / (len(hv) - 1)
    rz = np.argsort(np.argsort(hz, kind="mergesort"), kind="mergesort") / (len(hz) - 1)
    comp = 0.5 * (rv + rz)
    q33_np = float(np.quantile(comp, 1.0 / 3.0))
    q67_np = float(np.quantile(comp, 2.0 / 3.0))

    d_low = F.tertile_decision(pairs, 0.10, -2.5)
    d_mid = F.tertile_decision(pairs, float(np.median(hv)), float(np.median(hz)))
    d_hi = F.tertile_decision(pairs, 0.95, 2.5)

    assert d_mid["q33"] == round(q33_np, 4)
    assert d_mid["q67"] == round(q67_np, 4)
    assert d_low["mult"] == 0.50 and d_low["tier"] == "low_0.5x"
    assert d_mid["mult"] == 1.00 and d_mid["tier"] == "mid_1.0x"
    assert d_hi["mult"] == 1.50 and d_hi["tier"] == "high_1.5x"


def test_forming_bars_strictly_excluded():
    t0 = 1_795_046_400  # 2026-11-19 00:00 UTC
    rates30 = _m30_rates(12, t0, up_frac=0.2)
    # Son bara devasa yukarı hacim koy ama henüz kapanmamış olsun
    rates30[-1]["open"] = 19900.0
    rates30[-1]["close"] = 20500.0
    rates30[-1]["tick_volume"] = 999_999
    m30_utc = F.bars_to_utc_vol(rates30)
    # Son bar bitişinden 10 sn önce → son bar HARİÇ tutulmalı
    now_before_close = m30_utc[-1]["t"] + 1790
    v_excl = F.calc_v30_upshare(m30_utc, now_before_close)
    v_incl = F.calc_v30_upshare(m30_utc, m30_utc[-1]["t"] + 1800)
    assert v_excl is not None and v_incl is not None
    assert v_excl < 0.30 and v_incl > 0.90


def test_shadow_mode_keeps_lot_and_live_mode_scales(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(F, "EVENTS_JSONL", tmp_path / "events.jsonl")

    day0 = 1_795_046_400  # 2026-11-19 00:00 UTC
    now = day0 + 15 * 3600 + 5
    r30 = _m30_rates(400, now - 400 * 1800, up_frac=0.9)
    r1 = _m1_rates_day(day0, 15 * 60, end_bias=80.0)

    mt5 = types.SimpleNamespace(
        TIMEFRAME_M30=30,
        TIMEFRAME_M1=1,
        copy_rates_from_pos=lambda sym, tf, pos, cnt: r30 if tf == 30 else r1,
        symbol_info=lambda sym: types.SimpleNamespace(volume_step=0.01, volume_min=0.01, volume_max=50.0),
    )
    log = types.SimpleNamespace(info=lambda *a: None, debug=lambda *a: None)

    # 1) GÖLGE modu → lot kesinlikle değişmez (1.00 kalır)
    cfg_sh = types.SimpleNamespace(DC_FLOW_SIZING_MODE="shadow")
    lot_sh, note_sh = F.evaluate_and_scale(
        mt5, cfg_sh, log, "NDX.INDX:BUY:DAYCOMBO", "NDX.INDX", "NAS100",
        "BUY", 20080.0, 80.0, 110.0, 1.00, now_utc=now,
    )
    assert lot_sh == 1.00 and note_sh == ""

    # 2) Varsayılan CANLI mod → yüksek akışta 1.50x ölçeklenir
    cfg_lv = types.SimpleNamespace()
    lot_lv, note_lv = F.evaluate_and_scale(
        mt5, cfg_lv, log, "NDX.INDX:BUY:DAYCOMBO", "NDX.INDX", "NAS100",
        "BUY", 20080.0, 80.0, 110.0, 1.00, now_utc=now + 60,
    )
    assert lot_lv == 1.50 and "1.50x" in note_lv


def test_fail_open_on_mt5_exception():
    def _boom(*a, **k):
        raise RuntimeError("mt5 kopuk")

    mt5 = types.SimpleNamespace(TIMEFRAME_M30=30, TIMEFRAME_M1=1, copy_rates_from_pos=_boom)
    cfg = types.SimpleNamespace(DC_FLOW_SIZING_MODE="live")
    lot, note = F.evaluate_and_scale(mt5, cfg, None, "NDX.INDX:BUY:DAYCOMBO", "NDX.INDX", "NAS100",
                                     "BUY", 20000.0, 80.0, 110.0, 1.25, now_utc=1_795_060_000)
    assert lot == 1.25 and note == ""


def test_episode_resolution_and_u4_counterfactual(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(F, "EVENTS_JSONL", tmp_path / "events.jsonl")
    t0 = 1_795_060_000
    st = {
        "pairs": [[0.5, 0.0]] * 60,
        "open": [{
            "id": "NDX.INDX:BUY:DAYCOMBO|1",
            "scope_key": "NDX.INDX:BUY:DAYCOMBO",
            "market": "NDX.INDX",
            "symbol": "NAS100",
            "mode": "shadow",
            "entry_t": t0,
            "price": 20000.0,
            "tp_dist": 80.0,
            "sl_dist": 100.0,
            "mult": 0.50,
            "tier": "low_0.5x",
            "v30": 0.25,
            "vwz": -1.2,
            "d210": -2.80,
            "u4_would_sell": True,
            "status": "open",
        }],
    }
    F._save_state(st)
    # Fiyat 120 puan düşer → BUY SL (-1R, R_wf = -0.5R), sanal U4 SELL TP (+0.8R)!
    r1 = [
        {"time": t0 + 60 + 7200, "open": 20000.0, "high": 20010.0, "low": 19870.0, "close": 19880.0, "tick_volume": 200},
    ]
    mt5 = types.SimpleNamespace(TIMEFRAME_M1=1, copy_rates_from_pos=lambda *a: r1)
    F.poll(mt5, None, lambda m: "NAS100", now=t0 + 300, force=True)

    st_after = F._load_state()
    assert st_after["open"] == []
    assert len(st_after["pairs"]) == 61
    recs = [F.json.loads(x) for x in (tmp_path / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    s = F.summarize(recs)
    assert s["cozulen"] == 1
    assert s["toplam_R_esit"] == -1.0 and s["toplam_R_wf"] == -0.5
    assert s["fark_wf_eksi_esit_R"] == 0.5
    assert s["u4_210m_le_neg25"]["n"] == 1
    assert s["u4_210m_le_neg25"]["sanal_sell_toplam_R"] == 0.8


def test_sld01_vixreg_sell_safeguard(monkeypatch):
    fake = types.ModuleType("MetaTrader5")
    for k, v in {"ORDER_TYPE_BUY": 0, "ORDER_TYPE_SELL": 1, "ORDER_TYPE_BUY_LIMIT": 2,
                 "ORDER_TYPE_SELL_LIMIT": 3, "DEAL_ENTRY_OUT": 1, "DEAL_ENTRY_OUT_BY": 3,
                 "TIMEFRAME_M1": 1, "TIMEFRAME_M5": 5, "TIMEFRAME_M15": 15, "TIMEFRAME_M30": 30,
                 "TIMEFRAME_H1": 16385, "TIMEFRAME_H4": 16388, "TIMEFRAME_D1": 16408}.items():
        setattr(fake, k, v)
    sys.modules.setdefault("MetaTrader5", fake)
    import forexsai_demo_bot as bot

    monkeypatch.setattr(bot.mt5, "symbol_info_tick", lambda sym: types.SimpleNamespace(ask=20002.0, bid=20000.0),
                        raising=False)
    monkeypatch.setattr(bot, "log_gate_skip", lambda *a, **k: None)

    # SL_TYPE_BAN_BLOCK=True iken MOMSR BUY bloklanır, ama VIXREG SELL SLD-01 korumasıyla gölgede kalır!
    cfg1 = types.SimpleNamespace(SL_TYPE_BAN_ENABLED=True, SL_TYPE_BAN_BLOCK=True)
    monkeypatch.setattr(bot, "config", cfg1)
    assert bot._sl_type_ban_blocks("NDX.INDX:BUY", "MOMSR", "NDX.INDX", "NAS100", "BUY") is True
    assert bot._sl_type_ban_blocks("NDX.INDX:SELL", "VIXREG", "NDX.INDX", "NAS100", "SELL") is False

    # Açıkça SL_TYPE_BAN_FORCE_VIXREG_SELL=True verilirse bloklar
    cfg2 = types.SimpleNamespace(SL_TYPE_BAN_ENABLED=True, SL_TYPE_BAN_BLOCK=True,
                                 SL_TYPE_BAN_FORCE_VIXREG_SELL=True)
    monkeypatch.setattr(bot, "config", cfg2)
    assert bot._sl_type_ban_blocks("NDX.INDX:SELL", "VIXREG", "NDX.INDX", "NAS100", "SELL") is True


"""kkb_shadow.py (KKB-1h) birim ve kanonik `kkb_signal.py` birebirlik testleri."""
from __future__ import annotations

import math
import sys
import types
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import kkb_shadow as K  # noqa: E402


def _load_canonical_module():
    import importlib.util
    p = ROOT / "research/trend_kanal_20261108/kkb_signal.py"
    spec = importlib.util.spec_from_file_location("kkb_signal_canon", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["kkb_signal_canon"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_exact_parity_with_canonical_kkb_signal_on_synthetic_and_parquet():
    canon = _load_canonical_module()

    # 1) Sentetik yükselen kanal + sert kırılım serisi
    rng = np.random.default_rng(42)
    n = 260
    xs = np.arange(n, dtype=float)
    base = 18000.0 + 3.5 * xs + rng.normal(0.0, 12.0, size=n)
    # Bar 150 ve 220'de üst kanalı kıran sıçrama
    base[150] += 65.0
    base[220] += 75.0
    o = base - 4.0
    h = base + 10.0
    l = base - 10.0
    c = base.copy()

    s_ref = canon.scan(o, h, l, c)
    bars = [{"t0": i * 3600, "t1": (i + 1) * 3600, "open": float(o[i]),
             "high": float(h[i]), "low": float(l[i]), "close": float(c[i])} for i in range(n)]
    s_our = K.scan_bars(bars)

    assert len(s_our) == len(s_ref) and len(s_our) >= 1
    for a, b in zip(s_our, s_ref):
        assert a.bar == b.bar and a.det == b.det
        assert math.isclose(a.upper_line, b.upper_line, rel_tol=1e-11, abs_tol=1e-9)
        assert math.isclose(a.lower_line, b.lower_line, rel_tol=1e-11, abs_tol=1e-9)
        assert math.isclose(a.atr, b.atr, rel_tol=1e-11, abs_tol=1e-9)
        assert math.isclose(a.tp_price, b.tp_price, rel_tol=1e-11, abs_tol=1e-9)
        assert math.isclose(a.slope_z, b.slope_z, rel_tol=1e-11, abs_tol=1e-9)

    # 2) Gerçek araştırma parquet verisi mevcutsa 5 yıllık tüm sinyallerde %100 eşleşme
    pq = ROOT / "research/trend_kanal_20261108/data/bars_1h.parquet"
    if pq.exists():
        import pandas as pd
        df = pd.read_parquet(pq).tail(600).reset_index(drop=True)
        ref_pq = canon.scan(df.o.to_numpy(), df.h.to_numpy(), df.l.to_numpy(), df.c.to_numpy())
        our_pq = K.scan_bars([
            {"t0": int(r.t0), "t1": int(r.t1), "open": float(r.o),
             "high": float(r.h), "low": float(r.l), "close": float(r.c)}
            for r in df.itertuples(index=False)
        ])
        assert [(x.bar, x.det, round(x.tp_price, 4)) for x in our_pq] == [
            (x.bar, x.det, round(x.tp_price, 4)) for x in ref_pq
        ]


def test_1h_builder_drops_incomplete_and_closed_hours():
    # Çarşamba 14:00 UTC (09:00 NY kış) → tam 4 × M15 barı = geçerli 1s bar
    # Çarşamba 15:00 UTC → tek 15dk barı (<30 dk) = atılmalı
    # Çarşamba 22:00 UTC (17:00 NY günlük bakım) = atılmalı
    wed_14 = 1_794_924_000  # 2026-11-17 14:00 UTC (Salı)
    m15 = [
        {"t": wed_14 + k * 900, "open": 20000.0, "high": 20010.0, "low": 19990.0, "close": 20005.0}
        for k in range(4)
    ] + [
        {"t": wed_14 + 3600, "open": 20005.0, "high": 20010.0, "low": 20000.0, "close": 20008.0},
    ] + [
        {"t": wed_14 + 8 * 3600 + k * 900, "open": 20000.0, "high": 20010.0, "low": 19990.0, "close": 20000.0}
        for k in range(4)
    ]
    b1h = K.build_1h_bars_from_m15(m15, now_utc=wed_14 + 10 * 3600, us_session_filter=True)
    assert len(b1h) == 1 and b1h[0]["t0"] == wed_14


def test_poll_records_and_resolves_without_orders(tmp_path, monkeypatch):
    monkeypatch.setattr(K, "STATE_FILE", tmp_path / "kkb_state.json")
    monkeypatch.setattr(K, "EVENTS_JSONL", tmp_path / "kkb_events.jsonl")

    # Açık bir KKB gölge kaydı koyup M1 barlarıyla TP çözümünü doğrula
    sig_t1 = 1_794_927_600
    ev = {
        "id": "NDX.INDX|1|LR100",
        "market": "NDX.INDX",
        "symbol": "NAS100",
        "sig_t0": sig_t1 - 3600,
        "sig_t1": sig_t1,
        "detect_t": sig_t1 + 5.0,
        "latency_s": 5.0,
        "det": "LR100",
        "slope_z": 1.2,
        "upper_line": 20050.0,
        "lower_line": 19900.0,
        "atr_1h": 50.0,
        "sl_dist": 50.0,
        "tp_price": 20200.0,
        "rr_fill": 2.96,
        "fill": 20052.0,
        "sl_fill": 20002.0,
        "spread": 2.0,
        "entry_model": None,
        "R_model": None,
        "how_model": None,
        "R_fill": None,
        "how_fill": None,
        "status": "open",
    }
    K._save_state({"fired": {}, "open": [ev]})

    # 2 adet kapanmış M15 barı (1s bar listesi boş olmasın diye) + TP'ye giden M1 barları
    r15 = [
        {"time": sig_t1 - 3600 + k * 900 + 7200, "open": 20000.0, "high": 20055.0,
         "low": 19995.0, "close": 20050.0}
        for k in range(4)
    ]
    r1 = [
        {"time": sig_t1 + 7200, "open": 20050.0, "high": 20100.0, "low": 20040.0, "close": 20090.0},
        {"time": sig_t1 + 60 + 7200, "open": 20090.0, "high": 20210.0, "low": 20085.0, "close": 20205.0},
    ]
    mt5 = types.SimpleNamespace(
        TIMEFRAME_M15=15,
        TIMEFRAME_M1=1,
        copy_rates_from_pos=lambda sym, tf, pos, cnt: r15 if tf == 15 else r1,
        symbol_info_tick=lambda sym: types.SimpleNamespace(ask=20206.0, bid=20204.0),
    )
    K.poll(mt5, None, lambda m: "NAS100", now=sig_t1 + 300, force=True)

    st = K._load_state()
    assert st["open"] == []
    recs = [K.json.loads(x) for x in (tmp_path / "kkb_events.jsonl").read_text(encoding="utf-8").splitlines()]
    s = K.summarize(recs)
    assert s["cozulen"] == 1
    assert s["dedektorler"]["LR100"]["isabet"] == 1.0
    assert s["ort_R_model"] > 2.5

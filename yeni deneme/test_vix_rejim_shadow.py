"""vix_rejim_shadow.py birim testleri (MT5 gerekmez).
Çalıştır:  cd 'yeni deneme' && python3 -m pytest test_vix_rejim_shadow.py"""
import ast
import json
import logging
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import vix_rejim_shadow as vr

LOG = logging.getLogger("t")


def days(n, start=date(2026, 3, 2)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def test_emir_gondermez():
    """Modül order_send / order_check / positions çağırmaz (salt gölge)."""
    src = Path(vr.__file__).read_text(encoding="utf-8")
    names = {n.attr for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Attribute)}
    assert not names & {"order_send", "order_check", "positions_get", "Close"}


def test_rv20_pandas_ile_ayni():
    rng = np.random.default_rng(1); s = list(100 * np.cumprod(1 + rng.normal(0, 0.01, 60)))
    ref = pd.Series(s).pct_change().rolling(20).std().iloc[-1] * np.sqrt(252)
    assert vr.rv20(s) == pytest.approx(ref, rel=1e-9)
    assert vr.rv20(s[:20]) is None


def test_boyutlar():
    assert vr.sizes(None, 0.2, True) == {"V1": 0.0, "V2": 0.0, "V2F": 0.0}
    assert vr.sizes(18.3, 0.2, True)["V1"] == 0.0
    s = vr.sizes(18.4, 0.30, True)
    assert s["V1"] == 1.0 and s["V2"] == pytest.approx(0.5) and s["V2F"] == pytest.approx(0.5)
    assert vr.sizes(25, 0.05, True)["V2"] == vr.SIZE_CAP           # tavan
    assert vr.sizes(25, 0.30, False)["V2F"] == 0.0                 # fren kapalı


def test_fren():
    assert vr.brake_open({}) is True
    h = {str(date(2020, 1, 1) + timedelta(days=k)): -1.0 for k in range(vr.BRAKE_WIN)}
    assert vr.brake_open(h) is False
    h[str(date(2030, 1, 1))] = 1000.0                               # pencere kayar, en eski düşer
    assert vr.brake_open(h) is True


def test_pnl_ve_zincir(tmp_path, monkeypatch):
    monkeypatch.setattr(vr, "EVENTS_JSONL", tmp_path / "e.jsonl")
    d = days(25); S = [100 + k for k in range(25)]
    series = [{"d": dd, "S": s, "E": s, "t": 0} for dd, s in zip(d, S)]
    st = {"last_d": None, "prev": None, "vix_hist": {}, "v2_hist": {}}
    for i in range(25):
        vr.process_day(st, series, i, 20.0, LOG)
    rec = [json.loads(x) for x in (tmp_path / "e.jsonl").read_text().splitlines()]
    pnl = [r for r in rec if r["kind"] == "pnl"]
    assert len(pnl) == 24
    # RV yokken (ilk 20 gün) V2 = 0, V1 = 1 → V1 P&L = getiri − ilk gün geçiş − finansman
    r0 = pnl[0]
    exp = (101 / 100 - 1) * 1e4 - (vr.SPREAD_MODEL / 100) / 2 * 1e4 - vr.FIN_BP
    assert r0["bp"]["V1"] == pytest.approx(exp, abs=1e-3)
    assert r0["bp"]["V2"] == 0.0
    # ikinci gün aynı boyut → geçiş maliyeti yok
    exp1 = (102 / 101 - 1) * 1e4 - vr.FIN_BP
    assert pnl[1]["bp"]["V1"] == pytest.approx(exp1, abs=1e-3)
    assert pnl[-1]["size"]["V2"] > 0                                # RV oluşunca V2 açılır


def test_arastirma_paritesi():
    """Gölgenin saf fonksiyonları s14_fren.py'nin pandas formülüyle aynı günlük P&L'i üretir."""
    rng = np.random.default_rng(3); n = 80
    E = pd.Series(15000 * np.cumprod(1 + rng.normal(0, 0.012, n))); S = E * 1.0
    vix = pd.Series(rng.uniform(14, 30, n))
    v = vix.shift(1); rv = S.pct_change().rolling(20).std() * np.sqrt(252)
    size = ((v >= 18.4) * (0.15 / rv).clip(upper=1.5)).fillna(0)
    rE = (E.shift(-1) / E - 1).fillna(0); sb = 1.3 / E * 1e4
    ref = (size * (rE - 2 / 1e4) - size.diff().abs().fillna(size) * sb / 2 / 1e4) * 1e4
    prev = 0.0
    for t in range(n - 1):
        r = vr.rv20(list(S[: t + 1]))
        sz = vr.sizes(None if t == 0 else float(vix[t - 1]), r, True)["V2"]
        got = vr.day_pnl_bp(sz, prev, float(E[t]), float(E[t + 1]))
        assert got == pytest.approx(ref[t], abs=0.05), t   # boyut 4 ondalığa yuvarlanıyor
        prev = sz

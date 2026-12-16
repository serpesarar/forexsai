"""Karar kaydı (karar_kaydi.py + bot bağlantıları) birim testleri — MT5 gerekmez (sahte modül).

Asıl iddia: kayıt DAVRANIŞI DEĞİŞTİRMEZ.
  * _daycombo_kosul eski satır içi DAYCOMBO koşul koduyla (2026-12-16 öncesi) birebir aynı kararı verir
    ve 15m barı aynı koşulda çeker;
  * DC pozisyonu açıkken gölge değerlendirme canlı durumu (_daycombo_state) değiştirmez, emir açmaz;
  * kayıt yazılamasa bile hiçbir çağrı istisna fırlatmaz.
Çalıştır: cd 'yeni deneme' && python3 -m pytest -q test_karar_kaydi.py"""
import json
import random
import sys
import types
from datetime import datetime, timedelta, timezone

fake = types.ModuleType("MetaTrader5")
for k, v in {"ORDER_TYPE_BUY": 0, "ORDER_TYPE_SELL": 1, "ORDER_TYPE_BUY_LIMIT": 2, "ORDER_TYPE_SELL_LIMIT": 3,
             "DEAL_ENTRY_OUT": 1, "DEAL_ENTRY_OUT_BY": 3, "TIMEFRAME_M1": 1, "TIMEFRAME_M5": 5,
             "TIMEFRAME_M15": 15, "TIMEFRAME_M30": 30, "TIMEFRAME_H1": 16385, "TIMEFRAME_H4": 16388,
             "TIMEFRAME_D1": 16408}.items():
    setattr(fake, k, v)
sys.modules.setdefault("MetaTrader5", fake)

import karar_kaydi as kk  # noqa: E402
import forexsai_demo_bot as bot  # noqa: E402
import probation_exec  # noqa: E402
import reentry_exec  # noqa: E402

OFF = 2 * 3600                                   # broker = UTC+2
NOW = datetime(2026, 12, 14, 15, 0, 30, tzinfo=timezone.utc)   # Pazartesi, pencere içi


def _satirlar(path):
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _kayit_tmp(monkeypatch, tmp_path):
    p = tmp_path / "karar_kaydi.jsonl"
    monkeypatch.setattr(kk, "DOSYA", p)
    kk._son_yazim.clear()
    return p


# ── modül ─────────────────────────────────────────────────────────────────────

def test_yaz_satir_ve_alanlar(monkeypatch, tmp_path):
    p = _kayit_tmp(monkeypatch, tmp_path)
    kk.yaz("DAYCOMBO", "sinyal", "NDX.INDX:BUY:DAYCOMBO", None, sinyal_id="DAYCOMBO:1", fiyat=1.234567891)
    r = _satirlar(p)[0]
    assert r["aile"] == "DAYCOMBO" and r["olay"] == "sinyal" and r["sinyal_id"] == "DAYCOMBO:1"
    assert r["fiyat"] == 1.23457 and r["oturum"] == kk.OTURUM


def test_yazilamazsa_istisna_yok(monkeypatch, tmp_path):
    monkeypatch.setattr(kk, "DOSYA", tmp_path / "yok" / "alt" / "k.jsonl")   # klasör yok
    kk.yaz("VIXREG", "atlandi", neden="x")                                     # fırlatmamalı
    kk.yaz_seyrek(300, "VIXREG", "atlandi", neden="y")


def test_kapali_bayrak_yazmaz(monkeypatch, tmp_path):
    p = _kayit_tmp(monkeypatch, tmp_path)
    monkeypatch.setattr(bot.config, "KARAR_KAYDI_ENABLED", False, raising=False)
    kk.yaz("VIXREG", "atlandi")
    assert not p.exists()


def test_seyrek_tekrari_bastirir(monkeypatch, tmp_path):
    p = _kayit_tmp(monkeypatch, tmp_path)
    for _ in range(5):
        kk.yaz_seyrek(300, "VIXREG", "atlandi", "s", "oy_yok")
    kk.yaz_seyrek(300, "VIXREG", "atlandi", "s", "pozisyon_acik")
    assert [r["neden"] for r in _satirlar(p)] == ["oy_yok", "pozisyon_acik"]


def test_baglam_ic_ice_ve_sarmala(monkeypatch, tmp_path):
    _kayit_tmp(monkeypatch, tmp_path)
    with kk.baglam("A"):
        with kk.baglam("B"):
            assert kk.aktif_id() == "B"
        assert kk.aktif_id() == "A"
    assert kk.aktif_id() is None
    f = kk.sarmala("C", lambda: kk.aktif_id())
    assert f() == "C" and kk.aktif_id() is None


def test_ile_istisnayi_aynen_gecirir():
    def patla():
        raise ValueError("x")
    try:
        kk.ile("Z", patla)
        assert False
    except ValueError:
        pass
    assert kk.aktif_id() is None


def test_aile():
    assert kk.aile("NDX.INDX:BUY:DAYCOMBO") == "DAYCOMBO"
    assert kk.aile("NDX.INDX:SELL:VIXREG") == "VIXREG"
    assert kk.aile("NDX.INDX:BUY") == "MOMSR"


# ── DAYCOMBO koşul eşdeğerliği ────────────────────────────────────────────────

def _eski_dc_kosul(r5, r15_getir, off, bar_utc):
    """2026-12-16 ÖNCESİ check_daycombo satır içi koşul kodu (birebir kopya) → (ok, r15 çekildi mi)."""
    last5 = r5[-1]
    o5, h5, l5, c5 = (float(last5[k]) for k in ("open", "high", "low", "close"))
    rng = h5 - l5
    if not (c5 > o5 and rng > 0 and (c5 - o5) / rng > 0.5):
        return False, False
    day_utc = datetime.fromtimestamp(bar_utc, tz=timezone.utc).date()
    gece_acilis = premkt = None
    for r in r5:
        t_utc = datetime.fromtimestamp(int(r["time"]) - off, tz=timezone.utc)
        if t_utc.date() != day_utc:
            continue
        if gece_acilis is None:
            if t_utc.hour == 0 and t_utc.minute < 10:
                gece_acilis = float(r["open"])
            else:
                break
        if t_utc.hour * 60 + t_utc.minute <= 13 * 60 + 20:
            premkt = float(r["close"])
    if gece_acilis is None or premkt is None or premkt <= gece_acilis:
        return False, False
    r15 = r15_getir()
    if r15 is None or len(r15) < 30:
        return False, True
    closes = [float(x["close"]) for x in r15]
    ema, k = closes[0], 2.0 / 21.0
    hist = []
    for cx in closes:
        ema = cx * k + ema * (1 - k)
        hist.append(ema)
    if not (closes[-1] > hist[-1] and hist[-1] > hist[-4]):
        return False, True
    return True, True


def _barlar(son_acilis_utc, n, adim_s, rnd, trend=0.0, son_yesil=None, eksik_gece=False):
    out, px = [], 20000.0
    for i in range(n):
        t = son_acilis_utc - (n - 1 - i) * adim_s
        o = px
        c = o + rnd.gauss(trend, 5)
        if i == n - 1 and son_yesil is not None:
            c = o + (abs(rnd.gauss(8, 3)) if son_yesil else -abs(rnd.gauss(8, 3)))
        h, lo = max(o, c) + abs(rnd.gauss(0, 3)), min(o, c) - abs(rnd.gauss(0, 3))
        tu = datetime.fromtimestamp(t, tz=timezone.utc)
        if eksik_gece and tu.hour == 0 and tu.minute < 10:
            px = c
            continue
        out.append({"time": t + OFF, "open": o, "high": h, "low": lo, "close": c})
        px = c
    return out


def test_dc_kosul_eski_kodla_birebir():
    rnd = random.Random(7)
    son = int(datetime(2026, 12, 14, 14, 55, tzinfo=timezone.utc).timestamp())
    sayac = {"ok": 0, "red": 0}
    for i in range(600):
        r5 = _barlar(son, 300, 300, rnd, trend=rnd.choice([-1.0, 0.0, 1.0]),
                     son_yesil=rnd.choice([True, False, None]), eksik_gece=(i % 17 == 0))
        r15 = _barlar(son - 600, rnd.choice([20, 80]), 900, rnd, trend=rnd.choice([-2.0, 2.0]))
        bar_utc = int(r5[-1]["time"]) - OFF
        cagri_yeni = []
        yeni = bot._daycombo_kosul(r5, OFF, bar_utc, lambda: (cagri_yeni.append(1), r15)[1])
        eski_ok, eski_cekti = _eski_dc_kosul(r5, lambda: r15, OFF, bar_utc)
        assert yeni["ok"] == eski_ok, i
        assert bool(cagri_yeni) == eski_cekti, i                 # 15m barı aynı koşulda çekilir
        sayac["ok" if eski_ok else "red"] += 1
    assert sayac["ok"] > 20 and sayac["red"] > 20               # iki dal da sınandı


# ── check_daycombo uçtan uca (sahte MT5) ─────────────────────────────────────

class _Tick:
    def __init__(self, t):
        self.time, self.ask, self.bid = t, 20100.0, 20099.0


def _gecen_veri():
    """Koşulları kesin tutan r5/r15 (yükselen gün, gövdeli yeşil son mum, yükselen 15m)."""
    son = int(datetime(2026, 12, 14, 14, 55, tzinfo=timezone.utc).timestamp())
    r5, px = [], 20000.0
    for i in range(300):
        t = son - (299 - i) * 300
        o, c = px, px + 2.0
        r5.append({"time": t + OFF, "open": o, "high": c + 0.5, "low": o - 0.5, "close": c})
        px = c
    r15 = [{"time": son - (79 - i) * 900 + OFF, "close": 20000.0 + 3 * i} for i in range(80)]
    return r5, r15


def _kur_dc(monkeypatch, tmp_path, dc_acik):
    p = _kayit_tmp(monkeypatch, tmp_path)
    r5, r15 = _gecen_veri()

    def rates(sym, tf, pos, n):
        return r5 if tf == fake.TIMEFRAME_M5 else r15
    monkeypatch.setattr(bot.mt5, "copy_rates_from_pos", rates, raising=False)
    monkeypatch.setattr(bot.mt5, "symbol_info_tick", lambda s: _Tick(NOW.timestamp() + OFF), raising=False)

    class FakeDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW
    monkeypatch.setattr(bot, "datetime", FakeDT)
    monkeypatch.setattr(bot.time, "time", lambda: NOW.timestamp())
    monkeypatch.setattr(bot, "resolve_symbol", lambda s: "NAS100")
    monkeypatch.setattr(bot, "open_count", lambda *a, **k: 1 if dc_acik else 0)
    monkeypatch.setattr(bot, "_entry_window_blocks", lambda *a, **k: False)
    bot._daycombo_state.update({"last_bar": None, "offset": None, "offset_t": 0})
    bot._kd_dc_state.update({"golge_bar": None, "bayat_bar": None})
    acilan = []
    monkeypatch.setattr(bot, "open_trade",
                        lambda *a, **k: acilan.append((a, k, kk.aktif_id())))
    return p, acilan


def test_dc_sinyal_acar_ve_kimligi_tasir(monkeypatch, tmp_path):
    p, acilan = _kur_dc(monkeypatch, tmp_path, dc_acik=False)
    bot.check_daycombo()
    assert len(acilan) == 1
    a, k, sid = acilan[0]
    assert a[:4] == ("NDX.INDX:BUY:DAYCOMBO", "NDX.INDX", "NAS100", "BUY")
    assert k == {"magic": bot.DAYCOMBO_MAGIC} and a[5] == ["daycombo"]
    ev = _satirlar(p)
    assert ev[-1]["olay"] == "sinyal" and ev[-1]["sinyal_id"] == sid and sid.startswith("DAYCOMBO:")
    bot.check_daycombo()                                   # aynı bar ikinci kez işlenmez
    assert len(acilan) == 1


def test_dc_pozisyon_acikken_durum_degismez(monkeypatch, tmp_path):
    p, acilan = _kur_dc(monkeypatch, tmp_path, dc_acik=True)
    bot.check_daycombo()
    bot.check_daycombo()
    assert acilan == []
    assert bot._daycombo_state["last_bar"] is None              # canlı durum dokunulmadı
    ev = _satirlar(p)
    assert len(ev) == 1 and ev[0]["olay"] == "sinyal_atlandi" and ev[0]["neden"] == "dc_pozisyon_acik"


def test_dc_kayit_bozuksa_karar_ayni(monkeypatch, tmp_path):
    _, acilan = _kur_dc(monkeypatch, tmp_path, dc_acik=False)
    monkeypatch.setattr(kk, "DOSYA", tmp_path / "yok" / "x.jsonl")
    bot.check_daycombo()
    assert len(acilan) == 1


# ── probasyon ────────────────────────────────────────────────────────────────

class _Log:
    def info(self, *a, **k): pass
    warning = debug = error = info


def test_probasyon_kimlik_ve_iptal(monkeypatch, tmp_path):
    p = _kayit_tmp(monkeypatch, tmp_path)
    probation_exec._pending.clear()
    goren = []
    ok = probation_exec.queue(_Log(), "NDX.INDX:BUY:DAYCOMBO", "NDX.INDX", "NAS100", "BUY", 100.0, 0,
                              kk.sarmala("DAYCOMBO:9", lambda: goren.append(kk.aktif_id())),
                              magic=1, sinyal_id="DAYCOMBO:9")
    assert ok and probation_exec._pending[0]["sinyal_id"] == "DAYCOMBO:9"
    probation_exec._pending[0]["opener"]()
    assert goren == ["DAYCOMBO:9"]
    probation_exec._pending[0]["t0"] -= 10 ** 6                 # bayat → iptal
    probation_exec.process(types.SimpleNamespace(), _Log(), None, None)
    ev = _satirlar(p)
    assert ev[-1]["olay"] == "probasyon_iptal" and ev[-1]["sinyal_id"] == "DAYCOMBO:9"
    assert probation_exec._pending == []


def test_probasyon_eski_cagri_imzasi():
    probation_exec._pending.clear()
    assert probation_exec.queue(_Log(), "s", "NDX.INDX", "NAS100", "BUY", 1.0, 0, lambda: None, magic=1)
    assert probation_exec._pending[0]["sinyal_id"] is None
    probation_exec._pending.clear()


# ── re-entry ─────────────────────────────────────────────────────────────────

def test_reentry_bot_disi_magic_yazilir(monkeypatch, tmp_path):
    p = _kayit_tmp(monkeypatch, tmp_path)
    monkeypatch.setattr(reentry_exec, "mode", lambda: "live")
    monkeypatch.setattr(reentry_exec.pr, "flag", lambda c, n: ["NDX.INDX"] if n == "REENTRY_SYMBOLS" else None)
    reentry_exec._izlenen.clear()
    reentry_exec._izlenen[77] = {"fx": "NDX.INDX", "sym": "NAS100", "magic": 999, "dir": "BUY",
                                 "t_open": None, "comment": "x"}
    m5 = types.SimpleNamespace(positions_get=lambda symbol=None: [], ORDER_TYPE_BUY=0)
    reentry_exec.tara(m5, _Log(), lambda s: "NAS100")
    ev = _satirlar(p)
    assert ev and ev[-1]["olay"] == "re_dogmadi" and ev[-1]["neden"] == "bot_disi_magic"
    assert reentry_exec._pending == []

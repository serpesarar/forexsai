"""U2 gece/açılış-öncesi re-entry gölge kuralı (2026-12-01, defter SLD-D5) — saf testler."""
import types
from datetime import datetime, timezone

import phase_rules as pr
import reentry_exec as rx


def _srv(y, m, d, hh, mm):
    """New York duvar saati → sunucu epoch'u (sunucu = NY + 7)."""
    return datetime(y, m, d, hh + 7, mm, tzinfo=timezone.utc).timestamp()


def test_defaults_shadow():
    c = types.SimpleNamespace()
    assert pr.flag(c, "REENTRY_U2_ENABLED") is True
    assert pr.flag(c, "REENTRY_U2_BLOCK") is False


def test_same_day_after_open_allows():
    # kış: NY 10:15 = UTC 15:15
    w, _ = rx.u2_gece_engeli(_srv(2026, 12, 1, 10, 0), datetime(2026, 12, 1, 15, 15, tzinfo=timezone.utc))
    assert w is False


def test_overnight_parent_blocks():
    w, why = rx.u2_gece_engeli(_srv(2026, 11, 30, 14, 0), datetime(2026, 12, 1, 15, 15, tzinfo=timezone.utc))
    assert w is True and "önceki" in why


def test_pre_open_blocks_even_same_day():
    # NY 08:00 açılmış, NY 09:10 (UTC 14:10) re-entry
    w, _ = rx.u2_gece_engeli(_srv(2026, 12, 1, 8, 0), datetime(2026, 12, 1, 14, 10, tzinfo=timezone.utc))
    assert w is True


def test_summer_time_same_rule():
    # yaz: NY 09:45 = UTC 13:45; ana aynı gün 09:35
    w, _ = rx.u2_gece_engeli(_srv(2026, 7, 15, 9, 35), datetime(2026, 7, 15, 13, 45, tzinfo=timezone.utc))
    assert w is False


def test_unknown_open_time_no_decision():
    w, _ = rx.u2_gece_engeli(None, datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc))
    assert w is None


class _Log:
    def info(self, *a, **k): pass
    def debug(self, *a, **k): pass


def test_shadow_records_but_does_not_block(monkeypatch):
    rec, skips = [], []
    p = {"fx": "NDX.INDX", "sym": "NAS100", "dir": "BUY", "ana_ticket": 1, "kazandi": False,
         "ana_acilis": _srv(2020, 1, 2, 14, 0), "ana_magic": 52890973}
    out = rx._u2_engelliyor(p, 100.0, _Log(), lambda *a, **k: skips.append(a),
                            lambda *a, **k: rec.append((a, k)))
    assert out is False                         # gölge: emre dokunmaz
    assert rec and rec[0][0][4] == "reentry_u2" and rec[0][0][5] == "would_block"
    assert skips and skips[0][5] == "reentry_u2"


def test_block_flag_blocks(monkeypatch):
    monkeypatch.setattr(rx.config, "REENTRY_U2_BLOCK", True, raising=False)
    p = {"fx": "NDX.INDX", "sym": "NAS100", "dir": "BUY", "ana_ticket": 1, "kazandi": True,
         "ana_acilis": _srv(2020, 1, 2, 14, 0), "ana_magic": 1}
    assert rx._u2_engelliyor(p, 100.0, _Log(), None, None) is True

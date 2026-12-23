"""Telegram anlık bağlantısı: web önizlemesiyle tek kimlik, yedeğe düşme, geçersiz oturum, sessiz kaynak uyarısı."""
from __future__ import annotations

import asyncio
import sys
import time
import types
from datetime import datetime, timezone

import pytest

from scripts.telegram_login import merge_env
from services.newsfeed import adapters as ad
from services.newsfeed import telegram_push as tp
from services.newsfeed.catalog import SOURCES, SourceDef
from services.newsfeed.engine import NewsEngine
from services.newsfeed.scoreboard import SILENT_AFTER_S, Scoreboard
from tests.test_newsfeed import NullStore

SRC = SourceDef("mf_tg", "MF", "telegram", "https://t.me/s/MarketFeed", "squawk", "t/t", 20)
TITLE = "FED CUTS RATES BY 25 BASIS POINTS IN UNANIMOUS DECISION"


def _engine() -> NewsEngine:
    e = NewsEngine(sources=[SRC], store=NullStore())
    e._seeded.add(SRC.id)
    return e


def test_push_and_web_preview_are_one_item() -> None:
    e = _engine()
    now = time.time()
    e.tg_push.handle("marketfeed", 77, TITLE, now - 1)
    page = (f'<div class="tgme_widget_message_wrap"><div data-post="MarketFeed/77"><div class="tgme_widget_message_text">{TITLE}'
            f'</div><time datetime="{datetime.fromtimestamp(now, timezone.utc).isoformat()}"></time></div></div>').encode()
    e._absorb(SRC, ad.parse_telegram(page), 5)
    assert len(e.buffer) == 1 and e.buffer[0]["seeded"] is False
    assert e.store.sightings[0]["poll_interval_s"] == 0
    assert e.tg_push.status()["publish_lag_p50_s"] == pytest.approx(1, abs=0.5)


def test_push_before_first_web_load_does_not_mark_history_live() -> None:
    e = NewsEngine(sources=[SRC], store=NullStore())
    e.tg_push.handle("marketfeed", 77, TITLE, time.time())
    assert not e.buffer and not e.is_seeded(SRC.id)


def test_media_only_and_unknown_channel_ignored() -> None:
    e = _engine()
    e.tg_push.handle("marketfeed", 1, "", None)
    e.tg_push.handle("baska", 2, TITLE, None)
    assert not e.buffer


def test_text_with_less_than_sign_is_kept() -> None:
    assert tp.to_item("c", 1, "CPI < 3% & falling", None).title == "CPI < 3% & falling"


def test_covers_only_while_connected() -> None:
    push = _engine().tg_push
    push.live_channels = {"marketfeed"}
    assert not push.covers(SRC)
    push.state = "bağlı"
    assert push.covers(SRC)


def _fake_telethon(monkeypatch: pytest.MonkeyPatch, authorized: bool, usernames: list[str]) -> dict:
    seen: dict = {}

    class Client:
        def __init__(self, *_a: object) -> None:
            self.polls = 0

        async def connect(self) -> None: ...
        async def disconnect(self) -> None:
            seen["disconnected"] = True

        async def is_user_authorized(self) -> bool:
            return authorized

        async def iter_dialogs(self):
            for i, name in enumerate(usernames):
                yield types.SimpleNamespace(id=-i - 1, entity=types.SimpleNamespace(username=name))

        def add_event_handler(self, fn, _event) -> None:
            seen["handler"] = fn

        def is_connected(self) -> bool:
            self.polls += 1
            return self.polls < 2

    root = types.ModuleType("telethon")
    root.TelegramClient, root.events = Client, types.SimpleNamespace(NewMessage=lambda chats: chats)
    sessions = types.ModuleType("telethon.sessions")
    sessions.StringSession = lambda s: s
    monkeypatch.setitem(sys.modules, "telethon", root)
    monkeypatch.setitem(sys.modules, "telethon.sessions", sessions)
    monkeypatch.setattr(tp, "HEALTH_CHECK_S", 0)
    for k, v in zip(tp.ENV_KEYS, ("1", "h", "gizli-oturum")):
        monkeypatch.setenv(k, v)
    return seen


def test_session_delivers_message_and_disconnects(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake_telethon(monkeypatch, True, ["MarketFeed", "ozel_sohbet"])
    e = _engine()
    assert asyncio.run(e.tg_push._session()) is True
    msg = types.SimpleNamespace(id=5, message=TITLE, date=datetime.now(timezone.utc))
    asyncio.run(seen["handler"](types.SimpleNamespace(chat_id=-1, message=msg)))
    asyncio.run(seen["handler"](types.SimpleNamespace(chat_id=-2, message=msg)))
    assert [r["headline"] for r in e.buffer] == [TITLE] and seen["disconnected"]
    assert "gizli-oturum" not in str(e.status())


@pytest.mark.parametrize("authorized,names", [(False, ["marketfeed"]), (True, ["ozel_sohbet"])])
def test_unusable_session_stops_and_web_continues(monkeypatch: pytest.MonkeyPatch, authorized: bool, names: list[str]) -> None:
    _fake_telethon(monkeypatch, authorized, names)
    push = _engine().tg_push
    asyncio.run(asyncio.wait_for(push.run(), 2))
    assert not push.covers(SRC) and push.state not in ("bağlı", "başlatılmadı")


def test_not_configured_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in tp.ENV_KEYS:
        monkeypatch.delenv(k, raising=False)
    assert not tp.is_configured()


def test_fast_interval_ignores_adaptive_ranking() -> None:
    fast = SourceDef("f", "f", "telegram", "https://t.me/s/f", "squawk", "t/t", 20, fixed_interval_s=5)
    assert Scoreboard([fast]).interval_for("f") == 5 == Scoreboard([fast]).interval_for("f", burst=True)


def test_silent_source_is_reported() -> None:
    b = Scoreboard([SRC])
    b.health[SRC.id].last_ok_ts = time.time()
    b.health[SRC.id].newest_pub_ts = time.time() - 3600
    assert b.silent_sources() == []
    b.health[SRC.id].newest_pub_ts = time.time() - SILENT_AFTER_S - 90000
    assert [s["id"] for s in b.silent_sources()] == [SRC.id]


def test_catalog_telegram_channels_are_unique() -> None:
    names = [tp.channel_of(s) for s in SOURCES if s.kind == "telegram"]
    assert len(names) == len(set(names))


def test_login_env_merge_replaces_only_its_own_keys() -> None:
    old = "SUPABASE_URL=x\nTELEGRAM_BOT_TOKEN=bot\nTELEGRAM_SESSION=eski\n"
    out = merge_env(old, {"TELEGRAM_API_ID": "1", "TELEGRAM_SESSION": "yeni"})
    assert out == "SUPABASE_URL=x\nTELEGRAM_BOT_TOKEN=bot\nTELEGRAM_API_ID=1\nTELEGRAM_SESSION=yeni\n"

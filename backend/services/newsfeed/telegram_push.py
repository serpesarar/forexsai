"""Telegram anlık (push) bağlantısı: kanal iletisi yayımlandığı anda gelir, sorgu beklemesi yoktur.

Web önizlemesinin (t.me/s) yerine değil ÜSTÜNE çalışır: iletiler aynı kaynak kimliğine ve aynı `kanal/no` ext_id'sine
yazılır, dolayısıyla hangisi önce getirirse o kazanır ve ileti iki kez girmez. Bağlantı yokken web sorgusu hızlı
aralığına kendiliğinden döner. Oturum yalnız OKUR: ileti göndermez, okundu işaretlemez, kanala kendisi katılmaz.

Gerekli env: TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_SESSION (`scripts/telegram_login.py` üretir). Oturum dizesi
hesabın tam yetkili anahtarıdır; loga ve API yanıtına yazılmaz.
"""
from __future__ import annotations

import asyncio
import logging
import os
import statistics
import time
from collections import deque
from typing import TYPE_CHECKING, Any

from services.newsfeed.adapters import MAX_TITLE, RawItem, clean_text
from services.newsfeed.catalog import SourceDef

if TYPE_CHECKING:
    from services.newsfeed.engine import NewsEngine

logger = logging.getLogger(__name__)

ENV_KEYS = ("TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TELEGRAM_SESSION")
RECONNECT_S = 15.0
RECONNECT_MAX_S = 600.0
HEALTH_CHECK_S = 5.0


def is_configured() -> bool:
    """Üç anahtar da tanımlı mı?"""
    return all(os.getenv(k, "").strip() for k in ENV_KEYS)


def channel_of(src: SourceDef) -> str:
    """`https://t.me/s/<kanal>` adresinden kanal adını (küçük harf) çıkarır."""
    return src.url.rstrip("/").rsplit("/", 1)[-1].lower()


def to_item(channel: str, message_id: int, text: str | None, published_ts: float | None) -> RawItem | None:
    """Push iletisini web önizlemesiyle aynı biçime getirir; metinsiz (yalnız medya) ileti None."""
    title = clean_text((text or "").replace("<", "&lt;"))[:MAX_TITLE]
    if not title:
        return None
    return RawItem(f"{channel}/{message_id}", title, f"https://t.me/{channel}/{message_id}", published_ts)


class TelegramPush:
    """Tek Telegram oturumuyla katalogdaki tüm Telegram kanallarını dinler."""

    def __init__(self, engine: "NewsEngine", sources: list[SourceDef]) -> None:
        self.engine = engine
        self.by_channel = {channel_of(s): s for s in sources}
        self.live_channels: set[str] = set()
        self.state = "başlatılmadı"
        self.messages = 0
        self.last_message_ts: float | None = None
        self.lags: deque[float] = deque(maxlen=500)

    def covers(self, src: SourceDef) -> bool:
        """Bu kaynak şu an push ile geliyor mu? (Web sorgusu yedeğe düşebilir.)"""
        return self.state == "bağlı" and channel_of(src) in self.live_channels

    def handle(self, channel: str, message_id: int, text: str | None, published_ts: float | None) -> None:
        """Gelen iletiyi motora verir. İlk web sorgusu bitmeden gelen ileti atlanır; o sorgu zaten getirir."""
        src = self.by_channel.get(channel.lower())
        item = to_item(channel.lower(), message_id, text, published_ts)
        if src is None or item is None or not self.engine.is_seeded(src.id):
            return
        now = time.time()
        self.messages += 1
        self.last_message_ts = now
        if published_ts:
            self.lags.append(max(0.0, now - published_ts))
        self.engine.absorb_push(src, item)

    def status(self) -> dict[str, Any]:
        """Panel ve sağlık denetimi için özet (gizli bilgi içermez)."""
        return {
            "configured": is_configured(), "state": self.state, "channels": sorted(self.live_channels),
            "missing_channels": sorted(set(self.by_channel) - self.live_channels) if self.state == "bağlı" else [],
            "messages": self.messages,
            "last_message_ago_s": round(time.time() - self.last_message_ts) if self.last_message_ts else None,
            "publish_lag_p50_s": round(statistics.median(self.lags), 1) if self.lags else None,
        }

    async def _resolve(self, client: Any) -> dict[int, str]:
        """Oturumun ÜYE olduğu katalog kanalları: Telegram anlık güncellemeyi yalnız üyelere iletir."""
        found: dict[int, str] = {}
        async for dialog in client.iter_dialogs():
            name = (getattr(dialog.entity, "username", None) or "").lower()
            if name in self.by_channel:
                found[dialog.id] = name
        return found

    async def _session(self) -> bool:
        """Bir bağlantı ömrü. False → oturum geçersiz, yeniden denemenin anlamı yok."""
        from telethon import TelegramClient, events  # gecikmeli: yalnız anahtar tanımlıysa gerekir
        from telethon.sessions import StringSession

        client = TelegramClient(StringSession(os.environ["TELEGRAM_SESSION"].strip()),
                                int(os.environ["TELEGRAM_API_ID"]), os.environ["TELEGRAM_API_HASH"].strip())
        try:
            await client.connect()
            if not await client.is_user_authorized():
                self.state = "oturum geçersiz: telegram_login.py yeniden çalıştırılmalı"
                return False
            chats = await self._resolve(client)
            if not chats:
                self.state = "hesap hiçbir haber kanalına üye değil"
                return False

            async def on_message(event: Any) -> None:
                name = chats.get(event.chat_id)
                if name:
                    self.handle(name, event.message.id, event.message.message, event.message.date.timestamp())

            client.add_event_handler(on_message, events.NewMessage(chats=list(chats)))
            self.live_channels = set(chats.values())
            self.state = "bağlı"
            logger.info("[newsfeed] Telegram anlık bağlantı: %s", ", ".join(sorted(self.live_channels)))
            while client.is_connected():
                await asyncio.sleep(HEALTH_CHECK_S)
            return True
        finally:
            self.live_channels = set()
            await client.disconnect()

    async def run(self) -> None:
        """Bağlı kalır; kopunca artan beklemeyle yeniden dener."""
        wait = RECONNECT_S
        while True:
            started = time.time()
            try:
                if not await self._session():
                    logger.error("[newsfeed] Telegram anlık bağlantı kapalı: %s", self.state)
                    return
                self.state = "koptu, yeniden bağlanıyor"
            except asyncio.CancelledError:
                self.state = "durduruldu"
                raise
            except Exception as exc:  # noqa: BLE001 — istisna metni oturum bilgisi taşıyabilir, yalnız türü yazılır
                self.state = f"hata: {type(exc).__name__}"
                logger.warning("[newsfeed] Telegram anlık bağlantı hatası: %s", type(exc).__name__)
            wait = RECONNECT_S if time.time() - started > RECONNECT_MAX_S else min(RECONNECT_MAX_S, wait * 2)
            await asyncio.sleep(wait)

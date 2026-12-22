"""channels.py — Multi-channel instant notification dispatcher (ntfy + Telegram + optional webhooks).

Uses Python stdlib `urllib.request` so the Windows MT5 box needs zero extra
third-party packages. Uses ntfy's JSON publish endpoint (`POST https://ntfy.sh`)
so Turkish UTF-8 characters (Ş, Ğ, Ü, Ö, Ç, İ) render cleanly in both title and body.
"""
from __future__ import annotations

import json
import logging
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Optional

logger = logging.getLogger("nasdaq_bildirici.channels")

DEFAULT_NTFY_SERVER = "https://ntfy.sh"
HTTP_TIMEOUT_SEC = 10.0
MAX_RETRIES = 2


def _build_ssl_context() -> ssl.SSLContext:
    """Use certifi CA bundle when installed (fixes missing GoDaddy root on Windows)."""
    try:
        import certifi  # type: ignore
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_SSL_CTX = _build_ssl_context()


@dataclass(frozen=True)
class NotificationPayload:
    title: str
    text_plain: str
    text_html: str
    priority: int = 3           # ntfy: 1(min)..5(urgent); 4=high, 3=default
    tags: tuple[str, ...] = ()
    click_url: str = ""
    event_kind: str = "info"


def _default_post_json(url: str, body: dict[str, Any], headers: dict[str, str],
                       timeout: float = HTTP_TIMEOUT_SEC) -> tuple[int, str]:
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    hdrs = {"Content-Type": "application/json; charset=utf-8", "User-Agent": "ForexSAI-NasdaqBildirici/1.0"}
    hdrs.update(headers)
    req = urllib.request.Request(url, data=raw, headers=hdrs, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
            return int(resp.status), resp.read().decode("utf-8", errors="replace")[:400]
    except urllib.error.HTTPError as err:
        detail = ""
        try:
            detail = err.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        return int(err.code), detail


class NtfyChannel:
    """Instant mobile push via ntfy (iOS / Android app + web)."""

    name = "ntfy"

    def __init__(
        self,
        topic: str,
        server_url: str = DEFAULT_NTFY_SERVER,
        token: str = "",
        post_fn: Callable[[str, dict[str, Any], dict[str, str], float], tuple[int, str]] = _default_post_json,
    ) -> None:
        self.topic = (topic or "").strip().lstrip("/")
        self.server_url = (server_url or DEFAULT_NTFY_SERVER).rstrip("/")
        self.token = (token or "").strip()
        self._post = post_fn

    @property
    def enabled(self) -> bool:
        return bool(self.topic)

    def send(self, payload: NotificationPayload) -> dict[str, Any]:
        if not self.enabled:
            return {"channel": self.name, "ok": False, "skipped": True, "reason": "topic_unconfigured"}
        body: dict[str, Any] = {
            "topic": self.topic,
            "title": payload.title[:200],
            "message": payload.text_plain[:3900],
            "priority": max(1, min(5, int(payload.priority))),
        }
        if payload.tags:
            body["tags"] = list(payload.tags)
        if payload.click_url:
            body["click"] = payload.click_url
        headers: dict[str, str] = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        last_err = ""
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                code, resp_text = self._post(self.server_url, body, headers, HTTP_TIMEOUT_SEC)
                if 200 <= code < 300:
                    return {"channel": self.name, "ok": True, "status": code}
                last_err = f"HTTP {code}: {resp_text[:180]}"
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
            if attempt < MAX_RETRIES:
                time.sleep(0.8 * attempt)
        logger.warning("ntfy send failed: %s", last_err)
        return {"channel": self.name, "ok": False, "error": last_err}


class TelegramChannel:
    """Instant mobile push via Telegram Bot API (supports single or comma-separated chat IDs)."""

    name = "telegram"

    def __init__(
        self,
        bot_token: str,
        chat_ids: str | list[str],
        post_fn: Callable[[str, dict[str, Any], dict[str, str], float], tuple[int, str]] = _default_post_json,
    ) -> None:
        self.bot_token = (bot_token or "").strip()
        if isinstance(chat_ids, str):
            self.chat_ids = [c.strip() for c in chat_ids.split(",") if c.strip()]
        else:
            self.chat_ids = [str(c).strip() for c in (chat_ids or []) if str(c).strip()]
        self._post = post_fn

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_ids)

    def send(self, payload: NotificationPayload) -> dict[str, Any]:
        if not self.enabled:
            return {"channel": self.name, "ok": False, "skipped": True, "reason": "token_or_chat_unconfigured"}
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        per_chat: list[dict[str, Any]] = []
        all_ok = True
        for cid in self.chat_ids:
            body = {
                "chat_id": cid,
                "text": payload.text_html[:4050],
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            }
            last_err = ""
            ok = False
            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    code, resp_text = self._post(url, body, {}, HTTP_TIMEOUT_SEC)
                    if 200 <= code < 300:
                        ok = True
                        break
                    last_err = f"HTTP {code}: {resp_text[:180]}"
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
                if attempt < MAX_RETRIES:
                    time.sleep(0.8 * attempt)
            if not ok:
                all_ok = False
                logger.warning("Telegram send failed (chat=%s): %s", cid, last_err)
            per_chat.append({"chat_id": cid, "ok": ok, **({"error": last_err} if not ok else {})})
        return {"channel": self.name, "ok": all_ok, "chats": per_chat}


class MultiChannelDispatcher:
    """Fans out notifications to all configured channels safely (fail-isolated)."""

    def __init__(self, channels: list[Any]) -> None:
        self.channels = list(channels)

    def active_channel_names(self) -> list[str]:
        return [c.name for c in self.channels if getattr(c, "enabled", False)]

    def send_all(self, payload: NotificationPayload) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for ch in self.channels:
            try:
                res = ch.send(payload)
            except Exception as exc:
                logger.error("Channel %s crashed: %s", getattr(ch, "name", "?"), exc)
                res = {"channel": getattr(ch, "name", "?"), "ok": False, "error": str(exc)}
            results.append(res)
        return results


def build_dispatcher_from_settings(settings: dict[str, Any]) -> MultiChannelDispatcher:
    """Construct ntfy + Telegram channels from merged config/env settings dict."""
    ntfy = NtfyChannel(
        topic=str(settings.get("NTFY_TOPIC") or ""),
        server_url=str(settings.get("NTFY_URL") or DEFAULT_NTFY_SERVER),
        token=str(settings.get("NTFY_TOKEN") or ""),
    )
    tg = TelegramChannel(
        bot_token=str(settings.get("TELEGRAM_BOT_TOKEN") or ""),
        chat_ids=settings.get("TELEGRAM_CHAT_ID") or "",
    )
    return MultiChannelDispatcher([ntfy, tg])

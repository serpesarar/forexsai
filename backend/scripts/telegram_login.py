"""Telegram anlık haber bağlantısı için TEK SEFERLİK giriş. Kendi terminalinizde çalıştırın.

    .venv/bin/python backend/scripts/telegram_login.py

1. https://my.telegram.org → "API development tools" → api_id ve api_hash alın.
2. Bu betik telefon numarası ve Telegram'ın gönderdiği kodu sorar; onayınızla haber kanallarına üye olur.
3. TELEGRAM_* satırlarını backend/.env içine yazar (git'e girmez). Aynı üç satırı Railway değişkenlerine ekleyin.

Oturum dizesi hesaba tam erişim verir: kimseyle paylaşmayın. Mümkünse ana hesabınız yerine ikinci bir hesap kullanın.
İptal: Telegram → Ayarlar → Cihazlar → oturumu sonlandır.
"""
from __future__ import annotations

import os
import sys
from getpass import getpass
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from services.newsfeed.catalog import SOURCES  # noqa: E402
from services.newsfeed.telegram_push import ENV_KEYS, channel_of  # noqa: E402

ENV_FILE = BACKEND / ".env"


def merge_env(text: str, values: dict[str, str]) -> str:
    """Eski TELEGRAM_API_ID/HASH/SESSION satırlarını yenileriyle değiştirir, diğer satırlara dokunmaz."""
    keep = [ln for ln in text.splitlines() if ln.split("=", 1)[0].strip() not in values]
    return "\n".join(keep + [f"{k}={v}" for k, v in values.items()]) + "\n"


def main() -> None:
    """Etkileşimli giriş."""
    from telethon.sessions import StringSession
    from telethon.sync import TelegramClient
    from telethon.tl.functions.channels import JoinChannelRequest

    api_id = input("api_id: ").strip()
    api_hash = getpass("api_hash (ekranda görünmez): ").strip()
    channels = [channel_of(s) for s in SOURCES if s.kind == "telegram"]
    with TelegramClient(StringSession(), int(api_id), api_hash) as client:
        print("Haber kanalları:", ", ".join(channels))
        if input("Bu kanallara üye olunsun mu? Anlık ileti için gerekli. (e/h): ").strip().lower() == "e":
            for name in channels:
                try:
                    client(JoinChannelRequest(name))
                    print("  üye:", name)
                except Exception as exc:  # noqa: BLE001 — bir kanal hatası diğerlerini durdurmasın
                    print("  olmadı:", name, type(exc).__name__)
        session = client.session.save()
    old = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""
    ENV_FILE.write_text(merge_env(old, dict(zip(ENV_KEYS, (api_id, api_hash, session)))), encoding="utf-8")
    os.chmod(ENV_FILE, 0o600)
    print(f"Tamam. {ENV_FILE} içine yazıldı; aynı üç TELEGRAM_* satırını Railway değişkenlerine ekleyin.")


if __name__ == "__main__":
    main()

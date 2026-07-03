from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(slots=True)
class Config:
    bot_token: str
    owner_ids: set[int]
    webhook_secret: str
    base_url: str
    webhook_path: str
    db_path: str
    port: int

    @property
    def webhook_url(self) -> str:
        return f"{self.base_url.rstrip('/')}{self.webhook_path}"


def load_config() -> Config:
    load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    owner_ids_raw = os.getenv("OWNER_IDS", "").strip()
    webhook_secret = os.getenv("WEBHOOK_SECRET", "").strip()
    base_url = os.getenv("BASE_URL", "").strip()
    webhook_path = os.getenv("WEBHOOK_PATH", "/webhook").strip()
    db_path = os.getenv("DB_PATH", "data/bot.sqlite3").strip()
    port = int(os.getenv("PORT", "10000").strip())

    if not bot_token:
        raise RuntimeError("BOT_TOKEN is empty")
    if not owner_ids_raw:
        raise RuntimeError("OWNER_IDS is empty")
    if not webhook_secret:
        raise RuntimeError("WEBHOOK_SECRET is empty")
    if not base_url:
        raise RuntimeError("BASE_URL is empty")

    owner_ids: set[int] = set()
    for chunk in owner_ids_raw.split(","):
        chunk = chunk.strip()
        if chunk:
            owner_ids.add(int(chunk))

    if not owner_ids:
        raise RuntimeError("OWNER_IDS parsed to empty set")

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    if not webhook_path.startswith("/"):
        webhook_path = "/" + webhook_path

    return Config(
        bot_token=bot_token,
        owner_ids=owner_ids,
        webhook_secret=webhook_secret,
        base_url=base_url,
        webhook_path=webhook_path,
        db_path=db_path,
        port=port,
    )

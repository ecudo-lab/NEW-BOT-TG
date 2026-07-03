from __future__ import annotations

from aiogram import Bot

from bot.config import Config
from bot.db import Database

bot: Bot | None = None
config: Config | None = None
db: Database | None = None

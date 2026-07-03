from __future__ import annotations

import asyncio
import html
import re
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Message

from bot import runtime

DURATION_RE = re.compile(r"^(\d+)([mhd])$", re.IGNORECASE)


def is_group_chat(chat_type: str | ChatType) -> bool:
    return str(chat_type) in {ChatType.GROUP, ChatType.SUPERGROUP}


def normalize_trigger(text: str) -> str:
    return " ".join(text.strip().lower().split())


def extract_message_html(message: Message) -> str:
    if message.html_text:
        return message.html_text.strip()
    if message.caption_html:
        return message.caption_html.strip()
    if message.text:
        return html.escape(message.text)
    if message.caption:
        return html.escape(message.caption)
    return ""


def parse_duration(token: str) -> datetime | None:
    match = DURATION_RE.fullmatch(token.strip())
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2).lower()
    if unit == "m":
        delta = timedelta(minutes=amount)
    elif unit == "h":
        delta = timedelta(hours=amount)
    else:
        delta = timedelta(days=amount)
    return datetime.now(timezone.utc) + delta


async def delete_later(bot: Bot, chat_id: int, message_id: int, delay_seconds: int) -> None:
    await asyncio.sleep(delay_seconds)
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception:
        return


async def ensure_approved_message(message: Message) -> bool:
    if not runtime.db:
        return False
    if not is_group_chat(message.chat.type):
        return True
    if runtime.db.is_chat_approved(message.chat.id):
        return True
    await message.answer("⚠️ Этот чат не активирован. Команды и функции недоступны.")
    return False


async def ensure_approved_callback(callback: CallbackQuery) -> bool:
    if not runtime.db:
        return False
    if not callback.message:
        return False
    if not is_group_chat(callback.message.chat.type):
        return True
    if runtime.db.is_chat_approved(callback.message.chat.id):
        return True
    await callback.answer("Чат не активирован.", show_alert=True)
    return False

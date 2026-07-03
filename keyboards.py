from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def owner_activation_keyboard(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Одобрить", callback_data=f"approve:{chat_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject:{chat_id}"),
            ]
        ]
    )


def gg_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👋 Приветствие", callback_data="gg:welcome"),
                InlineKeyboardButton(text="🧹 Системные", callback_data="gg:system"),
            ],
            [InlineKeyboardButton(text="📌 Триггеры", callback_data="gg:triggers")],
        ]
    )


def welcome_keyboard(enabled: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"{'🟢' if enabled else '🔴'} Переключить", callback_data="welcome:toggle")],
            [InlineKeyboardButton(text="✏️ Изменить текст", callback_data="welcome:set")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="gg:back")],
        ]
    )


def system_keyboard(rules: dict[str, dict[str, int | str]]) -> InlineKeyboardMarkup:
    def title(key: str, label: str) -> str:
        mode = str(rules[key]["mode"])
        delay = int(rules[key]["delay_seconds"])
        if mode == "off":
            suffix = "OFF"
        elif mode == "instant":
            suffix = "сразу"
        else:
            suffix = f"{delay}с"
        return f"{label}: {suffix}"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=title("join", "Join"), callback_data="sys:join")],
            [InlineKeyboardButton(text=title("left", "Left"), callback_data="sys:left")],
            [InlineKeyboardButton(text=title("pinned", "Pinned"), callback_data="sys:pinned")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="gg:back")],
        ]
    )

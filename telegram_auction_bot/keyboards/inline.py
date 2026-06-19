"""Клавиатуры. Минимум кнопок, без подписей с эмодзи-спамом."""
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def join_keyboard(bot_username: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Войти", url=f"https://t.me/{bot_username}?start=join")
    return builder.as_markup()


def bid_keyboard(auction_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Ставка", callback_data=f"bid:{auction_id}")
    return builder.as_markup()


def empty_keyboard() -> InlineKeyboardMarkup:
    """Явно пустая клавиатура — Telegram не убирает кнопки, если параметр просто не передан."""
    return InlineKeyboardMarkup(inline_keyboard=[])

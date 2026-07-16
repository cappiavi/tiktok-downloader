"""Inline keyboard builders."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⬇️ Download Video", callback_data="menu:download")
    builder.button(text="❓ Help", callback_data="menu:help")
    builder.button(text="ℹ️ About", callback_data="menu:about")
    builder.button(text="📊 Statistics", callback_data="menu:stats")
    builder.adjust(2, 2)
    return builder.as_markup()


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Back to Menu", callback_data="menu:main")
    return builder.as_markup()


def video_result_keyboard(source_url: str, music_url: str | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🔗 Original Link", url=source_url)
    if music_url:
        builder.button(text="🎵 Music", url=music_url)
    builder.adjust(1)
    return builder.as_markup()

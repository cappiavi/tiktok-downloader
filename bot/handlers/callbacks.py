"""Handles taps on the inline menu buttons from /start."""
from aiogram import Router
from aiogram.types import CallbackQuery

from bot.database.db import Database
from bot.handlers.start import ABOUT_TEXT, HELP_TEXT, WELCOME_TEXT
from bot.keyboards import back_to_menu_keyboard, main_menu_keyboard

router = Router(name="callbacks")


@router.callback_query(lambda c: c.data == "menu:main")
async def cb_main(callback: CallbackQuery) -> None:
    await callback.message.edit_text(WELCOME_TEXT, reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(lambda c: c.data == "menu:download")
async def cb_download(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "⬇️ Just paste any TikTok link directly into this chat and I'll "
        "download it for you automatically — no need to type a command.",
        reply_markup=back_to_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "menu:help")
async def cb_help(callback: CallbackQuery) -> None:
    await callback.message.edit_text(HELP_TEXT, reply_markup=back_to_menu_keyboard())
    await callback.answer()


@router.callback_query(lambda c: c.data == "menu:about")
async def cb_about(callback: CallbackQuery) -> None:
    await callback.message.edit_text(ABOUT_TEXT, reply_markup=back_to_menu_keyboard())
    await callback.answer()


@router.callback_query(lambda c: c.data == "menu:stats")
async def cb_stats(callback: CallbackQuery, db: Database) -> None:
    stats = await db.get_statistics()
    text = (
        "📊 <b>Statistics</b>\n\n"
        f"👤 Registered users: <b>{stats.get('registered_users', 0)}</b>\n"
        f"✅ Successful downloads: <b>{stats.get('total_downloads', 0)}</b>\n"
        f"❌ Failed downloads: <b>{stats.get('total_failed', 0)}</b>\n"
        f"⚡ Cache hits: <b>{stats.get('cache_hits', 0)}</b>\n"
    )
    await callback.message.edit_text(text, reply_markup=back_to_menu_keyboard())
    await callback.answer()

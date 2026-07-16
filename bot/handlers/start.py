"""/start, /help, /about, /stats commands."""
from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from bot.database.db import Database
from bot.keyboards import main_menu_keyboard

router = Router(name="start")

WELCOME_TEXT = (
    "👋 <b>Welcome to TikTok No-Watermark Downloader!</b>\n\n"
    "Send me any TikTok video link and I'll download it for you "
    "<b>without the watermark</b> — fast, free, and with no limits.\n\n"
    "<b>Supported links:</b>\n"
    "• tiktok.com/@user/video/...\n"
    "• vm.tiktok.com/...\n"
    "• vt.tiktok.com/...\n"
    "• m.tiktok.com/...\n\n"
    "Just paste a link to get started, or use the buttons below."
)

HELP_TEXT = (
    "❓ <b>How to use this bot</b>\n\n"
    "1. Copy a TikTok video link (from the app's Share menu or your browser).\n"
    "2. Paste it here in the chat.\n"
    "3. I'll analyze it, strip the watermark, and send you the video.\n\n"
    "You can send several links in one message — I'll queue and process "
    "all of them.\n\n"
    "<b>Commands:</b>\n"
    "/start — show the welcome menu\n"
    "/help — show this message\n"
    "/about — about this bot\n"
    "/stats — usage statistics"
)

ABOUT_TEXT = (
    "ℹ️ <b>About</b>\n\n"
    "TikTok No-Watermark Downloader Bot\n"
    "Built with aiogram 3 + aiohttp, fully asynchronous.\n\n"
    "Videos are fetched from several free public providers with automatic "
    "fallback, so if one is down another takes over. No accounts, no API "
    "keys, no watermarks."
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(WELCOME_TEXT, reply_markup=main_menu_keyboard())


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("about"))
async def cmd_about(message: Message) -> None:
    await message.answer(ABOUT_TEXT)


@router.message(Command("stats"))
async def cmd_stats(message: Message, db: Database) -> None:
    stats = await db.get_statistics()
    text = (
        "📊 <b>Statistics</b>\n\n"
        f"👤 Registered users: <b>{stats.get('registered_users', 0)}</b>\n"
        f"✅ Successful downloads: <b>{stats.get('total_downloads', 0)}</b>\n"
        f"❌ Failed downloads: <b>{stats.get('total_failed', 0)}</b>\n"
        f"⚡ Cache hits: <b>{stats.get('cache_hits', 0)}</b>\n"
    )
    await message.answer(text)

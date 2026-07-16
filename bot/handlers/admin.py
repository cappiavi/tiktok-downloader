"""
Admin-only commands, gated by AdminFilter (checks config.admin_ids).

/broadcast <text>  — send a message to every registered user
/adminstats        — detailed statistics
/restart           — gracefully restart the bot process
/clearcache        — wipe the video metadata cache
/logs              — tail the last lines of the log file
/ban <user_id>      — ban a user
/unban <user_id>    — unban a user
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.filters import Command, BaseFilter
from aiogram.types import Message

from bot.config import config
from bot.database.db import Database

logger = logging.getLogger(__name__)

router = Router(name="admin")


class IsAdmin(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        return message.from_user is not None and message.from_user.id in config.admin_ids


router.message.filter(IsAdmin())


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, db: Database, bot: Bot) -> None:
    text = message.text.partition(" ")[2].strip()
    if not text:
        await message.answer("Usage: /broadcast <message text>")
        return

    user_ids = await db.all_user_ids()
    sent, failed = 0, 0
    status = await message.answer(f"📣 Broadcasting to {len(user_ids)} users...")

    for uid in user_ids:
        try:
            await bot.send_message(uid, f"📢 <b>Announcement</b>\n\n{text}")
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)  # gentle pacing to respect Telegram's flood limits

    await status.edit_text(f"✅ Broadcast complete — sent: {sent}, failed: {failed}")


@router.message(Command("adminstats"))
async def cmd_admin_stats(message: Message, db: Database) -> None:
    stats = await db.get_statistics()
    text = (
        "📊 <b>Admin Statistics</b>\n\n"
        f"👤 Registered users: {stats.get('registered_users', 0)}\n"
        f"🚫 Banned users: {stats.get('banned_users', 0)}\n"
        f"✅ Successful downloads: {stats.get('total_downloads', 0)}\n"
        f"❌ Failed downloads: {stats.get('total_failed', 0)}\n"
        f"⚡ Cache hits: {stats.get('cache_hits', 0)}\n"
    )
    await message.answer(text)


@router.message(Command("clearcache"))
async def cmd_clear_cache(message: Message, db: Database) -> None:
    count = await db.clear_cache()
    await message.answer(f"🧹 Cleared {count} cached entries.")


@router.message(Command("logs"))
async def cmd_logs(message: Message) -> None:
    log_path = Path("data/logs/bot.log")
    if not log_path.exists():
        await message.answer("No log file found yet.")
        return
    lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()[-40:]
    content = "\n".join(lines) or "(log file is empty)"
    if len(content) > 3500:
        content = content[-3500:]
    await message.answer(f"<pre>{content}</pre>")


@router.message(Command("ban"))
async def cmd_ban(message: Message, db: Database) -> None:
    args = message.text.split()
    if len(args) != 2 or not args[1].isdigit():
        await message.answer("Usage: /ban <user_id>")
        return
    await db.set_banned(int(args[1]), True)
    await message.answer(f"🚫 Banned user {args[1]}.")


@router.message(Command("unban"))
async def cmd_unban(message: Message, db: Database) -> None:
    args = message.text.split()
    if len(args) != 2 or not args[1].isdigit():
        await message.answer("Usage: /unban <user_id>")
        return
    await db.set_banned(int(args[1]), False)
    await message.answer(f"✅ Unbanned user {args[1]}.")


@router.message(Command("restart"))
async def cmd_restart(message: Message) -> None:
    await message.answer("♻️ Restarting bot process...")
    logger.warning("Restart requested by admin %s", message.from_user.id)
    # Re-exec the current process. Works when run directly or under a
    # process manager (Docker, systemd, Railway, etc.) that restarts on exit.
    os.execv(sys.executable, [sys.executable] + sys.argv)

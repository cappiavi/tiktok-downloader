"""
Entry point.

Run with:
    python main.py

Or via Docker (see Dockerfile / docker-compose.yml).
"""
from __future__ import annotations

import asyncio
import logging

import aiohttp

from bot.app import create_bot, create_dispatcher
from bot.config import config
from bot.database.db import Database
from bot.utils.cleanup import periodic_temp_cleanup
from bot.utils.logger import setup_logging

logger = logging.getLogger(__name__)


async def main() -> None:
    setup_logging(config.log_level)
    logger.info("Starting TikTok No-Watermark Downloader Bot...")

    db = Database(config.database_path)
    await db.connect()
    logger.info("Database ready at %s", config.database_path)

    connector = aiohttp.TCPConnector(limit=0)  # no artificial connection cap
    async with aiohttp.ClientSession(connector=connector) as session:
        bot = create_bot()
        dp = create_dispatcher(db, session)

        cleanup_task = None
        try:
            me = await bot.get_me()
            logger.info("Logged in as @%s (id=%s)", me.username, me.id)
            await bot.delete_webhook(drop_pending_updates=True)
            cleanup_task = asyncio.create_task(periodic_temp_cleanup(config.temp_dir))
            await dp.start_polling(bot)
        finally:
            if cleanup_task:
                cleanup_task.cancel()
            await db.close()
            await bot.session.close()
            logger.info("Bot shut down cleanly.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped by user.")

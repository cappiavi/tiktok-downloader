"""Bot application factory — wires together dispatcher, middlewares, and routers."""
from __future__ import annotations

import logging

import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config import config
from bot.database.db import Database
from bot.handlers import admin, callbacks, download, start
from bot.middlewares.ban_check import BanCheckMiddleware
from bot.middlewares.user_tracking import UserTrackingMiddleware

logger = logging.getLogger(__name__)


def create_dispatcher(db: Database, session: aiohttp.ClientSession) -> Dispatcher:
    dp = Dispatcher()

    # Shared resources injected into every handler via aiogram's data context
    dp["db"] = db
    dp["session"] = session

    # Middlewares (order matters: track user first, then check ban status)
    dp.message.middleware(UserTrackingMiddleware())
    dp.callback_query.middleware(UserTrackingMiddleware())
    dp.message.middleware(BanCheckMiddleware())
    dp.callback_query.middleware(BanCheckMiddleware())

    # Routers — admin first so its filtered commands take priority,
    # then start/help commands, then callbacks, then the catch-all
    # link-detection handler last.
    dp.include_router(admin.router)
    dp.include_router(start.router)
    dp.include_router(callbacks.router)
    dp.include_router(download.router)

    return dp


def create_bot() -> Bot:
    return Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

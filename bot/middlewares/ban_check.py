"""Silently drops updates from banned users before they reach handlers."""
import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User

logger = logging.getLogger(__name__)


class BanCheckMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user: User | None = data.get("event_from_user")
        db = data.get("db")
        if user and db and await db.is_banned(user.id):
            logger.info("Ignored update from banned user %s", user.id)
            return None

        return await handler(event, data)

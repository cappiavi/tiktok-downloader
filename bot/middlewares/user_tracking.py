"""Logs every incoming update and registers/updates the user in the DB."""
import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User

logger = logging.getLogger(__name__)


class UserTrackingMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user: User | None = data.get("event_from_user")
        db = data.get("db")
        if user and db:
            is_new = await db.upsert_user(user.id, user.username, user.first_name)
            if is_new:
                logger.info("New user registered: %s (%s)", user.id, user.username)

        return await handler(event, data)

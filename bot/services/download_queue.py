"""
Lightweight async download queue.

Not a rate limiter — there are no artificial delays or caps on concurrent
users. This exists purely so that a single user pasting a *batch* of links
in one message gets them processed as background tasks without blocking
the bot's event loop, and so overlapping downloads for the same video_id
don't race each other into duplicate work.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Optional

from bot.config import config

logger = logging.getLogger(__name__)


class DownloadQueue:
    def __init__(self):
        self._inflight: dict[str, asyncio.Future] = {}
        # Unset (None) by default = no cap, matching "unlimited downloads".
        # Only created if an operator explicitly opts into throttling via
        # MAX_CONCURRENT_DOWNLOADS in the environment.
        self._semaphore: Optional[asyncio.Semaphore] = (
            asyncio.Semaphore(config.max_concurrent_downloads)
            if config.max_concurrent_downloads > 0
            else None
        )

    async def run_deduped(self, key: str, coro_factory: Callable[[], Awaitable]):
        """
        If a task with this key is already running, await its result instead
        of starting duplicate work (e.g. two users posting the same link at
        the same moment). Otherwise, start it now.
        """
        existing = self._inflight.get(key)
        if existing is not None:
            logger.debug("Deduping in-flight download for key=%s", key)
            return await existing

        task = asyncio.ensure_future(self._run(coro_factory))
        self._inflight[key] = task
        try:
            return await task
        finally:
            self._inflight.pop(key, None)

    async def _run(self, coro_factory: Callable[[], Awaitable]):
        if self._semaphore is None:
            return await coro_factory()
        async with self._semaphore:
            return await coro_factory()

    def spawn(self, coro: Awaitable) -> asyncio.Task:
        """Fire-and-forget a background task (used for batch queues)."""
        async def _wrapped():
            if self._semaphore is None:
                return await coro
            async with self._semaphore:
                return await coro
        return asyncio.create_task(_wrapped())


download_queue = DownloadQueue()

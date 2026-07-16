"""
Safety-net cleanup for the temp directory.

Individual downloads clean up after themselves (see download_service /
download handler), but this catches anything orphaned by a crash or a
forced restart so temp storage never grows unbounded.
"""
from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

logger = logging.getLogger(__name__)


async def periodic_temp_cleanup(temp_dir: Path, max_age_seconds: int = 3600, interval_seconds: int = 900) -> None:
    while True:
        try:
            now = time.time()
            removed = 0
            for f in Path(temp_dir).glob("*"):
                if f.is_file() and (now - f.stat().st_mtime) > max_age_seconds:
                    f.unlink(missing_ok=True)
                    removed += 1
            if removed:
                logger.info("Cleaned up %d stale temp file(s)", removed)
        except Exception:
            logger.exception("Error during periodic temp cleanup")

        await asyncio.sleep(interval_seconds)

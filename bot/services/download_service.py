"""
Download service — orchestrates the full flow:

1. Resolve short URLs
2. Check cache
3. Try providers in priority order (via downloaders.manager)
4. Stream the video file to a temp directory
5. Return everything the handler needs to upload it and clean up after
"""
from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import aiofiles
import aiohttp

from bot.config import config
from bot.database.db import Database
from bot.downloaders.manager import AllProvidersFailedError, fetch_video
from bot.utils.url_utils import extract_video_id, resolve_short_url

logger = logging.getLogger(__name__)


class DownloadError(Exception):
    pass


@dataclass
class DownloadedVideo:
    file_path: Optional[Path]  # None if served from Telegram file_id cache
    file_id: Optional[str]     # Telegram file_id, if previously uploaded
    title: Optional[str]
    author: Optional[str]
    duration: Optional[int]
    thumbnail: Optional[str]
    provider: str
    video_id: Optional[str]
    from_cache: bool
    is_hd: bool = False


async def _stream_download(video_url: str, session: aiohttp.ClientSession, dest: Path) -> int:
    """Stream a remote video to disk without blocking the event loop. Returns bytes written."""
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.tiktok.com/"}
    total = 0
    async with session.get(
        video_url, headers=headers, timeout=aiohttp.ClientTimeout(total=120)
    ) as resp:
        if resp.status != 200:
            raise DownloadError(f"Video file request returned HTTP {resp.status}")
        async with aiofiles.open(dest, "wb") as f:
            async for chunk in resp.content.iter_chunked(1024 * 256):
                await f.write(chunk)
                total += len(chunk)
    return total


async def get_video(
    original_url: str,
    session: aiohttp.ClientSession,
    db: Database,
) -> DownloadedVideo:
    """
    Full pipeline for turning a TikTok URL into a downloaded, ready-to-send
    video. Raises DownloadError on unrecoverable failure.
    """
    resolved_url = await resolve_short_url(original_url, session)
    video_id = extract_video_id(resolved_url)

    # 1. Cache check (keyed by video_id when we can extract one)
    if video_id:
        cached = await db.get_cache(video_id, config.cache_ttl_seconds)
        if cached:
            logger.info("Cache hit for video_id=%s", video_id)
            if cached.get("file_id"):
                return DownloadedVideo(
                    file_path=None,
                    file_id=cached["file_id"],
                    title=cached.get("title"),
                    author=cached.get("author"),
                    duration=cached.get("duration"),
                    thumbnail=cached.get("thumbnail"),
                    provider=cached.get("provider") or "cache",
                    video_id=video_id,
                    from_cache=True,
                    is_hd=bool(cached.get("is_hd")),
                )
            # We have metadata but no Telegram file_id yet — re-download the
            # file bytes from the still-valid remote URL.
            dest = config.temp_dir / f"{uuid.uuid4().hex}.mp4"
            try:
                await _stream_download(cached["video_url"], session, dest)
            except Exception as exc:
                logger.warning("Cached video URL expired, refetching: %s", exc)
            else:
                return DownloadedVideo(
                    file_path=dest,
                    file_id=None,
                    title=cached.get("title"),
                    author=cached.get("author"),
                    duration=cached.get("duration"),
                    thumbnail=cached.get("thumbnail"),
                    provider=cached.get("provider") or "cache",
                    video_id=video_id,
                    from_cache=True,
                    is_hd=bool(cached.get("is_hd")),
                )

    # 2. Fetch fresh metadata + direct video URL via the provider chain
    try:
        result = await fetch_video(resolved_url, session, config.provider_timeout)
    except AllProvidersFailedError as exc:
        raise DownloadError(str(exc)) from exc

    final_video_id = result.video_id or video_id or uuid.uuid4().hex[:16]

    # 3. Download the actual bytes
    dest = config.temp_dir / f"{uuid.uuid4().hex}.mp4"
    try:
        size = await _stream_download(result.video_url, session, dest)
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise DownloadError(f"Failed to download video file: {exc}") from exc

    if size == 0:
        dest.unlink(missing_ok=True)
        raise DownloadError("Downloaded file was empty")

    # 4. Cache the metadata for next time (file_id gets added after upload)
    await db.set_cache(
        video_id=final_video_id,
        source_url=original_url,
        video_url=result.video_url,
        title=result.title,
        author=result.author,
        duration=result.duration,
        music_url=result.music_url,
        thumbnail=result.thumbnail,
        provider=result.provider,
        is_hd=result.is_hd,
    )

    return DownloadedVideo(
        file_path=dest,
        file_id=None,
        title=result.title,
        author=result.author,
        duration=result.duration,
        thumbnail=result.thumbnail,
        provider=result.provider,
        video_id=final_video_id,
        from_cache=False,
        is_hd=result.is_hd,
    )


def cleanup_file(path: Optional[Path]) -> None:
    if path is None:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except Exception:
        logger.exception("Failed to clean up temp file %s", path)

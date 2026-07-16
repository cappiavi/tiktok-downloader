"""
Core handler: detects TikTok links in any message, downloads them without
watermark, and sends the result back. Supports multiple links in a single
message (simple batch queue) — each is spawned as its own background task
so they download concurrently instead of one at a time.
"""
from __future__ import annotations

import logging
import re

import aiohttp
from aiogram import Router
from aiogram.types import FSInputFile, Message
from aiogram.exceptions import TelegramEntityTooLarge

from bot.config import config
from bot.database.db import Database
from bot.keyboards import video_result_keyboard
from bot.services.download_queue import download_queue
from bot.services.download_service import DownloadError, cleanup_file, get_video
from bot.utils.formatting import human_duration, truncate
from bot.utils.url_utils import TIKTOK_URL_PATTERN

logger = logging.getLogger(__name__)

router = Router(name="download")


def _find_all_urls(text: str) -> list[str]:
    return [m.rstrip(").,!?\"'") for m in TIKTOK_URL_PATTERN.findall(text or "")]


@router.message(lambda m: m.text and TIKTOK_URL_PATTERN.search(m.text))
async def handle_tiktok_link(message: Message, db: Database, session: aiohttp.ClientSession) -> None:
    urls = _find_all_urls(message.text)
    if not urls:
        return

    if len(urls) == 1:
        await _process_single(message, urls[0], db, session)
        return

    # Batch: acknowledge once, then process each link as its own background task
    await message.answer(f"📥 Found {len(urls)} links — queuing them all now...")
    for url in urls:
        download_queue.spawn(_process_single(message, url, db, session, silent_ack=True))


async def _process_single(
    message: Message,
    url: str,
    db: Database,
    session: aiohttp.ClientSession,
    silent_ack: bool = False,
) -> None:
    status_msg = None
    if not silent_ack:
        status_msg = await message.answer("🔎 Analyzing video...")

    try:
        video = await download_queue.run_deduped(
            key=url, coro_factory=lambda: get_video(url, session, db)
        )
    except DownloadError as exc:
        logger.warning("Download failed for %s: %s", url, exc)
        await db.log_download(message.from_user.id, url, None, None, "failed", str(exc))
        text = (
            "❌ Sorry, I couldn't download that video. All providers failed "
            "or the link may be private, region-locked, or invalid.\n\n"
            "Try again in a moment, or double-check the link."
        )
        if status_msg:
            await status_msg.edit_text(text)
        else:
            await message.answer(text)
        return
    except Exception:
        logger.exception("Unexpected error processing %s", url)
        await db.log_download(message.from_user.id, url, None, None, "failed", "unexpected error")
        text = "❌ Something went wrong while processing that link. Please try again."
        if status_msg:
            await status_msg.edit_text(text)
        else:
            await message.answer(text)
        return

    caption = _build_caption(video)

    try:
        if status_msg:
            await status_msg.edit_text("⬆️ Uploading video...")

        if video.file_id:
            sent = await message.answer_video(
                video.file_id,
                caption=caption,
                reply_markup=video_result_keyboard(url, None),
            )
        else:
            file_size = video.file_path.stat().st_size if video.file_path else 0
            if file_size > config.max_upload_bytes:
                # Too big to upload as a video — send as a document instead
                sent = await message.answer_document(
                    FSInputFile(video.file_path),
                    caption=caption + "\n\n⚠️ File was large, sent as a document.",
                    reply_markup=video_result_keyboard(url, None),
                )
            else:
                sent = await message.answer_video(
                    FSInputFile(video.file_path),
                    caption=caption,
                    reply_markup=video_result_keyboard(url, None),
                )
                if video.video_id and sent.video:
                    await db.update_cache_file_id(video.video_id, sent.video.file_id)

        if status_msg:
            await status_msg.delete()

        await db.log_download(message.from_user.id, url, video.video_id, video.provider, "success")

    except TelegramEntityTooLarge:
        text = "❌ This video is too large for Telegram to accept from a bot."
        if status_msg:
            await status_msg.edit_text(text)
        else:
            await message.answer(text)
        await db.log_download(message.from_user.id, url, video.video_id, video.provider, "failed", "file too large")
    except Exception:
        logger.exception("Failed to send video for %s", url)
        text = "❌ Downloaded the video but failed to send it. Please try again."
        if status_msg:
            await status_msg.edit_text(text)
        else:
            await message.answer(text)
        await db.log_download(message.from_user.id, url, video.video_id, video.provider, "failed", "send failed")
    finally:
        cleanup_file(video.file_path)


def _build_caption(video) -> str:
    parts = []
    if video.title:
        parts.append(f"📝 {truncate(video.title, 150)}")
    if video.author:
        parts.append(f"👤 {video.author}")
    if video.duration:
        parts.append(f"⏱ {human_duration(video.duration)}")
    quality = "🎬 HD" if getattr(video, "is_hd", False) else "🎬 Standard"
    parts.append(quality)
    return "\n".join(parts) if parts else "✅ Downloaded without watermark"

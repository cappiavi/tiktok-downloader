"""
yt-dlp fallback provider.

Used as the last resort when all lightweight HTTP-API providers fail.
yt-dlp is run in a thread pool executor since it is a blocking library,
so it never stalls the asyncio event loop.
"""
from __future__ import annotations

import asyncio

import aiohttp
import yt_dlp

from .base import BaseProvider, ProviderError, VideoResult


def _extract_sync(url: str) -> dict:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "format": "best",
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(url, download=False)


class YtDlpProvider(BaseProvider):
    name = "yt-dlp"

    async def fetch(self, url: str, session: aiohttp.ClientSession, timeout: int) -> VideoResult:
        loop = asyncio.get_running_loop()
        try:
            info = await asyncio.wait_for(
                loop.run_in_executor(None, _extract_sync, url), timeout=timeout
            )
        except asyncio.TimeoutError as exc:
            raise ProviderError("yt-dlp timed out") from exc
        except Exception as exc:  # yt_dlp raises its own broad exceptions
            raise ProviderError(f"yt-dlp failed: {exc}") from exc

        play_url = info.get("url")
        best_height = info.get("height") or 0
        best_filesize = info.get("filesize") or info.get("filesize_approx")
        if info.get("formats"):
            # Pick the highest-resolution progressive format available —
            # this is what gives us "high resolution" downloads instead of
            # whatever yt-dlp's default "best" happened to pick first.
            formats = [f for f in info["formats"] if f.get("url")]
            if formats:
                top = sorted(
                    formats, key=lambda f: f.get("height") or 0, reverse=True
                )[0]
                # Only override play_url if this format beats what we already have
                if not play_url or (top.get("height") or 0) >= best_height:
                    play_url = top["url"]
                    best_height = top.get("height") or best_height
                    best_filesize = top.get("filesize") or top.get("filesize_approx") or best_filesize

        if not play_url:
            raise ProviderError("yt-dlp could not resolve a playable URL")

        return VideoResult(
            video_id=str(info.get("id")) if info.get("id") else None,
            video_url=play_url,
            title=info.get("title"),
            author=info.get("uploader") or info.get("creator"),
            duration=info.get("duration"),
            music_url=None,
            thumbnail=info.get("thumbnail"),
            provider=self.name,
            is_hd=best_height >= 720,
            file_size=best_filesize,
        )

"""
tiklydown.eu.org provider — free public API mirror.

GET https://api.tiklydown.eu.org/api/download?url=<tiktok_url>
"""
from __future__ import annotations

import aiohttp

from .base import BaseProvider, ProviderError, VideoResult

API_URL = "https://api.tiklydown.eu.org/api/download"


class TiklydownProvider(BaseProvider):
    name = "tiklydown"

    async def fetch(self, url: str, session: aiohttp.ClientSession, timeout: int) -> VideoResult:
        try:
            async with session.get(
                API_URL,
                params={"url": url},
                timeout=aiohttp.ClientTimeout(total=timeout),
                headers={"User-Agent": "Mozilla/5.0"},
            ) as resp:
                if resp.status != 200:
                    raise ProviderError(f"tiklydown HTTP {resp.status}")
                payload = await resp.json(content_type=None)
        except aiohttp.ClientError as exc:
            raise ProviderError(f"tiklydown request failed: {exc}") from exc

        video = payload.get("video") or {}
        play_url = None
        if isinstance(video, dict):
            play_url = video.get("noWatermark") or video.get("watermark") or video.get("play")
        if not play_url:
            raise ProviderError("tiklydown response missing video URL")

        music = payload.get("music") or {}
        author = payload.get("author") or {}

        return VideoResult(
            video_id=str(payload.get("id")) if payload.get("id") else None,
            video_url=play_url,
            title=payload.get("title"),
            author=author.get("nickname") if isinstance(author, dict) else None,
            duration=payload.get("duration"),
            music_url=music.get("playUrl") if isinstance(music, dict) else None,
            thumbnail=payload.get("cover") or payload.get("thumbnail"),
            provider=self.name,
        )

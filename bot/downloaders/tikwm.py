"""
tikwm.com provider — free public API, no key required.

API docs (community-known, subject to change):
GET https://www.tikwm.com/api/?url=<tiktok_url>
"""
from __future__ import annotations

import aiohttp

from .base import BaseProvider, ProviderError, VideoResult

API_URL = "https://www.tikwm.com/api/"


class TikwmProvider(BaseProvider):
    name = "tikwm"

    async def fetch(self, url: str, session: aiohttp.ClientSession, timeout: int) -> VideoResult:
        try:
            async with session.get(
                API_URL,
                params={"url": url, "hd": "1"},
                timeout=aiohttp.ClientTimeout(total=timeout),
                headers={"User-Agent": "Mozilla/5.0"},
            ) as resp:
                if resp.status != 200:
                    raise ProviderError(f"tikwm HTTP {resp.status}")
                payload = await resp.json(content_type=None)
        except aiohttp.ClientError as exc:
            raise ProviderError(f"tikwm request failed: {exc}") from exc

        if payload.get("code") != 0 or "data" not in payload:
            raise ProviderError(f"tikwm returned error: {payload.get('msg', 'unknown error')}")

        data = payload["data"]
        # Prefer the HD render when tikwm provides one; fall back to the
        # standard-quality stream only if no HD variant was returned.
        hd_url = data.get("hdplay")
        sd_url = data.get("play")
        play_url = hd_url or sd_url
        is_hd = bool(hd_url)
        if not play_url:
            raise ProviderError("tikwm response missing play URL")

        if play_url.startswith("/"):
            play_url = "https://www.tikwm.com" + play_url

        music_url = data.get("music")
        if music_url and music_url.startswith("/"):
            music_url = "https://www.tikwm.com" + music_url

        thumbnail = data.get("cover") or data.get("origin_cover")
        if thumbnail and thumbnail.startswith("/"):
            thumbnail = "https://www.tikwm.com" + thumbnail

        file_size = data.get("hd_size") if is_hd else data.get("size")

        return VideoResult(
            video_id=str(data.get("id")) if data.get("id") else None,
            video_url=play_url,
            title=data.get("title"),
            author=(data.get("author") or {}).get("nickname") or (data.get("author") or {}).get("unique_id"),
            duration=data.get("duration"),
            music_url=music_url,
            thumbnail=thumbnail,
            provider=self.name,
            is_hd=is_hd,
            file_size=file_size,
        )

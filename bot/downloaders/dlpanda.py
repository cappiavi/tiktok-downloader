"""
dlpanda.com provider — free public web tool, scraped similarly to ssstik.

Kept as a lower-priority fallback since it depends on response markup
that the site owner could change at any time.
"""
from __future__ import annotations

import re

import aiohttp

from .base import BaseProvider, ProviderError, VideoResult

API_URL = "https://dlpanda.com/wp-json/aio-dl/video-data/"

LINK_PATTERN = re.compile(r'"url":"(https:[^"]+\.mp4[^"]*)"')
TITLE_PATTERN = re.compile(r'"title":"([^"]*)"')


class DlpandaProvider(BaseProvider):
    name = "dlpanda"

    async def fetch(self, url: str, session: aiohttp.ClientSession, timeout: int) -> VideoResult:
        headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        try:
            async with session.post(
                API_URL,
                data={"url": url},
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if resp.status != 200:
                    raise ProviderError(f"dlpanda HTTP {resp.status}")
                text = await resp.text()
        except aiohttp.ClientError as exc:
            raise ProviderError(f"dlpanda request failed: {exc}") from exc

        link_match = LINK_PATTERN.search(text)
        if not link_match:
            raise ProviderError("dlpanda did not return a downloadable link")

        title_match = TITLE_PATTERN.search(text)

        return VideoResult(
            video_id=None,
            video_url=link_match.group(1).replace("\\/", "/"),
            title=title_match.group(1) if title_match else None,
            author=None,
            duration=None,
            music_url=None,
            thumbnail=None,
            provider=self.name,
        )

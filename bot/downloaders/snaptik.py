"""
snaptik.app provider — free public web tool, scraped the same way as
ssstik. Added as another independent fallback source so a single site
going down, rate-limiting an IP, or changing its markup doesn't take the
whole bot offline — the manager just moves on to the next provider.

Depends on snaptik's response markup, which can change without notice;
that's expected and handled by raising ProviderError so the chain falls
through to the next source.
"""
from __future__ import annotations

import re

import aiohttp

from .base import BaseProvider, ProviderError, VideoResult

PAGE_URL = "https://snaptik.app/en"
ABC_URL = "https://snaptik.app/abc"

TOKEN_PATTERN = re.compile(r'name="token"\s+value="([^"]+)"')
LINK_PATTERN = re.compile(r'href="([^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*Download')
TITLE_PATTERN = re.compile(r'<span[^>]+class="[^"]*video-title[^"]*"[^>]*>([^<]+)</span>')


class SnaptikProvider(BaseProvider):
    name = "snaptik"

    async def fetch(self, url: str, session: aiohttp.ClientSession, timeout: int) -> VideoResult:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }
        try:
            async with session.get(
                PAGE_URL, timeout=aiohttp.ClientTimeout(total=timeout), headers=headers
            ) as resp:
                html = await resp.text()
            token_match = TOKEN_PATTERN.search(html)
            if not token_match:
                raise ProviderError("snaptik could not locate token")
            token = token_match.group(1)

            async with session.post(
                ABC_URL,
                data={"url": url, "lang": "en", "token": token},
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if resp.status != 200:
                    raise ProviderError(f"snaptik HTTP {resp.status}")
                fragment = await resp.text()
        except aiohttp.ClientError as exc:
            raise ProviderError(f"snaptik request failed: {exc}") from exc

        match = LINK_PATTERN.search(fragment)
        if not match:
            raise ProviderError("snaptik did not return a download link")

        title_match = TITLE_PATTERN.search(fragment)

        return VideoResult(
            video_id=None,
            video_url=match.group(1),
            title=title_match.group(1).strip() if title_match else None,
            author=None,
            duration=None,
            music_url=None,
            thumbnail=None,
            provider=self.name,
        )

"""
musicaldown.com provider — free public web tool, scraped similarly to
dlpanda/ssstik. Kept as a mid-priority fallback: it commonly exposes a
distinct "HD" link separate from the standard-quality one, so it's a good
secondary source for higher-resolution renders when tikwm doesn't have one.

Like the other scraped providers, this depends on response markup that the
site owner can change at any time — if it breaks, it raises ProviderError
and the manager moves on to the next provider in the chain.
"""
from __future__ import annotations

import re

import aiohttp

from .base import BaseProvider, ProviderError, VideoResult

PAGE_URL = "https://musicaldown.com/en"
API_URL = "https://musicaldown.com/download"

# musicaldown typically renders a handful of anchors: one watermark-free
# "server 1" link and, when available, a higher-bitrate "HD" link.
HD_LINK_PATTERN = re.compile(
    r'href="([^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*(?:Download\s+)?HD', re.IGNORECASE
)
SD_LINK_PATTERN = re.compile(
    r'href="([^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*Download(?:\s+Video)?(?:\s+\[No\s*Watermark\])?<',
    re.IGNORECASE,
)
TITLE_PATTERN = re.compile(r'<h3[^>]*>([^<]{3,200})</h3>')


class MusicalDownProvider(BaseProvider):
    name = "musicaldown"

    async def fetch(self, url: str, session: aiohttp.ClientSession, timeout: int) -> VideoResult:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Referer": PAGE_URL,
        }
        try:
            # Some mirrors require a token scraped from the homepage first;
            # others accept a direct POST. Try the homepage token silently —
            # if it's not present we just proceed without it.
            token = None
            async with session.get(
                PAGE_URL, timeout=aiohttp.ClientTimeout(total=timeout), headers=headers
            ) as resp:
                home_html = await resp.text()
            token_match = re.search(r'name="token"\s+value="([^"]+)"', home_html)
            if token_match:
                token = token_match.group(1)

            data = {"link": url, "locale": "en"}
            if token:
                data["token"] = token

            async with session.post(
                API_URL,
                data=data,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if resp.status != 200:
                    raise ProviderError(f"musicaldown HTTP {resp.status}")
                fragment = await resp.text()
        except aiohttp.ClientError as exc:
            raise ProviderError(f"musicaldown request failed: {exc}") from exc

        hd_match = HD_LINK_PATTERN.search(fragment)
        sd_match = SD_LINK_PATTERN.search(fragment)
        play_url = hd_match.group(1) if hd_match else (sd_match.group(1) if sd_match else None)
        if not play_url:
            raise ProviderError("musicaldown did not return a download link")

        title_match = TITLE_PATTERN.search(fragment)

        return VideoResult(
            video_id=None,
            video_url=play_url,
            title=title_match.group(1).strip() if title_match else None,
            author=None,
            duration=None,
            music_url=None,
            thumbnail=None,
            provider=self.name,
            is_hd=bool(hd_match),
        )

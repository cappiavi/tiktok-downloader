"""
ssstik.io provider — scrapes the public web form's response.

ssstik does not expose a stable JSON API, so this provider posts to the
same endpoint the website's own frontend uses and parses the returned
HTML fragment for the no-watermark download link. Because this depends
on ssstik's markup, it's kept as a lower-priority fallback — if their
HTML changes, this provider will raise ProviderError and the manager
will move on to the next one.
"""
from __future__ import annotations

import re

import aiohttp

from .base import BaseProvider, ProviderError, VideoResult

PAGE_URL = "https://ssstik.io/en"
ABC_URL = "https://ssstik.io/abc?url=dl"

LINK_PATTERN = re.compile(r'href="([^"]+)"[^>]*id="hd_download"')
FALLBACK_LINK_PATTERN = re.compile(
    r'<a[^>]+href="(https://[^"]+)"[^>]*class="[^"]*without_watermark[^"]*"'
)


class SsstikProvider(BaseProvider):
    name = "ssstik"

    async def fetch(self, url: str, session: aiohttp.ClientSession, timeout: int) -> VideoResult:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }
        try:
            # ssstik requires a tt (CSRF-ish token) scraped from the homepage first
            async with session.get(
                PAGE_URL, timeout=aiohttp.ClientTimeout(total=timeout), headers=headers
            ) as resp:
                html = await resp.text()
            token_match = re.search(r'name="tt"\s+value="([^"]+)"', html)
            if not token_match:
                raise ProviderError("ssstik could not locate CSRF token")
            token = token_match.group(1)

            async with session.post(
                ABC_URL,
                data={"id": url, "locale": "en", "tt": token},
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if resp.status != 200:
                    raise ProviderError(f"ssstik HTTP {resp.status}")
                fragment = await resp.text()
        except aiohttp.ClientError as exc:
            raise ProviderError(f"ssstik request failed: {exc}") from exc

        match = LINK_PATTERN.search(fragment) or FALLBACK_LINK_PATTERN.search(fragment)
        if not match:
            raise ProviderError("ssstik did not return a download link")

        play_url = match.group(1)

        title_match = re.search(r'<p class="maintext">([^<]*)</p>', fragment)
        title = title_match.group(1).strip() if title_match else None

        return VideoResult(
            video_id=None,
            video_url=play_url,
            title=title,
            author=None,
            duration=None,
            music_url=None,
            thumbnail=None,
            provider=self.name,
        )

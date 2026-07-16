"""
Helpers for detecting and resolving TikTok URLs.

Handles:
- Normal URLs: https://www.tiktok.com/@user/video/1234567890123456789
- Short links: https://vm.tiktok.com/XXXXXXX/
- Short links: https://vt.tiktok.com/XXXXXXX/
- Mobile links: https://m.tiktok.com/v/1234567890123456789.html
"""
from __future__ import annotations

import re

import aiohttp

TIKTOK_URL_PATTERN = re.compile(
    r"https?://(?:www\.|vm\.|vt\.|m\.)?tiktok\.com/\S+",
    re.IGNORECASE,
)

VIDEO_ID_PATTERN = re.compile(r"/video/(\d+)")


def extract_tiktok_url(text: str) -> str | None:
    """Return the first TikTok URL found in a message, or None."""
    if not text:
        return None
    match = TIKTOK_URL_PATTERN.search(text)
    if not match:
        return None
    # Strip trailing punctuation that often gets attached in chat messages
    return match.group(0).rstrip(").,!?\"'")


async def resolve_short_url(url: str, session: aiohttp.ClientSession) -> str:
    """
    Follow redirects for shortened TikTok links (vm.tiktok.com, vt.tiktok.com)
    and return the final resolved URL. Falls back to the original URL if
    resolution fails for any reason.
    """
    if "vm.tiktok.com" not in url and "vt.tiktok.com" not in url:
        return url

    try:
        async with session.get(
            url,
            allow_redirects=True,
            timeout=aiohttp.ClientTimeout(total=10),
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        ) as resp:
            return str(resp.url)
    except Exception:
        return url


def extract_video_id(url: str) -> str | None:
    match = VIDEO_ID_PATTERN.search(url)
    return match.group(1) if match else None

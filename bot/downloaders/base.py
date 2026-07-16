"""Shared base classes for all TikTok download providers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import aiohttp


class ProviderError(Exception):
    """Raised when a provider fails to fetch a video (caught by the manager)."""


@dataclass
class VideoResult:
    video_id: Optional[str]
    video_url: str          # direct, no-watermark, downloadable video URL
    title: Optional[str]
    author: Optional[str]
    duration: Optional[int]  # seconds
    music_url: Optional[str]
    thumbnail: Optional[str]
    provider: str
    is_hd: bool = False
    file_size: Optional[int] = None  # bytes, when the provider reports it upfront


class BaseProvider:
    """Interface every downloader provider must implement."""

    name: str = "base"

    async def fetch(self, url: str, session: aiohttp.ClientSession, timeout: int) -> VideoResult:
        raise NotImplementedError

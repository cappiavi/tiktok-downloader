"""
Provider manager — tries each registered downloader in priority order,
falling back to the next one automatically if a provider fails or times
out. Adding a new provider is a one-line change: implement BaseProvider
and append an instance to PROVIDERS below.
"""
from __future__ import annotations

import logging

import aiohttp

from .base import BaseProvider, ProviderError, VideoResult
from .dlpanda import DlpandaProvider
from .musicaldown import MusicalDownProvider
from .snaptik import SnaptikProvider
from .ssstik import SsstikProvider
from .tiklydown import TiklydownProvider
from .tikwm import TikwmProvider
from .ytdlp_provider import YtDlpProvider

logger = logging.getLogger(__name__)

# Priority order — first to succeed wins. Append new providers here.
# More sources in the chain = fewer failed downloads when any single free
# provider is down, rate-limited, or blocking an IP — the manager just
# falls through to the next one automatically.
PROVIDERS: list[BaseProvider] = [
    TikwmProvider(),        # JSON API, HD variant usually available
    TiklydownProvider(),    # JSON API mirror
    MusicalDownProvider(),  # scraped, often has a distinct HD link
    SnaptikProvider(),      # scraped
    SsstikProvider(),       # scraped
    DlpandaProvider(),      # scraped
    YtDlpProvider(),        # heavyweight, general-purpose, last-resort fallback
]


class AllProvidersFailedError(Exception):
    def __init__(self, errors: dict[str, str]):
        self.errors = errors
        summary = "; ".join(f"{name}: {err}" for name, err in errors.items())
        super().__init__(f"All providers failed — {summary}")


async def fetch_video(
    url: str, session: aiohttp.ClientSession, timeout: int
) -> VideoResult:
    """Try every provider in order, returning the first success."""
    errors: dict[str, str] = {}

    for provider in PROVIDERS:
        try:
            logger.info("Trying provider %s for %s", provider.name, url)
            result = await provider.fetch(url, session, timeout)
            logger.info("Provider %s succeeded for %s", provider.name, url)
            return result
        except ProviderError as exc:
            logger.warning("Provider %s failed: %s", provider.name, exc)
            errors[provider.name] = str(exc)
        except Exception as exc:  # never let one bad provider crash the chain
            logger.exception("Provider %s raised an unexpected error", provider.name)
            errors[provider.name] = f"unexpected error: {exc}"

    raise AllProvidersFailedError(errors)

"""
Central configuration loader.

All configuration is read from environment variables (via .env in local
development, or real environment variables in Docker / hosting platforms).
Nothing here is hardcoded — the bot will refuse to start without a token.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# override=True so a stale BOT_TOKEN already present in the shell/session
# environment never silently wins over what's actually written in .env
load_dotenv(override=True)


def _parse_admin_ids(raw: str) -> set[int]:
    ids = set()
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if chunk.isdigit():
            ids.add(int(chunk))
    return ids


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: set[int]
    database_path: Path
    temp_dir: Path
    provider_timeout: int
    max_upload_bytes: int
    cache_ttl_seconds: int
    log_level: str
    max_concurrent_downloads: int

    @staticmethod
    def load() -> "Config":
        token = os.getenv("BOT_TOKEN", "").strip().strip('"').strip("'")
        placeholder = "123456789:REPLACE_WITH_YOUR_TELEGRAM_BOT_TOKEN"
        if not token or token == placeholder:
            raise RuntimeError(
                "BOT_TOKEN is missing or still set to the placeholder value. "
                "Set a real token in your .env file (get one from @BotFather)."
            )

        db_path = Path(os.getenv("DATABASE_PATH", "data/bot.db"))
        temp_dir = Path(os.getenv("TEMP_DIR", "data/temp"))
        db_path.parent.mkdir(parents=True, exist_ok=True)
        temp_dir.mkdir(parents=True, exist_ok=True)

        return Config(
            bot_token=token,
            admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
            database_path=db_path,
            temp_dir=temp_dir,
            provider_timeout=int(os.getenv("PROVIDER_TIMEOUT", "25")),
            max_upload_bytes=int(os.getenv("MAX_UPLOAD_BYTES", "50000000")),
            cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", "86400")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            # 0 (default) = unlimited concurrent downloads, no artificial cap.
            # Set a positive number only if you want to throttle server load.
            max_concurrent_downloads=int(os.getenv("MAX_CONCURRENT_DOWNLOADS", "0")),
        )


config = Config.load()

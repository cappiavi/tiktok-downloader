"""
Async SQLite access layer.

A single Database instance is shared across the bot (stored in dispatcher
workflow_data). All methods are coroutine-safe via aiosqlite's own
connection handling; we open one shared connection and rely on SQLite's
WAL mode for concurrent readers/writers.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional

import aiosqlite

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


class Database:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute("PRAGMA foreign_keys=ON;")
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        await self._conn.executescript(schema)
        await self._conn.commit()
        await self._migrate()

    async def _migrate(self) -> None:
        """Add columns introduced after initial release to pre-existing DBs.

        CREATE TABLE IF NOT EXISTS never alters an existing table, so any
        new column added to schema.sql also needs a guarded ALTER TABLE
        here for people upgrading an already-running bot.
        """
        cur = await self._conn.execute("PRAGMA table_info(cache)")
        existing_cols = {row["name"] for row in await cur.fetchall()}
        if "is_hd" not in existing_cols:
            await self._conn.execute(
                "ALTER TABLE cache ADD COLUMN is_hd INTEGER NOT NULL DEFAULT 0"
            )
            await self._conn.commit()

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database not connected — call connect() first.")
        return self._conn

    # ---------------------------------------------------------------- users
    async def upsert_user(self, user_id: int, username: str | None, first_name: str | None) -> bool:
        """Returns True if this was a newly created user."""
        cur = await self.conn.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        existing = await cur.fetchone()
        if existing:
            await self.conn.execute(
                "UPDATE users SET username = ?, first_name = ?, last_seen = datetime('now') "
                "WHERE user_id = ?",
                (username, first_name, user_id),
            )
            await self.conn.commit()
            return False

        await self.conn.execute(
            "INSERT INTO users (user_id, username, first_name, last_seen) "
            "VALUES (?, ?, ?, datetime('now'))",
            (user_id, username, first_name),
        )
        await self.conn.execute(
            "UPDATE statistics SET value = value + 1 WHERE key = 'total_users'"
        )
        await self.conn.commit()
        return True

    async def is_banned(self, user_id: int) -> bool:
        cur = await self.conn.execute("SELECT is_banned FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        return bool(row and row["is_banned"])

    async def set_banned(self, user_id: int, banned: bool) -> None:
        await self.conn.execute(
            "UPDATE users SET is_banned = ? WHERE user_id = ?", (int(banned), user_id)
        )
        await self.conn.commit()

    async def all_user_ids(self) -> list[int]:
        cur = await self.conn.execute("SELECT user_id FROM users WHERE is_banned = 0")
        rows = await cur.fetchall()
        return [r["user_id"] for r in rows]

    # ----------------------------------------------------------- downloads
    async def log_download(
        self,
        user_id: int,
        url: str,
        video_id: str | None,
        provider: str | None,
        status: str,
        error: str | None = None,
    ) -> None:
        await self.conn.execute(
            "INSERT INTO downloads (user_id, video_id, url, provider, status, error) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, video_id, url, provider, status, error),
        )
        stat_key = "total_downloads" if status == "success" else "total_failed"
        await self.conn.execute(
            f"UPDATE statistics SET value = value + 1 WHERE key = '{stat_key}'"
        )
        await self.conn.commit()

    # ---------------------------------------------------------------- cache
    async def get_cache(self, video_id: str, ttl_seconds: int) -> Optional[dict[str, Any]]:
        cur = await self.conn.execute(
            "SELECT * FROM cache WHERE video_id = ?", (video_id,)
        )
        row = await cur.fetchone()
        if not row:
            return None

        cur2 = await self.conn.execute(
            "SELECT (strftime('%s','now') - strftime('%s', created_at)) AS age "
            "FROM cache WHERE video_id = ?",
            (video_id,),
        )
        age_row = await cur2.fetchone()
        if age_row and age_row["age"] is not None and age_row["age"] > ttl_seconds:
            return None

        await self.conn.execute(
            "UPDATE statistics SET value = value + 1 WHERE key = 'cache_hits'"
        )
        await self.conn.commit()
        return dict(row)

    async def set_cache(
        self,
        video_id: str,
        source_url: str,
        video_url: str,
        title: str | None,
        author: str | None,
        duration: int | None,
        music_url: str | None,
        thumbnail: str | None,
        provider: str | None,
        file_id: str | None = None,
        is_hd: bool = False,
    ) -> None:
        await self.conn.execute(
            "INSERT INTO cache (video_id, source_url, video_url, title, author, duration, "
            "music_url, thumbnail, provider, file_id, is_hd) VALUES (?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(video_id) DO UPDATE SET "
            "video_url=excluded.video_url, title=excluded.title, author=excluded.author, "
            "duration=excluded.duration, music_url=excluded.music_url, "
            "thumbnail=excluded.thumbnail, provider=excluded.provider, "
            "is_hd=excluded.is_hd, "
            "file_id=COALESCE(excluded.file_id, cache.file_id), created_at=datetime('now')",
            (video_id, source_url, video_url, title, author, duration, music_url,
             thumbnail, provider, file_id, int(is_hd)),
        )
        await self.conn.commit()

    async def update_cache_file_id(self, video_id: str, file_id: str) -> None:
        await self.conn.execute(
            "UPDATE cache SET file_id = ? WHERE video_id = ?", (file_id, video_id)
        )
        await self.conn.commit()

    async def clear_cache(self) -> int:
        cur = await self.conn.execute("SELECT COUNT(*) AS c FROM cache")
        row = await cur.fetchone()
        count = row["c"] if row else 0
        await self.conn.execute("DELETE FROM cache")
        await self.conn.commit()
        return count

    # ------------------------------------------------------------ stats
    async def get_statistics(self) -> dict[str, int]:
        cur = await self.conn.execute("SELECT key, value FROM statistics")
        rows = await cur.fetchall()
        stats = {r["key"]: r["value"] for r in rows}

        cur2 = await self.conn.execute("SELECT COUNT(*) AS c FROM users")
        stats["registered_users"] = (await cur2.fetchone())["c"]

        cur3 = await self.conn.execute("SELECT COUNT(*) AS c FROM users WHERE is_banned = 1")
        stats["banned_users"] = (await cur3.fetchone())["c"]

        return stats

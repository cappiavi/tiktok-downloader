-- SQLite schema for TikTok No Watermark Downloader Bot

CREATE TABLE IF NOT EXISTS users (
    user_id     INTEGER PRIMARY KEY,
    username    TEXT,
    first_name  TEXT,
    joined_at   TEXT NOT NULL DEFAULT (datetime('now')),
    is_banned   INTEGER NOT NULL DEFAULT 0,
    last_seen   TEXT
);

CREATE TABLE IF NOT EXISTS downloads (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    video_id     TEXT,
    url          TEXT NOT NULL,
    provider     TEXT,
    status       TEXT NOT NULL,          -- success | failed
    error        TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users (user_id)
);

CREATE TABLE IF NOT EXISTS cache (
    video_id     TEXT PRIMARY KEY,
    source_url   TEXT NOT NULL,
    video_url    TEXT NOT NULL,
    title        TEXT,
    author       TEXT,
    duration     INTEGER,
    music_url    TEXT,
    thumbnail    TEXT,
    provider     TEXT,
    is_hd        INTEGER NOT NULL DEFAULT 0,
    file_id      TEXT,                   -- Telegram file_id once uploaded once
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS statistics (
    key          TEXT PRIMARY KEY,
    value        INTEGER NOT NULL DEFAULT 0
);

INSERT OR IGNORE INTO statistics (key, value) VALUES ('total_downloads', 0);
INSERT OR IGNORE INTO statistics (key, value) VALUES ('total_failed', 0);
INSERT OR IGNORE INTO statistics (key, value) VALUES ('total_users', 0);
INSERT OR IGNORE INTO statistics (key, value) VALUES ('cache_hits', 0);

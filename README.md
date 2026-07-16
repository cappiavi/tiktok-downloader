# TikTok No-Watermark Downloader Bot

A production-ready, fully asynchronous Telegram bot that downloads TikTok
videos without the watermark. Built with **aiogram 3**, **aiohttp**, and
**SQLite**. No paid APIs required — it chains together several free public
providers with automatic fallback.

## Features

- Accepts normal, `vm.tiktok.com`, `vt.tiktok.com`, mobile, and desktop links
- Automatically resolves shortened URLs
- Fully async, handles many users concurrently — **no download limit by
  default** (optionally cap concurrency with `MAX_CONCURRENT_DOWNLOADS`)
- Prefers the highest-resolution ("HD") render any provider offers, and
  labels each result 🎬 HD or 🎬 Standard so you know what you got
- Provider chain with automatic retry/fallback across **seven** independent
  sources, so one site going down or rate-limiting doesn't take the bot
  offline: **tikwm → tiklydown → musicaldown → snaptik → ssstik → dlpanda → yt-dlp**
- Recent-download cache (metadata + Telegram `file_id` re-use)
- Batch link processing (paste multiple links in one message)
- Progress messages ("Analyzing...", "Uploading...")
- Automatic temp file cleanup (per-download + periodic sweep)
- Admin panel: broadcast, stats, restart, clear cache, view logs, ban/unban
- Docker-ready

## Project Structure

```
bot/
  handlers/       start.py, download.py, admin.py, callbacks.py
  services/       download_service.py, download_queue.py
  downloaders/    base.py, tikwm.py, tiklydown.py, musicaldown.py, snaptik.py,
                  ssstik.py, dlpanda.py, ytdlp_provider.py, manager.py
  database/       db.py, schema.sql
  middlewares/    user_tracking.py, ban_check.py
  config/         config.py
  utils/          logger.py, url_utils.py, formatting.py, cleanup.py
  app.py          dispatcher/router wiring
main.py           entry point
Dockerfile
docker-compose.yml
requirements.txt
.env.example
```

## Installation (Linux / macOS / Windows)

1. **Get a bot token** from [@BotFather](https://t.me/BotFather) on Telegram.
   > If you've ever pasted your token somewhere public (chat, GitHub, a
   > forum), revoke it with `/revoke` in BotFather and generate a new one —
   > treat any exposed token as compromised.

2. Clone/copy this project, then create a virtual environment:

   ```bash
   python -m venv venv
   # Linux/macOS
   source venv/bin/activate
   # Windows (PowerShell)
   venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment variables:

   ```bash
   cp .env.example .env
   ```

   Edit `.env`:

   ```
   BOT_TOKEN=your_real_token_here
   ADMIN_IDS=123456789
   ```

   `ADMIN_IDS` is your numeric Telegram user ID (get it from
   [@userinfobot](https://t.me/userinfobot)). Comma-separate multiple admins.

5. Run it:

   ```bash
   python main.py
   ```

## Docker Deployment

```bash
cp .env.example .env   # fill in BOT_TOKEN and ADMIN_IDS
docker compose up -d --build
```

Logs: `docker compose logs -f`
Stop: `docker compose down`
Update: `git pull && docker compose up -d --build`

Data (SQLite DB, logs, temp files) persists in `./data` on the host via the
volume mount, so restarts don't lose your database.

## Bot Commands

| Command | Description |
|---|---|
| `/start` | Welcome message + inline menu |
| `/help` | Usage instructions |
| `/about` | About the bot |
| `/stats` | Public usage statistics |

**Admin-only** (requires your ID in `ADMIN_IDS`):

| Command | Description |
|---|---|
| `/broadcast <text>` | Message every registered user |
| `/adminstats` | Detailed statistics incl. banned users |
| `/clearcache` | Wipe the cached video metadata |
| `/logs` | Show the last ~40 log lines |
| `/ban <user_id>` | Ban a user |
| `/unban <user_id>` | Unban a user |
| `/restart` | Restart the bot process |

## How the Provider Fallback Works

Every link goes through `bot/downloaders/manager.py`, which tries each
provider in `PROVIDERS` in order and moves to the next one on any failure
or timeout:

1. **tikwm** — free JSON API, usually fastest and most reliable, returns an
   explicit HD render when one exists
2. **tiklydown** — free JSON API mirror
3. **musicaldown** — scrapes the public web tool, often has a distinct HD link
4. **snaptik** — scrapes the public web tool's response
5. **ssstik** — scrapes the public web tool's response
6. **dlpanda** — scrapes the public web tool's response
7. **yt-dlp** — general-purpose extractor; picks the highest-resolution
   format it can find, last-resort fallback

Every provider that can distinguish quality reports it back, and the bot
tags the result 🎬 HD or 🎬 Standard in the caption.

To add a new provider: create a class in `bot/downloaders/` implementing
`BaseProvider.fetch()` (see `tikwm.py` for the simplest example), then add
an instance to the `PROVIDERS` list in `manager.py`.

> These are free, unofficial third-party services with no SLA. TikTok or
> the providers themselves can change their responses at any time, which
> is exactly why the chain-of-fallback design exists — if one breaks, the
> others take over automatically until you can patch or replace it.

## Deploying to Railway

The repo already includes a `railway.json` that tells Railway to build the
existing `Dockerfile` and restart the process automatically if it crashes.
This bot uses **long polling**, not webhooks, so it runs as a background
worker — it never needs an exposed HTTP port or a public domain.

### Option A — Railway dashboard (no CLI needed)

1. Push this project to a GitHub repo (Railway deploys from GitHub, or you
   can drag-and-drop / use the CLI as in Option B).
2. Go to [railway.app](https://railway.app) → **New Project** → **Deploy
   from GitHub repo** → pick this repo.
3. Railway detects `railway.json` and builds using the `Dockerfile`
   automatically — you don't need to configure a start command.
4. Open the new service → **Variables** tab → add:
   - `BOT_TOKEN` = your real token from @BotFather
   - `ADMIN_IDS` = your numeric Telegram user ID (comma-separated for more
     than one admin)
   - Optionally any of the other variables from `.env.example`
     (`PROVIDER_TIMEOUT`, `MAX_UPLOAD_BYTES`, `CACHE_TTL_SECONDS`,
     `MAX_CONCURRENT_DOWNLOADS`, `LOG_LEVEL`) — all have sane defaults if
     you skip them.
5. **Add a Volume** so your SQLite database, cache, and logs survive
   redeploys (Railway's filesystem is otherwise ephemeral): service →
   **Settings** → **Volumes** → **New Volume** → mount path `/app/data`.
6. Railway deploys automatically. Check **Deployments → View Logs** — you
   should see `Logged in as @yourbotname` once it's running.
7. Every future `git push` to the connected branch auto-redeploys.

### Option B — Railway CLI

```bash
npm i -g @railway/cli     # or: brew install railway
railway login
cd TikkiBot
railway init              # creates/links a Railway project
railway up                # builds Dockerfile and deploys

# Set required variables
railway variables --set "BOT_TOKEN=your_real_token_here" --set "ADMIN_IDS=123456789"

# Create the persistent data volume (one-time, dashboard step is easiest):
# Settings → Volumes → New Volume → mount path /app/data

railway logs              # tail logs to confirm it started
```

To redeploy after making changes: `railway up` again, or just `git push`
if you connected a GitHub repo through the dashboard.

### Other hosts

The same `Dockerfile` works anywhere that runs containers — Koyeb, Render
(background worker plan), Fly.io, an Oracle Cloud Always-Free VM, or your
own server via `docker compose up -d --build`. On any of them:
- Set `BOT_TOKEN` and `ADMIN_IDS` as environment variables in the
  platform's dashboard — never commit `.env`.
- No exposed port is needed (long polling).
- Mount a persistent volume at `/app/data`, or your SQLite DB, cache, and
  logs reset on every redeploy.
- Enable "auto-restart on crash" if the platform offers it as a separate
  toggle; the bot also exits cleanly on fatal errors so any supervisor can
  restart it.

## Updating

```bash
git pull
pip install -r requirements.txt --upgrade   # local
# or
docker compose up -d --build                # docker
```

## Troubleshooting

- **"BOT_TOKEN is missing or still set to the placeholder value"** — you
  haven't filled in `.env` yet, or you're passing the example token.
- **Bot doesn't respond at all** — check `/logs` (admin command) or your
  Docker logs; confirm the token is valid and hasn't been revoked.
- **"All providers failed"** — the video may be private/region-locked/
  deleted, or the free providers are temporarily down. Try again shortly.
- **Video sent as a document instead of a video** — the file exceeded
  Telegram's ~50MB bot upload limit; this is expected fallback behavior.
- **`yt-dlp` fallback is slow** — it's the heaviest provider by design,
  used only when the lightweight API providers all fail.

## Legal Note

This bot fetches publicly available TikTok content via free third-party
services. You are responsible for complying with TikTok's Terms of
Service and applicable copyright law in how you and your users use
downloaded content.

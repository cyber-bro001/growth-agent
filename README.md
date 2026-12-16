# Growth Agent

Creator intelligence that turns social-channel analytics into clear, evidence-based insights.

## MVP scope

- Telegram is the first interface; YouTube is the first analytics source.
- Python + FastAPI modular monolith.
- Supabase-hosted PostgreSQL as the product system of record.
- Slash commands and on-demand analysis first.
- Natural-language interaction, scheduled reports, more platforms, and a web interface are later milestones.

The repository includes a Telegram long-polling adapter. It receives private-chat commands from the Telegram Bot API, forwards them to the protected FastAPI command endpoint, and sends Mori's response back to Telegram. No public webhook endpoint is required.

## Documentation

- [Architecture](docs/architecture.md)
- [Database and migrations](docs/database.md)
- [Security](docs/security.md)
- [Configuration](docs/configuration.md)
- [Development guide](docs/development.md)
- [Roadmap and current status](docs/roadmap.md)

## Quick setup

Requires Python 3.11+ and a Supabase project with PostgreSQL enabled.

```bash
git clone https://github.com/cyber-bro001/growth-agent.git
cd growth-agent
git switch feat/intelligence-engine-foundation
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[dev]'
```

Edit the ignored `.env` file and set `DATABASE_URL` to your Supabase PostgreSQL connection URI using the `postgresql+psycopg://` scheme. Configure the other secrets as described in [Configuration](docs/configuration.md) and [Security](docs/security.md). Keep `TELEGRAM_BOT_TOKEN` and `INTERNAL_API_TOKEN` private; do not commit them or paste them into issues or chat.

If the database has not yet been initialized, run:

```bash
alembic upgrade head
```

## Run Mori locally

Keep the API and Telegram adapter running in separate terminals, from the project directory with the virtual environment activated.

Terminal 1 — API:

```bash
uvicorn app.main:app --reload
```

Terminal 2 — Telegram polling:

```bash
mori-telegram
```

The adapter reads `TELEGRAM_BOT_TOKEN` and `INTERNAL_API_TOKEN` from `.env`. Set `INTERNAL_API_BASE_URL=http://127.0.0.1:8000` when running the API locally. It checks that the bot has no webhook configured before polling and does not remove a webhook automatically. Only private-chat slash commands are processed; group messages are ignored.

Open your bot's private Telegram chat and send `/start`. Then try `/help`, `/connect`, `/overview`, or `/insights`. For local Google OAuth, open the authorization link in a browser on the same computer running the API because the configured callback uses `localhost`.

The polling process must remain running for the bot to respond. Only one polling process should run for this bot at a time.

The optional Docker Compose PostgreSQL service is only a local development fallback. It is not the selected deployed database.

Never commit real credentials or `.env`. The application deliberately requires an explicit `DATABASE_URL` so it cannot silently connect to an unintended local database.

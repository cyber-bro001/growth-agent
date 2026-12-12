# Growth Agent

Creator intelligence that turns social-channel analytics into clear, evidence-based insights.

## MVP scope

- Telegram is the first interface; YouTube is the first analytics source.
- Python + FastAPI modular monolith.
- Supabase-hosted PostgreSQL as the product system of record.
- Slash commands and on-demand analysis first.
- Natural-language interaction, scheduled reports, more platforms, and a web interface are later milestones.

The Telegram Serverless adapter is not implemented yet. The repository currently contains the backend command endpoint and application services.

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
git switch feat/mvp-foundation
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[dev]'
cp .env.example .env
```

Edit the ignored `.env` file and set `DATABASE_URL` to your Supabase PostgreSQL connection URI using the `postgresql+psycopg://` scheme. Add the other secrets as described in [Configuration](docs/configuration.md) and [Security](docs/security.md).

Then initialize the Supabase schema and start the API:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

The optional Docker Compose PostgreSQL service is only a local development fallback. It is not the selected deployed database.

Never commit real credentials or `.env`. The application deliberately requires an explicit `DATABASE_URL` so it cannot silently connect to an unintended local database.

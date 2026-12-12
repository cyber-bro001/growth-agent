# Development guide

## Requirements

- Python 3.11 or newer.
- Git.
- Access to a PostgreSQL database for integration/runtime checks. Supabase is the selected managed database; Docker Compose is available as a local fallback.
- Google OAuth credentials only when testing the real YouTube connection flow.

## Setup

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

Edit `.env` locally. Set `DATABASE_URL` to the intended database URI. For the chosen Supabase setup, use the connection information from the Supabase dashboard. Do not commit `.env`.

The optional local PostgreSQL fallback can be started with `docker compose up -d db`; in that case, use the local database URL and set `POSTGRES_PASSWORD` in `.env`.

## Run the API

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Useful endpoints:

- `GET /` — service name and health route.
- `GET /api/v1/health/live` — liveness response.
- `GET /api/v1/health/ready` — current placeholder readiness response.
- `POST /api/v1/telegram/command` — internal command endpoint; requires `Authorization: Bearer <INTERNAL_API_TOKEN>`.
- `GET /api/v1/youtube/oauth/callback` — Google OAuth callback.

Open `/docs` in a non-production environment to inspect the API schema.

## Tests and lint

Tests use an isolated in-memory SQLite database. They do not require Supabase, Google OAuth credentials, Telegram credentials, or a live network connection.

```bash
pytest -q
ruff check app tests migrations
```

The GitHub Actions workflow runs the tests and lint checks on pushes to the feature branch and on pull requests targeting `main`. It also renders the Alembic migration to SQL as a migration syntax/configuration check; this does not apply the migration to Supabase.

## Database migrations

After editing SQLAlchemy models, generate a candidate migration:

```bash
alembic revision --autogenerate -m "describe the change"
```

Review the generated file carefully, then test the migration. Apply it to the configured database with:

```bash
alembic upgrade head
```

Do not run migrations against the production Supabase database until the connection string is confirmed and a current backup is available.

## Working conventions

- Work on a feature branch; do not commit directly to `main`.
- Keep route handlers thin. Put application behavior in services and external HTTP behavior in integrations.
- Keep business logic independent of Telegram transport details.
- Add or update tests alongside behavior changes.
- Never commit secrets, local database files, virtual environments, or Python cache files.

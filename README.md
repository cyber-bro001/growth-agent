# Growth Agent

Creator intelligence that turns social-channel analytics into clear, evidence-based insights.

## MVP
- Telegram first, implemented as a thin interface adapter.
- YouTube first as the initial data source.
- Python + FastAPI modular monolith.
- PostgreSQL as the product system of record.
- Slash commands first; natural-language interaction can be added without changing application services.
- On-demand analysis first; scheduled reports deferred.

## Documentation
See docs/architecture.md, docs/database.md, docs/security.md, docs/configuration.md, docs/development.md, and docs/roadmap.md.

## Local setup
Requires Python 3.11+ and Docker Compose. Copy `.env.example` to `.env`, start PostgreSQL with `docker compose up -d db`, install with `pip install -e '.[dev]'`, run `alembic upgrade head`, then start with `uvicorn app.main:app --reload`.

Never commit real credentials or `.env`.

# Architecture

## Product boundary

Growth Agent is a creator analytics and decision-support service. Its purpose is to turn platform analytics into clear findings that distinguish observed facts from possible explanations.

The MVP is deliberately narrow:

- Telegram is the first user-facing interface.
- YouTube is the first analytics source.
- Analysis is requested on demand.
- Slash commands are the first interaction style.
- The backend is a Python/FastAPI modular monolith.
- PostgreSQL is the system of record. Supabase is the selected managed PostgreSQL host.

Natural-language chat, scheduled reports, additional social platforms, and a web interface are later work. They are not part of the current foundation.

## Logical components

1. **Interface adapter** — receives Telegram updates and translates supported slash commands into backend requests. The adapter is intended to be thin; it must not contain business or analytics logic. The Telegram Serverless adapter itself has not yet been implemented.
2. **FastAPI application** — exposes the backend API and coordinates request handling.
3. **Application services** — implement identity resolution, command dispatch, YouTube account connection, analytics synchronization, and deterministic insight generation.
4. **Platform integrations** — encapsulate HTTP calls to Google OAuth, YouTube Data API, and YouTube Analytics API.
5. **Persistence layer** — SQLAlchemy models and sessions store users, platform identities, connected accounts, encrypted OAuth credentials, and analytics observations.
6. **Database** — Supabase-hosted PostgreSQL is the intended deployed database. Alembic owns schema evolution.

## Request flow

### Telegram command

Telegram update → interface adapter (pending) → authenticated `POST /api/v1/telegram/command` → command service → identity / YouTube / insight services → SQLAlchemy session → PostgreSQL → command response → Telegram adapter.

The current backend exposes the internal command endpoint. It is not a public Telegram webhook and should only be called by a trusted adapter using the internal bearer token.

### YouTube connection and analytics

The user requests `/connect` → backend creates a short-lived, single-use OAuth state → Google authorization → callback validates and consumes the state → backend exchanges the code → channel and credentials are saved → later `/overview` or `/insights` requests refresh analytics and persist snapshots and daily metrics.

OAuth tokens are encrypted before storage. The raw OAuth state is not stored; its SHA-256 hash is stored instead.

## Identity model

`users.id` is the internal canonical UUID. A row in `user_identities` maps a provider identity (for example, a Telegram user ID) to that internal user.

The pair `(provider, provider_user_id)` is unique. A new Telegram identity creates a user. Repeated messages from the same Telegram identity resolve to that same user. Different providers must not be merged merely because usernames or display names look alike. Cross-interface account linking requires an explicit, verified linking flow and is not implemented in this MVP.

## Code layout

- `app/api/v1/routes/`: HTTP route handlers.
- `app/api/v1/schemas.py`: request and response validation.
- `app/core/`: environment configuration and security helpers.
- `app/db/`: SQLAlchemy declarative base and session factory.
- `app/integrations/`: external platform HTTP clients.
- `app/models/`: SQLAlchemy persistence models.
- `app/services/`: application and business logic.
- `migrations/`: Alembic environment and versioned schema changes.
- `tests/`: automated tests.
- `docs/`: project and operations documentation.

## Runtime status and boundaries

The API application, core service modules, SQLAlchemy models, and initial Alembic migration are in the repository. The app has not yet been connected to the owner's Supabase project or had its migration applied to that live database. No live OAuth flow or Telegram adapter deployment has been verified.

The `/health/ready` handler currently returns a static response; it does not perform a database connectivity check. Treat it as a placeholder, not proof that the database is reachable.

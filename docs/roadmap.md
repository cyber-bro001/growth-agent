# MVP roadmap and status

This document distinguishes code present in the repository from work that has not been connected or verified in a live environment.

## Foundation in repository

- FastAPI application entry point and versioned API router.
- Environment configuration through Pydantic Settings.
- SQLAlchemy 2.x declarative models and synchronous session factory.
- Alembic configuration and initial migration for users, identities, OAuth state, connected accounts, encrypted credentials, channel snapshots, and daily metrics.
- Internal bearer-token authentication helper and Fernet credential encryption helpers.
- Telegram command dispatch service and protected backend command endpoint.
- YouTube OAuth and YouTube Data / Analytics API integration modules.
- Deterministic seven-day versus previous-seven-day channel insight service.
- Dockerfile and optional local PostgreSQL Compose service.
- Project documentation and automated tests.

## Not yet verified or implemented

- The owner's Supabase connection string has not been supplied, so live database connectivity and applying the initial migration to Supabase remain unverified.
- The initial schema has not been confirmed against a live Supabase project.
- Google OAuth has not been tested with the owner's Google Cloud project and consent-screen configuration.
- Telegram Serverless adapter/webhook deployment has not been implemented.
- Backend-to-adapter authentication is represented by the internal bearer-token check; Telegram webhook verification belongs in the adapter and is still pending.
- End-to-end tests against live YouTube APIs and a real Telegram bot have not been run.
- The readiness endpoint is currently static and does not test database connectivity.
- Production deployment, monitoring, rate limiting, audit logging, and key rotation are not complete.

## Next sequence

1. Finish and review this foundation's documentation and automated tests.
2. Owner supplies the Supabase `DATABASE_URL` and required secrets in the appropriate environment. Verify connectivity and apply the initial Alembic migration only after confirming the target project.
3. Add a database-backed readiness check and test it against the configured database.
4. Implement the thin Telegram Serverless adapter, including Telegram webhook verification and secure forwarding to the FastAPI internal endpoint.
5. Complete an end-to-end YouTube OAuth connection and verify analytics ingestion and insight output.
6. Deploy the backend and adapter, then validate the slash-command MVP with a small number of users.

Scheduled reports, natural-language interaction, additional platforms, and the web interface remain later milestones. Their implementation should not be mixed into this foundation.

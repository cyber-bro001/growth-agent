# Mori roadmap and status

This document separates repository implementation from owner-reported live verification and remaining work.

## Foundation in repository

- FastAPI application and versioned API router.
- Pydantic Settings configuration.
- SQLAlchemy models and synchronous session factory.
- Alembic initial schema for users, identities, OAuth state, connected accounts, encrypted credentials, channel snapshots, and daily metrics.
- Internal bearer-token authentication and Fernet credential encryption.
- Telegram command dispatch service and protected backend endpoint.
- YouTube OAuth, Data API, and Analytics API integration modules.
- Deterministic seven-day versus previous-seven-day insight service.
- Dockerfile, optional local PostgreSQL Compose service, tests, and project documentation.

## Owner-reported verification

- Google OAuth consent and callback completed in local development.
- Callback identified the connected channel as Heis Kay.
- Local /overview returned channel-level subscriber, lifetime-view, and video counts.
- Local /insights returned the current insufficient-data message.
- A diagnostic query found zero persisted daily metric rows at that time.
- Stored credentials included YouTube read-only and YouTube Analytics read-only scopes.

These checks do not establish that the Analytics API report request succeeded. The current sync service suppresses HTTP errors and converts them to an empty result. See decisions/0001-analytics-sync-observability.md.

## Known gaps

- Successful empty reports and failed Analytics API requests are not distinguished.
- Insight generation does not validate daily date coverage before comparing seven-day periods.
- Tests do not cover Analytics API failures, empty responses, or incomplete reporting windows.
- CI push triggers currently target feat/mvp-foundation, not the active intelligence-engine feature branch.
- Telegram Serverless adapter/webhook is not implemented.
- Readiness endpoint is static and does not test database connectivity.
- Production deployment, monitoring, rate limiting, audit logging, and key rotation are incomplete.
- The assistant has not independently verified the live Supabase schema or database state.

## Next sequence

1. Analytics sync observability: distinguish successful empty reports from failed requests; add safe diagnostics and tests. Decision: ADR 0001.
2. Evidence quality: make trend analysis coverage-aware so partial reporting days cannot be presented as complete seven-day comparisons.
3. Intelligence foundation: define a structured evidence model for findings (metric, period, comparison, coverage, limitations) before adding generated explanations.
4. Video-level analytics: audit supported YouTube reporting dimensions, data availability, quota implications, and product value before deciding on schema changes.
5. Operational readiness: update CI branch triggers, implement a real database readiness check, and establish safe operational logging.
6. Telegram adapter: implement webhook verification and secure forwarding to the FastAPI command endpoint.
7. Pilot: deploy and validate the slash-command MVP with a small creator group.

Natural-language interaction, scheduled reports, additional platforms, and a web interface remain later milestones.

# Mori roadmap and status

This document separates repository implementation from owner-reported live verification and remaining work.

## Product objective

Prove that Mori can turn a creator's available channel data into at least one useful, evidence-backed insight. YouTube is the first data source, not the product itself.

## Foundation in repository

- FastAPI application and versioned API router.
- Pydantic Settings configuration.
- SQLAlchemy models and synchronous session factory.
- Alembic initial schema for users, identities, OAuth state, connected accounts, encrypted credentials, channel snapshots, and daily metrics.
- Internal bearer-token authentication and Fernet credential encryption.
- Telegram command dispatch service and protected backend endpoint, including personalized /start and /help greetings with profile fallbacks.
- Telegram Bot API long-polling adapter, private-chat command filtering, webhook preflight check, and `mori-telegram` runner.
- YouTube OAuth, Data API, and Analytics API integration modules.
- Deterministic seven-day versus previous-seven-day insight service.
- Dockerfile, optional local PostgreSQL Compose service, tests, and project documentation.

## Owner-reported verification

- Google OAuth consent and callback completed in local development.
- Callback identified the connected channel as Heis Kay.
- Local /overview returned channel-level subscriber, lifetime-view, and video counts.
- Local /insights returned the current insufficient-data message.
- A diagnostic query found zero persisted daily metric rows at that time.

These checks did not establish that the Analytics API report request succeeded. The sync implementation propagates provider and network failures instead of converting them into empty results. The actual report outcome still needs to be checked by running the updated branch locally.

## Delivery sequence

1. **Connect Telegram and verify the command loop:** pull the feature branch, run the API and polling process, and confirm a private-chat /start reply. The adapter has mocked tests; live Telegram verification is pending.
2. **Verify the first useful intelligence loop:** run /overview and /insights against the owner's configured environment and confirm valid Analytics ingestion.
3. **Creator validation:** demonstrate the flow to 3–5 creators and collect whether the finding is understandable and useful. Record feedback before expanding scope.
4. **Only after validation:** decide whether to add video-level analytics, generated explanations, scheduled reports, or more platforms based on observed creator needs.

## Explicitly deferred

- Video-level analytics dimensions and filters.
- LLM-generated analysis or recommendations.
- Additional social platforms.
- Web interface and scheduled reporting.

## Known operational gaps

- Readiness endpoint is static and does not test database connectivity.
- Production deployment, monitoring, rate limiting, audit logging, and key rotation are incomplete.
- The assistant has not independently verified the live Supabase schema or database state.

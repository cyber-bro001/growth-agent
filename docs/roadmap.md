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

These checks did not establish that the Analytics API report request succeeded. The sync implementation propagates API/network failures instead of converting them into empty results. The actual report outcome still needs to be checked by running the updated branch locally.

## Delivery decision: prioritize the first useful insight

The project has spent enough time on integration foundations. From this point, YouTube work is limited to fixing defects that prevent valid data ingestion or safe operation. We will not expand YouTube dimensions or add more platform integrations before proving the core insight loop.

## Next sequence

1. **First useful intelligence loop:** verify that the current YouTube daily report can be ingested; distinguish missing dates from zero activity; make trend comparisons coverage-aware; return a concise finding with its period, evidence, and limitation.
2. **Creator validation:** demonstrate the flow to 3–5 creators and collect whether the finding is understandable and useful. Record feedback before expanding scope.
3. **Only after validation:** decide whether to add video-level analytics, generated explanations, scheduled reports, or more platforms based on observed creator needs.

## Explicitly deferred

- Video-level analytics dimensions and filters.
- LLM-generated analysis or recommendations.
- Additional social platforms.
- Telegram Serverless adapter/webhook.
- Web interface and scheduled reporting.
- Production deployment hardening beyond fixes required to run a safe pilot.

## Known operational gaps

- Readiness endpoint is static and does not test database connectivity.
- Production deployment, monitoring, rate limiting, audit logging, and key rotation are incomplete.
- The assistant has not independently verified the live Supabase schema or database state.

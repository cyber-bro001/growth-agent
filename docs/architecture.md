# Architecture

## Product boundary

Growth Agent (Mori) is a creator analytics and decision-support service. Its purpose is to turn platform analytics into clear findings that distinguish observed facts from possible explanations.

The MVP is deliberately narrow: Telegram is the first interface; YouTube is the first analytics source; analysis is on demand; slash commands are the first interaction style; the backend is a Python/FastAPI modular monolith; PostgreSQL is the system of record, hosted by Supabase.

Natural-language chat, scheduled reports, additional platforms, and a web interface are later work.

## Logical components

1. Telegram polling adapter — receives private-chat updates from the Telegram Bot API and translates supported slash commands into authenticated backend requests.
2. FastAPI application — exposes the backend API and coordinates request handling.
3. Application services — implement identity resolution, command dispatch, YouTube account connection, analytics synchronization, and deterministic insight generation.
4. Platform integrations — encapsulate Google OAuth, YouTube Data API, and YouTube Analytics API HTTP calls.
5. Persistence — SQLAlchemy models and sessions store users, identities, connected accounts, encrypted credentials, and analytics observations.
6. Database — Supabase-hosted PostgreSQL. Alembic owns schema evolution.

## Request flow

### Telegram command

Telegram Bot API long polling → private-chat command filter → authenticated POST /api/v1/telegram/command → command service → identity / YouTube / insight services → SQLAlchemy → PostgreSQL → response → Telegram sendMessage.

The adapter uses the bot token only for Telegram API calls and the internal bearer token only for the protected FastAPI endpoint. The backend endpoint is not a public Telegram webhook. Before polling, the adapter checks getWebhookInfo and refuses to start if a webhook is configured; it never removes a webhook automatically. Group and supergroup messages are ignored so analytics and OAuth links are not exposed in group chats. Telegram API URLs contain the bot token, so logs record exception types rather than full request URLs or exception messages.

The command service personalizes /start and /help from the Telegram request profile (first and last name, then username, then a generic greeting); it does not use display names as identity keys.

### YouTube connection and analytics

/connect → short-lived, single-use OAuth state → Google authorization → callback validates and consumes state → code exchange → channel and encrypted credentials saved.

 /overview refreshes channel-level statistics through the YouTube Data API and persists a channel snapshot. It does not depend on the YouTube Analytics API.

 /insights refreshes channel statistics and separately fetches daily YouTube Analytics reports before generating evidence-based findings. Analytics failures do not roll back the channel snapshot already committed by the channel refresh. A successful empty Analytics report remains distinct from an API failure.

OAuth credentials are protected before storage. Temporary authorization state is stored only as a one-way hash. Analytics collection and insight generation are separate responsibilities. The deterministic channel insight layer reports reach (views), viewing depth (total watch time and views-weighted average view duration), and subscriber outcome (gained, lost, net change, and net change per 1,000 views). It compares only complete reporting periods and avoids causal claims; channel-level data cannot identify the individual videos responsible for a change.

## Identity model

users.id is the internal canonical UUID. user_identities maps a provider identity (such as a Telegram user ID) to that user. The pair (provider, provider_user_id) is unique. Usernames and display names must not be used to merge identities. Cross-interface linking requires an explicit verified flow and is not implemented.

## Code layout

- app/api/v1/routes/: HTTP handlers.
- app/api/v1/schemas.py: request and response validation.
- app/core/: configuration and security helpers.
- app/db/: SQLAlchemy base and session factory.
- app/integrations/: external platform clients.
- app/models/: persistence models.
- app/services/: application and business logic.
- app/telegram/: Telegram Bot API polling adapter.
- migrations/: Alembic schema history.
- docs/decisions/: architecture decision records.
- docs/: project, implementation, and operations documentation.

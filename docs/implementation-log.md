# Implementation log

This log records decisions and implementation work, including audit-only milestones. Documentation does not count as implementation of application behavior.

## 2026-12-16 — Intelligence engine foundation audit

Branch: feat/intelligence-engine-foundation  
Base inspected: feat/mvp-foundation  
Status: Audit completed.

### Findings

1. The Analytics API requests a 14-day daily report ending two days before the current date.
2. The sync service originally caught httpx.HTTPError and substituted an empty list, conflating provider/API failure with a successful empty report.
3. The command service catches broad exceptions and returns a generic refresh message.
4. The insight service compares rows present in two seven-calendar-day periods without validating date coverage.
5. Existing intelligence tests did not cover empty API responses, API failures, partial coverage, or ingestion failures.
6. The schema has no durable analytics-sync attempt/status record.
7. CI push triggers did not include the intelligence-engine feature branch.
8. Architecture and roadmap status text was stale relative to the owner's reported local OAuth and channel overview test.

### Decision recorded

ADR 0001 requires analytics sync outcomes to distinguish successful empty reports from API failures. Safe diagnostics and tests must precede expansion of the intelligence model or additional analytics dimensions.

## 2026-12-16 — Milestone 1: Analytics sync failure observability

**Status:** Code and tests committed to feat/intelligence-engine-foundation; local and CI verification pending.

### Implementation

- Removed the catch-and-empty behavior from YouTube analytics synchronization. HTTP and network errors now propagate to the command boundary.
- The Analytics report is fetched before a new channel snapshot is staged. A failed report therefore cannot leave a partial snapshot pending in the current database session.
- Added safe integration logging for Analytics API report window, successful row count, HTTP status failures, and network error type.
- Logging avoids sensitive request data and provider response content.
- Kept successful empty reports as valid sync outcomes.
- Added service tests proving a successful empty report commits a channel snapshot without daily metrics, and an HTTP failure propagates without staging a snapshot.
- Added a logging test verifying that useful failure context is present without sensitive request data.
- Updated CI push and pull-request branch filters to include feat/intelligence-engine-foundation.
- Removed fixed credential values from CI. The workflow now creates temporary test values at runtime and uses a local placeholder database configuration.

### Files changed

- app/integrations/youtube.py
- app/services/youtube.py
- tests/test_youtube_analytics_sync.py (new)
- .github/workflows/ci.yml
- docs/implementation-log.md
- docs/architecture.md
- docs/roadmap.md

### Verification

The assistant cannot execute the owner's local environment. Tests and lint have not yet been run locally or confirmed by a successful CI workflow. No database migration was required.

### Next

Run the test suite and lint on the feature branch. Then address evidence coverage in the insight engine so missing reporting dates cannot be treated as complete seven-day periods.


## 2026-12-16 — Personalized Telegram welcome greeting

**Status:** Implemented on feat/intelligence-engine-foundation; local verification pending.

### Decision and rationale

Use the Telegram profile fields already present on the authenticated command payload to personalize /start and /help. Prefer the combined first and last name, fall back to the Telegram username, and use "there" when neither is supplied. Do not add a database lookup: the command service already passes profile data into identity resolution, and get_or_create_telegram_user returns the canonical User rather than UserIdentity.

### Implementation

- Replaced invalid User.display_name and User.username access with values already normalized from TelegramCommandRequest.
- Added a safe greeting fallback chain: display name, username, then "there".
- Added API-level regression tests for a full display name, username fallback, and missing-profile fallback.
- No schema, migration, or identity-service changes were needed.

### Verification

Pending local pytest and Ruff results from the repository owner.


## 2026-12-16 — Milestone 2: Coverage-aware reporting windows

**Status:** Implementation and regression tests committed; local verification pending.

### Decision

Use the latest date targeted by the analytics ingestion window as the end of the reporting periods. Require seven distinct daily records in a period before describing it as a complete seven-day period. Do not interpret absent dates as zero activity.

### Implementation

- Aligned the insight periods with the analytics report end date, which is two days before the current date.
- Require complete coverage for the latest seven-day period before reporting a seven-day total or trend.
- Require complete coverage for the preceding seven-day period before calculating a percentage comparison.
- When the recent period is complete but the previous period is incomplete, report the recent total and explicitly withhold the comparison.
- Added regression tests for two complete periods, incomplete recent coverage, incomplete previous coverage, and no recent records.
- No database schema change was introduced.

### Verification

The implementation and tests are committed. The repository owner pulled commit 7a63e17 and reported: `pytest tests/test_intelligence.py -q` — 4 passed; `pytest -q` — 27 passed; `ruff check app tests migrations` — all checks passed. One non-blocking Starlette deprecation warning remains. This verifies the local test suite, not live Analytics API ingestion. No database migration was introduced.

## 2026-12-16 — Milestone 3: Initial creator-facing performance findings

**Status:** Implementation and regression tests committed; local verification pending.

### Decision

Use existing daily channel metrics to provide three evidence-based views: reach, viewing depth, and subscriber outcome. Keep findings at channel level and avoid causal claims. Do not expand data collection or the database schema for this milestone.

### Implementation

- Added total views and a guarded comparison with the previous complete reporting period.
- Added total estimated watch time and a views-weighted average view duration.
- Added subscribers gained, subscribers lost, net subscriber change, and net change per 1,000 views as a descriptive ratio, not a causal conversion rate.
- Added cautious interpretation when reach and average viewing duration move in opposite directions.
- Retained coverage requirements and explicit limitations when the previous period is incomplete.
- Added tests for the signal groups, weighted duration, incomplete periods, and missing data.
- No schema migration or additional platform permission was introduced.

### Verification

The service and regression tests are committed. Local test and lint results are pending. Live provider data has not been independently re-verified.


## 2026-12-16 — Milestone 4: Telegram long-polling adapter

**Status:** Adapter, configuration, runner, mocked tests, and setup documentation committed; live Telegram verification pending.

### Decision

Connect the existing Telegram command service through the Telegram Bot API using long polling. This avoids requiring a public webhook URL for local development and uses the existing protected FastAPI command endpoint.

### Implementation

- Added a long-polling adapter that receives Telegram updates and forwards supported slash commands to the internal authenticated command endpoint.
- Added the `TELEGRAM_BOT_TOKEN` setting as a secret and configurable internal API base URL.
- Added the `mori-telegram` console command.
- Process only private chats; group and supergroup messages are ignored to prevent analytics and OAuth links from being posted in group conversations.
- Check Telegram webhook status before polling. If a webhook exists, startup stops with an explanation; the adapter does not remove it automatically.
- Avoid logging Telegram request URLs or exception messages because Telegram API URLs contain the bot token.
- Added mocked tests for command forwarding, reply delivery, ignoring ordinary text and group chats, bot-name command mentions, and webhook conflict detection.
- Updated README, architecture, and roadmap instructions for local setup and operation.

### Files changed

- app/telegram/__init__.py
- app/telegram/polling.py
- app/core/config.py
- .env.example
- pyproject.toml
- tests/test_telegram_polling.py
- README.md
- docs/architecture.md
- docs/roadmap.md
- docs/implementation-log.md

### Verification

Mocked tests are committed but have not been run in the owner's local environment. The real bot token remains in the owner's local `.env` and is not stored in Git. No database migration or new external Python dependency was required.

### Run locally

1. Install the updated project with `pip install -e '.[dev]'`.
2. Keep `TELEGRAM_BOT_TOKEN` and `INTERNAL_API_TOKEN` in the local `.env`; set `INTERNAL_API_BASE_URL=http://127.0.0.1:8000`.
3. Run the FastAPI application and `mori-telegram` in separate terminals.
4. Send `/start` to the bot in a private Telegram chat.


## 2026-12-16 — Milestone 4: Telegram long-polling adapter

**Status:** Adapter, configuration, runner, mocked tests, and setup documentation committed; live Telegram verification pending.

### Decision

Use Telegram Bot API long polling to connect the existing command service without requiring a public webhook URL for local development.

### Implementation

- Added a long-polling adapter that forwards private-chat slash commands to the existing authenticated FastAPI command endpoint and sends responses back to Telegram.
- Added secret `TELEGRAM_BOT_TOKEN` configuration, configurable internal API base URL, and the `mori-telegram` console command.
- Ignore group and supergroup messages to prevent analytics and OAuth links being exposed in group conversations.
- Check webhook status before polling; refuse to start if a webhook is configured and do not remove it automatically.
- Avoid logging Telegram request URLs or exception messages because Telegram API URLs contain the bot token.
- Added mocked tests for command forwarding, replies, ordinary-text and group-chat filtering, bot-name mentions, and webhook conflict detection.
- Updated README, architecture, and roadmap for local setup and operation.

### Verification and security

Mocked tests are committed but have not yet been run in the owner's local environment. The real bot token remains in the owner's local `.env` and is not stored in Git. No database migration or new external Python dependency was required.

### Local run

Install with `pip install -e '.[dev]'`, keep `TELEGRAM_BOT_TOKEN` and `INTERNAL_API_TOKEN` in `.env`, run FastAPI and `mori-telegram` in separate terminals, then send `/start` to the bot in a private chat.

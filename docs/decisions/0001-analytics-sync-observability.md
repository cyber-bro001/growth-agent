# ADR 0001: Preserve analytics sync outcomes

- Status: Accepted
- Date: 2026-12-16
- Scope: YouTube Analytics ingestion and downstream creator insights

## Context

The current sync service catches HTTP errors from the YouTube Analytics API and replaces the result with an empty row list. This makes a successful report with no rows indistinguishable from a failed API request.

The owner completed local Google OAuth and retrieved channel-level statistics. No daily metric rows were found in a subsequent diagnostic. The required YouTube read-only and Analytics read-only scopes were present, but these facts do not prove the Analytics API report request succeeded.

## Decision

Analytics synchronization must preserve and expose the difference between a successful empty report and a failed report request.

The first implementation milestone will:
- stop silently converting Analytics API HTTP failures into empty results;
- retain safe diagnostic context: requested date window, HTTP status/provider error classification where available, and returned row count;
- never log access tokens, refresh tokens, authorization headers, OAuth codes, or credential-bearing request data;
- ensure failed collection is not presented to the intelligence layer as a valid zero-activity period;
- add tests for populated reports, successful empty reports, and API failures.

## Consequences

- Commands must not imply zero activity when refresh failed.
- Trend claims must use successfully collected data only.
- A successful empty report is a valid ingestion outcome, but is not automatically proof of zero views in every reporting context.
- No database migration is required for the first implementation. Durable sync-history records can be considered if product or operational requirements justify them.
- Unknown provider failures remain failures, not empty reports.

## Alternatives considered

- Keep swallowing HTTP errors: rejected because it hides integration failures and risks misleading conclusions.
- Add an LLM to interpret missing data: rejected because the issue is collection observability, not language generation.
- Add a sync-status table immediately: deferred until durable sync history is demonstrably needed.

## Verification criteria

- Tests distinguish a valid empty report from an API exception.
- Failed requests cannot become apparently successful zero-row syncs.
- Logs and user-facing errors do not expose credentials.
- Existing OAuth and channel snapshot behavior remains covered.

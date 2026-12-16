# ADR 0003: Initial creator-facing channel performance findings

- **Status:** Accepted
- **Date:** 2026-12-16

## Context

The first intelligence release must create creator value without expanding the initial platform integration. The current data model already stores daily views, estimated minutes watched, average view duration, subscribers gained, and subscribers lost.

These are channel-level metrics. They cannot identify the individual video, topic, thumbnail, or traffic source responsible for a channel-level change.

## Decision

Build the first deterministic insight output around three signal groups:

1. **Reach:** views over the latest complete reporting period and a comparison with the previous complete period when available.
2. **Viewing depth:** total estimated watch time and views-weighted average view duration.
3. **Subscriber outcome:** subscribers gained, subscribers lost, net change, and net change per 1,000 views as a descriptive ratio.

Provide cautious interpretation of co-occurring changes, but do not claim causation. Continue to enforce date-coverage requirements. If a comparison period is incomplete, show supported current-period totals and explicitly withhold the comparison.

## Alternatives considered

- Add video-level, traffic-source, or audience dimensions immediately. **Deferred:** prove value with existing stored data before increasing integration and persistence scope.
- Introduce generated explanations immediately. **Deferred:** deterministic evidence and limitations must be stable before generated interpretation is considered.
- Treat net subscribers per 1,000 views as a conversion rate. **Rejected:** channel-level subscriber changes can occur through several YouTube surfaces and are not necessarily attributable to views in the same reporting window.

## Consequences

- No new platform permission, API metric, database column, or migration is required.
- Average view duration is aggregated using daily views as weights rather than averaging daily averages equally.
- The subscriber-per-view ratio is descriptive and is not presented as causal attribution.
- Video-level and traffic-source diagnosis remain future work.

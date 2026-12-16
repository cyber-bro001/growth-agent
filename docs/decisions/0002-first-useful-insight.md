# ADR 0002: Prove the first useful creator insight before expanding integrations

- **Status:** Accepted
- **Date:** 2026-12-16

## Context

The MVP already includes command dispatch, channel connection, channel overview retrieval, daily analytics collection, persistence, and deterministic insight generation. Development has spent substantial time on the first platform integration, while creator-facing value has not yet been validated with a small group of creators.

The insight service previously compared available rows in two calendar periods without checking whether the periods contained all expected dates. This could produce a comparison from incomplete evidence.

## Decision

Prioritize a complete, demonstrable first insight loop over further platform or infrastructure expansion.

The immediate milestone is to verify ingestion, account for incomplete date coverage, and produce a deterministic finding that states its metric, period, evidence coverage, and limitation. Further platform work is limited to defects that block valid data ingestion or safe operation.

## Alternatives considered

1. Continue expanding the first platform integration and analytics dimensions before testing creator value. **Rejected:** this risks treating integration completeness as product progress.
2. Add generated explanations immediately. **Deferred:** richer language cannot compensate for incomplete evidence.
3. Add more platforms before validating the first one. **Rejected:** this multiplies integration work without proving the core value proposition.
4. Conduct creator interviews without a working insight loop. **Deferred:** a small working result will make feedback more concrete.

## Consequences

- The next milestone is limited to the first useful intelligence loop.
- Analysis remains deterministic; generated explanations are not required.
- No database migration is planned unless implementation inspection demonstrates a concrete need.
- Additional analytics dimensions, platforms, scheduled reporting, a web interface, and the external messaging adapter are deferred until creator validation.
- The roadmap and implementation log are the source of truth for delivery progress.

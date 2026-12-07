# ADR-005: Idempotent booking via Idempotency-Key

**Status**: Accepted, 28 November 2026

## Context
When a network timeout occurs, a client may retry a booking request. Without idempotency, the retry is treated as a new request. If the first request succeeded, the retry will fail with 409 Unavailable (because the room is now booked by the same guest), leaving the guest confused and thinking they have no room.

## Decision
Require an `Idempotency-Key` header for retries. The database contains an `idempotency_keys` table. On POST, we attempt to `INSERT` the key. If it succeeds, we proceed with the booking and `UPDATE` the row with the response. If it fails with a unique violation, we `SELECT` the existing row. If the `request_hash` matches, we return the cached response. If the hash differs, we return 422 Unprocessable Entity.

## Alternatives considered
1. **Client-side "do not retry"**: Simple, but a lost reply permanently loses the booking. Rejected.
2. **Application-level deduplication (Redis)**: Faster, but introduces a new failure domain and potential race conditions if the app crashes before writing to Redis. Rejected.
3. **Outbox pattern**: More robust for distributed systems, but overkill for a single-service retry scenario. (Deferred to P12c).

## Consequences
+ Clients can safely retry without fear of double-booking or false 409 errors.
+ The database enforces the invariant; no code path can bypass it.
+ A reused key with different payload is explicitly rejected (422), preventing subtle bugs.
- Adds a small amount of complexity to the booking endpoint.
- Requires clients to generate and manage unique idempotency keys.

## Revisit when
- The system scales to multiple independent services that all need to coordinate the same idempotent action (move to distributed outbox/saga).
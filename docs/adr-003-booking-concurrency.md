# ADR-003: Enforce booking concurrency with PostgreSQL Exclusion Constraint

**Status**: Accepted, 28 November 2026

## Context
Two guests can book the same room for overlapping dates if their requests arrive at the same moment. The application-level check (`has_overlap`) followed by `save` has a race condition. This must be prevented even if multiple instances of the app are running.

## Decision
Use a PostgreSQL exclusion constraint (`EXCLUDE USING gist`) on the `reservations` table to enforce that no two 'Confirmed' reservations for the same room can have overlapping date ranges. The application catches the resulting `IntegrityError` and maps it to a 409 Conflict response.

## Alternatives considered
1. **In-process lock**: Only works for a single instance. Fails immediately when scaling horizontally. Rejected.
2. **SELECT ... FOR UPDATE on a guard row**: Works, but forces the losing transaction to wait for a resource it will ultimately be denied. Wastes database connections and increases latency. Rejected.
3. **Optimistic concurrency (version checking)**: Works and avoids waiting, but requires the losing request to retry, doing the work twice. More complex to implement correctly across all code paths. Rejected.

## Consequences
+ The rule is enforced at the database level, meaning no code path (even direct SQL or a new microservice) can bypass it.
+ No waiting or retries are needed for the losing request; it fails fast with a constraint violation.
- Requires the `btree_gist` extension in PostgreSQL.
- Requires mapping the specific database integrity error to a user-friendly 409 response in the application.

## Revisit when
- Migrating to a database that does not support exclusion constraints (would require moving to optimistic concurrency with retries).
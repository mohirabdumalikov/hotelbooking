# ADR-006: Use Read Replica with Read-Your-Writes Consistency

**Status**: Accepted, 6 December 2026

## Context
As traffic grows, a single PostgreSQL instance becomes a bottleneck for read-heavy operations like room searches. We need to offload reads to a read replica. However, this introduces replication lag, meaning a guest who just booked a room might refresh the page and not see their booking, causing confusion and support tickets.

## Decision
Route all `GET /rooms/availability` and general `GET /reservations/{id}` requests to the read replica. To guarantee "read-your-writes" consistency, when a user successfully books or cancels, we set a `recent_booking` cookie containing the reservation ID with a 5-second `max_age`. If a subsequent read request for that specific reservation ID includes this cookie, the router directs the query to the primary database instead of the replica.

## Alternatives considered
1. **Synchronous replication**: Guarantees zero lag but severely impacts write latency and availability. Rejected.
2. **Client-side polling**: Forces the client to retry until the replica catches up. Adds complexity to the frontend and wastes resources. Rejected.
3. **No read-your-writes handling**: Simple, but results in a poor user experience immediately after booking. Rejected.

## Consequences
+ Read traffic is successfully offloaded to the replica, scaling the application horizontally.
+ Guests reliably see their own changes immediately after making them.
+ The 5-second window is a pragmatic trade-off between consistency and replica load.
- Adds slight complexity to the routing logic and cookie management.
- If the replica goes down, reads must failover to the primary, increasing its load.

## Revisit when
- The 5-second window proves insufficient for peak replication lag (adjust `max_age`).
- We implement a distributed transactional outbox (P12c), which may change how we handle cross-service consistency.
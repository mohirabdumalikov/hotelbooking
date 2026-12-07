# ADR-004: Use a bounded in-memory queue for notifications

**Status**: Accepted, 28 November 2026

## Context
Sending a confirmation email synchronously during the booking request makes the API slow and vulnerable to mail server outages. Moving it to a background worker solves this, but an unbounded queue can grow indefinitely during a traffic burst, leading to memory exhaustion (OOM).

## Decision
Use a bounded in-memory queue (`queue.Queue` with `maxsize`) for notifications. A background worker thread processes the queue. If the queue is full, the `send_confirmation` method catches the `Full` exception, increments a `refused` counter, and returns silently. The booking request still succeeds (201 Created), but the notification is dropped.

## Alternatives considered
1. **Unbounded in-memory queue**: Simple, but risks OOM during traffic spikes. Rejected.
2. **External message broker (RabbitMQ/Kafka)**: Durable and scalable, but introduces significant operational complexity and a new failure domain for a simple hotel app. Rejected for now.
3. **Database outbox pattern**: Durable and transactional, but requires polling or logical replication, adding complexity. (Deferred to P17).
4. **Synchronous sending**: Keeps the system simple but makes the API slow and fragile. Rejected.
5. **Fire-and-forget background thread per request**: Unbounded concurrency, risks overwhelming the mail server or the app's own resources. Rejected.

## Consequences
+ The booking API responds in milliseconds, regardless of mail server latency.
+ Memory usage is strictly bounded, preventing OOM crashes.
+ We have visibility into dropped notifications via the `refused` counter in `/stats`.
- Dropped notifications are lost forever (until P17 implements the outbox pattern).
- Requires a graceful shutdown hook to drain the queue and avoid losing in-flight notifications.

## Revisit when
- The business requires 100% guaranteed notification delivery (implement P17 outbox).
- The app scales to multiple instances, requiring a distributed queue (move to RabbitMQ/Redis Streams).
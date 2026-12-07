# ADR-002: Cache availability searches with Redis

**Status**: Accepted, 28 November 2026

## Context
The search endpoint (GET /rooms/availability) is the busiest part of the app. At the peak, 3.33 searches per second ask PostgreSQL 40 questions each: 133 queries per second. The answers change only when someone books or cancels.

## Decision
Use Redis as a cache-aside for the search endpoint. Key format: `availability:v{version}:{checkIn}:{checkOut}`. TTL: 30 seconds. On successful POST or DELETE, increment the version to invalidate all cached searches.

## Alternatives considered
- **No cache**: Simpler, but the database becomes the bottleneck at peak load.
- **Write-through cache**: More complex; the cache would need to know about every booking immediately.
- **Longer TTL (e.g., 5 minutes)**: Faster, but the stale-cache window is too long for guests who just booked.

## Consequences
+ Searches are 30x faster (1.5 ms vs 50 ms).
+ Database queries drop from 1,000 to 1 per 1,000 searches.
- The cache can be stale for up to 30 seconds if invalidation fails.
- Redis is now a dependency; if it goes down, searches fall back to PostgreSQL (graceful degradation).

## Revisit when
- The hotel adds 1,000+ rooms (the hot-key problem).
- The booking rate increases so much that cache invalidation becomes a bottleneck.
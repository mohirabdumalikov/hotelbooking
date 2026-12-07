# Cache experiment: measuring the search

## No cache (P07 baseline)
- 1,000 searches for 12-14 Nov
- Average: ~50 ms, p95: ~80 ms
- DB queries: 1,000 (one per search)

## Cache-aside, TTL 30 s (P08)
- 1,000 searches for 12-14 Nov
- Average: ~1.5 ms, p95: ~3 ms
- DB queries: 1 (only the first search hit the database)

## Stale result and invalidation
- Search 12-14 Nov: R7 and R8 are free (cached).
- Book R7 for 12-14 Nov: 201 Accepted.
- Search 12-14 Nov again: Only R8 is free.
- The cache was invalidated because the booking incremented `availability:version`.

## Hot key
- If everyone searches 31 Dec-2 Jan, one Redis key serves all requests.
- The bottleneck moves to POST /reservations and PostgreSQL writes.
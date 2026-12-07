# Replica Lag Measurements

## Quiet State
- Primary writes: 0
- Replica lag (bytes): 0
- Replica lag (seconds): 0

## Under Burst of Writes
- Primary writes: 30 concurrent bookings (20 created, 10 conflicts)
- Replica lag (bytes): 0
- Replica lag (seconds): 0 (caught up instantly)

## Experiment: Stopped Replica
- When the replica is stopped, the primary continues to accept writes.
- `sync_state` remains `async`.
- The app does not block; reads simply fall back to the primary.
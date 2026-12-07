from __future__ import annotations

import json
from typing import Any

import redis


class AvailabilityCache:
    def __init__(self, redis_client: redis.Redis) -> None:
        self._redis = redis_client
        self._version = 1

    def _key(self, check_in: str, check_out: str) -> str:
        return f"availability:v{self._version}:{check_in}:{check_out}"

    def get(self, check_in: str, check_out: str) -> dict[str, Any] | None:
        data = self._redis.get(self._key(check_in, check_out))
        if data:
            return json.loads(data)
        return None

    def set(self, check_in: str, check_out: str, data: dict[str, Any], ttl: int = 30) -> None:
        self._redis.setex(self._key(check_in, check_out), ttl, json.dumps(data))

    def invalidate(self) -> None:
        self._version += 1

    @property
    def version(self) -> int:
        return self._version
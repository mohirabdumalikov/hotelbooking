from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol

@dataclass
class KeyClaim:
    reservation_id: str | None
    response_body: str | None
    response_status: int | None

class IdempotencyStore(Protocol):
    def claim(self, key: str, request_hash: str) -> KeyClaim | None: ...
    def record(self, key: str, reservation_id: str, response_body: str, response_status: int) -> None: ...
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

@dataclass(frozen=True)
class Confirmation:
    reservation_id: str
    guest_email: str
    room_number: str
    check_in: date
    check_out: date

class NotificationSender(Protocol):
    def send_confirmation(self, confirmation: Confirmation) -> None: ...

class NotificationCounts:
    def __init__(self) -> None:
        self.enqueued: int = 0
        self.refused: int = 0
        self.completed: int = 0
        self.failed: int = 0
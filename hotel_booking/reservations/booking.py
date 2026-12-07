from __future__ import annotations
import time
from dataclasses import dataclass
from typing import Protocol
from hotel_booking.notifications import Confirmation, NotificationSender
from hotel_booking.reservations.domain import DateRange, Guest, Reservation, ReservationStatus
from hotel_booking.rooms import Room

class OverlapRejected(Exception):
    """Raised by the store when the database rejects an overlapping booking."""
    pass

class NextReservationId(Protocol):
    def next_id(self) -> str: ...

class ReservationStore(Protocol):
    def has_overlap(self, room: Room, stay: DateRange) -> bool: ...
    def save(self, reservation: Reservation) -> None: ...
    def find(self, reservation_id: str) -> Reservation | None: ...
    def count_confirmed(self, room: Room, stay: DateRange) -> int: ...

@dataclass(frozen=True)
class BookingResult:
    outcome: str
    reservation_id: str | None = None
    notification_failed: bool = False
    def __str__(self) -> str:
        return self.outcome if self.reservation_id is None else f"{self.outcome} {self.reservation_id}"

class BookingService:
    def __init__(self, rooms: list[Room], store: ReservationStore, notifications: NotificationSender, id_generator: NextReservationId, slow_step_seconds: float = 0) -> None:
        self.rooms = rooms
        self.store = store
        self.notifications = notifications
        self.id_generator = id_generator
        self.slow_step_seconds = slow_step_seconds

    def find_free_rooms(self, stay: DateRange) -> list[Room]:
        return [room for room in self.rooms if not self.store.has_overlap(room, stay)]

    def reserve(self, guest: Guest, room: Room, stay: DateRange) -> BookingResult:
        if not stay.is_valid():
            return BookingResult("InvalidDates")
        if self.store.has_overlap(room, stay):
            return BookingResult("Unavailable")
        
        time.sleep(self.slow_step_seconds)
        
        reservation_id = self.id_generator.next_id()
        reservation = Reservation(reservation_id, guest, room, stay)
        
        try:
            self.store.save(reservation)
        except OverlapRejected:
            return BookingResult("Unavailable")
            
        try:
            self.notifications.send_confirmation(
                Confirmation(reservation.id, guest.email, room.number, stay.check_in, stay.check_out)
            )
        except Exception:
            return BookingResult("Accepted", reservation.id, notification_failed=True)
        return BookingResult("Accepted", reservation.id)

    def cancel(self, reservation_id: str) -> bool:
        reservation = self.store.find(reservation_id)
        return reservation is not None and reservation.cancel()
        
    def view(self, reservation_id: str) -> Reservation | None:
        return self.store.find(reservation_id)
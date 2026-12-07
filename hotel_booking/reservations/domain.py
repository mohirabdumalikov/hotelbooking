from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from hotel_booking.rooms import Room

@dataclass(frozen=True)
class DateRange:
    check_in: date
    check_out: date
    def is_valid(self) -> bool:
        return self.check_in < self.check_out

@dataclass(frozen=True)
class Guest:
    name: str
    email: str

class ReservationStatus:
    CONFIRMED = "Confirmed"
    CANCELLED = "Cancelled"

@dataclass
class Reservation:
    id: str
    guest: Guest
    room: Room
    stay: DateRange
    status: str = ReservationStatus.CONFIRMED

    def blocks(self, room: Room, stay: DateRange) -> bool:
        return (self.room.number == room.number and 
                self.status == ReservationStatus.CONFIRMED and 
                self.stay.check_in < stay.check_out and 
                self.stay.check_out > stay.check_in)

    def cancel(self) -> bool:
        if self.status == ReservationStatus.CONFIRMED:
            self.status = ReservationStatus.CANCELLED
            return True
        return False
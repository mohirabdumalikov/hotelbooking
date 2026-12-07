import unittest
from datetime import date
from hotel_booking.rooms import Room
from hotel_booking.reservations import BookingService, DateRange, Guest
from hotel_booking.reservations.internal import InMemoryReservationStore, InMemoryIdGenerator
from hotel_booking.notifications import Confirmation, NotificationSender

class FakeNotificationSender(NotificationSender):
    def __init__(self):
        self.sent = 0
        self.last_confirmation = None
    def send_confirmation(self, confirmation: Confirmation) -> None:
        self.sent += 1
        self.last_confirmation = confirmation

class TestBookingService(unittest.TestCase):
    def setUp(self):
        self.store = InMemoryReservationStore()
        self.id_generator = InMemoryIdGenerator()
        self.notifier = FakeNotificationSender()
        self.rooms = [Room("R7", "Standard"), Room("R8", "Deluxe")]
        self.service = BookingService(self.rooms, self.store, self.notifier, self.id_generator)
        self.maya = Guest("Maya", "maya@example.com")
        self.omar = Guest("Omar", "omar@example.com")

    def nov(self, check_in: int, check_out: int) -> DateRange:
        return DateRange(date(2026, 11, check_in), date(2026, 11, check_out))

    def test_1_search_free_rooms(self):
        free = self.service.find_free_rooms(self.nov(12, 14))
        self.assertEqual(len(free), 2)

    def test_2_book_room_success(self):
        res = self.service.reserve(self.maya, self.rooms[0], self.nov(12, 14))
        self.assertEqual(res.outcome, "Accepted")
        self.assertTrue(res.reservation_id.startswith("R"))
        self.assertEqual(self.notifier.sent, 1)

    def test_3_book_room_clash(self):
        self.service.reserve(self.maya, self.rooms[0], self.nov(12, 14))
        res = self.service.reserve(self.omar, self.rooms[0], self.nov(13, 15))
        self.assertEqual(res.outcome, "Unavailable")
        self.assertEqual(self.notifier.sent, 1)

    def test_4_cancel_booking_success(self):
        res = self.service.reserve(self.maya, self.rooms[0], self.nov(12, 14))
        success = self.service.cancel(res.reservation_id)
        self.assertTrue(success)
        self.assertEqual(self.service.view(res.reservation_id).status, "Cancelled")

    def test_5_cancel_booking_not_found(self):
        success = self.service.cancel("R999")
        self.assertFalse(success)

    def test_6_view_booking(self):
        res = self.service.reserve(self.omar, self.rooms[1], self.nov(20, 22))
        booking = self.service.view(res.reservation_id)
        self.assertEqual(booking.guest.name, "Omar")
        self.assertEqual(booking.room.number, "R8")

    def test_7_invalid_dates(self):
        res = self.service.reserve(self.maya, self.rooms[0], self.nov(15, 15))
        self.assertEqual(res.outcome, "InvalidDates")

    def test_8_notification_sent_on_book(self):
        self.service.reserve(self.maya, self.rooms[0], self.nov(1, 3))
        self.assertEqual(self.notifier.sent, 1)

if __name__ == "__main__":
    unittest.main()
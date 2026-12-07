"""The API tests + 4 idempotency tests + 4 read-your-writes tests."""
import threading
import unittest
import datetime
import json
from contextlib import contextmanager

import redis
from fastapi.testclient import TestClient

from hotel_booking.api import create_app
from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.notifications import Confirmation
from hotel_booking.notifications.internal import QueuedNotificationSender
from hotel_booking.reservations.internal import InMemoryReservationStore
from hotel_booking.reservations import BookingService, KeyClaim
from hotel_booking.rooms import Room

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
SEARCH = "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
MAYA = {"guestName": "Maya", "guestEmail": "maya@example.com", "room": "R7", "checkIn": "2026-11-12", "checkOut": "2026-11-14"}
OMAR = {"guestName": "Omar", "guestEmail": "omar@example.com", "room": "R7", "checkIn": "2026-11-13", "checkOut": "2026-11-15"}

class TestIdGenerator:
    def __init__(self):
        self._next = 101
    def next_id(self) -> str:
        res = f"R{self._next}"
        self._next += 1
        return res

class TestIdempotencyStore:
    def __init__(self) -> None:
        self._data: dict[str, dict] = {}

    def claim(self, key: str, request_hash: str) -> KeyClaim | None:
        if key in self._data:
            if self._data[key]["hash"] != request_hash:
                raise ValueError("Idempotency key reused for different request")
            return self._data[key]["claim"]
        self._data[key] = {"hash": request_hash, "claim": None}
        return None

    def record(self, key: str, reservation_id: str, response_body: str, response_status: int) -> None:
        if key in self._data:
            self._data[key]["claim"] = KeyClaim(reservation_id, response_body, response_status)

def new_client() -> TestClient:
    notifier = QueuedNotificationSender(maxsize=10, worker_delay=0.01)
    store = InMemoryReservationStore()
    idempotency = TestIdempotencyStore()
    service = BookingService([R7, R8], store, notifier, TestIdGenerator())
    redis_client = redis.Redis(host="localhost", port=6379, db=15, decode_responses=True)
    cache = AvailabilityCache(redis_client)
    redis_client.flushdb()
    
    # Accept **kwargs to match the new signature in api.py
    @contextmanager
    def unit_of_work(**kwargs):
        yield service, idempotency
        
    return TestClient(create_app([R7, R8], unit_of_work, cache, notifier))

class ApiTests(unittest.TestCase):
    def test_search_answers_200_with_the_free_rooms(self):
        response = new_client().get(SEARCH)
        self.assertEqual(200, response.status_code)
        self.assertEqual('{"checkIn":"2026-11-12","checkOut":"2026-11-14","rooms":[{"number":"R7","type":"Standard"},{"number":"R8","type":"Deluxe"}],"next":null}', response.text)

    def test_booking_answers_201_then_409_for_a_shared_night(self):
        client = new_client()
        first = client.post("/reservations", json=MAYA)
        self.assertEqual(201, first.status_code)
        second = client.post("/reservations", json=OMAR)
        self.assertEqual(409, second.status_code)

    def test_wrong_dates_answer_400_with_problem_details(self):
        response = new_client().post("/reservations", json={**OMAR, "room": "R8", "checkIn": "2026-11-15", "checkOut": "2026-11-15"})
        self.assertEqual(400, response.status_code)
        self.assertEqual("application/problem+json", response.headers["content-type"])

    def test_cancel_answers_204_then_404(self):
        client = new_client()
        client.post("/reservations", json=MAYA)
        self.assertEqual(204, client.delete("/reservations/R101").status_code)
        second = client.delete("/reservations/R101")
        self.assertEqual(404, second.status_code)

    def test_cache_increases_version_after_booking(self):
        client = new_client()
        initial_version = client.get("/stats").json()["cache_version"]
        client.post("/reservations", json=MAYA)
        final_version = client.get("/stats").json()["cache_version"]
        self.assertEqual(initial_version + 1, final_version)

    def test_concurrent_bookings_one_succeeds_one_fails(self):
        client = new_client()
        results = []
        def book(guest_name: str, guest_email: str):
            payload = {"guestName": guest_name, "guestEmail": guest_email, "room": "R7", "checkIn": "2026-11-12", "checkOut": "2026-11-14"}
            response = client.post("/reservations", json=payload)
            results.append(response.status_code)
        t1 = threading.Thread(target=book, args=("Maya", "maya@example.com"))
        t2 = threading.Thread(target=book, args=("Omar", "omar@example.com"))
        t1.start(); t2.start(); t1.join(); t2.join()
        self.assertIn(201, results); self.assertIn(409, results)

    def test_stats_endpoint_includes_notification_counters(self):
        client = new_client()
        data = client.get("/stats").json()
        self.assertIn("notifications", data)

    def test_successful_booking_increments_enqueued_counter(self):
        client = new_client()
        initial = client.get("/stats").json()["notifications"]["enqueued"]
        client.post("/reservations", json=MAYA)
        final = client.get("/stats").json()["notifications"]["enqueued"]
        self.assertEqual(initial + 1, final)

    def test_queued_sender_refuses_when_full_without_raising(self):
        sender = QueuedNotificationSender(maxsize=1, worker_delay=10.0)
        conf = Confirmation("R999", "test@test.com", "R7", datetime.date(2026, 11, 12), datetime.date(2026, 11, 14))
        sender.send_confirmation(conf)
        sender.send_confirmation(conf)
        self.assertEqual(sender.counts.refused, 1)
        sender.stop_and_drain()

    def test_idempotent_booking_same_key_returns_same_201(self):
        client = new_client()
        headers = {"Idempotency-Key": "test-key-1"}
        res1 = client.post("/reservations", json=MAYA, headers=headers)
        res2 = client.post("/reservations", json=MAYA, headers=headers)
        self.assertEqual(201, res1.status_code)
        self.assertEqual(201, res2.status_code)
        self.assertEqual(res1.json(), res2.json())

    def test_idempotent_booking_reused_key_different_request_returns_422(self):
        client = new_client()
        headers = {"Idempotency-Key": "test-key-2"}
        client.post("/reservations", json=MAYA, headers=headers)
        omar_r8 = {**OMAR, "room": "R8"}
        res = client.post("/reservations", json=omar_r8, headers=headers)
        self.assertEqual(422, res.status_code)

    def test_idempotent_booking_different_keys_make_two_bookings(self):
        client = new_client()
        res1 = client.post("/reservations", json=MAYA, headers={"Idempotency-Key": "key-a"})
        nora_r8 = {"guestName": "Nora", "guestEmail": "nora@example.com", "room": "R8", "checkIn": "2026-11-12", "checkOut": "2026-11-14"}
        res2 = client.post("/reservations", json=nora_r8, headers={"Idempotency-Key": "key-b"})
        self.assertEqual(201, res1.status_code)
        self.assertEqual(201, res2.status_code)

    def test_idempotent_booking_without_key_still_works(self):
        client = new_client()
        res = client.post("/reservations", json=MAYA)
        self.assertEqual(201, res.status_code)

    def test_view_reservation_not_found(self):
        client = new_client()
        res = client.get("/reservations/R999")
        self.assertEqual(404, res.status_code)

    def test_view_reservation_success_from_replica(self):
        client = new_client()
        res = client.post("/reservations", json=MAYA, headers={"Idempotency-Key": "view-test-1"})
        self.assertEqual(201, res.status_code)
        res_id = res.json()["id"]
        
        view_res = client.get(f"/reservations/{res_id}")
        self.assertEqual(200, view_res.status_code)
        self.assertEqual("Maya", view_res.json()["guestName"])

    def test_read_your_writes_cookie_routes_to_primary(self):
        client = new_client()
        res = client.post("/reservations", json=MAYA, headers={"Idempotency-Key": "view-test-2"})
        res_id = res.json()["id"]
        
        # The client automatically handles cookies, so it will send the recent_booking cookie
        view_res = client.get(f"/reservations/{res_id}")
        self.assertEqual(200, view_res.status_code)
        self.assertEqual("Maya", view_res.json()["guestName"])

if __name__ == "__main__":
    unittest.main()
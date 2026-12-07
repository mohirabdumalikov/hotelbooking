"""P12 - Hotel booking: read replica and read-your-writes consistency."""
from __future__ import annotations

import os
import sys
import threading
import time
import signal
from contextlib import contextmanager
from datetime import date, timedelta

import redis
import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from hotel_booking.api import create_app
from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.notifications.internal import QueuedNotificationSender
from hotel_booking.reservations import BookingResult, BookingService, DateRange, Guest
from hotel_booking.reservations.internal import (
    InMemoryIdGenerator,
    InMemoryReservationStore,
    PostgresIdGenerator,
    PostgresIdempotencyStore,
    PostgresReservationStore,
)
from hotel_booking.rooms import Room
from hotel_booking.rooms.internal import InMemoryRoomCatalog, PostgresRoomCatalog

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
MAYA = Guest("Maya", "maya@example.com")
OMAR = Guest("Omar", "omar@example.com")
NORA = Guest("Nora", "nora@example.com")

CATALOG = InMemoryRoomCatalog([R7, R8])

def nov(check_in: int, check_out: int) -> DateRange:
    return DateRange(date(2026, 11, check_in), date(2026, 11, check_out))

def names(rooms: list[Room]) -> str:
    return ", ".join(room.number for room in rooms)

def run_demo() -> None:
    store = InMemoryReservationStore()
    notifier = QueuedNotificationSender(maxsize=100, worker_delay=0.01)
    idempotency = type('DummyIdempotency', (), {'claim': lambda *args: None, 'record': lambda *args: None})()
    service = BookingService(CATALOG.all(), store, notifier, InMemoryIdGenerator())
    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Maya books R7 12-14 Nov: {service.reserve(MAYA, R7, nov(12, 14))}")
    print(f"Omar books R7 13-15 Nov: {service.reserve(OMAR, R7, nov(13, 15))}")
    print(f"Nora books R7 14-16 Nov: {service.reserve(NORA, R7, nov(14, 16))}")
    print(f"Omar books R8 15-15 Nov: {service.reserve(OMAR, R8, nov(15, 15))}")
    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Maya cancels R101: {service.cancel('R101')}")
    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Notifications enqueued: {notifier.counts.enqueued}")
    notifier.stop_and_drain()

def run_race() -> None:
    store = InMemoryReservationStore()
    notifier = QueuedNotificationSender(maxsize=100, worker_delay=0.01)
    service = BookingService(CATALOG.all(), store, notifier, InMemoryIdGenerator(), slow_step_seconds=0.5)
    stay = nov(12, 14)
    results: dict[str, BookingResult] = {}
    print("Maya and Omar both book R7 for 12-14 Nov at the same moment...")
    maya_request = threading.Thread(target=lambda: results.update({"Maya": service.reserve(MAYA, R7, stay)}))
    omar_request = threading.Thread(target=lambda: results.update({"Omar": service.reserve(OMAR, R7, stay)}))
    maya_request.start()
    time.sleep(0.1)
    omar_request.start()
    maya_request.join()
    omar_request.join()
    print(f"Maya: {results['Maya']}")
    print(f"Omar: {results['Omar']}")
    confirmed = store.count_confirmed(R7, stay)
    print("Only one guest has R7." if confirmed == 1 else f"Confirmed reservations for R7 on 12-14 Nov: {confirmed}")
    notifier.stop_and_drain()

def run_api() -> None:
    port = int(os.getenv("HOTEL_PORT", "5080"))
    slow_step = float(os.getenv("HOTEL_SLOW_STEP", "0"))
    
    # Primary engine for writes
    primary_engine = create_engine(f"postgresql+psycopg://hotel:hotel@localhost:{os.getenv('HOTEL_DB_PORT', '5432')}/hotel")
    # Replica engine for reads (port 5433)
    replica_engine = create_engine(f"postgresql+psycopg://hotel:hotel@localhost:5433/hotel")
    
    rooms = PostgresRoomCatalog(primary_engine).all()
    notifier = QueuedNotificationSender(maxsize=100, worker_delay=0.1)
    redis_client = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)
    cache = AvailabilityCache(redis_client)

    @contextmanager
    def unit_of_work(primary: bool = True):
        engine = primary_engine if primary else replica_engine
        with Session(engine) as session:
            store = PostgresReservationStore(session, rooms)
            idempotency = PostgresIdempotencyStore(session)
            id_gen = PostgresIdGenerator(session)
            service = BookingService(rooms, store, notifier, id_gen, slow_step_seconds=slow_step)
            try:
                yield service, idempotency
                if primary:
                    store.save_changes()
            except Exception:
                session.rollback()
                raise

    app = create_app(rooms, unit_of_work, cache, notifier)
    
    def shutdown_handler(signum, frame):
        print("\nShutting down, draining notification queue...")
        notifier.stop_and_drain()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)

    print(f"Starting API on http://localhost:{port} ...")
    uvicorn.run(app, host="localhost", port=port, log_level="warning")

if __name__ == "__main__":
    if "--race" in sys.argv:
        run_race()
    elif "--demo" in sys.argv:
        run_demo()
    else:
        run_api()
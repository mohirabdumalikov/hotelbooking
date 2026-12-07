"""The HTTP API: endpoints that turn HTTP requests into BookingService calls and back."""
from __future__ import annotations

import hashlib
import json
import re
from contextlib import AbstractContextManager
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Tuple

from fastapi import Body, Cookie, FastAPI, Header, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from hotel_booking.notifications import NotificationCounts
from hotel_booking.reservations import BookingResult, BookingService, DateRange, Guest, IdempotencyStore
from hotel_booking.rooms import Room

UnitOfWork = Callable[..., AbstractContextManager[Tuple[BookingService, IdempotencyStore]]]

FIELDS = ("guestName", "guestEmail", "room", "checkIn", "checkOut")
BODY_DETAIL = "The body must be JSON with guestName, guestEmail, room, checkIn and checkOut."
DATE_DETAIL = "checkIn and checkOut must be dates such as 2026-11-12."

query_count = 0

def problem(status: int, title: str, detail: str) -> JSONResponse:
    return JSONResponse({"title": title, "status": status, "detail": detail}, status,
                        media_type="application/problem+json")

def parse_date(text: Any) -> date | None:
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None

def to_http(result: BookingResult) -> JSONResponse:
    if result.outcome == "Accepted":
        return JSONResponse({"id": result.reservation_id, "status": "Confirmed",
                             "notificationFailed": result.notification_failed}, 201)
    if result.outcome == "Unavailable":
        return problem(409, "Unavailable", "The room is booked for at least one night of this stay.")
    return problem(400, "InvalidDates", "checkOut must be after checkIn.")

def create_app(rooms: list[Room], unit_of_work: UnitOfWork, cache, notifier) -> FastAPI:
    global query_count
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.exception_handler(RequestValidationError)
    def not_json(request, error) -> JSONResponse:
        return problem(400, "InvalidRequest", BODY_DETAIL)

    @app.get("/openapi.yaml")
    def contract() -> Response:
        return Response(Path("docs/openapi.yaml").read_text(encoding="utf-8"), media_type="application/yaml")

    @app.get("/stats")
    def stats() -> JSONResponse:
        counts = notifier.counts if hasattr(notifier, 'counts') else NotificationCounts()
        return JSONResponse({
            "queries": query_count, 
            "cache_version": cache.version,
            "notifications": {
                "enqueued": counts.enqueued,
                "refused": counts.refused,
                "completed": counts.completed,
                "failed": counts.failed,
            }
        })

    @app.get("/rooms/availability")
    def find_free_rooms(checkIn: str = "", checkOut: str = "", limit: str = "20", after: str = "") -> JSONResponse:
        global query_count
        check_in, check_out = parse_date(checkIn), parse_date(checkOut)
        if check_in is None or check_out is None:
            return problem(400, "InvalidDates", DATE_DETAIL)
        stay = DateRange(check_in, check_out)
        if not stay.is_valid():
            return problem(400, "InvalidDates", "checkOut must be after checkIn.")
        if not re.fullmatch(r"[0-9]{1,3}", limit) or not 1 <= int(limit) <= 100:
            return problem(400, "InvalidRequest", "limit must be a whole number from 1 to 100.")

        cached = cache.get(checkIn, checkOut)
        if cached:
            return JSONResponse(cached)

        # READ FROM REPLICA (primary=False)
        with unit_of_work(primary=False) as (service, idempotency):
            free = service.find_free_rooms(stay)
            query_count += 1
        
        rest = sorted((room for room in free if room.number > after), key=lambda room: room.number)
        page = rest[:int(limit)]
        response_data = {
            "checkIn": checkIn, "checkOut": checkOut,
            "rooms": [{"number": room.number, "type": room.type} for room in page],
            "next": page[-1].number if len(rest) > len(page) else None,
        }
        
        cache.set(checkIn, checkOut, response_data, ttl=30)
        return JSONResponse(response_data)

    @app.post("/reservations")
    def reserve(
        body: Any = Body(None), 
        idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
        response: Response = None
    ) -> JSONResponse:
        if not isinstance(body, dict) or not all(isinstance(body.get(field), str) and body[field] for field in FIELDS):
            return problem(400, "InvalidRequest", BODY_DETAIL)
        
        request_hash = hashlib.md5(json.dumps(body, sort_keys=True).encode()).hexdigest()
        
        # WRITE TO PRIMARY (primary=True)
        with unit_of_work(primary=True) as (service, idempotency):
            if idempotency_key:
                try:
                    claim = idempotency.claim(idempotency_key, request_hash)
                except ValueError:
                    return problem(422, "UnprocessableEntity", "Idempotency key reused for different request")
                
                if claim and claim.response_status:
                    return JSONResponse(json.loads(claim.response_body), status_code=claim.response_status)
            
            check_in, check_out = parse_date(body["checkIn"]), parse_date(body["checkOut"])
            if check_in is None or check_out is None:
                return problem(400, "InvalidDates", DATE_DETAIL)
            room = next((room for room in rooms if room.number == body["room"]), None)
            if room is None:
                return problem(400, "UnknownRoom", f"There is no room {body['room']}.")

            result = service.reserve(Guest(body["guestName"], body["guestEmail"]), room, DateRange(check_in, check_out))
            response_obj = to_http(result)
            
            if idempotency_key:
                body_str = response_obj.body.decode() if isinstance(response_obj.body, bytes) else str(response_obj.body)
                idempotency.record(idempotency_key, result.reservation_id or "", body_str, response_obj.status_code)
            
        if result.outcome == "Accepted":
            cache.invalidate()
            # Set a cookie for read-your-writes consistency (valid for 5 seconds)
            response.set_cookie(key="recent_booking", value=result.reservation_id, max_age=5)
            
        return response_obj

    @app.delete("/reservations/{reservation_id}")
    def cancel(reservation_id: str, response: Response = None) -> Response:
        # WRITE TO PRIMARY (primary=True)
        with unit_of_work(primary=True) as (service, idempotency):
            cancelled = service.cancel(reservation_id)
        if not cancelled:
            return problem(404, "NotFound", f"There is no confirmed reservation {reservation_id}.")
        
        cache.invalidate()
        response.set_cookie(key="recent_booking", value=reservation_id, max_age=5)
        return Response(status_code=204)

    @app.get("/reservations/{reservation_id}")
    def view_reservation(reservation_id: str, recent_booking: str | None = Cookie(None)) -> JSONResponse:
        # READ-YOUR-WRITES: If the user just made this booking, read from PRIMARY
        use_primary = (recent_booking == reservation_id)
        
        with unit_of_work(primary=use_primary) as (service, idempotency):
            reservation = service.view(reservation_id)
            
        if reservation is None:
            return problem(404, "NotFound", f"There is no confirmed reservation {reservation_id}.")
            
        return JSONResponse({
            "id": reservation.id,
            "guestName": reservation.guest.name,
            "guestEmail": reservation.guest.email,
            "room": reservation.room.number,
            "checkIn": reservation.stay.check_in.isoformat(),
            "checkOut": reservation.stay.check_out.isoformat(),
            "status": reservation.status
        })

    return app
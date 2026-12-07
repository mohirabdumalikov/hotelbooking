import httpx
import concurrent.futures

def book(i: int) -> int:
    # Vary the dates so the database accepts multiple bookings
    day = (i % 20) + 1
    payload = {
        "guestName": f"Guest{i}",
        "guestEmail": f"guest{i}@example.com",
        "room": "R7",
        "checkIn": f"2026-12-{day:02d}",
        "checkOut": f"2026-12-{day+1:02d}"
    }
    try:
        response = httpx.post("http://localhost:5080/reservations", json=payload)
        return response.status_code
    except Exception:
        return 0

def main():
    print("Bursting 30 bookings for R7 on different dates...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=30) as executor:
        results = list(executor.map(book, range(30)))
    
    success = sum(1 for r in results if r == 201)
    conflict = sum(1 for r in results if r == 409)
    print(f"Results: {success} x 201 Created, {conflict} x 409 Conflict")
    
    stats = httpx.get("http://localhost:5080/stats").json()
    print(f"Notification Stats: {stats['notifications']}")

if __name__ == "__main__":
    main()
import httpx
import threading

def book(guest_name: str, guest_email: str, room: str, check_in: str, check_out: str, port: int = 5080) -> None:
    url = f"http://localhost:{port}/reservations"
    payload = {
        "guestName": guest_name,
        "guestEmail": guest_email,
        "room": room,
        "checkIn": check_in,
        "checkOut": check_out
    }
    try:
        response = httpx.post(url, json=payload)
        print(f"{guest_name}: {response.status_code} {response.text.strip()}")
    except Exception as e:
        print(f"{guest_name}: Error {e}")

def main() -> None:
    print("Racing two bookings for R7 on 2026-11-12 to 2026-11-14...")
    # We simulate two instances by targeting two different ports (5080 and 5081)
    # For a single-instance test, just change both to 5080
    t1 = threading.Thread(target=book, args=("Maya", "maya@example.com", "R7", "2026-11-12", "2026-11-14", 5080))
    t2 = threading.Thread(target=book, args=("Omar", "omar@example.com", "R7", "2026-11-12", "2026-11-14", 5080))
    
    t1.start()
    t2.start()
    t1.join()
    t2.join()

if __name__ == "__main__":
    main()
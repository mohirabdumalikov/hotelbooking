import time
import httpx

def measure():
    url = "http://localhost:5080"
    
    # Get initial stats
    initial_stats = httpx.get(f"{url}/stats").json()
    initial_queries = initial_stats["queries"]
    
    # Warm up
    httpx.get(f"{url}/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14")
    
    times = []
    for _ in range(1000):
        start = time.perf_counter()
        httpx.get(f"{url}/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14")
        end = time.perf_counter()
        times.append((end - start) * 1000) # ms
        
    final_stats = httpx.get(f"{url}/stats").json()
    final_queries = final_stats["queries"]
    
    times.sort()
    avg = sum(times) / len(times)
    p95 = times[int(len(times) * 0.95)]
    
    print(f"Measurements for 1,000 searches:")
    print(f"  Average: {avg:.2f} ms")
    print(f"  p95:     {p95:.2f} ms")
    print(f"  Total:   {sum(times):.2f} ms")
    print(f"  DB Queries made during test: {final_queries - initial_queries}")

if __name__ == "__main__":
    measure()
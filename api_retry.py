import time
import random
import httpx

def retry_request(client: httpx.Client, method: str, url: str, **kwargs) -> httpx.Response:
    deadline = time.time() + 5.0  # 5 seconds deadline
    attempt = 0
    base_delay = 0.1
    
    while time.time() < deadline:
        attempt += 1
        try:
            return client.request(method, url, **kwargs)
        except httpx.RequestError:
            if time.time() + base_delay >= deadline:
                raise
            # Full jitter: random delay between 0 and base_delay * 2^attempt
            delay = random.uniform(0, min(base_delay * (2 ** attempt), 2.0))
            time.sleep(delay)
            
    raise httpx.RequestError("Deadline exceeded")
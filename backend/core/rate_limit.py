"""Single-process rate limiter for local demo; use Redis/shared gateway in production."""
import time
import threading
from collections import defaultdict, deque
from fastapi import HTTPException, Request
_lock = threading.Lock()
_counters = defaultdict(deque)

def rate_limit(bucket: str, limit: int, window_seconds: int):
    def check(request: Request):
        # Do not trust arbitrary x-forwarded-for headers outside a configured proxy.
        ip = request.client.host if request.client else 'unknown'
        key = (bucket, ip)
        now = time.monotonic()
        with _lock:
            times = _counters[key]
            while times and times[0] <= now-window_seconds:
                times.popleft()
            if len(times) >= limit:
                raise HTTPException(429, detail='Quá nhiều yêu cầu, vui lòng thử lại sau')
            times.append(now)
    return check

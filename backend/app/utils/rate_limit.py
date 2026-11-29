"""Per-user sliding window, in memory. Right for one instance; use Redis to scale out."""
import time
from collections import defaultdict, deque

from app.utils.errors import ApiError

_hits: dict[str, deque] = defaultdict(deque)


def check(user_id: str, action: str, limit: int, seconds: int = 60) -> None:
    now, hits = time.monotonic(), _hits[f"{action}:{user_id}"]
    while hits and now - hits[0] > seconds:
        hits.popleft()
    if len(hits) >= limit:
        raise ApiError(429, "rate_limited", "Too many requests. Wait a minute and try again.")
    hits.append(now)

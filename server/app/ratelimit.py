"""A small in-memory rate limiter: "at most N hits per key in the last W seconds".

Counts live in this process only. With several server processes each one limits on its own, so the real
limit is N times the process count. That is still enough to stop key guessing and login hammering.
"""

import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._last_sweep = time.monotonic()

    def count(self, key: str, window: float) -> int:
        """How many hits `key` has had in the last `window` seconds."""
        with self._lock:
            return len(self._recent(key, window))

    def hit(self, key: str, window: float) -> int:
        """Record a hit and return how many `key` has now had in the window."""
        with self._lock:
            recent = self._recent(key, window)
            recent.append(time.monotonic())
            self._sweep(window)
            return len(recent)

    def _recent(self, key: str, window: float) -> deque[float]:
        hits = self._hits.setdefault(key, deque())
        cutoff = time.monotonic() - window
        while hits and hits[0] < cutoff:
            hits.popleft()
        return hits

    def _sweep(self, window: float) -> None:
        """Forget keys that went quiet, so the dictionary cannot grow forever."""
        if time.monotonic() - self._last_sweep < 60:
            return
        self._last_sweep = time.monotonic()
        cutoff = time.monotonic() - max(window, 60)
        for key in [k for k, hits in self._hits.items() if not hits or hits[-1] < cutoff]:
            del self._hits[key]

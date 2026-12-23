"""A small shared limit that protects the API quota of a public demo."""

import time
from collections import deque


class RateLimiter:
    def __init__(self, per_minute: int, per_day: int, clock=time.monotonic) -> None:
        self.per_minute = per_minute
        self.per_day = per_day
        self.clock = clock
        self.calls: deque[float] = deque()

    def allow(self) -> bool:
        now = self.clock()
        while self.calls and now - self.calls[0] >= 86_400:
            self.calls.popleft()
        last_minute = sum(now - call < 60 for call in self.calls)
        if last_minute >= self.per_minute or len(self.calls) >= self.per_day:
            return False
        self.calls.append(now)
        return True

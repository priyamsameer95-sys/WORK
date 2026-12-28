"""Bound origin work on public search cache misses. State is per warm process."""
from collections import OrderedDict, deque
from ipaddress import ip_address
from math import ceil
from threading import Lock
from time import monotonic


class Window:
    def __init__(self, limit=60, seconds=60, capacity=4096):
        self.limit, self.seconds, self.capacity = limit, seconds, capacity
        self.visits: OrderedDict[str, deque[float]] = OrderedDict()
        self.lock = Lock()

    def retry_after(self, address):
        try:
            key = str(ip_address(address))
        except ValueError:
            key = "unknown"
        with self.lock:
            now = monotonic()
            hits = self.visits.setdefault(key, deque())
            self.visits.move_to_end(key)
            if len(self.visits) > self.capacity:
                self.visits.popitem(last=False)
            while hits and hits[0] <= now - self.seconds:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(1, ceil(hits[0] + self.seconds - now))
            hits.append(now)
            return 0


search_limit = Window()

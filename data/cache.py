import time
from datetime import datetime, timedelta


class DataCache:
    def __init__(self, ttl_seconds=300):
        self._cache = {}
        self._ttl = ttl_seconds

    def get(self, key):
        if key in self._cache:
            entry = self._cache[key]
            if time.time() - entry["time"] < self._ttl:
                return entry["data"]
            del self._cache[key]
        return None

    def set(self, key, data):
        self._cache[key] = {"data": data, "time": time.time()}

    def clear(self):
        self._cache.clear()


cache = DataCache(ttl_seconds=60)

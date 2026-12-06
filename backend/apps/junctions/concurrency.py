import threading
from contextlib import contextmanager
from typing import Iterator


class JunctionLockManager:
    """Process-local per-junction reentrant lock registry to serialize state mutations."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._locks: dict[str, threading.RLock] = {}

    def get_lock(self, junction_id: str) -> threading.RLock:
        with self._guard:
            if junction_id not in self._locks:
                self._locks[junction_id] = threading.RLock()
            return self._locks[junction_id]

    @contextmanager
    def acquire(self, junction_id: str) -> Iterator[None]:
        lock = self.get_lock(junction_id)
        lock.acquire()
        try:
            yield
        finally:
            lock.release()


junction_lock_manager = JunctionLockManager()

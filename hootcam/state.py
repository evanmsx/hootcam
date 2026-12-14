"""Small state containers shared by the camera thread and the web requests."""

import copy
import threading


class LiveState:
    """A dictionary that can be read without a lock and replaced in one step.

    The capture thread reads :attr:`data` on every frame. Update methods build
    a new dictionary and swap it in, so a reader never sees a half-applied
    change and never has to wait for a lock.
    """

    def __init__(self, data=None):
        self._lock = threading.Lock()
        self._data = copy.deepcopy(dict(data or {}))

    @property
    def data(self):
        return self._data

    def get(self, key, default=None):
        return self._data.get(key, default)

    def update(self, patch):
        """Merge a validated patch and return the new state."""
        with self._lock:
            merged = copy.deepcopy(self._data)
            merged.update(copy.deepcopy(patch))
            self._data = merged
            return merged

    def replace(self, data):
        with self._lock:
            self._data = copy.deepcopy(dict(data or {}))
            return self._data

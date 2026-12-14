"""The Roost: a short visual memory of the session.

Every few seconds HootCam keeps one frame, a thumbnail and the room light at
that moment. The page turns this into a film strip you can look back through.
A frame you like can be kept as a real photo in the media folder.

The buffer lives in memory only. It is bounded, so a long session cannot grow
without limit, and it never writes to disk unless you keep a frame.
"""

import threading
import time

import cv2

DEFAULT_INTERVAL = 5.0
DEFAULT_MAX_ITEMS = 72
THUMB_WIDTH = 240


class RoostBuffer:
    def __init__(self, interval=DEFAULT_INTERVAL, max_items=DEFAULT_MAX_ITEMS,
                 quality=72, clock=time.time):
        self.interval = float(interval)
        self.max_items = int(max_items)
        self.quality = int(quality)
        self._clock = clock
        self._lock = threading.Lock()
        self._items = []
        self._next_id = 1
        self._last_at = -float("inf")
        self._size = (0, 0)

    # -- capture -----------------------------------------------------------
    def capture(self, frame, brightness=0.0, faces=0, now=None):
        """Keep one frame if the interval has passed. True when it did."""
        now = self._clock() if now is None else now
        if frame is None:
            return False
        with self._lock:
            if now - self._last_at < self.interval:
                return False
            self._last_at = now

        ok, buffer = cv2.imencode(
            ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), self.quality]
        )
        if not ok:
            return False
        height, width = frame.shape[:2]
        thumb = self._thumbnail(frame)

        with self._lock:
            item = {
                "id": self._next_id,
                "time": float(now),
                "brightness": round(float(brightness or 0.0), 1),
                "faces": int(faces or 0),
                "jpeg": buffer.tobytes(),
                "thumb": thumb,
            }
            self._items.append(item)
            self._next_id += 1
            self._size = (int(width), int(height))
            if len(self._items) > self.max_items:
                self._items = self._items[-self.max_items:]
        return True

    @staticmethod
    def _thumbnail(frame):
        height, width = frame.shape[:2]
        if width > THUMB_WIDTH:
            scale = THUMB_WIDTH / float(width)
            small = cv2.resize(
                frame,
                (THUMB_WIDTH, max(1, int(height * scale))),
                interpolation=cv2.INTER_AREA,
            )
        else:
            small = frame
        ok, buffer = cv2.imencode(
            ".jpg", small, [int(cv2.IMWRITE_JPEG_QUALITY), 68]
        )
        return buffer.tobytes() if ok else b""

    # -- reads -------------------------------------------------------------
    def items(self):
        """Frame metadata, oldest first. No image bytes."""
        with self._lock:
            return [
                {
                    "id": item["id"],
                    "time": item["time"],
                    "brightness": item["brightness"],
                    "faces": item["faces"],
                }
                for item in self._items
            ]

    def count(self):
        with self._lock:
            return len(self._items)

    def get(self, item_id, thumb=True):
        with self._lock:
            for item in self._items:
                if item["id"] == int(item_id):
                    return item["thumb"] if thumb else item["jpeg"]
        return None

    def size(self):
        with self._lock:
            return self._size

    # -- keeping a moment --------------------------------------------------
    def keep(self, item_id, library):
        """Write one frame into the media folder. Returns its gallery item."""
        with self._lock:
            found = None
            for item in self._items:
                if item["id"] == int(item_id):
                    found = dict(item)
                    break
            width, height = self._size
        if found is None or not found["jpeg"]:
            return None
        return library.save_bytes(
            found["jpeg"], prefix="moment", size=(width, height)
        )

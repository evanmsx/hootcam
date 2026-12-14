"""Write the live picture to an AVI file in a background thread.

The capture thread only puts a frame in a short queue, so a slow disk never
stalls the camera. When the queue is full frames are dropped and counted, and
the count is reported in the interface.

The file is WebM with VP8 video when the OpenCV build can write it, because
Edge, Chrome and Firefox play that in the gallery. When no browser codec is
available the recorder falls back to MJPG inside AVI, which VLC plays but a
browser cannot show.
"""

import collections
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2

MAX_QUEUE = 30
MAX_SECONDS = 1800.0

# Tried in order. The first one OpenCV accepts is used.
CODECS = (
    ("VP80", ".webm"),
    ("VP90", ".webm"),
    ("MJPG", ".avi"),
)


class Recorder:
    """One recording session: open the file, take frames, close the file."""

    def __init__(self, folder, size, fps):
        self.folder = Path(folder)
        self.width = int(size[0])
        self.height = int(size[1])
        self.fps = float(fps or 24)
        self._writer = None
        self._thread = None
        self._lock = threading.Lock()
        self._wake = threading.Condition(self._lock)
        self._frames = collections.deque()
        self._stop = threading.Event()
        self._name = None
        self._codec = None
        self._error = None
        self._written = 0
        self._dropped = 0
        self._started_at = None
        self._duration = 0.0

    # -- state -------------------------------------------------------------
    @property
    def error(self):
        return self._error

    @property
    def active(self):
        return bool(
            self._writer is not None
            and self._thread is not None
            and self._thread.is_alive()
            and not self._error
        )

    @property
    def limit_reached(self):
        with self._lock:
            started = self._started_at
        return started is not None and time.monotonic() - started >= MAX_SECONDS

    def info(self):
        with self._lock:
            started = self._started_at
            seconds = self._duration
            if started is not None and self.active:
                seconds = time.monotonic() - started
            return {
                "active": self.active,
                "name": self._name,
                "seconds": round(max(0.0, seconds), 1),
                "frames": self._written,
                "dropped": self._dropped,
                "fps": self.fps,
                "codec": self._codec,
                "limit_seconds": MAX_SECONDS,
            }

    # -- lifecycle ---------------------------------------------------------
    def start(self):
        if self.active:
            return True
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self._error = "Cannot create the media folder: {0}".format(exc)
            return False

        writer = self._open_writer()
        if writer is None:
            self._error = "Cannot start a video writer in {0}.".format(self.folder)
            return False

        self._writer = writer
        self._error = None
        self._written = 0
        self._dropped = 0
        self._duration = 0.0
        with self._wake:
            self._frames.clear()
            self._started_at = time.monotonic()
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="hootcam-recorder", daemon=True
        )
        self._thread.start()
        return True

    def submit(self, frame):
        """Queue one frame. Never blocks the capture thread."""
        if self._writer is None or frame is None:
            return
        with self._wake:
            if len(self._frames) >= MAX_QUEUE:
                self._dropped += 1
                return
            self._frames.append(frame)
            self._wake.notify()

    def stop(self):
        """Stop the writer, close the file, and return the final numbers."""
        with self._wake:
            self._stop.set()
            self._wake.notify_all()
        thread, self._thread = self._thread, None
        if thread is not None and thread.is_alive():
            thread.join(timeout=3.0)
        writer, self._writer = self._writer, None
        if writer is not None:
            writer.release()
        with self._lock:
            if self._started_at is not None:
                self._duration = time.monotonic() - self._started_at
                self._started_at = None
        return self.info()

    def _open_writer(self):
        for fourcc, suffix in CODECS:
            name = self._unique_name(suffix)
            path = self.folder / name
            writer = cv2.VideoWriter(
                str(path),
                cv2.VideoWriter_fourcc(*fourcc),
                self.fps,
                (self.width, self.height),
            )
            if writer.isOpened():
                self._name = name
                self._codec = fourcc
                return writer
            writer.release()
            try:
                path.unlink()
            except OSError:
                pass
        return None

    def _unique_name(self, suffix):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        base = "hootcam-{0}".format(stamp)
        name = base + suffix
        counter = 1
        while (self.folder / name).exists():
            counter += 1
            name = "{0}-{1}{2}".format(base, counter, suffix)
        return name

    def _run(self):
        while True:
            frame = None
            with self._wake:
                if not self._frames:
                    if self._stop.is_set():
                        return
                    self._wake.wait(timeout=0.2)
                if self._frames:
                    frame = self._frames.popleft()
                elif self._stop.is_set():
                    return
            if frame is None:
                continue
            try:
                self._writer.write(frame)
                self._written += 1
            except Exception as exc:  # keep the camera alive, report the reason
                self._error = "Video writing failed: {0}".format(exc)
                return

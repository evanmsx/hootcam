"""Own the single shared camera for the whole process."""

import threading
import time

from ..processing.pipeline import Pipeline
from .stream import CameraStream


class CameraManager:
    """Create one CameraStream on first use and share it with every viewer.

    The camera stops again after IDLE_TIMEOUT seconds without a request and
    without a connected viewer, so a closed tab does not keep the camera on.
    """

    def __init__(self, config, pipeline_factory=Pipeline, clock=time.monotonic):
        self._config = dict(config)
        self._pipeline_factory = pipeline_factory
        self._clock = clock
        self._idle_timeout = float(self._config.get("IDLE_TIMEOUT") or 0)
        self._camera = None
        self._last_use = 0.0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._janitor = None

    def get(self):
        with self._lock:
            self._last_use = self._clock()
            if self._camera is None:
                self._camera = self._create()
            camera = self._camera
        self._start_janitor()
        return camera

    def _create(self):
        config = self._config
        width, height = config["RESOLUTION"]
        pipeline = self._pipeline_factory(
            confidence=config["DETECTION_CONFIDENCE"],
            max_side=config["DETECTION_MAX_SIDE"],
        )
        camera = CameraStream(
            source=config["CAMERA_SOURCE"],
            pipeline=pipeline,
            width=width,
            height=height,
            fps=config["TARGET_FPS"],
            jpeg_quality=config["JPEG_QUALITY"],
            max_failures=config["MAX_READ_FAILURES"],
        )
        camera.start()
        return camera

    @property
    def active(self):
        with self._lock:
            return self._camera is not None

    def close_if_idle(self):
        """Stop the camera when nobody used it for a while. True if it stopped."""
        with self._lock:
            camera = self._camera
            if camera is None or self._idle_timeout <= 0:
                return False
            if camera.viewers > 0:
                return False
            if self._clock() - self._last_use < self._idle_timeout:
                return False
            self._camera = None
        camera.close()
        return True

    def close(self):
        """Stop the idle watcher and the camera. Safe to call more than once."""
        self._stop.set()
        janitor, self._janitor = self._janitor, None
        if janitor is not None and janitor.is_alive():
            janitor.join(timeout=1.0)
        with self._lock:
            camera, self._camera = self._camera, None
        if camera is not None:
            camera.close()

    def _start_janitor(self):
        if self._idle_timeout <= 0:
            return
        with self._lock:
            if self._janitor is not None:
                return
            self._stop.clear()
            self._janitor = threading.Thread(
                target=self._watch, name="hootcam-idle", daemon=True
            )
            self._janitor.start()

    def _watch(self):
        interval = min(1.0, max(0.1, self._idle_timeout / 4.0))
        while not self._stop.wait(interval):
            self.close_if_idle()

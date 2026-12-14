"""Own the single shared camera for the whole process."""

import threading

from ..processing.pipeline import Pipeline
from .stream import CameraStream


class CameraManager:
    """Create one CameraStream on first use and share it with every viewer."""

    def __init__(self, config):
        self._config = dict(config)
        self._camera = None
        self._lock = threading.Lock()

    def get(self):
        with self._lock:
            if self._camera is None:
                config = self._config
                width, height = config["RESOLUTION"]
                pipeline = Pipeline(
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
                self._camera = camera
            return self._camera

    def close(self):
        """Stop the stream and forget it, so a later request can open it again."""
        with self._lock:
            camera, self._camera = self._camera, None
        if camera is not None:
            camera.close()

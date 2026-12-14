"""One capture thread that shares JPEG frames with every viewer."""

import threading
import time

import cv2

from ..processing.metrics import PerformanceMonitor
from .source import open_source


class CameraStream:
    """Read a source in a background thread and share the latest JPEG frame.

    One capture is shared by all viewers, so a second browser does not open
    the device again. close() stops the thread and releases the device.
    """

    def __init__(self, source, pipeline, width, height, fps, jpeg_quality,
                 max_failures=30, monitor=None):
        self.source = source
        self.pipeline = pipeline
        self.width = width
        self.height = height
        self.fps = fps
        self.jpeg_quality = jpeg_quality
        self.max_failures = max_failures
        self.monitor = monitor or PerformanceMonitor()

        self._capture = None
        self._kind = "camera"
        self._size = (width, height)
        self._source_fps = float(fps or 0)
        self._thread = None
        self._stop = threading.Event()
        self._condition = threading.Condition()
        self._jpeg = None
        self._frame_id = 0
        self._error = None
        self._stats = {"faces": 0, "pose": False}
        self._viewers = 0

    # -- lifecycle ---------------------------------------------------------
    def start(self):
        """Open the source and start the reader thread. False if it failed."""
        self._capture, self._kind, error = open_source(
            self.source, self.width, self.height, self.fps
        )
        if self._capture is None:
            self._set_error(error)
            return False
        self._size = self._read_size()
        self._source_fps = self._read_source_fps()
        self._thread = threading.Thread(
            target=self._run, name="hootcam-camera", daemon=True
        )
        self._thread.start()
        return True

    def _read_size(self):
        """Return the size the device really gives us, not the one we asked for."""
        try:
            width = int(self._capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            height = int(self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        except Exception:
            width = height = 0
        if width > 0 and height > 0:
            return (width, height)
        return (self.width, self.height)

    def _read_source_fps(self):
        try:
            value = float(self._capture.get(cv2.CAP_PROP_FPS) or 0)
        except Exception:
            value = 0.0
        return value if value > 0 else float(self.fps or 0)

    def _run(self):
        frame_interval = 1.0 / max(1, int(self.fps or 24))
        failures = 0
        try:
            with self.pipeline:
                while not self._stop.is_set():
                    started = time.perf_counter()
                    ok, frame = self._capture.read()
                    if not ok or frame is None:
                        if self._kind == "file":
                            # Rewind a test or demo clip instead of stopping.
                            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                            time.sleep(0.05)
                            continue
                        failures += 1
                        if failures >= self.max_failures:
                            self._set_error(
                                "The camera stopped sending frames. Check the "
                                "connection and reload the page."
                            )
                            return
                        time.sleep(0.1)
                        continue
                    failures = 0
                    self.monitor.record_capture()

                    frame, stats = self.pipeline.process(frame)
                    encoded, jpeg = cv2.imencode(
                        ".jpg",
                        frame,
                        [int(cv2.IMWRITE_JPEG_QUALITY), int(self.jpeg_quality)],
                    )
                    if not encoded:
                        continue
                    duration = time.perf_counter() - started
                    self.monitor.record_frame(duration, frame_interval)

                    with self._condition:
                        self._jpeg = jpeg.tobytes()
                        self._frame_id += 1
                        self._stats = stats
                        self._condition.notify_all()

                    remaining = frame_interval - (time.perf_counter() - started)
                    if remaining > 0:
                        time.sleep(remaining)
        except Exception as exc:  # keep the server alive and report the reason
            self._set_error("Video processing failed: {0}".format(exc))
        finally:
            self._release()

    def close(self):
        """Stop the reader thread and release the device."""
        self._stop.set()
        with self._condition:
            self._condition.notify_all()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._release()

    def _release(self):
        capture, self._capture = self._capture, None
        if capture is not None:
            capture.release()

    def _set_error(self, message):
        with self._condition:
            self._error = message
            self._condition.notify_all()

    # -- state -------------------------------------------------------------
    @property
    def error(self):
        with self._condition:
            return self._error

    @property
    def viewers(self):
        with self._condition:
            return self._viewers

    def status(self):
        performance = self.monitor.snapshot(self._source_fps)
        with self._condition:
            return {
                "running": bool(
                    self._thread is not None
                    and self._thread.is_alive()
                    and not self._error
                ),
                "fps": performance["detection_fps"],
                "faces": self._stats["faces"],
                "pose": self._stats["pose"],
                "error": self._error,
                "source": str(self.source),
                "source_kind": self._kind,
                "resolution": list(self._size),
                "viewers": self._viewers,
                "performance": performance,
            }

    # -- streaming ---------------------------------------------------------
    def frames(self):
        """Yield JPEG frames as an MJPEG stream body."""
        with self._condition:
            self._viewers += 1
        last_id = -1
        try:
            while not self._stop.is_set():
                with self._condition:
                    self._condition.wait_for(
                        lambda: self._frame_id != last_id
                        or self._error
                        or self._stop.is_set(),
                        timeout=5.0,
                    )
                    if self._stop.is_set():
                        return
                    if self._error:
                        return
                    if self._jpeg is None or self._frame_id == last_id:
                        continue
                    last_id = self._frame_id
                    jpeg = self._jpeg

                header = (
                    b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
                    % len(jpeg)
                )
                yield header + jpeg + b"\r\n"
        finally:
            with self._condition:
                self._viewers -= 1

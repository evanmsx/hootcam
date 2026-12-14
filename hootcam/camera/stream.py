"""One capture thread that shares JPEG frames with every viewer."""

import threading
import time

import cv2

from ..processing.effects import EffectRenderer
from ..processing.looks import LookAnimator
from ..processing.metrics import PerformanceMonitor
from ..tracking.perch import EMPTY as PERCH_EMPTY, perch_guidance
from .source import open_source


class CameraStream:
    """Read a source in a background thread and share the latest JPEG frame.

    One capture is shared by all viewers, so a second browser does not open
    the device again. Effects, detection, the snapshot buffer and the video
    recorder all run inside this one thread, so the live picture and the saved
    files show exactly the same image.
    """

    def __init__(self, source, pipeline, width, height, fps, jpeg_quality,
                 max_failures=30, monitor=None, effects=None, tracking=None,
                 media=None, roost=None):
        self.source = source
        self.pipeline = pipeline
        self.width = width
        self.height = height
        self.fps = fps
        self.jpeg_quality = jpeg_quality
        self.max_failures = max_failures
        self.monitor = monitor or PerformanceMonitor()
        self._effects = effects
        self._tracking = tracking
        self._media = media
        self._roost = roost
        self._renderer = EffectRenderer()
        self._animator = LookAnimator()
        self._brightness = 0.0
        self._brightness_at = 0.0
        self._look = "bare"
        self._perch = dict(PERCH_EMPTY)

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
        self._stats = {
            "faces": 0,
            "pose": False,
            "landmarks": False,
            "tracking": True,
            "face_boxes": [],
        }
        self._viewers = 0
        self._last_frame = None
        self._recorder = None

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
                                "The camera stopped sending frames. HootCam "
                                "will reconnect by itself when it comes back."
                            )
                            return
                        time.sleep(0.1)
                        continue
                    failures = 0
                    self.monitor.record_capture()

                    if self._effects is not None:
                        render = self._animator.step(
                            self._effects.data, time.perf_counter()
                        )
                        self._look = str(render.get("look", "bare"))
                        frame = self._renderer.apply(frame, render)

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

                    now = time.perf_counter()
                    if now - self._brightness_at > 0.5:
                        small = frame if max(frame.shape[:2]) < 120 else cv2.resize(
                            frame, (96, 54), interpolation=cv2.INTER_AREA
                        )
                        self._brightness = round(float(small.mean()), 1)
                        self._brightness_at = now
                    perch = perch_guidance(
                        stats.get("face_boxes") or [], self._size[0], self._size[1]
                    )

                    with self._condition:
                        self._jpeg = jpeg.tobytes()
                        self._frame_id += 1
                        self._stats = stats
                        self._last_frame = frame
                        self._perch = perch
                        self._condition.notify_all()

                    self._feed_recorder(frame)
                    if self._roost is not None:
                        self._roost.capture(
                            frame,
                            brightness=self._brightness,
                            faces=stats.get("faces", 0),
                        )

                    remaining = frame_interval - (time.perf_counter() - started)
                    if remaining > 0:
                        time.sleep(remaining)
        except Exception as exc:  # keep the server alive and report the reason
            self._set_error("Video processing failed: {0}".format(exc))
        finally:
            self._release()

    def _feed_recorder(self, frame):
        recorder = self._recorder
        if recorder is None or not recorder.active:
            return
        recorder.submit(frame)
        if recorder.limit_reached:
            self._recorder = None
            try:
                recorder.stop()
            except Exception:
                pass

    def close(self):
        """Stop the recorder, the reader thread, and release the device."""
        self._stop.set()
        with self._condition:
            self._condition.notify_all()
        recorder, self._recorder = self._recorder, None
        if recorder is not None and recorder.active:
            try:
                recorder.stop()
            except Exception:
                pass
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

    @property
    def running(self):
        with self._condition:
            return bool(
                self._thread is not None
                and self._thread.is_alive()
                and not self._error
            )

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
                "faces": self._stats.get("faces", 0),
                "pose": bool(self._stats.get("pose")),
                "landmarks": bool(self._stats.get("landmarks")),
                "error": self._error,
                "source": str(self.source),
                "source_kind": self._kind,
                "resolution": list(self._size),
                "viewers": self._viewers,
                "performance": performance,
                "effects": dict(self._effects.data) if self._effects else None,
                "tracking": dict(self._tracking.data) if self._tracking else None,
                "recording": self.recording_status(),
                "brightness": self._brightness,
                # The chosen plumage, not the frame halfway through a blend.
                "look": str(self._effects.data.get("look", self._look))
                if self._effects
                else self._look,
                "perch": dict(self._perch),
            }

    def perch(self):
        """Cached framing guidance, for the fast coach poll."""
        with self._condition:
            return dict(self._perch)

    # -- snapshots and recording -------------------------------------------
    def snapshot(self):
        """Save the current picture and return its gallery item."""
        with self._condition:
            frame = self._last_frame
            error = self._error
        if error:
            raise RuntimeError(error)
        if frame is None:
            raise RuntimeError("Wait for the first camera frame, then try again.")
        if self._media is None:
            raise RuntimeError("No media folder is set.")
        item = self._media.save_jpeg(frame)
        if item is None:
            raise RuntimeError(
                "Could not save the snapshot. Check the media folder in Settings."
            )
        return item

    def start_recording(self):
        if not self.running:
            raise RuntimeError("The camera is not running. Reconnect it first.")
        if self._media is None:
            raise RuntimeError("No media folder is set.")
        recorder = self._recorder
        if recorder is not None and recorder.active:
            raise RuntimeError("A recording is already running.")
        recorder = self._media.recorder(self._size, self.fps)
        if not recorder.start():
            raise RuntimeError(recorder.error or "Cannot start recording.")
        self._recorder = recorder
        return recorder.info()

    def stop_recording(self):
        recorder, self._recorder = self._recorder, None
        if recorder is None:
            raise RuntimeError("No recording is running.")
        return recorder.stop()

    def recording_status(self):
        recorder = self._recorder
        if recorder is None:
            return {
                "active": False,
                "name": None,
                "seconds": 0.0,
                "frames": 0,
                "dropped": 0,
                "fps": float(self.fps or 0),
                "limit_seconds": 1800.0,
            }
        return recorder.info()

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

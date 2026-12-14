"""Performance numbers for the status line and the monitor panel."""

import collections
import threading
import time


def _rate(times):
    """Frames per second from a deque of timestamps."""
    if len(times) < 2:
        return 0.0
    span = times[-1] - times[0]
    if span <= 0:
        return 0.0
    return (len(times) - 1) / span


class PerformanceMonitor:
    """Track capture rate, detection rate, frame time, late frames and CPU use.

    late_frames counts frames that took longer than the target interval, so the
    loop fell behind and the picture stutters. dropped_fps estimates source
    frames that never reached the page, from the source frame rate and the real
    capture rate. A camera driver hides its own buffer, so dropped_fps is an
    estimate; the status shows it apart from the measured numbers.
    """

    def __init__(self, window=30, clock=time.perf_counter,
                 cpu_clock=time.process_time):
        self._window = window
        self._clock = clock
        self._cpu_clock = cpu_clock
        self._lock = threading.Lock()
        self._capture_times = collections.deque(maxlen=window)
        self._frame_times = collections.deque(maxlen=window)
        self._durations = collections.deque(maxlen=window)
        self._frames = 0
        self._late = 0
        self._last_snapshot = clock()
        self._last_cpu = cpu_clock()
        self._cpu_value = 0.0

    def record_capture(self):
        """Count one frame read from the source."""
        with self._lock:
            self._capture_times.append(self._clock())

    def record_frame(self, duration, target_interval=None):
        """Count one processed frame and how long it took, in seconds."""
        with self._lock:
            now = self._clock()
            self._frame_times.append(now)
            self._durations.append(duration)
            self._frames += 1
            if target_interval and duration > target_interval:
                self._late += 1
            return now

    def snapshot(self, source_fps=0.0):
        """Return the current numbers. Also refreshes the CPU baseline."""
        with self._lock:
            now = self._clock()
            cpu_now = self._cpu_clock()
            frame_ms = 0.0
            if self._durations:
                frame_ms = 1000.0 * sum(self._durations) / len(self._durations)

            capture_fps = _rate(self._capture_times)
            detection_fps = _rate(self._frame_times)

            wall = now - self._last_snapshot
            # Several tabs can poll together. Only refresh the CPU baseline
            # when enough time has passed, so a burst does not fake a spike.
            if wall >= 0.25:
                self._cpu_value = max(
                    0.0, 100.0 * (cpu_now - self._last_cpu) / wall
                )
                self._last_snapshot = now
                self._last_cpu = cpu_now

            source = float(source_fps or 0.0)
            dropped = max(0.0, source - capture_fps) if source > 0 else 0.0

            return {
                "capture_fps": round(capture_fps, 1),
                "detection_fps": round(detection_fps, 1),
                "frame_ms": round(frame_ms, 1),
                "source_fps": round(source, 1),
                "dropped_fps": round(dropped, 1),
                "late_frames": self._late,
                "frames": self._frames,
                "cpu_percent": round(self._cpu_value, 1),
            }

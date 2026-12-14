"""Open a camera, a video file, or the built-in test pattern."""

import os

import cv2
import numpy as np

SYNTHETIC = "synthetic"


class SyntheticSource:
    """Draw a moving test pattern, so HootCam runs without a webcam.

    Set HOOTCAM_CAMERA=synthetic to try the interface and the overlay on a
    machine with no camera. It behaves like a capture object on purpose.
    """

    def __init__(self, width, height, fps):
        self.width = int(width or 640)
        self.height = int(height or 480)
        self.fps = float(fps or 24)
        self._index = 0
        self._released = False

    def isOpened(self):
        return not self._released

    def read(self):
        if self._released:
            return False, None
        frame = np.zeros((self.height, self.width, 3), np.uint8)
        frame[:, :, 0] = np.linspace(40, 90, self.width, dtype=np.uint8)[None, :]
        frame[:, :, 1] = np.linspace(10, 40, self.height, dtype=np.uint8)[:, None]
        x = int(self.width / 2 + self.width / 4 * np.sin(self._index / 20.0))
        y = int(self.height / 2 + self.height / 6 * np.cos(self._index / 15.0))
        cv2.circle(frame, (x, y), max(12, self.height // 8), (200, 220, 240), -1)
        cv2.putText(
            frame,
            "HootCam test pattern",
            (16, 32),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            "frame {0}".format(self._index),
            (16, self.height - 16),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (220, 220, 220),
            1,
            cv2.LINE_AA,
        )
        self._index += 1
        return True, frame

    def set(self, prop, value):
        return False

    def release(self):
        self._released = True


def _camera_candidates(index):
    backend = None
    if os.name == "nt":
        # DirectShow starts faster and is more reliable on Windows.
        backend = cv2.CAP_DSHOW
    elif hasattr(cv2, "CAP_V4L2"):
        backend = cv2.CAP_V4L2
    if backend is None:
        return [(index, None)]
    return [(index, backend), (index, None)]


def open_source(source, width, height, fps):
    """Return (reader, kind, error). kind is camera, file or synthetic."""
    text = str(source).strip()

    if text.lower() == SYNTHETIC:
        return SyntheticSource(width, height, fps), SYNTHETIC, None

    if text.isdigit():
        index = int(text)
        for candidate, backend in _camera_candidates(index):
            capture = (
                cv2.VideoCapture(candidate)
                if backend is None
                else cv2.VideoCapture(candidate, backend)
            )
            if capture.isOpened():
                if width and height:
                    capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                if fps:
                    capture.set(cv2.CAP_PROP_FPS, fps)
                return capture, "camera", None
            capture.release()
        return None, "camera", (
            "No camera found at source '{0}'. Connect a webcam, close other "
            "apps that use it, then reload the page. On Windows, allow camera "
            "access in Settings > Privacy > Camera. To try the interface "
            "without a camera, set HOOTCAM_CAMERA=synthetic.".format(text)
        )

    capture = cv2.VideoCapture(text)
    if capture.isOpened():
        return capture, "file", None
    capture.release()
    return None, "file", (
        "Cannot open the video file '{0}'. Check the path in "
        "HOOTCAM_CAMERA.".format(text)
    )

"""Shared test fixtures. No webcam is needed for any test."""

import cv2
import numpy as np
import pytest

from hootcam import create_app


class StubPipeline:
    """Stand-in for the detection pipeline: no MediaPipe, no CPU cost."""

    def __init__(self, confidence=0.5, max_side=640, live=None):
        self.confidence = confidence
        self.max_side = max_side
        self.live = live

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def process(self, frame):
        return frame, {"faces": 0, "pose": False}


class FakeCamera:
    """Camera double for route tests."""

    error = None

    def status(self):
        return {
            "running": True,
            "fps": 12.5,
            "faces": 1,
            "pose": True,
            "error": None,
            "source": "0",
            "source_kind": "camera",
            "resolution": [1280, 720],
        }

    def frames(self):
        yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: 1\r\n\r\nx\r\n"


class FailingCamera:
    """Camera double for the no-camera path."""

    error = "No camera found at source '9'."

    def status(self):
        return {
            "running": False,
            "fps": 0.0,
            "faces": 0,
            "pose": False,
            "error": self.error,
            "source": "9",
            "source_kind": "camera",
            "resolution": [1280, 720],
        }

    def frames(self):
        return iter(())


@pytest.fixture
def stub_pipeline():
    return StubPipeline()


@pytest.fixture
def sample_video(tmp_path):
    """A short MJPG clip, so tests need no webcam."""
    path = tmp_path / "sample.avi"
    writer = cv2.VideoWriter(
        str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10.0, (160, 120)
    )
    assert writer.isOpened(), "OpenCV could not open a video writer"
    for index in range(20):
        frame = np.full((120, 160, 3), 50, np.uint8)
        cv2.circle(frame, (20 + index * 6, 60), 18, (210, 220, 230), -1)
        writer.write(frame)
    writer.release()
    return str(path)


@pytest.fixture
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "CAMERA_SOURCE": "synthetic",
            "RESOLUTION": (320, 240),
            "TARGET_FPS": 10,
            "IDLE_TIMEOUT": 0,
            "MEDIA_DIR": str(tmp_path),
            "DATA_DIR": str(tmp_path / "data"),
            "SETTINGS_PATH": str(tmp_path / "data" / "settings.json"),
        }
    )
    yield application
    application.extensions["hootcam"].camera.close()


@pytest.fixture
def client(app):
    return app.test_client()

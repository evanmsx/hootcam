import cv2

from hootcam.camera import source
from hootcam.camera.source import SYNTHETIC, open_source


class RecordingCapture:
    """Fake capture that records the settings it is asked for."""

    def __init__(self):
        self.calls = []

    def set(self, prop, value):
        self.calls.append((prop, value))
        return True


def test_open_source_video_file(sample_video):
    capture, kind, error = open_source(sample_video, 0, 0, 0)
    try:
        assert kind == "file"
        assert error is None
        assert capture.isOpened()
        assert int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)) == 160
        assert int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)) == 120
    finally:
        capture.release()


def test_open_source_synthetic_reports_its_size():
    capture, kind, error = open_source("synthetic", 320, 240, 15)
    try:
        assert kind == SYNTHETIC
        assert error is None
        assert int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)) == 320
        assert int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)) == 240
        assert int(capture.get(cv2.CAP_PROP_FPS)) == 15
    finally:
        capture.release()


def test_open_source_missing_file_reports_an_error(tmp_path):
    capture, kind, error = open_source(str(tmp_path / "nope.avi"), 0, 0, 0)
    assert capture is None
    assert kind == "file"
    assert "Cannot open the video file" in error


def test_windows_setup_asks_for_mjpg_before_the_size(monkeypatch):
    monkeypatch.setattr(source, "IS_WINDOWS", True)
    capture = RecordingCapture()

    source.configure_capture(capture, 1280, 720, 30)

    props = [prop for prop, _ in capture.calls]
    assert props[0] == cv2.CAP_PROP_FOURCC
    assert capture.calls[0][1] == cv2.VideoWriter_fourcc(*"MJPG")
    assert props.index(cv2.CAP_PROP_FRAME_WIDTH) < props.index(cv2.CAP_PROP_FPS)
    assert cv2.CAP_PROP_BUFFERSIZE in props


def test_other_platforms_skip_the_mjpg_request(monkeypatch):
    monkeypatch.setattr(source, "IS_WINDOWS", False)
    capture = RecordingCapture()

    source.configure_capture(capture, 640, 480, 15)

    props = [prop for prop, _ in capture.calls]
    assert cv2.CAP_PROP_FOURCC not in props
    assert cv2.CAP_PROP_BUFFERSIZE in props
    assert props.index(cv2.CAP_PROP_FRAME_WIDTH) < props.index(cv2.CAP_PROP_FPS)

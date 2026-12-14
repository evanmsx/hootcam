import time

from hootcam.camera.source import SyntheticSource
from hootcam.camera.stream import CameraStream


def _wait_for_frames(stream, timeout=5.0):
    deadline = time.time() + timeout
    while stream.status()["fps"] == 0 and time.time() < deadline:
        time.sleep(0.02)
    return stream.status()


def test_stream_reads_a_video_file(sample_video, stub_pipeline):
    stream = CameraStream(sample_video, stub_pipeline, 160, 120, 10, 80)
    try:
        assert stream.start() is True
        status = _wait_for_frames(stream)
        assert status["running"] is True
        assert status["fps"] > 0
        assert status["source_kind"] == "file"

        chunk = next(stream.frames())
        assert b"--frame" in chunk
        assert b"Content-Type: image/jpeg" in chunk
        assert chunk.endswith(b"\r\n")
    finally:
        stream.close()

    assert stream.status()["running"] is False


def test_stream_missing_file_reports_an_error(tmp_path, stub_pipeline):
    stream = CameraStream(str(tmp_path / "missing.avi"), stub_pipeline, 160, 120, 10, 80)
    assert stream.start() is False
    assert "Cannot open the video file" in stream.error
    assert stream.status()["running"] is False
    stream.close()


def test_stream_synthetic_source_needs_no_camera(stub_pipeline):
    stream = CameraStream("synthetic", stub_pipeline, 320, 240, 15, 80)
    try:
        assert stream.start() is True
        status = _wait_for_frames(stream)
        assert status["running"] is True
        assert status["source_kind"] == "synthetic"
        assert status["resolution"] == [320, 240]
    finally:
        stream.close()


def test_stream_reports_real_frame_size_from_the_device(stub_pipeline):
    stream = CameraStream("synthetic", stub_pipeline, 640, 480, 15, 80)
    try:
        stream.start()
        assert stream.status()["resolution"] == [640, 480]
    finally:
        stream.close()


def test_stream_counts_viewers(stub_pipeline):
    stream = CameraStream("synthetic", stub_pipeline, 160, 120, 15, 80)
    try:
        stream.start()
        frames = stream.frames()
        assert next(frames)
        assert stream.viewers == 1

        frames.close()
        assert stream.viewers == 0
    finally:
        stream.close()


def test_stream_reports_performance_numbers(stub_pipeline):
    stream = CameraStream("synthetic", stub_pipeline, 160, 120, 15, 80)
    try:
        stream.start()
        time.sleep(0.3)
        status = stream.status()
        performance = status["performance"]
        for key in (
            "capture_fps",
            "detection_fps",
            "frame_ms",
            "source_fps",
            "dropped_fps",
            "late_frames",
            "frames",
            "cpu_percent",
        ):
            assert key in performance
        assert performance["frames"] > 0
        assert status["fps"] > 0
        assert status["resolution"] == [160, 120]
    finally:
        stream.close()


def test_synthetic_source_draws_frames():
    source = SyntheticSource(320, 240, 15)
    ok, frame = source.read()
    assert ok is True
    assert frame.shape == (240, 320, 3)
    assert frame.max() > 0

    source.release()
    assert source.read() == (False, None)

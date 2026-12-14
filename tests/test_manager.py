from hootcam.camera.manager import CameraManager

from .conftest import StubPipeline


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def _config(idle_timeout=0.0, source="synthetic"):
    return {
        "RESOLUTION": (160, 120),
        "CAMERA_SOURCE": source,
        "TARGET_FPS": 10,
        "JPEG_QUALITY": 80,
        "DETECTION_CONFIDENCE": 0.5,
        "DETECTION_MAX_SIDE": 320,
        "MAX_READ_FAILURES": 5,
        "IDLE_TIMEOUT": idle_timeout,
    }


def test_manager_creates_one_shared_camera():
    manager = CameraManager(_config(), pipeline_factory=StubPipeline)
    try:
        first = manager.get()
        assert manager.get() is first
        assert first.status()["running"] is True
        assert manager.active is True
    finally:
        manager.close()

    assert manager.active is False


def test_manager_reports_a_missing_source_without_crashing(tmp_path):
    manager = CameraManager(
        _config(source=str(tmp_path / "missing.avi")),
        pipeline_factory=StubPipeline,
    )
    try:
        camera = manager.get()
        assert camera.error
        assert camera.status()["running"] is False
    finally:
        manager.close()


def test_manager_keeps_a_recently_used_camera():
    clock = FakeClock()
    manager = CameraManager(
        _config(idle_timeout=1.0), pipeline_factory=StubPipeline, clock=clock
    )
    try:
        manager.get()
        clock.advance(0.5)
        assert manager.close_if_idle() is False
    finally:
        manager.close()


def test_manager_stops_an_idle_camera():
    clock = FakeClock()
    manager = CameraManager(
        _config(idle_timeout=1.0), pipeline_factory=StubPipeline, clock=clock
    )
    try:
        manager.get()
        clock.advance(1.5)
        assert manager.close_if_idle() is True
        assert manager.active is False
    finally:
        manager.close()


def test_manager_reopens_the_camera_after_an_idle_stop():
    clock = FakeClock()
    manager = CameraManager(
        _config(idle_timeout=1.0), pipeline_factory=StubPipeline, clock=clock
    )
    try:
        first = manager.get()
        clock.advance(2.0)
        assert manager.close_if_idle() is True

        second = manager.get()
        assert second is not first
        assert second.status()["running"] is True
    finally:
        manager.close()


def test_an_open_viewer_prevents_the_idle_stop():
    clock = FakeClock()
    manager = CameraManager(
        _config(idle_timeout=1.0), pipeline_factory=StubPipeline, clock=clock
    )
    try:
        camera = manager.get()
        frames = camera.frames()
        assert next(frames)

        clock.advance(5.0)
        assert manager.close_if_idle() is False

        frames.close()
        clock.advance(0.1)
        assert manager.close_if_idle() is True
    finally:
        manager.close()


def test_idle_timeout_zero_disables_the_watcher():
    clock = FakeClock()
    manager = CameraManager(
        _config(idle_timeout=0), pipeline_factory=StubPipeline, clock=clock
    )
    try:
        manager.get()
        clock.advance(60.0)
        assert manager.close_if_idle() is False
        assert manager.active is True
    finally:
        manager.close()

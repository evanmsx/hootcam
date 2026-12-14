from hootcam.processing.metrics import PerformanceMonitor


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def _monitor():
    clock = FakeClock()
    cpu = FakeClock()
    return PerformanceMonitor(clock=clock, cpu_clock=cpu), clock, cpu


def test_rates_and_frame_time():
    monitor, clock, _ = _monitor()
    for _ in range(10):
        monitor.record_capture()
        monitor.record_frame(0.02, 0.04)
        clock.advance(0.1)

    snap = monitor.snapshot(source_fps=10.0)
    assert snap["capture_fps"] == 10.0
    assert snap["detection_fps"] == 10.0
    assert snap["frame_ms"] == 20.0
    assert snap["late_frames"] == 0
    assert snap["dropped_fps"] == 0.0
    assert snap["frames"] == 10


def test_late_frames_count_slow_frames():
    monitor, clock, _ = _monitor()
    for _ in range(3):
        monitor.record_frame(0.06, 0.04)
        clock.advance(0.1)

    assert monitor.snapshot()["late_frames"] == 3


def test_dropped_fps_compares_source_and_capture_rates():
    monitor, clock, _ = _monitor()
    for _ in range(10):
        monitor.record_capture()
        clock.advance(0.1)

    assert monitor.snapshot(source_fps=24.0)["dropped_fps"] == 14.0


def test_cpu_percent_uses_process_time():
    monitor, clock, cpu = _monitor()
    clock.advance(2.0)
    cpu.advance(1.0)

    assert monitor.snapshot()["cpu_percent"] == 50.0


def test_cpu_is_stable_when_several_tabs_poll_together():
    monitor, clock, cpu = _monitor()
    clock.advance(2.0)
    cpu.advance(1.0)
    assert monitor.snapshot()["cpu_percent"] == 50.0

    clock.advance(0.1)
    cpu.advance(0.1)
    assert monitor.snapshot()["cpu_percent"] == 50.0

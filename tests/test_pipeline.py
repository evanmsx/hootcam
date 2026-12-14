import numpy as np

from hootcam.processing.frames import scaled_copy
from hootcam.processing.pipeline import Pipeline


def test_scaled_copy_limits_the_long_side():
    frame = np.zeros((1000, 500, 3), np.uint8)
    small = scaled_copy(frame, 640)
    assert max(small.shape[:2]) == 640
    assert small.shape[0] == 640


def test_scaled_copy_keeps_small_frames():
    frame = np.zeros((120, 160, 3), np.uint8)
    assert scaled_copy(frame, 640) is frame


def test_pipeline_detects_on_a_blank_frame():
    frame = np.zeros((240, 320, 3), np.uint8)
    with Pipeline(confidence=0.5, max_side=320) as pipeline:
        result, stats = pipeline.process(frame)
    assert result.shape == (240, 320, 3)
    assert stats["faces"] == 0
    assert stats["pose"] is False
    assert stats["landmarks"] is False
    assert stats["tracking"] is True


def test_pipeline_can_process_more_than_one_frame():
    with Pipeline(confidence=0.5, max_side=320) as pipeline:
        first = pipeline.process(np.zeros((120, 160, 3), np.uint8))[1]
        second = pipeline.process(np.zeros((120, 160, 3), np.uint8))[1]
    assert first == second
    assert first["faces"] == 0 and first["pose"] is False


def test_pipeline_can_turn_tracking_off_without_a_restart():
    from hootcam.state import LiveState
    from hootcam.tracking.settings import default_tracking

    live = LiveState(default_tracking())
    with Pipeline(confidence=0.5, max_side=320, live=live) as pipeline:
        assert pipeline.process(np.zeros((120, 160, 3), np.uint8))[1]["tracking"] is True
        live.update({"enabled": False})
        assert pipeline.process(np.zeros((120, 160, 3), np.uint8))[1]["tracking"] is False

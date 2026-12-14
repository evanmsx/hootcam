from hootcam.camera.settings import parse_resolution, validate_camera_update


def test_valid_update_is_normalised():
    settings, errors = validate_camera_update(
        {"source": "2", "resolution": "960x540", "fps": "30"}
    )
    assert errors == []
    assert settings == {"source": "2", "resolution": (960, 540), "fps": 30}


def test_synthetic_source_is_allowed():
    settings, errors = validate_camera_update({"source": "synthetic"})
    assert errors == []
    assert settings["source"] == "synthetic"


def test_unknown_source_is_rejected():
    for source in ("abc", "../etc", "-1", "9", "", "https://example.com"):
        settings, errors = validate_camera_update({"source": source})
        assert settings == {}
        assert errors


def test_unknown_resolution_is_rejected():
    for resolution in ("100x100", "3840x2160", "1280x720x2", 1280, None):
        settings, errors = validate_camera_update({"resolution": resolution})
        assert settings == {}
        assert errors


def test_frame_rate_limits_are_enforced():
    for fps in (0, 4, 61, 1000, "fast", None):
        settings, errors = validate_camera_update({"fps": fps})
        assert settings == {}
        assert errors


def test_empty_update_is_rejected():
    settings, errors = validate_camera_update({})
    assert settings == {}
    assert errors


def test_non_object_body_is_rejected():
    settings, errors = validate_camera_update(["source", "0"])
    assert settings == {}
    assert errors


def test_extra_keys_are_ignored():
    settings, errors = validate_camera_update({"source": "1", "camera_path": "/etc/passwd"})
    assert errors == []
    assert settings == {"source": "1"}


def test_parse_resolution_accepts_text_and_pairs():
    assert parse_resolution("1280x720") == (1280, 720)
    assert parse_resolution([640, 360]) == (640, 360)
    assert parse_resolution("640X360") == (640, 360)
    assert parse_resolution("bad") is None

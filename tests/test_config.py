from hootcam.config import DEFAULT_RESOLUTION, default_media_dir, load_config


def test_defaults_are_local_and_sane():
    config = load_config({})
    assert config["HOST"] == "127.0.0.1"
    assert config["PORT"] == 5000
    assert config["RESOLUTION"] == DEFAULT_RESOLUTION
    assert config["CAMERA_SOURCE"] == "0"
    assert config["DETECTION_MAX_SIDE"] == 640


def test_environment_overrides():
    config = load_config(
        {
            "HOOTCAM_CAMERA": "synthetic",
            "HOOTCAM_PORT": "8080",
            "HOOTCAM_RESOLUTION": "960x540",
            "HOOTCAM_CONFIDENCE": "0.7",
            "HOOTCAM_MEDIA_DIR": "/tmp/media",
            "HOOTCAM_HOST": "0.0.0.0",
        }
    )
    assert config["CAMERA_SOURCE"] == "synthetic"
    assert config["PORT"] == 8080
    assert config["RESOLUTION"] == (960, 540)
    assert config["DETECTION_CONFIDENCE"] == 0.7
    assert config["MEDIA_DIR"] == "/tmp/media"
    assert config["HOST"] == "0.0.0.0"


def test_bad_values_fall_back():
    config = load_config(
        {"HOOTCAM_PORT": "abc", "HOOTCAM_RESOLUTION": "wide", "HOOTCAM_CONFIDENCE": "2"}
    )
    assert config["PORT"] == 5000
    assert config["RESOLUTION"] == DEFAULT_RESOLUTION
    assert config["DETECTION_CONFIDENCE"] == 0.5


def test_media_dir_default_uses_videos_folder():
    path = default_media_dir({})
    assert path.name == "HootCam"
    assert path.parent.name == "Videos"

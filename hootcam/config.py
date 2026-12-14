"""HootCam settings.

Every value can be overridden with an environment variable, so the defaults
work on a normal Windows laptop without editing this file.
"""

import os
from pathlib import Path

DEFAULT_RESOLUTION = (1280, 720)
DEFAULT_DETECTION_MAX_SIDE = 640
DEFAULT_TARGET_FPS = 24
DEFAULT_JPEG_QUALITY = 80


def _text(env, name, default=""):
    value = env.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def _int(env, name, default, minimum=1):
    try:
        value = int(_text(env, name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if value >= minimum else default


def _float(env, name, default, low=0.0, high=1.0):
    try:
        value = float(_text(env, name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if low <= value <= high else default


def _flag(env, name, default=False):
    return _text(env, name, "1" if default else "0").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def parse_resolution(text):
    """Turn "1280x720" into (1280, 720). Bad input gives the default."""
    try:
        width, height = str(text).lower().split("x", 1)
        return max(320, int(width)), max(240, int(height))
    except (AttributeError, ValueError):
        return DEFAULT_RESOLUTION


def default_data_dir(env=None):
    """Folder for settings and thumbnails, next to the application code."""
    env = os.environ if env is None else env
    override = _text(env, "HOOTCAM_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parent.parent / "data"


def default_media_dir(env=None):
    """Folder for recordings and snapshots: Videos/HootCam in the home folder."""
    env = os.environ if env is None else env
    override = _text(env, "HOOTCAM_MEDIA_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / "Videos" / "HootCam"


def load_config(env=None):
    """Read all settings from the environment. Returns a dict for Flask."""
    env = os.environ if env is None else env
    width, height = parse_resolution(_text(env, "HOOTCAM_RESOLUTION", "1280x720"))
    return {
        "SECRET_KEY": _text(env, "HOOTCAM_SECRET_KEY", "dev-only-change-me"),
        "DEBUG": _flag(env, "HOOTCAM_DEBUG"),
        # Local only by default. Set HOOTCAM_HOST=0.0.0.0 to allow LAN access.
        "HOST": _text(env, "HOOTCAM_HOST", "127.0.0.1"),
        "PORT": _int(env, "HOOTCAM_PORT", 5000),
        # Camera index, a video file path, or "synthetic" for a test pattern.
        "CAMERA_SOURCE": _text(env, "HOOTCAM_CAMERA", "0"),
        "RESOLUTION": (width, height),
        "TARGET_FPS": _int(env, "HOOTCAM_FPS", DEFAULT_TARGET_FPS),
        "JPEG_QUALITY": _int(env, "HOOTCAM_JPEG_QUALITY", DEFAULT_JPEG_QUALITY),
        "MAX_READ_FAILURES": 30,
        # Stop the camera this many seconds after the last viewer leaves.
        # 0 keeps it on until the app stops.
        "IDLE_TIMEOUT": _int(env, "HOOTCAM_IDLE_TIMEOUT", 15, minimum=0),
        "DETECTION_CONFIDENCE": _float(env, "HOOTCAM_CONFIDENCE", 0.5),
        "DETECTION_MAX_SIDE": DEFAULT_DETECTION_MAX_SIDE,
        "MEDIA_DIR": str(default_media_dir(env)),
        # Settings file and thumbnail cache. Never inside the media folder.
        "DATA_DIR": str(default_data_dir(env)),
        "SETTINGS_PATH": str(default_data_dir(env) / "settings.json"),
        "PERSIST_SETTINGS": True,
    }

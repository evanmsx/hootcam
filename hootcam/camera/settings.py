"""Validate camera settings that come from the browser.

The browser may change only what this module allows. A path, an unknown size
or a wild frame rate is rejected before the camera is touched.
"""

ALLOWED_RESOLUTIONS = (
    (640, 360),
    (960, 540),
    (1280, 720),
    (1600, 900),
    (1920, 1080),
)
MIN_FPS = 5
MAX_FPS = 60
MAX_CAMERA_INDEX = 4


def _resolution_text():
    return ", ".join("{0}x{1}".format(w, h) for w, h in ALLOWED_RESOLUTIONS)


def parse_resolution(value):
    """Accept "1280x720" or [1280, 720]. Return (width, height) or None."""
    if isinstance(value, (list, tuple)) and len(value) == 2:
        parts = list(value)
    elif isinstance(value, str):
        parts = value.lower().split("x")
    else:
        return None
    if len(parts) != 2:
        return None
    try:
        width, height = int(parts[0]), int(parts[1])
    except (TypeError, ValueError):
        return None
    if (width, height) not in ALLOWED_RESOLUTIONS:
        return None
    return (width, height)


def validate_camera_update(payload):
    """Return (settings, errors). settings holds only valid keys."""
    if not isinstance(payload, dict):
        return {}, ["Send a JSON object."]

    settings = {}
    errors = []

    if "source" in payload:
        source = str(payload["source"]).strip()
        if source.lower() == "synthetic":
            settings["source"] = "synthetic"
        elif source.isdigit() and 0 <= int(source) <= MAX_CAMERA_INDEX:
            settings["source"] = str(int(source))
        else:
            errors.append(
                "Camera must be a number from 0 to {0}, or 'synthetic'.".format(
                    MAX_CAMERA_INDEX
                )
            )

    if "resolution" in payload:
        resolution = parse_resolution(payload["resolution"])
        if resolution is None:
            errors.append("Resolution must be one of: " + _resolution_text() + ".")
        else:
            settings["resolution"] = resolution

    if "fps" in payload:
        try:
            fps = int(payload["fps"])
        except (TypeError, ValueError):
            fps = None
        if fps is None or not MIN_FPS <= fps <= MAX_FPS:
            errors.append(
                "Frame rate must be a whole number from {0} to {1}.".format(
                    MIN_FPS, MAX_FPS
                )
            )
        else:
            settings["fps"] = fps

    if not settings and not errors:
        errors.append("No settings to change.")

    return settings, errors

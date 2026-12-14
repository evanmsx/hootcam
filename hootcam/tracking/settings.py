"""Tracking options that can change while the camera runs."""

DEFAULT_TRACKING = {
    "enabled": True,
    "faces": True,
    "pose": True,
    "landmarks": False,
    "confidence": 0.5,
    "model_complexity": 1,
}

FLAGS = ("enabled", "faces", "pose", "landmarks")


def default_tracking():
    return dict(DEFAULT_TRACKING)


def validate_tracking(payload):
    """Return (patch, errors) for a tracking update from the page."""
    if not isinstance(payload, dict):
        return {}, ["Send a JSON object."]

    patch = {}
    errors = []

    for key in FLAGS:
        if key in payload:
            if not isinstance(payload[key], bool):
                errors.append("{0} must be true or false.".format(key.capitalize()))
                continue
            patch[key] = payload[key]

    if "confidence" in payload:
        try:
            confidence = float(payload["confidence"])
        except (TypeError, ValueError):
            confidence = None
        if confidence is None or not 0.1 <= confidence <= 0.9:
            errors.append("Confidence must be a number from 0.1 to 0.9.")
        else:
            patch["confidence"] = round(confidence, 2)

    if "model_complexity" in payload:
        try:
            complexity = int(payload["model_complexity"])
        except (TypeError, ValueError):
            complexity = None
        if complexity not in (0, 1):
            errors.append("Pose model must be 0 (fast) or 1 (full).")
        else:
            patch["model_complexity"] = complexity

    if not patch and not errors:
        errors.append("No tracking settings to change.")

    return patch, errors

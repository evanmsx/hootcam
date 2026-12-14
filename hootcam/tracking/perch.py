"""Perch: quiet framing guidance for the face in the frame.

The rules are deliberately gentle. HootCam gives one short hint at a time and
says nothing when the framing is fine. It uses the face boxes that detection
already produces, so the coach costs no extra CPU.
"""

EMPTY = {
    "present": False,
    "state": "empty",
    "hint": "Sit where the light is and let HootCam find you.",
    "box": None,
}

GOOD = {
    "present": True,
    "state": "good",
    "hint": "Good perch.",
}


def _clamp(value, low=0.0, high=1.0):
    return max(low, min(high, float(value)))


def perch_guidance(boxes, width=None, height=None):
    """Turn face boxes into one hint and the box to draw.

    Boxes are normalized [x, y, w, h] in the frame. The largest face is the
    one the coach follows.
    """
    if not boxes:
        return dict(EMPTY)

    best = None
    best_area = 0.0
    for box in boxes:
        try:
            x, y, w, h = (float(part) for part in box[:4])
        except (TypeError, ValueError):
            continue
        x, y = _clamp(x), _clamp(y)
        w, h = _clamp(w), _clamp(h)
        if w <= 0 or h <= 0:
            continue
        area = w * h
        if area > best_area:
            best_area = area
            best = (x, y, min(w, 1.0 - x), min(h, 1.0 - y))

    if best is None:
        return dict(EMPTY)

    x, y, w, h = best
    centre_x = x + w / 2.0
    centre_y = y + h / 2.0

    result = {
        "present": True,
        "box": [round(x, 4), round(y, 4), round(w, 4), round(h, 4)],
        "centre": [round(centre_x, 4), round(centre_y, 4)],
    }

    if w < 0.10:
        result.update(state="far", hint="Move a little closer to the camera.")
    elif w > 0.62:
        result.update(state="near", hint="One small step back.")
    elif centre_x < 0.30:
        result.update(state="left", hint="Shift a little to your right.")
    elif centre_x > 0.70:
        result.update(state="right", hint="Shift a little to your left.")
    elif centre_y < 0.24:
        result.update(state="high", hint="Tilt the camera down a little.")
    elif centre_y > 0.78:
        result.update(state="low", hint="Tilt the camera up a little.")
    else:
        result.update(state="good", hint=GOOD["hint"])

    return result
